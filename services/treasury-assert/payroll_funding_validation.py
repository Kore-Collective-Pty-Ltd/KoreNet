"""Payroll funding-path validation — READ-ONLY audit-mode verification.

Doctrine (KoreNet payment-truth directive):

* This module NEVER moves money and NEVER mutates financial state. It reads
  configured runbooks and independently recorded funding evidence, then
  reports PASS / FAIL / BLOCKED with the evidence ids behind every verdict.
* A runbook in blocked/stub posture (e.g. RB-PAYROLL-VAULT-PREFUND-MULTI-001)
  yields BLOCKED with the runbook's own recorded blockers — the blockers are
  authoritative because the runbook file is the owner's corrected truth.
* Internal ledger entries are NEVER proof of cash: an ``INTERNAL_LEDGER``
  evidence record cannot verify a funding source. Only bank-grade evidence
  (``BANK_CONFIRMED`` — MT940 / credit advice / bank API confirmation
  recorded out-of-band) verifies. No bank-grade evidence means BLOCKED
  (missing evidence), never PASS.
* A contradiction (runbook missing, route absent, declared behaviour
  mismatch) is FAIL. Missing evidence or missing infrastructure is BLOCKED.
* Everything unresolved fails closed toward BLOCKED — never toward PASS.

Configuration (out-of-band, no secrets inline):
    TREASURY_ASSERT_RUNBOOK_DIR          directory of runbook YAML files
        (default: /app/config/runbooks, then the repo-relative
        ../../config/runbooks for dev checkouts).
    TREASURY_ASSERT_FUNDING_EVIDENCE_DIR directory of funding-evidence
        records (*.json / *.jsonl). Each record:
        {"evidenceId", "fundingSource", "evidenceClass"
         (BANK_CONFIRMED|INTERNAL_LEDGER|...), "reference",
         "settlementReference", "observedAt"}.
    TREASURY_ASSERT_VALIDATION_AUDIT_LOG_PATH  JSONL audit log for every
        validation outcome (default data/treasury-assert-validation-audit.jsonl).
"""

from __future__ import annotations

import json
import logging
import os
import threading
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional, Tuple
from uuid import uuid4

logger = logging.getLogger(__name__)

try:
    import yaml  # PyYAML — added to the service image alongside this module
except ImportError:  # pragma: no cover - image always ships pyyaml
    yaml = None


# ---------------------------------------------------------------------------
# environment
# ---------------------------------------------------------------------------

def _runbook_dir() -> str:
    env = os.environ.get("TREASURY_ASSERT_RUNBOOK_DIR", "").strip()
    if env:
        return env
    if os.path.isdir("/app/config/runbooks"):
        return "/app/config/runbooks"
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.abspath(os.path.join(here, "..", "..", "config", "runbooks"))


def _evidence_dir() -> str:
    return os.environ.get("TREASURY_ASSERT_FUNDING_EVIDENCE_DIR", "").strip()


def _audit_log_path() -> str:
    return os.environ.get(
        "TREASURY_ASSERT_VALIDATION_AUDIT_LOG_PATH",
        "data/treasury-assert-validation-audit.jsonl",
    ).strip()


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# runbook resolution
# ---------------------------------------------------------------------------

