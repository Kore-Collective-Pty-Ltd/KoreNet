"""Ledger Truth Mesh — discrepancy register over existing PCF engines.

Consolidates the outputs of ``ledger_recon.ReconciliationEngine`` (deterministic
matching, duplicates, orphans, reversals, breaks) and ``ledger_truth.decide``
(contradictory and missing evidence) into one register of discrepancies with
deterministic ids and escalation. It does not re-implement matching.

Rules
-----
* A discrepancy id is a hash of (kind, subject, sorted references): re-running
  the same reconciliation yields the same ids; nothing is raised twice.
* Discrepancies are never auto-resolved. Resolution is a separate,
  append-only record that requires an actor, a reason and an evidence
  reference (authorised exception workflow).
* Persistence is evidence-only (``ledger.LedgerDiscrepancies`` and
  ``ledger.LedgerDiscrepancyResolutions``); no balance, posting or
  instruction is written. When MSSQL is configured and the write cannot be
  verified, callers must fail closed.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from .ledger_recon import MatchOutcome, MatchResult, ReconciliationRun
from .ledger_truth import LedgerTruthDecision


class DiscrepancyKind(str, Enum):
    DUPLICATE = "DUPLICATE"
    ORPHAN = "ORPHAN"
    MISSING_EVIDENCE = "MISSING_EVIDENCE"
    CONTRADICTION = "CONTRADICTION"
    REVERSAL = "REVERSAL"
    BREAK = "BREAK"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"


class Severity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


ESCALATION_EVENT = "ledger.discrepancy.raised"
REQUIRED_ACTION = "INVESTIGATE_VIA_EXCEPTION_WORKFLOW"

_RECON_CLASS: Mapping[MatchOutcome, Tuple[DiscrepancyKind, Severity]] = {
    MatchOutcome.DUPLICATE_ACTUAL: (DiscrepancyKind.DUPLICATE, Severity.HIGH),
    MatchOutcome.OVER_SETTLEMENT: (DiscrepancyKind.DUPLICATE, Severity.HIGH),
    MatchOutcome.UNMATCHED_ACTUAL: (DiscrepancyKind.ORPHAN, Severity.MEDIUM),
    MatchOutcome.UNMATCHED_EXPECTED: (
        DiscrepancyKind.MISSING_EVIDENCE,
        Severity.MEDIUM,
    ),
    MatchOutcome.REVERSED: (DiscrepancyKind.REVERSAL, Severity.MEDIUM),
    MatchOutcome.RETURNED: (DiscrepancyKind.REVERSAL, Severity.MEDIUM),
    MatchOutcome.AMOUNT_BREAK: (DiscrepancyKind.BREAK, Severity.HIGH),
    MatchOutcome.CURRENCY_BREAK: (DiscrepancyKind.BREAK, Severity.HIGH),
    MatchOutcome.VALUE_DATE_BREAK: (DiscrepancyKind.BREAK, Severity.MEDIUM),
    MatchOutcome.PARTIAL_SETTLEMENT: (DiscrepancyKind.BREAK, Severity.HIGH),
    MatchOutcome.PROPOSED_MATCH: (DiscrepancyKind.REVIEW_REQUIRED, Severity.LOW),
}


def discrepancy_id(
    kind: DiscrepancyKind, subject: str, references: Sequence[str]
) -> str:
    raw = json.dumps([kind.value, subject, sorted(references)], separators=(",", ":"))
    return "LD-" + hashlib.sha256(raw.encode()).hexdigest()[:32]


@dataclass(frozen=True)
class Discrepancy:
    discrepancy_id: str
    kind: DiscrepancyKind
    severity: Severity
    subject: str
    source: str
    references: Tuple[str, ...]
    detail: str = ""

    def as_dict(self) -> Dict[str, Any]:
        return {
            "discrepancyId": self.discrepancy_id,
            "kind": self.kind.value,
            "severity": self.severity.value,
            "subject": self.subject,
            "source": self.source,
            "references": list(self.references),
            "detail": self.detail,
            "requiredAction": REQUIRED_ACTION,
        }


def _make(kind, severity, subject, source, refs, detail) -> Discrepancy:
    refs = tuple(sorted(set(refs)))
    return Discrepancy(
        discrepancy_id(kind, subject, refs),
        kind,
        severity,
        subject,
        source,
        refs,
        detail,
    )


def from_reconciliation(run: ReconciliationRun, subject: str = "") -> List[Discrepancy]:
    out = []
    for r in run.results:
        cls = _RECON_CLASS.get(r.outcome)
        if not cls:
            continue
        refs = [f"expected:{i}" for i in r.expected_ids] + [
            f"actual:{i}" for i in r.actual_ids
        ]
        detail = (
            r.outcome.value
            + (f" difference={r.difference}" if r.difference else "")
            + (f" {r.detail}" if r.detail else "")
        )
        out.append(
            _make(
                cls[0],
                cls[1],
                subject or (r.key or "recon"),
                "pcf.ledger-reconciliation",
                refs,
                detail,
            )
        )
    return out


def from_decision(decision: LedgerTruthDecision, subject: str) -> List[Discrepancy]:
    out = [
        _make(
            DiscrepancyKind.CONTRADICTION,
            Severity.CRITICAL,
            subject,
            "pcf.ledger-truth",
            [f"event:{e}" for e in c.event_ids],
            f"{c.kind}: {c.detail}",
        )
        for c in decision.conflicts
    ]
    if decision.awaiting_authoritative_evidence and decision.outstanding_evidence:
        needs = sorted(
            str(o.get("state") or o.get("evidence") or json.dumps(o, sort_keys=True))
            for o in decision.outstanding_evidence
        )
        out.append(
            _make(
                DiscrepancyKind.MISSING_EVIDENCE,
                Severity.LOW,
                subject,
                "pcf.ledger-truth",
                [f"outstanding:{n}" for n in needs],
                "awaiting authoritative evidence",
            )
        )
    return out


@dataclass
class Resolution:
    discrepancy_id: str
    actor: str
    reason: str
    evidence_reference: str
    resolved_at: str

    def as_dict(self) -> Dict[str, Any]:
        return {
            "discrepancyId": self.discrepancy_id,
            "actor": self.actor,
            "reason": self.reason,
            "evidenceReference": self.evidence_reference,
            "resolvedAt": self.resolved_at,
        }


class ResolutionRejected(ValueError):
    pass


class DiscrepancyRegister:
    """Register with optional durable MSSQL write-through.

    ``record`` returns True only for a discrepancy not seen before (in memory or
    in MSSQL), which is the signal to escalate exactly once.
    """

    def __init__(self, writer: Optional["MssqlDiscrepancyWriter"] = None) -> None:
        self._lock = threading.Lock()
        self._items: Dict[str, Discrepancy] = {}
        self._resolutions: Dict[str, Resolution] = {}
        self._writer = writer

    @property
    def persistence(self) -> str:
        return "MSSQL" if self._writer else "MEMORY_ONLY"

    def record(self, d: Discrepancy) -> bool:
        with self._lock:
            if d.discrepancy_id in self._items:
                return False
            new = self._writer.insert(d) if self._writer else True
            self._items[d.discrepancy_id] = d
            return new

    def resolve(
        self,
        discrepancy_id: str,
        *,
        actor: str,
        reason: str,
        evidence_reference: str,
        at: Optional[str] = None,
    ) -> Resolution:
        if not (actor and reason and evidence_reference):
            raise ResolutionRejected(
                "actor, reason and evidenceReference are all required"
            )
        with self._lock:
            if discrepancy_id not in self._items:
                raise KeyError(discrepancy_id)
            if discrepancy_id in self._resolutions:
                raise ResolutionRejected("discrepancy already resolved")
            res = Resolution(
                discrepancy_id,
                actor,
                reason,
                evidence_reference,
                at or datetime.now(timezone.utc).isoformat(),
            )
            if self._writer:
                self._writer.insert_resolution(res)
            self._resolutions[discrepancy_id] = res
            return res

    def list(self, *, status: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._lock:
            rows = []
            for k in sorted(self._items):
                res = self._resolutions.get(k)
                st = "RESOLVED" if res else "OPEN"
                if status and status.upper() != st:
                    continue
                rows.append(
                    dict(
                        self._items[k].as_dict(),
                        status=st,
                        resolution=res.as_dict() if res else None,
                    )
                )
            return rows


INSERT_DISCREPANCY_SQL = (
    "INSERT INTO [ledger].[LedgerDiscrepancies] ([DiscrepancyId],[Kind],[Severity],[Subject],[Source],"
    "[References],[Detail]) VALUES (?,?,?,?,?,?,?)"
)
INSERT_RESOLUTION_SQL = (
    "INSERT INTO [ledger].[LedgerDiscrepancyResolutions] ([DiscrepancyId],[Actor],[Reason],"
    "[EvidenceReference],[ResolvedAt]) VALUES (?,?,?,?,?)"
)


class MssqlDiscrepancyWriter:
    """Append-only writer; duplicate keys (2627/2601) mean idempotent replay."""

    def __init__(self, connect) -> None:
        self._connect = connect
        self._conn = None

    def _execute(self, sql: str, row: Sequence[Any]) -> bool:
        try:
            if self._conn is None:
                self._conn = self._connect()
            self._conn.cursor().execute(sql, list(row))
            return True
        except Exception as exc:
            if "2627" in str(exc) or "2601" in str(exc):
                return False
            self._conn = None
            raise

    def insert(self, d: Discrepancy) -> bool:
        return self._execute(
            INSERT_DISCREPANCY_SQL,
            (
                d.discrepancy_id,
                d.kind.value,
                d.severity.value,
                d.subject,
                d.source,
                json.dumps(list(d.references)),
                d.detail[:2000],
            ),
        )

    def insert_resolution(self, r: Resolution) -> None:
        if not self._execute(
            INSERT_RESOLUTION_SQL,
            (r.discrepancy_id, r.actor, r.reason, r.evidence_reference, r.resolved_at),
        ):
            raise ResolutionRejected("discrepancy already resolved")


def writer_from_env() -> Optional[MssqlDiscrepancyWriter]:
    from .ledger_store_mssql import WRITER_ENV

    dsn = os.environ.get(WRITER_ENV)
    if not dsn:
        return None
    from .mssql_source import _normalize_dsn, pyodbc_connect

    normalized = _normalize_dsn(dsn).replace(";ApplicationIntent=ReadOnly", "")
    return MssqlDiscrepancyWriter(
        lambda: pyodbc_connect(
            normalized, timeout_s=15, normalize=False, autocommit=True
        )
    )


def assess(
    run: Optional[ReconciliationRun] = None,
    decisions: Iterable[Tuple[str, LedgerTruthDecision]] = (),
    subject: str = "",
) -> List[Discrepancy]:
    out: Dict[str, Discrepancy] = {}
    for d in from_reconciliation(run, subject) if run else []:
        out.setdefault(d.discrepancy_id, d)
    for sk, dec in decisions:
        for d in from_decision(dec, sk):
            out.setdefault(d.discrepancy_id, d)
    return [out[k] for k in sorted(out)]
