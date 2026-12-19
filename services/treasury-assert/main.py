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
    TREASURY_ASSERT_DECISION_LOG_PATH  JSONL decision log backing
        ``POST /api/v1/decisions``. Assert/override writes require a
        ``decision_id`` that resolves against this server-recorded log —
        caller-minted decision bodies are rejected (fail closed).
"""

# ---------------------------------------------------------------------------
# W18-KWARG-CLAIMS -- explicit caller kwargs / literal claims asserting
# payment outcomes relabelled to honest floors (UNCONFIRMED_NOT_EVIDENCED /
# NOT_EVIDENCED / NOT_POSTED / UNVERIFIED / LEDGER_ACCEPTED / PDNG).
# truthNote: kwargs are inputs, not defaults; asserted outcomes carried no
# rail/ledger/bank evidence behind them.
# See docs/omega-master-directive/fleet/W18-KWARG-CLAIMS.md
# ---------------------------------------------------------------------------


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

import payroll_funding_validation as payroll_validation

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


# ---------------------------------------------------------------------------
# Server-recorded outcome-decision log
#
# Assert/override writes must present ``decision_id``/``decision_ref`` of a
# decision this service RECORDED via ``POST /api/v1/decisions`` — a decision
# dict minted in the request body is never trusted (fail closed). Records are
# appended to a JSONL log (``TREASURY_ASSERT_DECISION_LOG_PATH``) so they
# survive restarts; an unwritable log refuses the decision.
# ---------------------------------------------------------------------------

_DECISION_LOG_PATH = os.environ.get(
    "TREASURY_ASSERT_DECISION_LOG_PATH", "data/treasury-assert-decisions.jsonl"
).strip()
_DECISIONS_LOCK = threading.Lock()
_DECISION_INDEX: Dict[str, Dict[str, Any]] = {}
_DECISIONS_LOADED = False


def _load_decision_index() -> None:
    """Hydrate the decision index from the JSONL log (once)."""
    global _DECISIONS_LOADED
    with _DECISIONS_LOCK:
        if _DECISIONS_LOADED:
            return
        _DECISIONS_LOADED = True
        if not _DECISION_LOG_PATH or not os.path.isfile(_DECISION_LOG_PATH):
            return
        try:
            with open(_DECISION_LOG_PATH, "r", encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        rec = json.loads(line)
                    except ValueError:
                        continue
                    did = str(rec.get("decision_id") or "").strip()
                    if did:
                        _DECISION_INDEX[did] = rec
        except OSError:
            _DECISION_INDEX.clear()  # fail closed: nothing resolves


def _append_decision_record(rec: Mapping[str, Any]) -> None:
    if not _DECISION_LOG_PATH:
        return
    parent = os.path.dirname(_DECISION_LOG_PATH)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(_DECISION_LOG_PATH, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, sort_keys=True, default=str) + "\n")


def _resolve_recorded_decision(decision: Any, *, context: str) -> Dict[str, Any]:
    """Resolve ``decision_id``/``decision_ref`` against the recorded log.

    Only the server-recorded record is authoritative: echoed caller fields
    that disagree with it are a tamper attempt and fail closed. Anything that
    does not resolve raises PaymentTruthError.
    """
    _load_decision_index()
    if not isinstance(decision, Mapping):
        raise PaymentTruthError(
            f"{context}: decision must be an object carrying the "
            "decision_id of a server-recorded decision"
        )
    did = str(
        decision.get("decision_id")
        or decision.get("decisionId")
        or decision.get("decision_ref")
        or decision.get("decisionRef")
        or ""
    ).strip()
    if not did:
        raise PaymentTruthError(
            f"{context}: decision_id of a recorded decision is required — "
            "inline/caller-minted decisions are rejected (fail-closed)"
        )
    rec = _DECISION_INDEX.get(did)
    if rec is None:
        raise PaymentTruthError(
            f"{context}: decision_id {did!r} does not resolve to a "
            "server-recorded decision"
        )
    aliases = {
        "verdict": ("verdict", "decision"),
        "scope": ("scope",),
        "rule": ("rule", "rule_id"),
        "evidence": ("evidence", "evidence_ref"),
        "decider": ("decider",),
        "nextAction": ("nextAction", "next_action", "next_authorised_action"),
    }
    for canonical, names in aliases.items():
        supplied = ""
        for name in names:
            value = str(decision.get(name) or "").strip()
            if value:
                supplied = value
                break
        recorded = str(rec.get(canonical) or "").strip()
        if supplied and recorded and supplied != recorded:
            raise PaymentTruthError(
                f"{context}: decision field {canonical!r} does not match the "
                "recorded decision — refusing caller-amended authority "
                "(fail-closed)"
            )
    out = pt_require_durable_decision(rec, context=context)
    out["decision_id"] = did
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
            "Durable settlement decision: must carry decision_id/decision_ref "
            "of a decision recorded via POST /api/v1/decisions "
            "(verdict=fail_closed|accept_for_purpose with "
            "scope/rule/evidence/decider/nextAction)"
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
        description=(
            "Durable settlement decision (required to post): must carry "
            "decision_id/decision_ref of a decision recorded via "
            "POST /api/v1/decisions"
        ),
    )


class OutcomeDecisionRequest(BaseModel):
    """Server-side outcome decision — POST first, then reference decision_id."""

    verdict: Optional[str] = Field(
        default=None, description="fail_closed | accept_for_purpose"
    )
    decision: Optional[str] = Field(default=None, description="alias for verdict")
    scope: str = Field(default="", description="decision scope")
    rule: Optional[str] = Field(default=None)
    rule_id: Optional[str] = Field(default=None, description="alias for rule")
    evidence: Optional[str] = Field(default=None)
    evidence_ref: Optional[str] = Field(default=None, description="alias for evidence")
    decider: str = Field(default="", description="deciding authority/agent")
    nextAction: Optional[str] = Field(default=None)
    next_action: Optional[str] = Field(default=None)
    next_authorised_action: Optional[str] = Field(
        default=None, description="alias for nextAction"
    )
    rule_version: str = Field(default="1")
    metadata: Dict[str, Any] = Field(default_factory=dict)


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
        dec = _resolve_recorded_decision(decision, context=capability)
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

    _CLAIMS.mark(key, "LEDGER_ACCEPTED")
    return JSONResponse(
        status_code=200,
        content={
            "id": key,
            "status": "LEDGER_ACCEPTED",
            "durableDecision": dec,
            "ledgerResponse": ledger_response,
            "outcomeFacts": pt_outcome_facts(
                assertion="LEDGER_ACCEPTED",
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


@app.post("/api/v1/decisions")
async def record_outcome_decision(request: OutcomeDecisionRequest):
    """Record a durable outcome decision server-side.

    Assert/override writes require the returned ``decision_id`` (echoed as
    ``decision.decision_id`` or ``decision_ref``); caller-minted decision
    bodies are rejected. The record is appended to the JSONL decision log —
    if the log is not durable the decision is refused (fail closed).
    """
    body = {
        "verdict": request.verdict or request.decision,
        "scope": request.scope,
        "rule": request.rule or request.rule_id,
        "evidence": request.evidence or request.evidence_ref,
        "decider": request.decider,
        "nextAction": (
            request.nextAction
            or request.next_action
            or request.next_authorised_action
        ),
    }
    try:
        norm = pt_require_durable_decision(body, context="decisions.record")
    except PaymentTruthError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    did = f"DEC-{uuid4().hex}"
    rec: Dict[str, Any] = {
        "decision_id": did,
        "verdict": norm["verdict"],
        "service": SERVICE,
        "recordedAt": _utcnow(),
    }
    for key in ("scope", "rule", "evidence", "decider", "nextAction"):
        if norm.get(key):
            rec[key] = norm[key]
    if request.rule_version:
        rec["rule_version"] = str(request.rule_version)
    if request.metadata:
        rec["metadata"] = request.metadata
    with _DECISIONS_LOCK:
        _DECISION_INDEX[did] = rec
        try:
            _append_decision_record(rec)
        except OSError as exc:
            _DECISION_INDEX.pop(did, None)
            raise HTTPException(
                status_code=503, detail="decision log is not durable"
            ) from exc
    return {"decision_id": did, "decision": rec, "service": SERVICE}


# ─── Payroll funding-path validation (READ-ONLY) ─────────────────
class PayrollFundingPathValidationRequest(BaseModel):
    """Contract of the governed MCP tool ``validatePayrollFundingPath``.

    READ-ONLY audit-mode validation: this endpoint NEVER moves money and
    never mutates financial state. It verifies a payroll funding path
    end-to-end and reports PASS / FAIL / BLOCKED with evidence ids.
    """

    payrollRunbookId: str = Field(..., description="payroll runbook identifier")
    payrollPeriod: str = Field(default="", description="payroll period label")
    expectedFundingSource: str = Field(..., description="expected funding source")
    expectedRoute: str = Field(default="", description="expected vault/route path")
    expectedSettlementBehavior: str = Field(
        default="", description="expected settlement behaviour declaration"
    )
    correlationId: str = Field(default="")
    causationId: str = Field(default="")
    evidenceMode: str = Field(default="audit")


@app.post("/api/v1/treasury/payroll/validate-funding-path")
async def validate_payroll_funding_path(
    request: PayrollFundingPathValidationRequest,
):
    """Validate a payroll funding path end-to-end. READ-ONLY, audit mode.

    PASS  — every check verified with bank-grade evidence.
    FAIL  — a contradiction was found (missing runbook, absent route
            adapter, behaviour mismatch).
    BLOCKED — evidence or infrastructure is missing (incl. internal-ledger-
            only funding support: internal ledger entries are NEVER proof of
            cash) or the runbook itself is in blocked/stub posture.

    The outcome is LICK-signed when the fleet signing key is provisioned;
    otherwise the honest ``signedOutcome.status`` reports why it is not.
    """
    outcome = payroll_validation.validate_funding_path(
        payroll_runbook_id=request.payrollRunbookId,
        payroll_period=request.payrollPeriod,
        expected_funding_source=request.expectedFundingSource,
        expected_route=request.expectedRoute,
        expected_settlement_behavior=request.expectedSettlementBehavior,
        correlation_id=request.correlationId or f"corr-{uuid4().hex}",
        causation_id=request.causationId,
        evidence_mode=request.evidenceMode or "audit",
    )
    logger.info(
        "payroll funding-path validation %s -> %s (%d exceptions)",
        request.payrollRunbookId,
        outcome["status"],
        len(outcome["exceptions"]),
    )

    # sign the outcome with the fleet LICK key when provisioned (never inline)
    security = getattr(app.state, "fleet_security", None)
    signed: Dict[str, Any]
    sign_payload = {
        k: outcome[k]
        for k in (
            "status",
            "payrollRunbookId",
            "payrollPeriod",
            "checks",
            "exceptions",
            "evidenceIds",
            "auditIds",
            "validatedAt",
        )
    }
    if security is not None and security.lick.enabled:
        try:
            headers = security.sign_payload(sign_payload)
            signed = {
                "status": "SIGNED",
                "algorithm": "LICK-HMAC-SHA256",
                "headers": headers,
                "signedPayloadHash": pt_instruction_hash(sign_payload),
            }
        except Exception as exc:  # never fabricate a signature
            signed = {"status": "UNSIGNED", "reason": str(exc)}
    else:
        signed = {
            "status": "UNSIGNED_KEY_NOT_PROVISIONED",
            "reason": "fleet LICK signing key is not provisioned; the outcome "
            "is emitted unsigned rather than fabricating a signature",
        }
    outcome["signedOutcome"] = signed
    return outcome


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
