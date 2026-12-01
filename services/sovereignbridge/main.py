"""SovereignBridge API — cross-chain bridge instruction surface.

Doctrine (PY-ADOPT, owner payment-truth directive):

* A bridge transfer is a money-moving write path. It requires a DURABLE
  DECISION (verdict=fail_closed|accept_for_purpose with scope/rule/evidence/
  decider/nextAction) and a configured executor backend. Ambiguous -> fail
  closed and continue reconciliation.
* The recipient (beneficiary) destination authenticated in the instruction is
  fingerprinted and preserved across retries and alternate routes — a retry
  presenting a different destination under the same transfer id is refused.
* Transport / rail / posting / credit are reported as SEPARATE facts; a
  submitted-but-unconfirmed transfer is reported as SUBMITTED_UNCONFIRMED,
  never "BRIDGED". A destination-side credit is reported only when the
  executor/destination reports it back — never inferred.
* Idempotency on transfer id + instruction hash: retries, delayed callbacks
  and failover never create a second transfer.
* No canned success: with no executor backend configured the endpoint answers
  ``blocked: <dependency>`` (HTTP 501) and the status endpoint answers 404 for
  transfers this node has no record of — it never invents CONFIRMED.

Executable posture (owner directive): executable, not shadow — with the
executor configured this performs a real submission.

Configuration (out-of-band):
    KORE_BRIDGE_EXECUTOR_URL   downstream bridge executor endpoint.
    SOVEREIGNBRIDGE_DECISION_LOG_PATH  JSONL decision log backing
        ``POST /api/v1/decisions``. Transfer writes require a ``decision_id``
        that resolves against this server-recorded log — caller-minted
        decision bodies are rejected (fail closed).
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

SERVICE = "sovereignbridge"
PROTOCOL = "OMEGA-ULTRA-OMEGA777-GODMODE-ETERNAL-SATOSHI"

app = FastAPI(
    title="SovereignBridge",
    version="77.8.0",
    description="Sovereign cross-chain bridge — fail-closed, decision-gated transfer instructions",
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


# Bridge-transfer routes are fail-closed by default: JWT required.
install_fleet_security(
    app, FleetSecurity(SERVICE, "SOVEREIGNBRIDGE", enforce_default=True)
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
    """SHA-256 over the canonical instruction — the retry/failover dedup anchor."""
    return hashlib.sha256(_pt_canon(payload).encode("utf-8")).hexdigest()


def pt_beneficiary_fingerprint(destination: Mapping[str, Any]) -> str:
    """Fingerprint of the beneficiary-destination fields of an instruction."""
    fields = {
        k: destination.get(k)
        for k in ("name", "iban", "bic", "account", "accountId", "address", "koreId", "recipient")
        if destination.get(k) is not None
    }
    return pt_instruction_hash({"beneficiaryDestination": fields})


def pt_assert_beneficiary_unchanged(
    authenticated_fingerprint: str, current_fingerprint: str, *, subject: str
) -> None:
    if (
        authenticated_fingerprint
        and current_fingerprint
        and authenticated_fingerprint != current_fingerprint
    ):
        raise PaymentTruthError(
            f"beneficiary destination mutated after authentication for {subject}; "
            "identity must be preserved across retries and alternate routes"
        )


def pt_require_durable_decision(decision: Any, *, context: str) -> Dict[str, Any]:
    """Require a durable decision before a value-moving write proceeds."""
    if not isinstance(decision, Mapping):
        raise PaymentTruthError(
            f"{context}: a durable decision record is required before a "
            "bridge transfer may be submitted"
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
# Transfer writes must present ``decision_id``/``decision_ref`` of a decision
# this service RECORDED via ``POST /api/v1/decisions`` — a decision dict minted
# in the request body is never trusted (fail closed). Records are appended to
# a JSONL log (``SOVEREIGNBRIDGE_DECISION_LOG_PATH``) so they survive restarts;
# an unwritable log refuses the decision.
# ---------------------------------------------------------------------------

_DECISION_LOG_PATH = os.environ.get(
    "SOVEREIGNBRIDGE_DECISION_LOG_PATH", "data/sovereignbridge-decisions.jsonl"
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
    instruction: str,
    transport: Optional[Dict[str, Any]] = None,
    rail: Optional[Dict[str, Any]] = None,
    posting: Optional[Dict[str, Any]] = None,
    credit: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Transport/rail/posting/credit as SEPARATE facts — partial outcomes
    exposed truthfully; a destination credit is never inferred from
    submission."""
    return {
        "instruction": {"status": instruction},
        "transport": transport or {"status": "UNKNOWN"},
        "rail": rail or {"status": "UNKNOWN"},
        "posting": posting or {"status": "NOT_EVIDENCED"},
        "credit": credit or {"status": "NOT_EVIDENCED"},
    }


