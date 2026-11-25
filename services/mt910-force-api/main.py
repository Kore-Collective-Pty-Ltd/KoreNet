"""MT910 Force API — durable-decision-gated settlement/credit posting surface.

Doctrine (PY-ADOPT, owner payment-truth directive):

* This service emits settled/credited/finalised/vault-delivery outcomes, so
  every write path requires a DURABLE DECISION record
  (verdict=fail_closed|accept_for_purpose with scope/rule/evidence/decider/
  nextAction). Ambiguous or missing -> fail closed and continue
  reconciliation; nothing is asserted.
* An internal or vault-side outcome is NEVER converted into a beneficiary
  credit. ``beneficiaryCredit`` is only ever reported as a separate fact and
  only when a counterparty-issued credit confirmation is supplied as
  evidence — never inferred from a posting we performed ourselves.
* Transport / rail / posting / credit are recorded as SEPARATE facts so a
  partially-completed outcome is exposed truthfully.
* Idempotency on execution id + instruction hash: retries, delayed callbacks
  and node recovery never create a second posting.
* No canned success: where the beneficiary-ledger posting backend is not
  configured the endpoint answers ``blocked: <dependency>`` truthfully
  (HTTP 501), never a fabricated SETTLED/CREDITED/SPENDABLE.

Executable posture (owner directive): these endpoints are NOT shadow — when
the required evidence and the posting backend are present they perform real
work via the configured beneficiary-ledger endpoint. Absent either, they
refuse rather than simulate.

Configuration (out-of-band, never inline):
    KORE_BENEFICIARY_LEDGER_URL     beneficiary-ledger posting endpoint.
    KORE_BANK_ACK_EVIDENCE_URL      inward-confirmation-ingestor evidence
        endpoint; queried as ``?uetr=<uetr>`` for a captured MT910/camt.054/
        gpi credit confirmation (the ONLY admissible beneficiary-credit fact).
    MT910_DECISION_LOG_PATH         JSONL decision log backing
        ``POST /api/v1/decisions``. Write paths require a ``decision_id``
        that resolves against this server-recorded log — caller-minted
        decision bodies are rejected (fail closed).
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
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any, Dict, Mapping, Optional
from uuid import uuid4

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="MT910 Force API", version="8.0.0")

SERVICE = "mt910-force-api"


# ---------------------------------------------------------------------------
# payment-truth contract (PY-ADOPT inline — mirrors the contract
# services/shared/payment_truth.py ships; swap for the shared import when it
# lands).
# ---------------------------------------------------------------------------

PT_FAIL_CLOSED = "fail_closed"
PT_ACCEPT_FOR_PURPOSE = "accept_for_purpose"
_PT_DECISION_VERDICTS = {PT_FAIL_CLOSED, PT_ACCEPT_FOR_PURPOSE}
_GENUINE_CREDIT_SOURCES = {"MT910", "CAMT.054", "GPI"}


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
        for k in ("name", "iban", "bic", "account", "accountId", "address", "koreId", "bank")
        if destination.get(k) is not None
    }
    return pt_instruction_hash({"beneficiaryDestination": fields})


def pt_assert_beneficiary_unchanged(
    authenticated_fingerprint: str, current_fingerprint: str, *, subject: str
) -> None:
    """Reject beneficiary-destination drift after instruction authentication.

    The destination authenticated at instruction time is the only destination
    that may ever be posted to — retries and alternate routes preserve it.
    """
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
    """Require a durable decision before emitting settled/credited/finalised.

    Returns the normalised record. ``verdict=fail_closed`` returns a record the
    caller MUST honour by refusing and continuing reconciliation; any other
    malformed/ambiguous input raises (fail closed).
    """
    if not isinstance(decision, Mapping):
        raise PaymentTruthError(
            f"{context}: a durable decision record is required before a "
            "settled/credited/finalised outcome may be asserted"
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
            k
            for k in ("scope", "rule", "evidence", "decider", "nextAction")
            if not out.get(k)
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
# Write paths must present ``decision_id``/``decision_ref`` of a decision this
# service RECORDED via ``POST /api/v1/decisions`` — a decision dict minted in
# the request body is never trusted (fail closed). Records are appended to a
# JSONL log (``MT910_DECISION_LOG_PATH``) so they survive restarts wherever
# the service filesystem does; an unwritable log refuses the decision.
# ---------------------------------------------------------------------------

_DECISION_LOG_PATH = os.environ.get(
    "MT910_DECISION_LOG_PATH", "data/mt910-force-decisions.jsonl"
).strip()
_DECISIONS_LOCK = threading.Lock()
_DECISION_INDEX: Dict[str, Dict[str, Any]] = {}
_DECISIONS_LOADED = False


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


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
    """Transport/rail/posting/credit as SEPARATE facts.

    ``credit`` is the beneficiary-credit fact — populated ONLY from
    counterparty-issued evidence, never converted from a posting/transport
    outcome. Anything not evidenced is reported UNKNOWN/NOT_EVIDENCED so a
    partial outcome is exposed truthfully.
    """
    return {
        "instruction": {"status": instruction},
        "transport": transport or {"status": "UNKNOWN"},
        "rail": rail or {"status": "UNKNOWN"},
        "posting": posting or {"status": "NOT_EVIDENCED"},
        "credit": credit or {"status": "NOT_EVIDENCED"},
    }


class PtIdempotencyRegister:
    """Dedup on payment/execution id + instruction hash.

    Retries, delayed callbacks, failover and node recovery replay the same
    claim; a conflicting payload under the same id is refused rather than
    silently producing a second posting.
    """

    def __init__(self) -> None:
        self._records: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.Lock()

    def claim(self, key: str, ihash: str, beneficiary_fp: str = "") -> str:
        with self._lock:
            rec = self._records.get(key)
            if rec is None:
                self._records[key] = {
                    "hash": ihash,
                    "beneficiaryFingerprint": beneficiary_fp,
                    "result": None,
                }
                return "EXECUTE"
            if rec["hash"] != ihash:
                return "CONFLICT"
            return "DUPLICATE"

    def beneficiary_fingerprint(self, key: str) -> str:
        rec = self._records.get(key)
        return str((rec or {}).get("beneficiaryFingerprint") or "")

    def complete(self, key: str, result: Any) -> None:
        with self._lock:
            rec = self._records.get(key)
            if rec is not None:
                rec["result"] = result

    def outcome(self, key: str) -> Optional[Any]:
        rec = self._records.get(key)
        return None if rec is None else rec.get("result")


_IDEMPOTENCY = PtIdempotencyRegister()


# ---------------------------------------------------------------------------
# Beneficiary-ledger posting backend (real behaviour — never simulated)
# ---------------------------------------------------------------------------


def _ledger_url() -> str:
    return os.environ.get("KORE_BENEFICIARY_LEDGER_URL", "").strip()


def _post_to_beneficiary_ledger(
    posting: Mapping[str, Any], *, timeout_s: float = 10.0
) -> Dict[str, Any]:
    """Submit a posting to the configured beneficiary-ledger endpoint.

    Returns the ledger system's own response. Raises on transport failure —
    submission outcome is then ambiguous and the caller must check whether the
    original can still execute (the register retains the claim for retry).
    """
    url = _ledger_url()
    if not url:
        raise PaymentTruthError(
            "blocked: beneficiary-ledger posting backend is not configured "
            "(KORE_BENEFICIARY_LEDGER_URL)"
        )
    body = json.dumps(posting).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:  # noqa: S310
        raw = resp.read().decode("utf-8")
        try:
            return json.loads(raw)
        except ValueError:
            return {"httpStatus": resp.status, "raw": raw}


def _fetch_credit_evidence(uetr: str) -> Optional[Dict[str, Any]]:
    """Ask the inward-confirmation-ingestor for a captured bank credit message.

    A beneficiary-credit fact can only be a statement BY the counterparty
    (MT910/camt.054/gpi). Absence, timeout or transport failure returns None —
    never a partial or assumed credit.
    """
    base = os.environ.get("KORE_BANK_ACK_EVIDENCE_URL", "").strip()
    if not base or not uetr:
        return None
    url = f"{base}?{urllib.parse.urlencode({'uetr': uetr})}"
    try:
        with urllib.request.urlopen(url, timeout=5.0) as response:  # noqa: S310
            if response.status != 200:
                return None
            body = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError, TypeError):
        return None
    if not isinstance(body, dict):
        return None
    reference = str(body.get("bankReference", "")).strip()
    source = str(body.get("source", "")).strip()
    if not reference or source.upper() not in _GENUINE_CREDIT_SOURCES:
        return None
    return {
        "status": "CREDITED",
        "evidence": "counterparty-issued",
        "bankReference": reference,
        "source": str(body.get("bankName") or body.get("swift") or source).strip(),
        "channel": source,
        "capturedAt": body.get("capturedAt"),
        "evidenceRef": body.get("evidenceRef"),
    }


def _blocked(
    capability: str, dependency: str, *, decision: Optional[Dict[str, Any]] = None
) -> JSONResponse:
    """Truthful refusal: the operation cannot be performed; say what is missing."""
    payload: Dict[str, Any] = {
        "status": "blocked",
        "capability": capability,
        "blockedReason": f"blocked: {dependency}",
        "service": SERVICE,
        "outcomeFacts": pt_outcome_facts(instruction="NOT_SUBMITTED"),
        "policy": (
            "KoreNet payment-truth directive: a settled/credited/finalised or "
            "beneficiary outcome may only be reported by the system that "
            "produced it. Fabricating success is prohibited."
        ),
    }
    if decision:
        payload["durableDecision"] = decision
    return JSONResponse(status_code=501, content=payload)


def _gated_execute(
    *,
    capability: str,
    execution_key: str,
    ihash: str,
    decision: Any,
    posting: Mapping[str, Any],
    uetr: str,
    beneficiary_fp: str = "",
) -> JSONResponse:
    """Shared write path: durable decision -> idempotent claim -> real post.

    fail_closed verdicts refuse (HTTP 409) and continue reconciliation. Every
    other malformed input raises PaymentTruthError -> HTTP 409 as well; nothing
    proceeds ambiguously.
    """
    try:
        dec = _resolve_recorded_decision(decision, context=capability)
    except PaymentTruthError as exc:
        return JSONResponse(status_code=409, content={"error": "fail_closed", "message": str(exc), "service": SERVICE})
    if dec["verdict"] == PT_FAIL_CLOSED:
        return JSONResponse(
            status_code=409,
            content={
                "status": "refused",
                "durableDecision": dec,
                "reconciliation": "continue",
                "outcomeFacts": pt_outcome_facts(instruction="NOT_SUBMITTED"),
            },
        )

    claim = _IDEMPOTENCY.claim(execution_key, ihash, beneficiary_fp)
    if claim == "CONFLICT":
        return JSONResponse(
            status_code=409,
            content={
                "error": "idempotency_conflict",
                "message": (
                    f"{execution_key} was already claimed with a different "
                    "instruction payload — refusing a second, divergent posting"
                ),
                "service": SERVICE,
            },
        )
    if claim == "DUPLICATE":
        # Identity preservation: the beneficiary fingerprint recorded at first
        # claim is the only destination a retry/alternate route may post to.
        try:
            pt_assert_beneficiary_unchanged(
                _IDEMPOTENCY.beneficiary_fingerprint(execution_key),
                beneficiary_fp,
                subject=execution_key,
            )
        except PaymentTruthError as exc:
            return JSONResponse(
                status_code=409,
                content={"error": "fail_closed", "message": str(exc), "service": SERVICE},
            )
        prior = _IDEMPOTENCY.outcome(execution_key)
        if prior is not None:
            return JSONResponse(
                status_code=200,
                content={**prior, "duplicate": True, "replayed": True},
            )
        # Claimed but outcome unknown (ambiguous prior submission). Before
        # resubmitting, check whether the original can still execute: report
        # in-flight truthfully rather than double-post.
        return JSONResponse(
            status_code=202,
            content={
                "status": "submission_ambiguous",
                "executionKey": execution_key,
                "message": (
                    "a prior submission of this instruction is in-flight or its "
                    "outcome is unknown; reconcile before resubmitting"
                ),
                "outcomeFacts": pt_outcome_facts(instruction="IN_FLIGHT"),
            },
        )

    if not _ledger_url():
        return _blocked(capability, "beneficiary-ledger posting backend (KORE_BENEFICIARY_LEDGER_URL)", decision=dec)

    try:
        ledger_response = _post_to_beneficiary_ledger(posting)
    except (urllib.error.URLError, OSError) as exc:
        # Ambiguous submission: outcome unknown — surface as such, keep the
        # claim so a retry can check whether the original executed.
        return JSONResponse(
            status_code=502,
            content={
                "status": "submission_ambiguous",
                "error": "ledger_transport_failed",
                "message": str(exc),
                "outcomeFacts": pt_outcome_facts(
                    instruction="SUBMITTED_UNCONFIRMED",
                    transport={"status": "FAILED", "error": str(exc)},
                ),
            },
        )

    credit_fact = _fetch_credit_evidence(uetr)
    result = {
        "status": "accepted",
        "capability": capability,
        "executionKey": execution_key,
        "durableDecision": dec,
        "ledgerResponse": ledger_response,
        "beneficiaryCredit": credit_fact or {
            "status": "NOT_EVIDENCED",
            "note": (
                "no counterparty-issued credit confirmation captured; an "
                "internal posting is never converted into a beneficiary credit"
            ),
        },
        "outcomeFacts": pt_outcome_facts(
            instruction="LEDGER_ACCEPTED",
            transport={"status": "DELIVERED"},
            posting={"status": "ACCEPTED_BY_LEDGER", "response": ledger_response},
            credit=credit_fact,
        ),
    }
    _IDEMPOTENCY.complete(execution_key, result)
    return JSONResponse(status_code=200, content=result)


# ---------------------------------------------------------------------------


class MT910ForceRequest(BaseModel):
    execution_id: str = Field(..., description="Execution ID")
    operation: str = Field(..., description="Operation type")
    timestamp: str = Field(..., description="Request timestamp")
    transaction: Dict[str, Any] = Field(default_factory=dict)
    authentication: Dict[str, Any] = Field(default_factory=dict)
    mt910: Dict[str, Any] = Field(default_factory=dict)
    ops_directive: Dict[str, Any] = Field(default_factory=dict)
    decision: Optional[Dict[str, Any]] = Field(
        default=None,
        description=(
            "Durable settlement decision: must carry decision_id/decision_ref "
            "of a decision recorded via POST /api/v1/decisions "
            "(verdict=fail_closed|accept_for_purpose with "
            "scope/rule/evidence/decider/nextAction)"
        ),
    )


class ForceCreditRequest(BaseModel):
    execution_id: str = Field(..., description="Execution ID")
    kore_id: str = Field(..., description="KoreID")
    uetr: str = Field(..., description="UETR")
    amount: str = Field(..., description="Amount")
    currency: str = Field(..., description="Currency")
    beneficiary_account: str = Field(..., description="Beneficiary account")
    beneficiary_name: str = Field(..., description="Beneficiary name")
    beneficiary_bank: str = Field(..., description="Beneficiary bank")
    authentication: Dict[str, Any] = Field(default_factory=dict)
    decision: Optional[Dict[str, Any]] = Field(
        default=None,
        description=(
            "Durable settlement decision (required to post): must carry "
            "decision_id/decision_ref of a decision recorded via "
            "POST /api/v1/decisions"
        ),
    )


@app.get("/health")
@app.get("/health/ready")
@app.get("/health/live")
async def health():
    return {
        "status": "healthy",
        "service": SERVICE,
        "version": "8.0.0",
        "postingBackendConfigured": bool(_ledger_url()),
    }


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


@app.post("/api/v1/decisions")
async def record_outcome_decision(request: OutcomeDecisionRequest):
    """Record a durable outcome decision server-side.

    Write endpoints require the returned ``decision_id`` (echoed as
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


@app.post("/api/v1/mt910/force")
async def force_mt910_confirmation(
    request: MT910ForceRequest,
    x_korenet_execution_id: Optional[str] = Header(None),
):
    """Post an MT910 credit confirmation to the beneficiary ledger.

    Requires a durable accept_for_purpose decision. The beneficiary credit fact
    is populated ONLY from captured counterparty evidence (MT910/camt.054/gpi);
    the posting itself is never reported as a beneficiary credit.
    """
    ihash = pt_instruction_hash(
        {
            "op": request.operation,
            "transaction": request.transaction,
            "mt910": request.mt910,
        }
    )
    _ben = request.mt910.get("beneficiary") or request.transaction.get(
        "beneficiary"
    )
    beneficiary_fp = (
        pt_beneficiary_fingerprint(_ben) if isinstance(_ben, Mapping) else ""
    )
    posting = {
        "kind": "MT910_CREDIT_CONFIRMATION",
        "executionId": request.execution_id,
        "operation": request.operation,
        "transaction": request.transaction,
        "mt910": request.mt910,
        "instructionHash": ihash,
    }
    logger.info(
        "mt910 force requested: execution=%s hash=%s",
        request.execution_id,
        ihash[:16],
    )
    return _gated_execute(
        capability="mt910.force_confirmation",
        execution_key=request.execution_id,
        ihash=ihash,
        decision=request.decision,
        posting=posting,
        uetr=str(request.transaction.get("uetr") or ""),
        beneficiary_fp=beneficiary_fp,
    )


@app.post("/api/v1/settlement/force-credit")
async def force_credit_settlement(
    request: ForceCreditRequest,
    x_korenet_execution_id: Optional[str] = Header(None),
):
    """Post a settlement credit to the beneficiary ledger (decision-gated)."""
    destination = {
        "account": request.beneficiary_account,
        "name": request.beneficiary_name,
        "bank": request.beneficiary_bank,
    }
    beneficiary_fp = pt_beneficiary_fingerprint(destination)
    ihash = pt_instruction_hash(
        {
            "koreId": request.kore_id,
            "uetr": request.uetr,
            "amount": request.amount,
            "currency": request.currency,
            "beneficiary": beneficiary_fp,
        }
    )
    posting = {
        "kind": "SETTLEMENT_CREDIT",
        "executionId": request.execution_id,
        "koreId": request.kore_id,
        "uetr": request.uetr,
        "amount": request.amount,
        "currency": request.currency,
        "beneficiary": destination,
        "beneficiaryFingerprint": beneficiary_fp,
        "instructionHash": ihash,
    }
    return _gated_execute(
        capability="settlement.force_credit",
        execution_key=request.execution_id,
        ihash=ihash,
        decision=request.decision,
        posting=posting,
        uetr=request.uetr,
        beneficiary_fp=beneficiary_fp,
    )


class CreditToBeneficiaryLedgerRequest(BaseModel):
    execution_id: str = Field(..., description="Execution ID")
    kore_id: str = Field(..., description="KoreID")
    uetr: str = Field(..., description="UETR")
    trn: str = Field(None, description="Transaction Reference Number")
    amount: str = Field(..., description="Amount")
    currency: str = Field(..., description="Currency")
    beneficiary_account: str = Field(..., description="Beneficiary account")
    beneficiary_name: str = Field(..., description="Beneficiary name")
    beneficiary_bank: str = Field(..., description="Beneficiary bank")
    beneficiary_bic: str = Field(None, description="Beneficiary BIC")
    ops_team_leader: Dict[str, Any] = Field(
        default_factory=dict, description="Ops team leader details"
    )
    dynamics_case: Dict[str, Any] = Field(
        default_factory=dict, description="Microsoft Dynamics case details"
    )
    authentication: Dict[str, Any] = Field(default_factory=dict)
    decision: Optional[Dict[str, Any]] = Field(
        default=None,
        description=(
            "Durable settlement decision (required to post): must carry "
            "decision_id/decision_ref of a decision recorded via "
            "POST /api/v1/decisions"
        ),
    )


@app.post("/api/v1/settlement/credit-to-beneficiary-ledger")
async def credit_to_beneficiary_ledger(
    request: CreditToBeneficiaryLedgerRequest,
    x_korenet_execution_id: Optional[str] = Header(None),
):
    """Credit the beneficiary ledger with an ESD Dynamics case note."""
    destination = {
        "account": request.beneficiary_account,
        "name": request.beneficiary_name,
        "bank": request.beneficiary_bank,
        "bic": request.beneficiary_bic,
    }
    destination = {k: v for k, v in destination.items() if v}
    beneficiary_fp = pt_beneficiary_fingerprint(destination)
    ihash = pt_instruction_hash(
        {
            "koreId": request.kore_id,
            "uetr": request.uetr,
            "trn": request.trn,
            "amount": request.amount,
            "currency": request.currency,
            "beneficiary": beneficiary_fp,
        }
    )
    posting = {
        "kind": "BENEFICIARY_LEDGER_CREDIT",
        "executionId": request.execution_id,
        "koreId": request.kore_id,
        "uetr": request.uetr,
        "trn": request.trn,
        "amount": request.amount,
        "currency": request.currency,
        "beneficiary": destination,
        "beneficiaryFingerprint": beneficiary_fp,
        "instructionHash": ihash,
        "dynamicsCase": {
            "caseId": request.dynamics_case.get("case_id"),
            "caseNumber": request.dynamics_case.get("case_number"),
            "entryBy": request.ops_team_leader.get("name"),
            "entryEmail": request.ops_team_leader.get("email"),
        },
    }
    return _gated_execute(
        capability="settlement.credit_to_beneficiary_ledger",
        execution_key=request.execution_id,
        ihash=ihash,
        decision=request.decision,
        posting=posting,
        uetr=request.uetr,
        beneficiary_fp=beneficiary_fp,
    )


@app.post("/v1/escrow/release")
async def release_escrow(
    request: Dict[str, Any],
    x_korenet_execution_id: Optional[str] = Header(None),
):
    """Release escrowed funds to the beneficiary (decision-gated).

    Escrow release is a value-moving call: it requires a durable
    accept_for_purpose decision and posts through the beneficiary-ledger
    backend. It never asserts beneficiary credit — that fact comes only from
    counterparty evidence.
    """
    execution_id = str(request.get("execution_id") or f"ESC-REL-{uuid4().hex[:8].upper()}")
    transaction = request.get("transaction") or {}
    beneficiary = request.get("beneficiary") or {}
    beneficiary_fp = pt_beneficiary_fingerprint(beneficiary)
    ihash = pt_instruction_hash(
        {
            "executionId": execution_id,
            "transaction": transaction,
            "beneficiary": beneficiary_fp,
        }
    )
    posting = {
        "kind": "ESCROW_RELEASE",
        "executionId": execution_id,
        "escrowId": request.get("escrow_id"),
        "contractAddress": request.get("contract_address"),
        "transaction": transaction,
        "beneficiary": beneficiary,
        "beneficiaryFingerprint": beneficiary_fp,
        "instructionHash": ihash,
    }
    return _gated_execute(
        capability="escrow.release",
        execution_key=execution_id,
        ihash=ihash,
        decision=request.get("decision"),
        posting=posting,
        uetr=str(transaction.get("uetr") or ""),
        beneficiary_fp=beneficiary_fp,
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8080)