def load_runbook(runbook_id: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Resolve a runbook id against configured runbook YAML files.

    Returns ``(runbook_dict, error)``. ``error`` is None on success, else a
    machine-readable reason. Never raises.
    """
    if yaml is None:
        return None, "RUNBOOK_PARSER_UNAVAILABLE"
    rdir = _runbook_dir()
    if not os.path.isdir(rdir):
        return None, "RUNBOOK_DIRECTORY_NOT_CONFIGURED"
    wanted = runbook_id.strip().lower()
    try:
        names = sorted(os.listdir(rdir))
    except OSError:
        return None, "RUNBOOK_DIRECTORY_UNREADABLE"
    for name in names:
        if not name.lower().endswith((".yaml", ".yml")):
            continue
        path = os.path.join(rdir, name)
        try:
            with open(path, "r", encoding="utf-8-sig", errors="replace") as fh:
                doc = yaml.safe_load(fh)
        except Exception as exc:  # malformed yaml must not crash validation
            logger.warning("runbook %s unreadable: %s", name, exc)
            continue
        if not isinstance(doc, Mapping):
            continue
        rid = str(doc.get("runbookId") or doc.get("runbook_id") or "").strip()
        if rid.lower() == wanted:
            out = dict(doc)
            out["_file"] = name
            return out, None
    return None, "RUNBOOK_NOT_FOUND"


def runbook_blocked_reasons(runbook: Mapping[str, Any]) -> List[Dict[str, str]]:
    """Blocker records declared by the runbook itself (authoritative)."""
    reasons: List[Dict[str, str]] = []
    status = str(runbook.get("status") or "").strip().upper()
    posture = ""
    contract = runbook.get("contract")
    if isinstance(contract, Mapping):
        posture = str(contract.get("executablePosture") or "").strip().lower()
    blocked = status in {"BLOCKED", "BLOCKED-STUB", "STUB"} or "blocked" in posture
    if not blocked:
        return reasons
    blockers = runbook.get("blockers")
    if isinstance(blockers, list):
        for item in blockers:
            if isinstance(item, Mapping):
                reasons.append(
                    {
                        "id": str(item.get("id") or "RUNBOOK_BLOCKED"),
                        "detail": str(item.get("detail") or ""),
                    }
                )
            elif item:
                reasons.append({"id": "RUNBOOK_BLOCKED", "detail": str(item)})
    if not reasons:
        reasons.append(
            {
                "id": "RUNBOOK_BLOCKED",
                "detail": f"runbook status={status or 'UNKNOWN'} posture={posture or 'undeclared'}",
            }
        )
    return reasons


# ---------------------------------------------------------------------------
# funding evidence resolution
# ---------------------------------------------------------------------------

_BANK_GRADE_CLASSES = {"BANK_CONFIRMED", "BANK_CREDIT_ADVICE", "MT940_CONFIRMED"}


def load_funding_evidence() -> Tuple[List[Dict[str, Any]], Optional[str]]:
    """Load independently recorded funding-evidence records.

    Returns ``(records, error)``. Evidence is recorded OUT-OF-BAND by the
    ingestion pipeline (bank statements / credit advices); this service only
    reads it. Absence of a configured evidence store is infrastructure-
    missing -> BLOCKED, never fabricated.
    """
    edir = _evidence_dir()
    if not edir or not os.path.isdir(edir):
        return [], "EVIDENCE_STORE_NOT_CONFIGURED"
    records: List[Dict[str, Any]] = []
    try:
        names = sorted(os.listdir(edir))
    except OSError:
        return [], "EVIDENCE_STORE_UNREADABLE"
    for name in names:
        path = os.path.join(edir, name)
        try:
            if name.lower().endswith(".jsonl"):
                with open(path, "r", encoding="utf-8-sig", errors="replace") as fh:
                    for line in fh:
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            rec = json.loads(line)
                        except ValueError:
                            continue
                        if isinstance(rec, dict):
                            records.append(rec)
            elif name.lower().endswith(".json"):
                with open(path, "r", encoding="utf-8-sig", errors="replace") as fh:
                    rec = json.load(fh)
                if isinstance(rec, dict):
                    records.append(rec)
                elif isinstance(rec, list):
                    records.extend(r for r in rec if isinstance(r, dict))
        except (OSError, ValueError) as exc:
            logger.warning("evidence file %s unreadable: %s", name, exc)
    return records, None


def classify_funding_evidence(
    funding_source: str, records: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """Classify what evidence class supports the funding source.

    Internal-ledger records NEVER count as proof of cash — they are surfaced
    for transparency but cannot verify.
    """
    wanted = funding_source.strip().lower()
    bank_grade: List[Dict[str, Any]] = []
    internal_only: List[Dict[str, Any]] = []
    other: List[Dict[str, Any]] = []
    for rec in records:
        src = str(
            rec.get("fundingSource") or rec.get("funding_source") or ""
        ).strip().lower()
        if src != wanted:
            continue
        klass = str(
            rec.get("evidenceClass") or rec.get("evidence_class") or ""
        ).strip().upper()
        if klass in _BANK_GRADE_CLASSES:
            bank_grade.append(rec)
        elif klass in {"INTERNAL_LEDGER", "INTERNAL_LEDGER_ONLY", "LEDGER_ENTRY"}:
            internal_only.append(rec)
        else:
            other.append(rec)
    if bank_grade:
        cls = "bank-confirmed"
    elif internal_only or other:
        cls = "internal-ledger-only"
    else:
        cls = "missing"
    ids = [
        str(r.get("evidenceId") or r.get("evidence_id") or "")
        for r in bank_grade + internal_only + other
    ]
    refs = [
        str(r.get("settlementReference") or r.get("reference") or "")
        for r in bank_grade
    ]
    return {
        "evidenceClass": cls,
        "bankGradeEvidenceIds": [
            str(r.get("evidenceId") or r.get("evidence_id") or "") for r in bank_grade
        ],
        "internalLedgerEvidenceIds": [
            str(r.get("evidenceId") or r.get("evidence_id") or "") for r in internal_only
        ],
        "evidenceIds": [i for i in ids if i],
        "settlementReferences": [r for r in refs if r],
    }


# ---------------------------------------------------------------------------
# validation audit log (append-only)
# ---------------------------------------------------------------------------

_AUDIT_LOCK = threading.Lock()


def append_validation_audit(record: Mapping[str, Any]) -> bool:
    """Append the validation outcome to the JSONL audit log.

    Returns True when durably written. A failure is reported honestly in the
    response (``auditPersisted: false``) — the validation itself is read-only
    so it is not refused, but the gap is never hidden.
    """
    path = _audit_log_path()
    if not path:
        return False
    try:
        parent = os.path.dirname(path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with _AUDIT_LOCK:
            with open(path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(record, sort_keys=True, default=str) + "\n")
        return True
    except OSError as exc:
        logger.error("validation audit log not writable: %s", exc)
        return False


# ---------------------------------------------------------------------------
# core validation
# ---------------------------------------------------------------------------

def validate_funding_path(
    *,
    payroll_runbook_id: str,
    payroll_period: str,
    expected_funding_source: str,
    expected_route: str,
    expected_settlement_behavior: str,
    correlation_id: str,
    causation_id: str,
    evidence_mode: str = "audit",
) -> Dict[str, Any]:
    """Validate a payroll funding path end-to-end. READ-ONLY.

    Returns the outcome dict (status PASS|FAIL|BLOCKED + items + evidence).
    Money is never moved; no financial state is mutated.
    """
    checks: List[Dict[str, Any]] = []
    exceptions: List[Dict[str, Any]] = []
    evidence_ids: List[str] = []
    settlement_refs: List[str] = []

    def add(check: str, status: str, detail: str,
            exc_id: Optional[str] = None,
            ev_ids: Optional[List[str]] = None) -> None:
        item: Dict[str, Any] = {"check": check, "status": status, "detail": detail}
        if ev_ids:
            item["evidenceIds"] = ev_ids
            evidence_ids.extend(ev_ids)
        checks.append(item)
        if status in {"FAIL", "BLOCKED"} and exc_id:
            exceptions.append({"check": check, "exception": exc_id, "detail": detail})

    # -- 1. resolve the runbook -------------------------------------------
    runbook, rb_err = load_runbook(payroll_runbook_id)
    runbook_blockers: List[Dict[str, str]] = []
    if runbook is None:
        add(
            "runbook-resolution",
            "FAIL" if rb_err == "RUNBOOK_NOT_FOUND" else "BLOCKED",
            f"payroll runbook {payroll_runbook_id!r} could not be resolved ({rb_err})",
            exc_id=rb_err,
        )
    else:
        runbook_blockers = runbook_blocked_reasons(runbook)
        if runbook_blockers:
            ids = "; ".join(b["id"] for b in runbook_blockers)
            add(
                "runbook-resolution",
                "BLOCKED",
                f"runbook {payroll_runbook_id} is in blocked/stub posture: {ids}",
                exc_id="RUNBOOK_BLOCKED_POSTURE",
            )
        else:
            add(
                "runbook-resolution",
                "PASS",
                f"runbook {payroll_runbook_id} resolved "
                f"({runbook.get('_file', 'unknown file')})",
            )

    # -- 2. funding-source evidence class ----------------------------------
    records, ev_err = load_funding_evidence()
    if ev_err:
        add(
            "funding-source",
            "BLOCKED",
            "funding evidence store is not configured/readable — no bank-grade "
            "evidence infrastructure is available to prove cash "
            f"({ev_err})",
            exc_id=ev_err,
        )
    else:
        classification = classify_funding_evidence(expected_funding_source, records)
        cls = classification["evidenceClass"]
        ev_ids = classification["evidenceIds"]
        settlement_refs.extend(classification["settlementReferences"])
        if cls == "bank-confirmed":
            add(
                "funding-source",
                "PASS",
                f"funding source {expected_funding_source!r} is supported by "
                "bank-confirmed evidence",
                ev_ids=classification["bankGradeEvidenceIds"],
            )
        elif cls == "internal-ledger-only":
            add(
                "funding-source",
                "BLOCKED",
                f"funding source {expected_funding_source!r} is supported only by "
                "internal ledger entries — internal ledger records are NOT proof "
                "of cash; bank-grade confirmation is missing",
                exc_id="BANK_EVIDENCE_MISSING",
                ev_ids=ev_ids,
            )
        else:
            add(
                "funding-source",
                "BLOCKED",
                f"no evidence of any class exists for funding source "
                f"{expected_funding_source!r}",
                exc_id="FUNDING_EVIDENCE_MISSING",
            )

    # -- 3. route verification ---------------------------------------------
    route_missing = False
    route_detail = ""
    if runbook is not None:
        blockers_by_id = {b["id"] for b in runbook_blockers}
        if "NO_VAULT_TRANSFER_ADAPTER" in blockers_by_id:
            route_missing = True
            route_detail = (
                "no governed vault-to-vault transfer adapter is bound for the "
                "declared corridor vaults (runbook blocker NO_VAULT_TRANSFER_ADAPTER)"
            )
    if route_missing:
        add("route-binding", "FAIL", route_detail, exc_id="ROUTE_ADAPTER_ABSENT")
    elif runbook is None:
        add(
            "route-binding",
            "BLOCKED",
            "route cannot be verified — the declaring runbook did not resolve",
            exc_id="ROUTE_DECLARATION_UNAVAILABLE",
        )
    else:
        legs = []
        intent = runbook.get("intent")
        if isinstance(intent, Mapping):
            legs = intent.get("declaredLegs") or []
        declared = [
            str(leg.get("toVaultId") or "")
            for leg in legs
            if isinstance(leg, Mapping)
        ]
        if expected_route and declared:
            if any(v and v in expected_route for v in declared):
                add(
                    "route-binding",
                    "PASS",
                    f"expected route matches runbook declared vault-to-vault legs "
                    f"({len(declared)} legs declared)",
                )
            else:
                add(
                    "route-binding",
                    "FAIL",
                    f"expected route {expected_route!r} does not match any declared "
                    f"runbook leg ({'; '.join(declared) or 'none declared'})",
                    exc_id="ROUTE_MISMATCH",
                )
        elif declared:
            add(
                "route-binding",
                "PASS",
                f"runbook declares {len(declared)} vault-to-vault leg(s); no "
                "contradicting adapter absence recorded",
            )
        else:
            add(
                "route-binding",
                "BLOCKED",
                "runbook declares no vault-to-vault legs — route expectation "
                "cannot be verified",
                exc_id="ROUTE_NOT_DECLARED",
            )

    # -- 4. settlement-behaviour expectation -------------------------------
    if runbook is None:
        add(
            "settlement-behavior",
            "BLOCKED",
            "settlement behaviour cannot be verified — the declaring runbook "
            "did not resolve",
            exc_id="BEHAVIOR_DECLARATION_UNAVAILABLE",
        )
    else:
        contract = runbook.get("contract") if isinstance(runbook.get("contract"), Mapping) else {}
        declared_bits: List[str] = []
        if contract:
            if contract.get("movesMoney") is True:
                declared_bits.append("moves-money")
            if contract.get("observeOnly") is True:
                declared_bits.append("observe-only")
            if contract.get("pnrPreflightRequired") is True:
                declared_bits.append("pnr-preflight-required")
            if contract.get("approvalEnvelopeRequired") is True:
                declared_bits.append("approval-envelope-required")
            if contract.get("dryRunByDefault") is True:
                declared_bits.append("dry-run-by-default")
        mode = str(runbook.get("mode") or "").strip()
        if mode:
            declared_bits.append(mode.lower().replace("_", "-"))
        declared_text = "; ".join(declared_bits)
        if not declared_bits:
            add(
                "settlement-behavior",
                "BLOCKED",
                "runbook declares no settlement-behaviour contract — the "
                "expectation cannot be verified",
                exc_id="BEHAVIOR_NOT_DECLARED",
            )
        elif expected_settlement_behavior:
            expected_norm = expected_settlement_behavior.strip().lower().replace("_", "-")
            tokens = [t for t in expected_norm.replace(",", " ").split() if t]
            matched = [t for t in tokens if t in declared_text]
            # require every meaningful expected token to be reflected in the
            # runbook declaration; partial overlap is a contradiction signal
            if tokens and len(matched) == len(tokens):
                add(
                    "settlement-behavior",
                    "PASS",
                    f"expected settlement behaviour matches runbook declaration "
                    f"({declared_text})",
                )
            elif matched:
                add(
                    "settlement-behavior",
                    "FAIL",
                    f"expected settlement behaviour "
                    f"{expected_settlement_behavior!r} only partially matches the "
                    f"runbook declaration ({declared_text}) — undeclared "
                    "expectations are a contradiction",
                    exc_id="SETTLEMENT_BEHAVIOR_MISMATCH",
                )
            else:
                add(
                    "settlement-behavior",
                    "FAIL",
                    f"expected settlement behaviour "
                    f"{expected_settlement_behavior!r} contradicts the runbook "
                    f"declaration ({declared_text})",
                    exc_id="SETTLEMENT_BEHAVIOR_MISMATCH",
                )
        else:
            add(
                "settlement-behavior",
                "PASS",
                f"runbook settlement-behaviour declaration present "
                f"({declared_text}); no expectation asserted by caller",
            )

    # -- aggregate ----------------------------------------------------------
    statuses = [c["status"] for c in checks]
    if "FAIL" in statuses:
        status = "FAIL"
    elif "BLOCKED" in statuses:
        status = "BLOCKED"
    else:
        status = "PASS"

    audit_id = f"AUD-{uuid4().hex}"
    outcome: Dict[str, Any] = {
        "status": status,
        "payrollRunbookId": payroll_runbook_id,
        "payrollPeriod": payroll_period,
        "expectedFundingSource": expected_funding_source,
        "expectedRoute": expected_route,
        "expectedSettlementBehavior": expected_settlement_behavior,
        "evidenceMode": evidence_mode,
        "checks": checks,
        "exceptions": exceptions,
        "evidenceIds": sorted(set(e for e in evidence_ids if e)),
        "settlementReferences": sorted(set(r for r in settlement_refs if r)),
        "auditIds": [audit_id],
        "correlationId": correlation_id,
        "causationId": causation_id,
        "movesMoney": False,
        "readOnly": True,
        "provenance": "LOCAL_IMPLEMENTATION",
        "fabricated": False,
        "validatedAt": _utcnow(),
    }
    if runbook_blockers:
        outcome["runbookBlockers"] = runbook_blockers

    audit_record = {
        "auditId": audit_id,
        "kind": "PAYROLL_FUNDING_PATH_VALIDATION",
        "correlationId": correlation_id,
        "causationId": causation_id,
        "outcomeStatus": status,
        "exceptionCount": len(exceptions),
        "recordedAt": outcome["validatedAt"],
    }
    outcome["auditPersisted"] = append_validation_audit(audit_record)
    return outcome
