"""Core settlement engine — durable, idempotent, truth-classified.

Remediation of BYPASS-AUDIT H3/L2 and IDEMP-FENCING for this path:

  * **Durability** — ledger commits, settlement outcomes, dedupe records and
    payment-truth facts are persisted under a configurable data directory
    (``KORENET_SETTLEMENT_DATA_DIR`` env or the ``data_dir`` constructor arg,
    default ``<tempdir>/korenet-settlement``) as fsynced JSONL. A restart
    replays commits into the ``LedgerEngine`` so balances and the
    idempotency index survive.

  * **Idempotency** — every instruction is deduped on
    ``(payment_id=correlation_id, instruction_hash)`` via
    ``payment_truth.PaymentDedupe`` backed by ``JsonlDedupeStore``. A repeat
    delivery returns the ORIGINAL recorded outcome; a same-payment_id /
    different-instruction attempt raises ``DedupeConflict`` and fails closed.
    A dedupe hit with no recorded outcome (crash between intent and commit)
    returns ``INDETERMINATE`` — never an automatic resubmit.

  * **Truth classification** — an internal ledger posting is a
    ``DESTINATION_POSTING`` / internal milestone at most. It is NEVER
    reported as beneficiary credit: the emitted status is
    ``POSTED_INTERNAL`` / ``SHADOW_POSTED_INTERNAL`` (never ``SETTLED``),
    the event payload carries ``evidenceClass: destination_posting`` and
    ``truthClass: internal_ledger_posting``, and a ``FactLedger`` fact of
    class ``DESTINATION_POSTING`` is recorded. ``BENEFICIARY_CREDIT`` /
    ``END_TO_END`` remain impossible from this path — they require
    counterparty-authenticated evidence the internal ledger cannot produce.

  * **Fencing** — when the path can run multi-replica, a
    ``fencing.LeaderElector`` lease (file-backed under the data dir by
    default; inject a SQL-backed elector for shared deployments) must be
    held before ANY state mutation. The fencing epoch is stamped into the
    ledger entry metadata and the emitted event. Not-leader => fail closed.

Public signatures used by ``agents/orchestrator.py`` are unchanged:
``SettlementEngine(event_bus, ledger)`` and ``SettlementRequest`` /
``SettlementResult`` keep working; new fields are keyword-only with
safe defaults.
"""

from __future__ import annotations

import os
import threading
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Dict, Mapping, Optional

from core.eventbus.bus import EventBus
from core.ledger.engine import LedgerEngine, LedgerEntry

# services/shared is a namespace package; fall back to sys.path insertion for
# runtimes that vendor core/ without the services tree layout.
try:
    from services.shared import fencing as _fencing
    from services.shared import payment_truth as _truth
except ImportError:  # pragma: no cover - vendored layouts
    import sys

    _shared = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
        "services",
        "shared",
    )
    if os.path.isdir(_shared) and _shared not in sys.path:
        sys.path.insert(0, _shared)
    import fencing as _fencing  # type: ignore[no-redef]
    import payment_truth as _truth  # type: ignore[no-redef]

from core.settlement.store import (  # noqa: E402
    JsonlMap,
    SettlementLog,
    apply_ledger_commit,
    serialise_entry,
    snapshot_ledger_accounts,
    temp_data_dir,
)


# Truthful outcome statuses. The internal ledger posting is an internal
# milestone — DESTINATION_POSTING evidence class at most — and is NEVER
# labelled SETTLED / beneficiary credit.
STATUS_POSTED_INTERNAL = "POSTED_INTERNAL"
STATUS_SHADOW_POSTED_INTERNAL = "SHADOW_POSTED_INTERNAL"
STATUS_INDETERMINATE = "INDETERMINATE"
STATUS_REJECTED = "REJECTED"

EVIDENCE_CLASS_DESTINATION_POSTING = "destination_posting"
TRUTH_CLASS_INTERNAL_LEDGER_POSTING = "internal_ledger_posting"

_LEASE_NAME = "korenet-settlement-engine"
_LEASE_TTL_S = 30.0
_DECISION_RULE_ID = "KORENET.CORE_SETTLEMENT.INTERNAL_POSTING"
_DECISION_RULE_VERSION = "1"


@dataclass
class SettlementRequest:
    correlation_id: str
    runbook_id: str
    source_account: str
    destination_account: str
    amount: Decimal
    reference: str
    shadow_mode: bool = True
    metadata: Optional[Dict[str, str]] = None