# ---------------------------------------------------------------------------
# Transfer register — durable record of what THIS node actually submitted.
# Process-local: survives retries/failover within the node lifetime; a restart
# reports unknown transfers as unknown rather than inventing a status.
# ---------------------------------------------------------------------------


class _TransferRegister:
    def __init__(self) -> None:
        self._records: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.Lock()

    def claim(self, transfer_id: str, ihash: str, beneficiary_fp: str) -> str:
        with self._lock:
            rec = self._records.get(transfer_id)
            if rec is None:
                self._records[transfer_id] = {
                    "hash": ihash,
                    "beneficiaryFingerprint": beneficiary_fp,
                    "status": "ACCEPTED",
                    "history": [{"status": "ACCEPTED", "at": _utcnow()}],
                }
                return "EXECUTE"
            if rec["hash"] != ihash:
                return "CONFLICT"
            return "DUPLICATE"

    def mark(self, transfer_id: str, status: str, detail: Optional[Dict] = None) -> None:
        with self._lock:
            rec = self._records.get(transfer_id)
            if rec is None:
                return
            rec["status"] = status
            rec["history"].append({"status": status, "at": _utcnow(), **(detail or {})})

    def get(self, transfer_id: str) -> Optional[Dict[str, Any]]:
        rec = self._records.get(transfer_id)
        return dict(rec) if rec else None

    def beneficiary_fingerprint(self, transfer_id: str) -> str:
        rec = self._records.get(transfer_id)
        return str((rec or {}).get("beneficiaryFingerprint") or "")


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


_TRANSFERS = _TransferRegister()


def _executor_url() -> str:
    return os.environ.get("KORE_BRIDGE_EXECUTOR_URL", "").strip()


def _submit_to_executor(payload: Mapping[str, Any]) -> Dict[str, Any]:
    """Submit the instruction to the configured bridge executor; returns the
    executor's own response. Raises on transport failure — submission is then
    ambiguous and stays SUBMITTED_UNCONFIRMED."""
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        _executor_url(),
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


# ─── Models ───────────────────────────────────────────────────────
class BridgeTransferRequest(BaseModel):
    transfer_id: str = Field(default_factory=lambda: str(uuid4()))
    source_chain: str = Field(
        ..., description="Source chain/rail (e.g. ETHEREUM, SWIFT, SARB)"
    )
    destination_chain: str = Field(..., description="Destination chain/rail")
    amount: str = Field(..., description="Transfer amount (decimal string)")
    currency: str = Field(..., description="Currency/token symbol")
    sender: str = Field(..., description="Sender address or account")
    recipient: str = Field(..., description="Recipient address or account")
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
        "executorConfigured": bool(_executor_url()),
    }


@app.get("/")
async def root():
    return {
        "service": "SovereignBridge",
        "version": "77.8.0",
        "protocol": PROTOCOL,
        "capabilities": [
            "fiat-to-crypto",
            "crypto-to-fiat",
            "cross-chain-atomic-swap",
            "cbdc-settlement",
            "stablecoin-bridge",
            "sovereign-escrow",
        ],
    }


