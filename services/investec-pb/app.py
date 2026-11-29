"""Investec Programmable Banking integration — HTTP surface (FastAPI).

READ-ONLY observability over a real, Investec-issued Programmable Banking
account: list accounts, read balance, read transactions, and verify saved
beneficiary readiness. Investec is the
licensed issuer; this service never issues cards, never moves money, and never
fabricates a balance or funding state. Value-moving actions (transfers/pay) are
intentionally absent and remain gated behind the runbook executor.

Auth/secrets: INVESTEC_CLIENT_ID / INVESTEC_CLIENT_SECRET / INVESTEC_API_KEY are
projected from Azure Key Vault (never inline). The service fails closed — /readyz
is false and API calls return 503 when credentials are absent.
"""

from __future__ import annotations

import json
import os
import sys
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

sys.path.insert(0, os.path.dirname(__file__))

import eventbus  # noqa: E402
from fastapi import FastAPI, Header, HTTPException, Request  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from investec_client import InvestecClient, InvestecError  # noqa: E402

from config import load_config  # noqa: E402

VERSION = "1.0.0"
SERVICE = "investec-pb"

app = FastAPI(title="KoreNet Investec Programmable Banking", version=VERSION)
_config = load_config()
_client: Optional[InvestecClient] = None


def _log(correlation_id: str, severity: str, message: str, **data: Any) -> None:
    sys.stdout.write(
        json.dumps(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "source": SERVICE,
                "correlationId": correlation_id,
                "severity": severity,
                "message": message,
                **({"data": data} if data else {}),
            }
        )
        + "\n"
    )
    sys.stdout.flush()


def _get_client() -> InvestecClient:
    global _client
    if _client is None:
        _client = InvestecClient(_config)
    return _client


def _corr(header: Optional[str]) -> str:
    return header or str(uuid.uuid4())


@app.get("/health")
def health() -> Dict[str, Any]:
    """Liveness — always 200 if the process is up."""
    return {"status": "ok", "service": SERVICE, "version": VERSION}


@app.get("/readyz")
def readyz() -> JSONResponse:
    """Readiness — fail closed when Investec credentials are not configured."""
    ready = _config.credentials_present
    return JSONResponse(
        status_code=200 if ready else 503,
        content={
            "status": "ready" if ready else "not-ready",
            "credentialsPresent": ready,
            "bankAccessChecked": False,
            "service": SERVICE,
        },
    )


def _handle(correlation_id: str, op: str, fn: Any) -> Dict[str, Any]:
    try:
        # Truth labels (canonical payment-truth doctrine): this surface is a
        # read-only proxy of upstream Investec account/bank data. Relayed bank
        # data is account/transport evidence at most — never rail settlement,
        # destination posting, or beneficiary credit — so the envelope states
        # provenance explicitly and asserts no evidence class.
        return {
            "correlationId": correlation_id,
            "provenance": "investec-upstream-read-only",
            "sourceAuthenticityVerified": False,
            "settlementVerified": False,
            "canonicalEvidenceClass": None,
            "data": fn(),
        }
    except InvestecError as err:
        _log(
            correlation_id,
            "HIGH",
            f"{op} failed",
            error=str(err),
            status=err.status,
            diagnostics=err.diagnostics,
        )
        eventbus.publish_error(
            correlation_id,
            f"INVESTEC_{op.upper()}_FAILED",
            f"{op} failed: {err}",
            context={"op": op, "status": err.status, "diagnostics": err.diagnostics},
        )
        # 503 for auth/credential failures, 502 for upstream errors
        code = 503 if (err.status in (401, 403) or "credentials" in str(err)) else 502
        raise HTTPException(
            status_code=code,
            detail={
                "error": str(err),
                "correlationId": correlation_id,
                "diagnostics": err.diagnostics,
            },
        )


@app.get("/api/v1/accounts")
def accounts(x_correlation_id: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    cid = _corr(x_correlation_id)
    return _handle(cid, "get_accounts", lambda: _get_client().get_accounts())


@app.get("/api/v1/accounts/{account_id}/balance")
def balance(
    account_id: str, x_correlation_id: Optional[str] = Header(default=None)
) -> Dict[str, Any]:
    cid = _corr(x_correlation_id)
    return _handle(cid, "get_balance", lambda: _get_client().get_balance(account_id))


@app.get("/api/v1/accounts/{account_id}/transactions")
def transactions(
    account_id: str,
    fromDate: Optional[str] = None,  # noqa: N803 (Investec query param name)
    toDate: Optional[str] = None,  # noqa: N803
    x_correlation_id: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    cid = _corr(x_correlation_id)
    return _handle(
        cid,
        "get_transactions",
        lambda: _get_client().get_transactions(account_id, fromDate, toDate),
    )


@app.get("/api/v1/profiles/{profile_id}/accounts/{account_id}/beneficiary-readiness")
def beneficiary_readiness(
    profile_id: str,
    account_id: str,
    accountLast4: str,  # noqa: N803 (public API query parameter)
    bank: str,
    x_correlation_id: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    if len(accountLast4) != 4 or not accountLast4.isdigit():
        raise HTTPException(status_code=400, detail="accountLast4 must be four digits")

    cid = _corr(x_correlation_id)

    def check() -> Dict[str, Any]:
        response = _get_client().get_beneficiaries(profile_id, account_id)
        beneficiaries = response.get("data", [])
        normalized_bank = bank.strip().casefold()

        def bank_matches(item: Dict[str, Any]) -> bool:
            bank_name = str(item.get("bank", "")).strip()
            bank_initials = "".join(
                word[0] for word in bank_name.split() if word and word[0].isalnum()
            ).casefold()
            return (
                normalized_bank in bank_name.casefold()
                or normalized_bank == bank_initials
            )

        matches = [
            item
            for item in beneficiaries
            if str(item.get("accountNumber", "")).endswith(accountLast4)
            and bank_matches(item)
        ]
        return {
            "beneficiaryFound": len(matches) == 1,
            "matchCount": len(matches),
            "accountNumberMasked": f"*******{accountLast4}",
            "bank": bank.strip(),
            "beneficiaryIdPresent": len(matches) == 1
            and bool(matches[0].get("beneficiaryId")),
            "priorPaymentRecorded": len(matches) == 1
            and bool(matches[0].get("lastPaymentDate")),
            "fasterPaymentAllowed": len(matches) == 1
            and matches[0].get("fasterPaymentAllowed") is True,
        }

    return _handle(cid, "get_beneficiary_readiness", check)


@app.exception_handler(Exception)
async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
    cid = _corr(request.headers.get("x-correlation-id"))
    _log(cid, "HIGH", "unhandled error", path=str(request.url.path), error=str(exc))
    eventbus.publish_error(
        cid,
        "INVESTEC_UNHANDLED",
        f"unhandled error: {exc}",
        context={"path": str(request.url.path)},
    )
    return JSONResponse(
        status_code=500,
        content={"error": "internal error", "correlationId": cid},
    )
