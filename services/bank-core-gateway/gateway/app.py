"""KoreNet Bank Core Gateway.

Connector-gateway contract implementation for USETTL member banks. Sits behind
/api/v1/connectors/{connectorId}/... and executes LICK-verified postings into
the KoreNet posting vault store (korenet-posting), resolving per-account vaults
from the member accountVaults map. Read endpoints are served from posting
history — no stubs: every route returns real vault data or an honest error.
"""

import hashlib
import hmac
import json
import os
import re
import time
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

app = FastAPI(title="KoreNet Bank Core Gateway", version="1.0.0")

POSTING_BASE = os.environ.get(
    "KORENET_POSTING_URL", "http://korenet-posting:8080"
).rstrip("/")
LICK_KEY_ENV = os.environ.get("GATEWAY_LICK_KEY_ENV", "LICK_HMAC_KEY")
MAX_CLOCK_SKEW_S = int(os.environ.get("LICK_MAX_SKEW_S", "600"))

_INSTITUTIONS = json.loads(
    (Path(__file__).parent / "institutions.json").read_text(encoding="utf-8")
)


def _lick_key() -> bytes:
    secret = os.environ.get(LICK_KEY_ENV, "")
    if not secret:
        raise RuntimeError(f"{LICK_KEY_ENV} not configured")
    # Mirror node-desk: base64-decode when the secret is well-formed b64.
    if len(secret) % 4 == 0 and re.fullmatch(r"[A-Za-z0-9+/]+={0,2}", secret):
        import base64

        return base64.b64decode(secret)
    return secret.encode("utf-8")


def _dec_str(v) -> str:
    if v is None:
        return ""
    d = Decimal(str(v))
    return format(d.normalize(), "f")


def _sig_payload(r: dict) -> str:
    return "|".join(
        [
            str(r.get("accountId") or ""),
            _dec_str(r.get("amount")),
            str(r.get("currency") or ""),
            str(r.get("postingType") or ""),
            str(r.get("valueDate") or ""),
            str(r.get("reference") or ""),
            str(r.get("authorizedBy") or ""),
            str(r.get("counterpartyAccount") or ""),
            str(r.get("counterpartyName") or ""),
            str(r.get("remittanceInfo") or ""),
            str(r.get("bookingInstructionId") or ""),
            str(r.get("uetr") or ""),
        ]
    )