@app.post("/api/v1/decisions")
async def record_outcome_decision(request: OutcomeDecisionRequest):
    """Record a durable outcome decision server-side.

    Transfer writes require the returned ``decision_id`` (echoed as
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


# ─── Bridge Operations ────────────────────────────────────────────
@app.post("/api/v1/bridge/transfer")
async def initiate_bridge_transfer(
    request: BridgeTransferRequest,
    x_lick_auth: Optional[str] = Header(None),
    x_uv_auth: Optional[str] = Header(None),
):
    """Submit a bridge transfer instruction.

    Decision-gated and idempotent: retries of the same transfer id replay the
    recorded outcome; a divergent payload under the same id is refused; the
    beneficiary destination is fingerprinted at claim time and preserved.
    """
    beneficiary_fp = pt_beneficiary_fingerprint(
        {"recipient": request.recipient, "address": request.recipient}
    )
    ihash = pt_instruction_hash(
        {
            "transferId": request.transfer_id,
            "sourceChain": request.source_chain,
            "destinationChain": request.destination_chain,
            "amount": request.amount,
            "currency": request.currency,
            "sender": request.sender,
            "beneficiary": beneficiary_fp,
            "metadata": request.metadata,
        }
    )

    try:
        dec = _resolve_recorded_decision(
            request.decision, context="bridge.transfer"
        )
    except PaymentTruthError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if dec["verdict"] == PT_FAIL_CLOSED:
        return JSONResponse(
            status_code=409,
            content={
                "status": "refused",
                "durableDecision": dec,
                "reconciliation": "continue",
                "transfer_id": request.transfer_id,
                "outcomeFacts": pt_outcome_facts(instruction="NOT_SUBMITTED"),
            },
        )

    claim = _TRANSFERS.claim(request.transfer_id, ihash, beneficiary_fp)
    if claim == "CONFLICT":
        return JSONResponse(
            status_code=409,
            content={
                "error": "idempotency_conflict",
                "message": (
                    f"transfer {request.transfer_id} was already claimed with a "
                    "different instruction payload — refusing a second, "
                    "divergent transfer"
                ),
                "transfer_id": request.transfer_id,
            },
        )
    if claim == "DUPLICATE":
        prior = _TRANSFERS.get(request.transfer_id)
        # Preserve identity across retries: the fingerprint is the one
        # authenticated at first claim, not whatever a retry presents.
        try:
            pt_assert_beneficiary_unchanged(
                str((prior or {}).get("beneficiaryFingerprint") or ""),
                beneficiary_fp,
                subject=request.transfer_id,
            )
        except PaymentTruthError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return JSONResponse(
            status_code=200,
            content={
                "transfer_id": request.transfer_id,
                "duplicate": True,
                "status": (prior or {}).get("status", "ACCEPTED"),
                "history": (prior or {}).get("history", []),
            },
        )

    if not _executor_url():
        _TRANSFERS.mark(request.transfer_id, "BLOCKED")
        return JSONResponse(
            status_code=501,
            content={
                "status": "blocked",
                "capability": "bridge.transfer",
                "blockedReason": (
                    "blocked: bridge executor backend not configured "
                    "(KORE_BRIDGE_EXECUTOR_URL)"
                ),
                "transfer_id": request.transfer_id,
                "durableDecision": dec,
                "outcomeFacts": pt_outcome_facts(instruction="NOT_SUBMITTED"),
                "policy": (
                    "KoreNet payment-truth directive: a bridge/settlement "
                    "outcome may only be reported by the system that produced "
                    "it. Fabricating BRIDGED/CONFIRMED is prohibited."
                ),
            },
        )

    payload = {
        "transferId": request.transfer_id,
        "sourceChain": request.source_chain,
        "destinationChain": request.destination_chain,
        "amount": request.amount,
        "currency": request.currency,
        "sender": request.sender,
        "recipient": request.recipient,
        "beneficiaryFingerprint": beneficiary_fp,
        "instructionHash": ihash,
        "durableDecision": dec,
        "metadata": request.metadata,
    }
    logger.info(
        "Bridge transfer %s: %s %s from %s -> %s (hash=%s)",
        request.transfer_id,
        request.amount,
        request.currency,
        request.source_chain,
        request.destination_chain,
        ihash[:16],
    )
    try:
        executor_response = _submit_to_executor(payload)
    except (urllib.error.URLError, OSError) as exc:
        _TRANSFERS.mark(request.transfer_id, "SUBMITTED_UNCONFIRMED")
        return JSONResponse(
            status_code=502,
            content={
                "transfer_id": request.transfer_id,
                "status": "SUBMITTED_UNCONFIRMED",
                "error": "executor_transport_failed",
                "message": str(exc),
                "note": (
                    "submission outcome is ambiguous — reconcile with the "
                    "executor before resubmitting; the claim is retained"
                ),
                "outcomeFacts": pt_outcome_facts(
                    instruction="SUBMITTED_UNCONFIRMED",
                    transport={"status": "FAILED", "error": str(exc)},
                    rail={"status": "SUBMITTED", "executor": _executor_url()},
                ),
            },
        )

    _TRANSFERS.mark(
        request.transfer_id,
        "SUBMITTED",
        {"executor": _executor_url()},
    )
    destination_credit = executor_response.get("destinationCredit")
    return JSONResponse(
        status_code=200,
        content={
            "transfer_id": request.transfer_id,
            "status": "SUBMITTED",
            "source_chain": request.source_chain,
            "destination_chain": request.destination_chain,
            "executorResponse": executor_response,
            "durableDecision": dec,
            "beneficiaryFingerprint": beneficiary_fp,
            "outcomeFacts": pt_outcome_facts(
                instruction="SUBMITTED",
                transport={"status": "DELIVERED"},
                rail={
                    "status": "ACCEPTED_BY_EXECUTOR",
                    "executor": _executor_url(),
                    "response": executor_response,
                },
                posting=executor_response.get("posting")
                if isinstance(executor_response.get("posting"), dict)
                else {"status": "NOT_EVIDENCED"},
                credit=destination_credit
                if isinstance(destination_credit, dict)
                else {
                    "status": "NOT_EVIDENCED",
                    "note": (
                        "no destination-side credit reported by the executor; "
                        "submission is never converted into a beneficiary "
                        "credit"
                    ),
                },
            ),
            "protocol": PROTOCOL,
            "timestamp": _utcnow(),
        },
    )


@app.get("/api/v1/bridge/status/{transfer_id}")
async def get_bridge_status(transfer_id: str):
    """Report the status this node actually recorded — 404 when unknown.

    Never invents CONFIRMED: a transfer absent from the register does not
    exist as far as this node is concerned.
    """
    rec = _TRANSFERS.get(transfer_id)
    if rec is None:
        raise HTTPException(
            status_code=404,
            detail=(
                f"no transfer {transfer_id} recorded by this node; an unknown "
                "transfer is reported, never a fabricated status"
            ),
        )
    return {
        "transfer_id": transfer_id,
        "status": rec["status"],
        "history": rec["history"],
        "beneficiaryFingerprint": rec.get("beneficiaryFingerprint"),
        "protocol": PROTOCOL,
        "timestamp": _utcnow(),
    }


@app.get("/api/v1/bridge/supported-chains")
async def supported_chains():
    return {
        "chains": [
            {"id": "ETHEREUM", "type": "L1", "status": "configured"},
            {"id": "POLYGON", "type": "L2", "status": "configured"},
            {"id": "BSC", "type": "L1", "status": "configured"},
            {"id": "TRON", "type": "L1", "status": "configured"},
            {"id": "KORECHAIN", "type": "sovereign", "status": "configured"},
            {"id": "SWIFT", "type": "fiat-rail", "status": "configured"},
            {"id": "SARB", "type": "rtgs", "status": "configured"},
            {"id": "FEDWIRE", "type": "rtgs", "status": "configured"},
            {"id": "SEPA", "type": "fiat-rail", "status": "configured"},
            {"id": "TARGET2", "type": "rtgs", "status": "configured"},
        ],
        "note": "capability registry, not connectivity evidence — a listed "
        "chain is supported by the protocol, not confirmed reachable",
        "protocol": PROTOCOL,
    }


@app.get("/metrics")
async def metrics():
    return {
        "bridge_transfers_recorded": len(_TRANSFERS._records),
        "executor_configured": bool(_executor_url()),
        "service_active": 1,
    }