@dataclass
class SettlementResult:
    accepted: bool
    status: str
    reference: str
    correlation_id: str
    ledger_entry_id: Optional[str] = None
    reason: Optional[str] = None
    # --- truth/dedupe/fencing fields (defaults keep old callers working) ---
    duplicate: bool = False
    evidence_class: str = EVIDENCE_CLASS_DESTINATION_POSTING
    truth_class: str = TRUTH_CLASS_INTERNAL_LEDGER_POSTING
    fencing_epoch: int = 0


class SettlementEngine:
    """Durable, idempotent, truth-classified settlement posting engine.

    Parameters beyond the original ``(event_bus, ledger)`` are keyword-only
    so existing callers are unaffected:

      * ``data_dir`` — durable state directory (env
        ``KORENET_SETTLEMENT_DATA_DIR`` wins when set; otherwise this arg;
        otherwise ``<tempdir>/korenet-settlement``).
      * ``elector`` — a ``fencing.LeaderElector`` to fence state mutation.
        ``None`` builds a file-backed elector under ``<data_dir>/leases``
        (correct for single-replica and shared-volume deployments; inject a
        ``SqlLeaseStore``-backed elector for cross-replica fencing).
    """

    def __init__(
        self,
        event_bus: EventBus,
        ledger: LedgerEngine,
        *,
        data_dir: Optional[str] = None,
        elector: Optional[Any] = None,
    ) -> None:
        self._event_bus = event_bus
        self._ledger = ledger

        resolved_dir = (
            os.environ.get("KORENET_SETTLEMENT_DATA_DIR")
            or data_dir
            or temp_data_dir()
        )
        self._log = SettlementLog(resolved_dir)
        self._data_dir = self._log.data_dir

        # --- payment-truth primitives, all backed by the durable log -------
        self._dedupe = _truth.PaymentDedupe(
            _truth.JsonlDedupeStore(str(self._data_dir / "dedupe.jsonl"))
        )
        self._facts = _truth.FactLedger(
            event_sink=self._truth_sink("payment_truth.fact")
        )
        self._legs = _truth.AtomicLegLedger(
            store=JsonlMap(self._data_dir / "legs.jsonl"),
            event_sink=self._truth_sink("payment_truth.leg"),
        )
        self._decisions = _truth.OutcomeDecisionLog(
            event_sink=self._truth_sink("payment_truth.decision")
        )

        # --- fencing ---------------------------------------------------------
        if elector is None:
            elector = _fencing.LeaderElector(
                _LEASE_NAME,
                _fencing.FileLeaseStore(str(self._data_dir / "leases")),
                ttl_s=_LEASE_TTL_S,
            )
        self._elector = elector

        # --- replay durable state --------------------------------------------
        self._commits_seen = 0
        self._entry_ids: set = set()
        for entry in self._ledger._entries:  # noqa: SLF001 - pre-existing state
            self._entry_ids.add(entry.entry_id)
        self._replay_commits(self._log.commits)
        self._commits_seen = len(self._log.commits)
        self._replay_fact_records()

        self._lock = threading.Lock()

    # ------------------------------------------------------------------ #
    # Durable-state plumbing                                              #
    # ------------------------------------------------------------------ #
    def _truth_sink(self, prefix: str):
        bus = self._event_bus

        def _sink(subject: str, body: Mapping[str, Any]) -> None:
            try:
                bus.publish(
                    "korenet-ops-events",
                    {
                        "correlationId": str(body.get("payment_id") or body.get("decision_id") or ""),
                        "runbookId": "RB-MASTER-SOVEREIGN-FULL-STACK-V1",
                        "stage": f"{prefix}.{subject.split('.')[-1]}",
                        "status": "RECORDED",
                        "timestampUtc": _utc(),
                        "payload": dict(body),
                    },
                )
            except Exception:
                pass  # observability must never break settlement truth

        return _sink

    def _replay_commits(self, commits) -> None:
        """Apply ledger_commit records not yet reflected in the engine."""
        for commit in commits[self._commits_seen:]:
            try:
                apply_ledger_commit(self._ledger, commit, self._entry_ids)
            except Exception:
                # A corrupt commit must not brick the engine; it also must not
                # be silently re-executed — dedupe/outcome records still gate.
                continue

    def _refresh_commits(self) -> None:
        """Pick up commits appended by this or a peer process, then replay."""
        try:
            self._log.refresh()
        except Exception:
            pass
        self._replay_commits(self._log.commits)
        self._commits_seen = len(self._log.commits)

    def _replay_fact_records(self) -> None:
        """Rebuild FactLedger state from durable fact_record lines."""
        for rec in self._log.fact_records:
            kind = rec.get("kind")
            try:
                if kind == "register_payment":
                    self._facts.register_payment(
                        str(rec.get("payment_id", "")),
                        amount=rec.get("amount"),
                        currency=str(rec.get("currency", "")),
                    )
                elif kind == "fact":
                    self._facts.record_fact(
                        str(rec.get("payment_id", "")),
                        _truth.EvidenceClass(str(rec.get("evidence_class", ""))),
                        evidence_ref=str(rec.get("evidence_ref", "")),
                        source=str(rec.get("source", "")),
                        authenticated=bool(rec.get("authenticated", False)),
                        amount=rec.get("amount"),
                        currency=rec.get("currency"),
                        channel=str(rec.get("channel", "")),
                        instructed_vault_delivery=bool(
                            rec.get("instructed_vault_delivery", False)
                        ),
                    )
            except Exception:
                # Corrupt/duplicate replay lines are skipped — the durable
                # dedupe + outcome records remain the execution gate.
                continue

    # ------------------------------------------------------------------ #
    # Instruction identity                                                 #
    # ------------------------------------------------------------------ #
    @staticmethod
    def _instruction_hash(request: SettlementRequest) -> str:
        instruction: Dict[str, Any] = {
            "runbook_id": request.runbook_id,
            "source_account": request.source_account,
            "destination_account": request.destination_account,
            "amount": str(request.amount),
            "reference": request.reference,
            "shadow_mode": bool(request.shadow_mode),
            "metadata": dict(request.metadata or {}),
        }
        return _truth.instruction_digest(instruction)

    # ------------------------------------------------------------------ #
    # Main entry point (signature unchanged for agents/orchestrator.py)     #
    # ------------------------------------------------------------------ #
    def process(self, request: SettlementRequest) -> SettlementResult:
        try:
            if request.amount <= 0:
                raise ValueError("Settlement amount must be greater than zero")
            if request.source_account == request.destination_account:
                raise ValueError("Source and destination account cannot be the same")
            if not str(request.correlation_id or "").strip():
                raise ValueError("correlation_id is required")

            with self._lock:
                # --- fencing BEFORE any state mutation (multi-replica safe) --
                if not self._elector.acquire_or_renew():
                    raise _fencing.FencingError(
                        f"{_LEASE_NAME}: could not acquire leader lease"
                    )
                fencing_epoch = int(self._elector.require_leader())

                # Fold durable commits (incl. peer appends) before deciding.
                self._refresh_commits()

                instruction_hash = self._instruction_hash(request)
                dedupe = self._dedupe.check(
                    request.correlation_id,
                    instruction_hash,
                    channel="settlement.submit",
                )

                if dedupe.duplicate:
                    return self._duplicate_outcome(
                        request, dedupe.key, fencing_epoch
                    )

                try:
                    return self._execute(request, dedupe.key, fencing_epoch)
                except _DurableCommitError:
                    # Posted to the in-memory ledger but the durable commit
                    # failed — the true state is unknowable after a restart.
                    # Record INDETERMINATE (fail closed, no auto-resubmit) and
                    # surface it as a rejection to the caller.
                    indeterminate = SettlementResult(
                        accepted=False,
                        status=STATUS_INDETERMINATE,
                        reference=request.reference,
                        correlation_id=request.correlation_id,
                        reason=(
                            "settlement posted but durable commit failed — "
                            "outcome indeterminate; manual reconciliation "
                            "required, no auto-resubmit"
                        ),
                        duplicate=False,
                        fencing_epoch=fencing_epoch,
                    )
                    self._safe_record_outcome(dedupe.key, request.correlation_id, indeterminate)
                    raise
                except Exception as exc:
                    # Record the terminal rejection so a retry of the SAME
                    # instruction returns this outcome instead of
                    # re-executing or reporting a misleading INDETERMINATE.
                    rejected = SettlementResult(
                        accepted=False,
                        status=STATUS_REJECTED,
                        reference=request.reference,
                        correlation_id=request.correlation_id,
                        reason=f"settlement rejected: {exc}",
                    )
                    self._safe_record_outcome(dedupe.key, request.correlation_id, rejected)
                    raise
        except Exception as exc:
            self._event_bus.publish_error(
                "settlement",
                correlation_id=request.correlation_id,
                source="core.settlement.engine",
                code="SETTLEMENT_REJECTED",
                message=str(exc),
                context={"reference": request.reference},
                severity="HIGH",
            )
            return SettlementResult(
                accepted=False,
                status=STATUS_REJECTED,
                reference=request.reference,
                correlation_id=request.correlation_id,
                reason=str(exc),
            )

    # ------------------------------------------------------------------ #
    def _safe_record_outcome(
        self, dedupe_key: str, payment_id: str, result: SettlementResult
    ) -> None:
        """Best-effort outcome persistence — must never mask the real error."""
        try:
            self._log.append_outcome(dedupe_key, payment_id, _result_dict(result))
        except Exception:
            pass

    def _duplicate_outcome(
        self, request: SettlementRequest, dedupe_key: str, fencing_epoch: int
    ) -> SettlementResult:
        """A repeat delivery of an already-seen instruction.

        Returns the ORIGINAL recorded outcome — never re-executes. If the
        dedupe record exists but no outcome was ever committed (crash between
        intent and completion), the truthful answer is INDETERMINATE: fail
        closed, no automatic resubmit.
        """
        stored = self._log.outcome_for(dedupe_key)
        if stored is None:
            self._event_bus.publish(
                "korenet-ops-events",
                {
                    "correlationId": request.correlation_id,
                    "runbookId": request.runbook_id,
                    "stage": "settlement.indeterminate",
                    "status": "INDETERMINATE",
                    "timestampUtc": _utc(),
                    "payload": {
                        "reference": request.reference,
                        "reason": (
                            "dedupe record exists but no settlement outcome was "
                            "committed — possible crash mid-flight; manual "
                            "reconciliation required, no auto-resubmit"
                        ),
                        "fencingEpoch": fencing_epoch,
                    },
                },
            )
            return SettlementResult(
                accepted=False,
                status=STATUS_INDETERMINATE,
                reference=request.reference,
                correlation_id=request.correlation_id,
                reason=(
                    "prior attempt recorded but outcome uncommitted — "
                    "indeterminate, fail-closed"
                ),
                duplicate=True,
                fencing_epoch=fencing_epoch,
            )

        result = SettlementResult(**{k: v for k, v in stored.items() if k in _RESULT_FIELDS})
        result.duplicate = True
        result.fencing_epoch = fencing_epoch
        self._event_bus.publish(
            "korenet-ops-events",
            {
                "correlationId": request.correlation_id,
                "runbookId": request.runbook_id,
                "stage": "settlement.dedupe",
                "status": "DUPLICATE_SUPPRESSED",
                "timestampUtc": _utc(),
                "payload": {
                    "reference": request.reference,
                    "originalStatus": result.status,
                    "ledgerEntryId": result.ledger_entry_id,
                    "fencingEpoch": fencing_epoch,
                },
            },
        )
        return result

    # ------------------------------------------------------------------ #
    def _execute(
        self, request: SettlementRequest, dedupe_key: str, fencing_epoch: int
    ) -> SettlementResult:
        """First-seen instruction: precheck, post, record truth, commit."""
        self._event_bus.publish(
            "korenet-ops-events",
            {
                "correlationId": request.correlation_id,
                "runbookId": request.runbook_id,
                "stage": "settlement.precheck",
                "status": "PASSED",
                "timestampUtc": _utc(),
                "payload": {
                    "reference": request.reference,
                    "shadowMode": request.shadow_mode,
                    "fencingEpoch": fencing_epoch,
                },
            },
        )

        metadata = dict(request.metadata or {})
        metadata["fencing_epoch"] = str(fencing_epoch)
        metadata["truth_class"] = TRUTH_CLASS_INTERNAL_LEDGER_POSTING
        metadata["evidence_class"] = EVIDENCE_CLASS_DESTINATION_POSTING

        entry: LedgerEntry = self._ledger.post_double_entry(
            correlation_id=request.correlation_id,
            reference=request.reference,
            debit_account=request.source_account,
            credit_account=request.destination_account,
            amount=request.amount,
            idempotency_key=f"settlement:{request.reference}:{request.correlation_id}",
            metadata=metadata,
        )
        self._entry_ids.add(entry.entry_id)

        # --- payment-truth recording (internal milestone only) -------------
        payment_id = str(request.correlation_id)
        try:
            self._facts.register_payment(
                payment_id, amount=entry.amount, currency=entry.currency
            )
            self._log.append_fact_record(
                {
                    "kind": "register_payment",
                    "payment_id": payment_id,
                    "amount": str(entry.amount),
                    "currency": entry.currency,
                }
            )
            fact = self._facts.record_fact(
                payment_id,
                _truth.EvidenceClass.DESTINATION_POSTING,
                evidence_ref=entry.entry_id,
                source="core.settlement.engine",
                authenticated=False,
                amount=entry.amount,
                currency=entry.currency,
                channel="internal_ledger",
            )
            self._log.append_fact_record(
                {
                    "kind": "fact",
                    "payment_id": payment_id,
                    "evidence_class": fact.evidence_class.value,
                    "evidence_ref": fact.evidence_ref,
                    "source": fact.source,
                    "authenticated": fact.authenticated,
                    "amount": str(fact.amount) if fact.amount is not None else None,
                    "currency": fact.currency,
                    "channel": fact.channel,
                }
            )
            leg = self._legs.open_leg(
                payment_id,
                "internal_ledger_posting",
                details={
                    "entry_id": entry.entry_id,
                    "reference": request.reference,
                    "truth_class": TRUTH_CLASS_INTERNAL_LEDGER_POSTING,
                },
            )
            self._legs.transition(
                leg.leg_id,
                _truth.LegState.SETTLED,
                evidence_ref=entry.entry_id,
                details={"outcome": "internal_posting_recorded"},
            )
            self._decisions.record(
                decision=_truth.DECISION_ACCEPT_FOR_PURPOSE,
                scope=f"core-settlement:{payment_id}",
                rule_id=_DECISION_RULE_ID,
                rule_version=_DECISION_RULE_VERSION,
                decider="core.settlement.engine",
                next_authorised_action="await_counterparty_beneficiary_credit_evidence",
                evidence_ref=entry.entry_id,
            )
        except Exception:
            # Truth recording is best-effort observability around an already
            # posted internal entry; it must not convert a posted internal
            # milestone into a rejection (the outcome is still durable).
            pass

        status = (
            STATUS_SHADOW_POSTED_INTERNAL
            if request.shadow_mode
            else STATUS_POSTED_INTERNAL
        )
        result = SettlementResult(
            accepted=True,
            status=status,
            reference=request.reference,
            correlation_id=request.correlation_id,
            ledger_entry_id=entry.entry_id,
            duplicate=False,
            evidence_class=EVIDENCE_CLASS_DESTINATION_POSTING,
            truth_class=TRUTH_CLASS_INTERNAL_LEDGER_POSTING,
            fencing_epoch=fencing_epoch,
        )

        # --- durable commit: ledger snapshot + outcome, before the event ---
        try:
            self._log.append_ledger_commit(
                dedupe_key,
                accounts=snapshot_ledger_accounts(self._ledger),
                entry=serialise_entry(entry),
                idempotency_key=f"settlement:{request.reference}:{request.correlation_id}",
            )
            self._log.append_outcome(
                dedupe_key, payment_id, _result_dict(result)
            )
        except Exception as exc:
            raise _DurableCommitError(str(exc)) from exc

        self._event_bus.publish(
            "korenet-settlement-events",
            {
                "correlationId": request.correlation_id,
                "runbookId": request.runbook_id,
                "stage": "settlement.post",
                "status": status,
                "timestampUtc": _utc(),
                "payload": {
                    "reference": request.reference,
                    "entryId": entry.entry_id,
                    "amount": str(entry.amount),
                    "currency": entry.currency,
                    "shadowMode": request.shadow_mode,
                    # --- truth fields: internal milestone, never beneficiary --
                    "evidenceClass": EVIDENCE_CLASS_DESTINATION_POSTING,
                    "truthClass": TRUTH_CLASS_INTERNAL_LEDGER_POSTING,
                    "beneficiaryCredit": False,
                    "endToEnd": False,
                    "fencingEpoch": fencing_epoch,
                    "duplicate": False,
                },
            },
        )
        return result


class _DurableCommitError(RuntimeError):
    """Internal: the ledger post succeeded but the durable commit failed."""


_RESULT_FIELDS = {
    "accepted",
    "status",
    "reference",
    "correlation_id",
    "ledger_entry_id",
    "reason",
    "duplicate",
    "evidence_class",
    "truth_class",
    "fencing_epoch",
}


def _result_dict(result: SettlementResult) -> Dict[str, Any]:
    return {k: getattr(result, k) for k in _RESULT_FIELDS}


def _utc() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
