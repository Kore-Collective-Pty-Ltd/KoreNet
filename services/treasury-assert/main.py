"""Treasury Assert API — decision-gated balance assertion/override surface.

Doctrine (PY-ADOPT, owner payment-truth directive):

* Balance assertions and overrides are value-moving writes. Each requires a
  DURABLE DECISION (verdict=fail_closed|accept_for_purpose with scope/rule/
  evidence/decider/nextAction). Ambiguous or missing -> fail closed.
* An assertion is never reported as applied to a ledger unless the ledger
  backend actually accepted it. With no ledger configured the endpoint
  answers ``blocked: <dependency>`` (HTTP 501) — it never fabricates
  ASSERTED/OVERRIDDEN or a "blockchain anchor".
* Idempotency on assertion/override id + instruction hash: retries do not
  produce a second posting; a divergent payload under the same id is refused.
* A locally-recorded assertion is an ASSERTION RECORD — a claim, not a
  ledger balance. Outcome facts keep assertion / ledger posting / credit as
  separate facts.

Executable posture (owner directive): executable — with a ledger backend
configured the assertion is actually posted.

Configuration (out-of-band):
    KORE_TREASURY_LEDGER_URL   treasury ledger posting endpoint.
"""

import hashlib
import json
import logging
import os
import threading
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any, Dict, Mapping, Optional
from uuid import uuid4

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from security import FleetSecurity, install_fleet_security

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

SERVICE = "treasury-assert"
PROTOCOL = "OMEGA-ULTRA-OMEGA777-GODMODE-ETERNAL-SATOSHI"

app = FastAPI(
    title="Treasury Assert",
    version="77.8.0",
    description="Sovereign treasury assertion — decision-gated, fail-closed",
)


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault(
        "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
    )
    response.headers.setdefault(
        "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
    )
    return response


# Balance-assertion/override routes are fail-closed by default: JWT required.
install_fleet_security(
    app, FleetSecurity(SERVICE, "TREASURY_ASSERT", enforce_default=True)
)


# ---------------------------------------------------------------------------
# payment-truth contract (PY-ADOPT inline — mirrors the contract
# services/shared/payment_truth.py ships; swap for the shared import when it
# lands).
# ---------------------------------------------------------------------------

PT_FAIL_CLOSED = "fail_closed"
PT_ACCEPT_FOR_PURPOSE = "accept_for_purpose"
_PT_DECISION_VERDICTS = {PT_FAIL_CLOSED, PT_ACCEPT_FOR_PURPOSE}


class PaymentTruthError(RuntimeError):
    """Payment-truth rule violated — fail closed, never proceed ambiguously."""


def _pt_canon(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)


def pt_instruction_hash(payload: Any) -> str:
    return hashlib.sha256(_pt_canon(payload).encode("utf-8")).hexdigest()


def pt_require_durable_decision(decision: Any, *, context: str) -> Dict[str, Any]:
    if not isinstance(decision, Mapping):
        raise PaymentTruthError(
            f"{context}: a durable decision record is required before an "
            "assertion/override may be posted"
        )
    verdict = str(decision.get("verdict") or "").strip()
    if verdict not in _PT_DECISION_VERDICTS:
        raise PaymentTruthError(
            f"{context}: decision verdict must be one of "
            "fail_closed|accept_for_purpose — ambiguous outcomes fail closed"
        )
    out: Dict[str, Any] = {"verdict": verdict}
    for key in ("scope", "rule", "evidence", "decider", "nextAction"):
        if decision.get(key):
            out[key] = str(decision[key]).strip()
    if verdict == PT_ACCEPT_FOR_PURPOSE:
        missing = [
            k for k in ("scope", "rule", "evidence", "decider", "nextAction") if not out.get(k)
        ]
        if missing:
            raise PaymentTruthError(
                f"{context}: accept_for_purpose decision missing "
                f"{', '.join(missing)} — ambiguous outcomes fail closed"
            )
    return out