def _verify_lick(r: dict) -> tuple[bool, str]:
    sig = (r.get("lickSignature") or "").strip()
    ts = r.get("lickTimestamp")
    if not sig or ts is None:
        return False, "MISSING_LICK_SIGNATURE"
    try:
        ts_i = int(ts)
    except (TypeError, ValueError):
        return False, "INVALID_LICK_TIMESTAMP"
    if abs(time.time() - ts_i) > MAX_CLOCK_SKEW_S:
        return False, "LICK_TIMESTAMP_EXPIRED"
    expected = hmac.new(
        _lick_key(), f"{_sig_payload(r)}\n{ts_i}".encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return (
        hmac.compare_digest(expected, sig),
        "INVALID_LICK_SIGNATURE" if expected != sig else "",
    )


def _institution(connector_id: str):
    return _INSTITUTIONS.get(connector_id) or _INSTITUTIONS.get(connector_id.lower())


def _resolve_vault(
    inst: dict,
    account_id: str,
    counterparty_account: str,
    posting_type: str,
    authorized_by: str = "",
) -> str | None:
    ptype = posting_type.upper()
    accounts = inst.get("accounts") or {}

    def _resolve_one(key):
        hit = accounts.get(str(key))
        return hit["vaultId"] if hit and hit.get("vaultId") else None

    if ptype == "CREDIT" and authorized_by.strip().lower() == "nodedesk":
        candidates = [
            inst.get("postingAccountId") or "",
            account_id,
            counterparty_account,
        ]
    elif ptype == "CREDIT":
        candidates = [counterparty_account, account_id]
    else:
        candidates = [account_id]

    # Fail-closed on ambiguous credit targets: when accountId and
    # counterpartyAccount are both set and resolve to *different* vaults,
    # the posting target is ambiguous. Historically the counterparty won
    # silently, which hopped intermediary credit legs into end-beneficiary
    # vaults — the systemic source of duplicate "-CREDIT" postings.
    if ptype == "CREDIT" and account_id and counterparty_account:
        vault_a = _resolve_one(account_id)
        vault_b = _resolve_one(counterparty_account)
        if vault_a and vault_b and vault_a != vault_b:
            raise AmbiguousCreditTarget(
                account_id, counterparty_account, vault_a, vault_b
            )

    for acct_key in candidates:
        vault = _resolve_one(acct_key)
        if vault:
            return vault
    return None  # hard block: no tenant-vault fallback on posting execution


class AmbiguousCreditTarget(Exception):
    def __init__(self, account_id, counterparty_account, vault_a, vault_b):
        super().__init__(
            f"Ambiguous credit target: accountId '{account_id}' -> {vault_a}, "
            f"counterpartyAccount '{counterparty_account}' -> {vault_b}"
        )
        self.account_id = account_id
        self.counterparty_account = counterparty_account
        self.vault_a = vault_a
        self.vault_b = vault_b


def _vault_linkages(inst: dict) -> dict:
    """Return non-routing vault linkage metadata.

    ``vaultLinkages`` is evidence/audit/unity metadata only. Posting-route
    resolution intentionally remains the scalar ``accounts[account].vaultId``
    lookup above; this helper must never be called by posting execution.
    """
    return inst.get("vaultLinkages") or {}


def _account_meta(inst: dict, account_id: str) -> dict:
    return (inst.get("accounts") or {}).get(str(account_id)) or {}


def _account_currency(inst: dict, account_id: str) -> str | None:
    return _account_meta(inst, account_id).get("currency")


def _epoch() -> str:
    return "EP-" + datetime.now(timezone.utc).strftime("%Y%m")


async def _posting_apply(payload: dict):
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(f"{POSTING_BASE}/api/posting/apply", json=payload)
        return resp.status_code, resp.json() if resp.content else {}


async def _posting_health():
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.get(f"{POSTING_BASE}/health")
        return (
            response.status_code == 200 and response.text.strip().lower() == "healthy"
        )


async def _posting_history(vault_id: str, epoch: str | None = None):
    epoch = epoch or _epoch()
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.get(
            f"{POSTING_BASE}/api/posting/history",
            params={"vaultId": vault_id, "epochId": epoch, "limit": 1000},
        )
        resp.raise_for_status()
        if resp.status_code != 200:
            raise httpx.HTTPStatusError(
                "Posting history did not return a completed result",
                request=resp.request,
                response=resp,
            )
        body = resp.json()
        if (
            not isinstance(body, dict)
            or body.get("success") is False
            or not isinstance(body.get("entries"), list)
        ):
            raise ValueError("Posting history response is incomplete")
        return body["entries"]


def _err(status: int, msg: str, **extra):
    return JSONResponse(
        {"success": False, "errorMessage": msg, **extra}, status_code=status
    )


@app.get("/health")
async def health():
    # A gateway that cannot sign postings or has no member registry cannot
    # serve traffic; report unready instead of a literal 200.
    try:
        if not _INSTITUTIONS:
            raise RuntimeError("institutions registry is empty")
        _lick_key()
    except Exception as exc:
        return JSONResponse(
            {
                "status": "error",
                "module": "bank-core-gateway",
                "errorMessage": str(exc),
            },
            status_code=503,
        )
    return {
        "status": "ok",
        "module": "bank-core-gateway",
        "institutions": len(_INSTITUTIONS),
    }


@app.get("/api/v1/connectors/{connector_id}/health")
async def connector_health(connector_id: str):
    inst = _institution(connector_id)
    if not inst:
        return _err(404, f"Connector '{connector_id}' not found")
    try:
        ready = await _posting_health()  # probe: read-only posting-service health
        if not ready:
            return _err(
                503,
                "Posting backend is not healthy",
                connectorId=connector_id,
                healthy=False,
            )
    except (httpx.HTTPError, ValueError):
        return _err(
            503,
            "Posting backend health unavailable",
            connectorId=connector_id,
            healthy=False,
        )
    return {
        "success": True,
        "connectorId": connector_id,
        "healthy": True,
        "systemName": "KoreNet Bank Core Gateway",
        "version": "1.0.0",
        "checkedAtUtc": datetime.now(timezone.utc).isoformat(),
        "metadata": {
            "tenantVaultId": inst["tenantVaultId"],
            "accounts": len(inst.get("accounts") or {}),
        },
    }


@app.get("/api/v1/connectors/{connector_id}/vault-linkages")
async def vault_linkages(connector_id: str):
    inst = _institution(connector_id)
    if not inst:
        return _err(404, f"Connector '{connector_id}' not found")
    return {
        "success": True,
        "connectorId": connector_id,
        "linkageSemantics": "EVIDENCE_UNITY_ONLY",
        "postingRouteAuthority": "accounts[accountRef].vaultId",
        "vaultLinkages": _vault_linkages(inst),
    }


@app.post("/api/v1/connectors/{connector_id}/posting/execute")
async def execute_posting(connector_id: str, request: Request):
    inst = _institution(connector_id)
    if not inst:
        return _err(404, f"Connector '{connector_id}' not found")
    try:
        r = await request.json()
    except Exception:
        return _err(400, "Invalid JSON body")

    ok, reason = _verify_lick(r)
    if not ok:
        return _err(400, "LICK signature verification failed", rejectReason=reason)

    posting_type = str(r.get("postingType") or "")
    ptype = 0 if posting_type.upper() == "DEBIT" else 1
    try:
        vault_id = _resolve_vault(
            inst,
            str(r.get("accountId") or ""),
            str(r.get("counterpartyAccount") or ""),
            posting_type,
            str(r.get("authorizedBy") or ""),
        )
    except AmbiguousCreditTarget as amb:
        return _err(
            422,
            f"Posting blocked: ambiguous credit target — accountId '{amb.account_id}' resolves to "
            f"{amb.vault_a} but counterpartyAccount '{amb.counterparty_account}' resolves to {amb.vault_b}. "
            "Pass exactly one target key or make both keys resolve to the same vault.",
            rejectReason="AMBIGUOUS_CREDIT_TARGET",
        )
    if not vault_id:
        acct_key = (
            str(r.get("counterpartyAccount") or "")
            if posting_type.upper() == "CREDIT"
            else str(r.get("accountId") or "")
        )
        return _err(
            422,
            f"Posting blocked: account '{acct_key or '(none)'}' is not provisioned on connector '{connector_id}'. "
            "Account-level bank ledger only — tenant vault fallback disabled.",
            rejectReason="ACCOUNT_NOT_PROVISIONED",
        )
    reference = str(r.get("reference") or "")
    payload = {
        "vaultId": vault_id,
        "epochId": _epoch(),
        "transactionId": str(r.get("bookingInstructionId") or reference),
        "type": ptype,
        "amount": r.get("amount"),
        "currency": str(r.get("currency") or "USD"),
        "postedBy": "bank-core-gateway",
        "narrative": str(r.get("remittanceInfo") or reference),
        "counterpartyVaultId": None,
        "externalReference": reference,
        "correlationId": str(uuid.uuid4()),
        "metadata": {
            "connectorId": connector_id,
            "accountId": r.get("accountId"),
            "counterpartyAccount": r.get("counterpartyAccount"),
            "counterpartyName": r.get("counterpartyName"),
            "uetr": r.get("uetr"),
            "authorizedBy": r.get("authorizedBy"),
        },
    }
    try:
        code, body = await _posting_apply(payload)
    except Exception as exc:
        return _err(502, f"posting backend unreachable: {exc}")
    if not isinstance(body, dict):
        body = {}
    if code >= 300 or body.get("success") is False:
        return _err(
            502,
            body.get("errorMessage") or f"posting backend http {code}",
            rejectReason=body.get("errorCode"),
        )
    posted = (
        code in (200, 201)
        and body.get("success") is True
        and bool(body.get("postingId"))
        and body.get("transactionId") == payload["transactionId"]
        and body.get("vaultId") == vault_id
    )
    if not posted:
        return {
            "success": code == 202,
            "transactionId": payload["transactionId"],
            "postingState": "PENDING" if code == 202 else "UNKNOWN",
            "postingId": body.get("postingId"),
            "settlementClass": "CONNECTOR_LEDGER_ONLY",
            "bankConfirmed": False,
            "railDispatch": "NOT_DISPATCHED",
            "reconciliationRequired": True,
            "upstreamStatusCode": code,
        }
    return {
        "success": True,
        "transactionId": body.get("transactionId") or payload["transactionId"],
        "postingState": "POSTED",
        "postedAt": body.get("postedAtUtc"),
        "postingId": body.get("postingId"),
        "vaultId": body.get("vaultId"),
        "balanceAfter": body.get("balanceAfter"),
        "auditHash": body.get("auditHash"),
        "lickSignature": body.get("lickSignature"),
        # Governance: a connector post is an internal KoreNet vault entry only.
        # It is NOT a bank-side settlement and must never be presented as one.
        "settlementClass": "CONNECTOR_LEDGER_ONLY",
        "bankConfirmed": False,
        "railDispatch": "NOT_DISPATCHED",
        "railNote": "No instruction was sent to the institution's core banking or payment rail. "
        "Bank-side credit requires the institution's own credentials/rail.",
    }


@app.post("/api/v1/connectors/{connector_id}/accounts/discover")
async def discover_accounts(connector_id: str, request: Request):
    inst = _institution(connector_id)
    if not inst:
        return _err(404, f"Connector '{connector_id}' not found")
    body = {}
    try:
        body = await request.json()
    except Exception:
        pass
    accounts = []
    for acct, meta in (inst.get("accounts") or {}).items():
        if body.get("accountType") and meta.get("accountType") != body["accountType"]:
            continue
        accounts.append(
            {
                "accountId": acct,
                "accountNumber": acct,
                "vaultId": meta.get("vaultId"),
                "accountName": meta.get("accountName"),
                "accountType": meta.get("accountType"),
                "currency": meta.get("currency") or body.get("currency") or "USD",
            }
        )
    accounts.append(
        {
            "accountId": inst["tenantVaultId"],
            "accountNumber": inst["tenantVaultId"],
            "vaultId": inst["tenantVaultId"],
            "accountName": "Tenant settlement vault",
            "accountType": "NOSTRO",
            "currency": inst.get("currency") or body.get("currency") or "USD",
        }
    )
    return {"success": True, "accounts": accounts, "totalCount": len(accounts)}


async def _ledger_state_impl(connector_id: str, account_id: str, currency: str = ""):
    inst = _institution(connector_id)
    if not inst:
        return _err(404, f"Connector '{connector_id}' not found")
    vault = _resolve_vault(inst, account_id, "", "DEBIT")
    if not vault:
        return _err(
            404,
            f"Account '{account_id or '(none)'}' not provisioned on connector '{connector_id}'",
            rejectReason="ACCOUNT_NOT_PROVISIONED",
        )
    entries = await _posting_history(vault)
    balance = entries[0]["balanceAfter"] if entries else 0
    effective_currency = (
        currency
        or (str(entries[0].get("currency") or "") if entries else "")
        or str((inst.get("accounts") or {}).get(account_id, {}).get("currency") or "")
        or "USD"
    )
    return {
        "success": True,
        "accountId": account_id,
        "vaultId": vault,
        "availableBalance": balance,
        "ledgerBalance": balance,
        "currency": _account_currency(inst, account_id) or r.get("currency") or "USD",
        "settlementClass": "CONNECTOR_LEDGER_ONLY",
        "bankConfirmed": False,
        "asOfUtc": datetime.now(timezone.utc).isoformat(),
        "postingCount": len(entries),
    }


@app.post("/api/v1/connectors/{connector_id}/ledger/state")
async def ledger_state(connector_id: str, request: Request):
    r = await request.json()
    return await _ledger_state_impl(
        connector_id, str(r.get("accountId") or ""), str(r.get("currency") or "")
    )


@app.get("/api/v1/connectors/{connector_id}/ledger/state")
async def ledger_state_get(connector_id: str, accountId: str = "", currency: str = ""):
    return await _ledger_state_impl(connector_id, accountId, currency)


@app.post("/api/v1/connectors/{connector_id}/transactions")
async def transactions(connector_id: str, request: Request):
    inst = _institution(connector_id)
    if not inst:
        return _err(404, f"Connector '{connector_id}' not found")
    r = await request.json()
    account_id = str(r.get("accountId") or "")
    vault = _resolve_vault(
        inst, account_id, str(r.get("counterpartyAccount") or ""), "CREDIT"
    )
    if not vault:
        return _err(
            404,
            f"Account '{account_id or '(none)'}' not provisioned on connector '{connector_id}'",
            rejectReason="ACCOUNT_NOT_PROVISIONED",
        )
    entries = await _posting_history(vault)
    txns = [
        {
            "transactionId": e.get("transactionId"),
            "postingId": e.get("postingId"),
            "amount": e.get("amount"),
            "currency": e.get("currency"),
            "direction": "CREDIT" if e.get("type") == 1 else "DEBIT",
            "valueDate": e.get("postedAtUtc"),
            "reference": e.get("externalReference"),
            "postingStatus": "POSTED",
            "narrativeText": e.get("narrative"),
        }
        for e in entries
    ]
    return {"success": True, "transactions": txns, "totalCount": len(txns)}


@app.post("/api/v1/connectors/{connector_id}/posting/status")
async def posting_status(connector_id: str, request: Request):
    inst = _institution(connector_id)
    if not inst:
        return _err(404, f"Connector '{connector_id}' not found")
    r = await request.json()
    tx_id = str(r.get("transactionId") or "")
    vaults = {inst["tenantVaultId"]} | {
        (v or {}).get("vaultId") for v in (inst.get("accounts") or {}).values()
    }
    for vault in vaults:
        if not vault:
            continue
        for e in await _posting_history(vault):
            if e.get("transactionId") == tx_id:
                return {
                    "success": True,
                    "transactionId": tx_id,
                    "postingState": "POSTED",
                    "postedAt": e.get("postedAtUtc"),
                    "postedAmount": e.get("amount"),
                    "currency": e.get("currency"),
                    "postingId": e.get("postingId"),
                    "vaultId": vault,
                    "settlementClass": "CONNECTOR_LEDGER_ONLY",
                    "bankConfirmed": False,
                    "railDispatch": "NOT_DISPATCHED",
                }
    return {
        "success": False,
        "transactionId": tx_id,
        "postingState": "UNKNOWN",
        "errorMessage": "transaction not found",
    }


@app.post("/api/v1/connectors/{connector_id}/artifacts")
async def artifacts(connector_id: str, request: Request):
    inst = _institution(connector_id)
    if not inst:
        return _err(404, f"Connector '{connector_id}' not found")
    r = await request.json()
    tx_id = str(r.get("transactionId") or "")
    status = await posting_status(connector_id, _FakeRequest({"transactionId": tx_id}))
    if isinstance(status, JSONResponse) or not status.get("success"):
        return {"success": False, "artifacts": [], "errorMessage": "no posting found"}
    art = {
        "artifactId": f"ART-{tx_id}",
        "artifactType": r.get("artifactType") or "CREDIT_ADVICE",
        "transactionId": tx_id,
        "contentType": "application/json",
        "content": json.dumps(status).encode(),
        "retrievedAt": datetime.now(timezone.utc).isoformat(),
        "metadata": {
            "postingId": status.get("postingId"),
            "vaultId": status.get("vaultId"),
        },
    }
    return {"success": True, "artifacts": [art]}


@app.post("/api/v1/connectors/{connector_id}/nostro")
async def nostro(connector_id: str, request: Request):
    inst = _institution(connector_id)
    if not inst:
        return _err(404, f"Connector '{connector_id}' not found")
    entries = await _posting_history(inst["tenantVaultId"])
    closing = entries[0]["balanceAfter"] if entries else 0
    opening = entries[-1]["balanceBefore"] if entries else 0
    credits = sum(e["amount"] for e in entries if e.get("type") == 1)
    debits = sum(e["amount"] for e in entries if e.get("type") == 0)
    return {
        "success": True,
        "nostroAccountId": inst["tenantVaultId"],
        "openingBalance": opening,
        "closingBalance": closing,
        "pendingCredits": 0,
        "pendingDebits": 0,
        "currency": inst.get("currency") or "USD",
        "asOfDate": datetime.now(timezone.utc).isoformat(),
        "movements": [
            {
                "movementId": e.get("postingId"),
                "amount": e.get("amount"),
                "direction": "CREDIT" if e.get("type") == 1 else "DEBIT",
                "valueDate": e.get("postedAtUtc"),
                "reference": e.get("externalReference"),
            }
            for e in entries[:100]
        ],
    }


class _FakeRequest:
    def __init__(self, payload):
        self._payload = payload

    async def json(self):
        return self._payload