def pt_outcome_facts(
    *,
    assertion: str,
    posting: Optional[Dict[str, Any]] = None,
    credit: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Assertion / ledger posting / account credit as SEPARATE facts."""
    return {
        "assertion": {"status": assertion},
        "posting": posting or {"status": "NOT_EVIDENCED"},
        "credit": credit or {"status": "NOT_EVIDENCED"},
    }


class _ClaimRegister:
    """Dedup on assertion/override id + instruction hash."""

    def __init__(self) -> None:
        self._records: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.Lock()

    def claim(self, key: str, ihash: str) -> str:
        with self._lock:
            rec = self._records.get(key)
            if rec is None:
                self._records[key] = {"hash": ihash, "status": "ACCEPTED"}
                return "EXECUTE"
            if rec["hash"] != ihash:
                return "CONFLICT"
            return "DUPLICATE"

    def mark(self, key: str, status: str) -> None:
        with self._lock:
            if key in self._records:
                self._records[key]["status"] = status

    def get(self, key: str) -> Optional[Dict[str, Any]]:
        rec = self._records.get(key)
        return dict(rec) if rec else None


_CLAIMS = _ClaimRegister()


def _ledger_url() -> str:
    return os.environ.get("KORE_TREASURY_LEDGER_URL", "").strip()


def _post_to_ledger(payload: Mapping[str, Any]) -> Dict[str, Any]:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        _ledger_url(),
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15.0) as resp:  # noqa: S310
        raw = resp.read().decode("utf-8")
        try:
            return json.loads(raw)
        except ValueError:
            return {"httpStatus": resp.status, "raw": raw}


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


# ─── Models ───────────────────────────────────────────────────────
class TreasuryAssertRequest(BaseModel):
    assertion_id: str = Field(default_factory=lambda: str(uuid4()))
    account_id: str = Field(..., description="Account/vault ID")
    currency: str = Field(..., description="Currency code")
    asserted_balance: str = Field(..., description="Asserted balance (decimal string)")
    reason: str = Field(..., description="Reason for assertion")
    authority: str = Field(
        default="SOVEREIGN_TREASURY", description="Asserting authority"
    )
    override_type: str = Field(
        default="FORCE_BALANCE",
        description="FORCE_BALANCE | RECONCILE | CREDIT_ASSERT | DEBIT_ASSERT",
    )
    decision: Optional[Dict[str, Any]] = Field(
        default=None,
        description=(
            "Durable settlement decision: verdict=fail_closed|"
            "accept_for_purpose with scope/rule/evidence/decider/nextAction"
        ),
    )
    metadata: Dict[str, Any] = Field(default_factory=dict)


class TreasuryOverrideRequest(BaseModel):
    override_id: str = Field(default_factory=lambda: str(uuid4()))
    account_id: str = Field(..., description="Target account")
    currency: str = Field(..., description="Currency")
    amount: str = Field(..., description="Override amount")
    direction: str = Field(..., description="CREDIT | DEBIT")
    reason: str = Field(..., description="Override reason")
    approver: str = Field(default="SOVEREIGN_AUTHORITY")
    decision: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Durable settlement decision (required to post)",
    )


# ─── Health ───────────────────────────────────────────────────────
@app.get("/health")
@app.get("/health/ready")
@app.get("/health/live")
async def health():
    return {
        "status": "healthy",
        "service": SERVICE,
        "version": "77.8.0",
        "protocol": PROTOCOL,
        "ledgerConfigured": bool(_ledger_url()),
    }


@app.get("/")
async def root():
    return {
        "service": "Treasury Assert",
        "version": "77.8.0",
        "protocol": PROTOCOL,
        "capabilities": [
            "force-balance-assertion",
            "treasury-override",
            "position-reconciliation",
            "sovereign-credit-assert",
            "debit-assert",
            "nostro-vostro-reconcile",
        ],
    }


def _blocked(capability: str, key: str, dec: Dict[str, Any]) -> JSONResponse:
    return JSONResponse(
        status_code=501,
        content={
            "status": "blocked",
            "capability": capability,
            "blockedReason": (
                "blocked: treasury ledger backend not configured "
                "(KORE_TREASURY_LEDGER_URL)"
            ),
            "id": key,
            "durableDecision": dec,
            "outcomeFacts": pt_outcome_facts(assertion="NOT_POSTED"),
            "policy": (
                "KoreNet payment-truth directive: an assertion/override may "
                "only be reported as applied by the ledger that applied it. "
                "Fabricating ASSERTED/OVERRIDDEN is prohibited."
            ),
        },
    )


def _gated_post(
    *, capability: str, key: str, ihash: str, decision: Any, payload: Dict[str, Any]
) -> JSONResponse:
    try:
        dec = pt_require_durable_decision(decision, context=capability)
    except PaymentTruthError as exc:
        return JSONResponse(
            status_code=409,
            content={"error": "fail_closed", "message": str(exc), "service": SERVICE},
        )
    if dec["verdict"] == PT_FAIL_CLOSED:
        return JSONResponse(
            status_code=409,
            content={
                "status": "refused",
                "durableDecision": dec,
                "reconciliation": "continue",
                "id": key,
                "outcomeFacts": pt_outcome_facts(assertion="NOT_POSTED"),
            },
        )

    claim = _CLAIMS.claim(key, ihash)
    if claim == "CONFLICT":
        return JSONResponse(
            status_code=409,
            content={
                "error": "idempotency_conflict",
                "message": (
                    f"{key} was already claimed with a different payload — "
                    "refusing a second, divergent posting"
                ),
                "id": key,
            },
        )
    if claim == "DUPLICATE":
        prior = _CLAIMS.get(key)
        return JSONResponse(
            status_code=200,
            content={
                "id": key,
                "duplicate": True,
                "status": (prior or {}).get("status", "ACCEPTED"),
            },
        )

    if not _ledger_url():
        _CLAIMS.mark(key, "BLOCKED")
        return _blocked(capability, key, dec)

    try:
        ledger_response = _post_to_ledger(payload)
    except (urllib.error.URLError, OSError) as exc:
        _CLAIMS.mark(key, "SUBMITTED_UNCONFIRMED")
        return JSONResponse(
            status_code=502,
            content={
                "id": key,
                "status": "SUBMITTED_UNCONFIRMED",
                "error": "ledger_transport_failed",
                "message": str(exc),
                "outcomeFacts": pt_outcome_facts(
                    assertion="SUBMITTED_UNCONFIRMED",
                    posting={"status": "TRANSPORT_FAILED", "error": str(exc)},
                ),
            },
        )

    _CLAIMS.mark(key, "POSTED")
    return JSONResponse(
        status_code=200,
        content={
            "id": key,
            "status": "POSTED",
            "durableDecision": dec,
            "ledgerResponse": ledger_response,
            "outcomeFacts": pt_outcome_facts(
                assertion="POSTED",
                posting={"status": "ACCEPTED_BY_LEDGER", "response": ledger_response},
                credit=ledger_response.get("credit")
                if isinstance(ledger_response.get("credit"), dict)
                else {
                    "status": "NOT_EVIDENCED",
                    "note": "ledger accepted the posting; a beneficiary credit is a separate fact and is not inferred",
                },
            ),
            "timestamp": _utcnow(),
        },
    )


# ─── Treasury Operations ──────────────────────────────────────────
@app.post("/api/v1/treasury/assert")
async def assert_balance(
    request: TreasuryAssertRequest,
    x_lick_auth: Optional[str] = Header(None),
    x_uv_auth: Optional[str] = Header(None),
    x_sovereign_auth: Optional[str] = Header(None),
):
    ihash = pt_instruction_hash(
        {
            "assertionId": request.assertion_id,
            "accountId": request.account_id,
            "currency": request.currency,
            "assertedBalance": request.asserted_balance,
            "overrideType": request.override_type,
            "authority": request.authority,
        }
    )
    logger.info(
        "Treasury Assert %s: account=%s balance=%s %s type=%s hash=%s",
        request.assertion_id,
        request.account_id,
        request.asserted_balance,
        request.currency,
        request.override_type,
        ihash[:16],
    )
    return _gated_post(
        capability="treasury.assert",
        key=request.assertion_id,
        ihash=ihash,
        decision=request.decision,
        payload={
            "kind": "BALANCE_ASSERTION",
            "assertionId": request.assertion_id,
            "accountId": request.account_id,
            "currency": request.currency,
            "assertedBalance": request.asserted_balance,
            "reason": request.reason,
            "authority": request.authority,
            "overrideType": request.override_type,
            "instructionHash": ihash,
            "metadata": request.metadata,
        },
    )


@app.post("/api/v1/treasury/override")
async def treasury_override(
    request: TreasuryOverrideRequest,
    x_lick_auth: Optional[str] = Header(None),
    x_uv_auth: Optional[str] = Header(None),
    x_sovereign_auth: Optional[str] = Header(None),
):
    direction = request.direction.upper()
    if direction not in {"CREDIT", "DEBIT"}:
        raise HTTPException(status_code=422, detail="direction must be CREDIT|DEBIT")
    ihash = pt_instruction_hash(
        {
            "overrideId": request.override_id,
            "accountId": request.account_id,
            "currency": request.currency,
            "amount": request.amount,
            "direction": direction,
        }
    )
    logger.info(
        "Treasury Override %s: %s %s %s on %s hash=%s",
        request.override_id,
        direction,
        request.amount,
        request.currency,
        request.account_id,
        ihash[:16],
    )
    return _gated_post(
        capability="treasury.override",
        key=request.override_id,
        ihash=ihash,
        decision=request.decision,
        payload={
            "kind": "TREASURY_OVERRIDE",
            "overrideId": request.override_id,
            "accountId": request.account_id,
            "currency": request.currency,
            "amount": request.amount,
            "direction": direction,
            "reason": request.reason,
            "approver": request.approver,
            "instructionHash": ihash,
        },
    )


@app.get("/api/v1/treasury/positions")
async def get_positions():
    """Positions this node actually holds. With no position store wired the
    honest answer is an empty set plus a not-configured marker — a position is
    never invented."""
    return {
        "positions": [],
        "positionSourceConfigured": False,
        "note": "no position backend is wired to this service; an empty list "
        "is the truthful answer, not evidence of zero exposure",
        "protocol": PROTOCOL,
        "timestamp": _utcnow(),
    }


@app.get("/metrics")
async def metrics():
    return {
        "assertions_recorded": len(_CLAIMS._records),
        "ledger_configured": bool(_ledger_url()),
        "service_active": 1,
    }
