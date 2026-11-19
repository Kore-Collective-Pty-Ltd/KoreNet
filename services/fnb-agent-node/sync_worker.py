"""FNB ledger-sync and reconciliation worker.

Consumes canonicalised bank observations from Azure Service Bus in peek-lock
mode, compares each against the primary KoreNet ledger, records a reconciliation
verdict, and emits the result. It is the terminus of the ingestion pipeline.

WHAT THIS WORKER DOES NOT DO
----------------------------
It does not post to the primary ledger. The FNB node's vault binding grants
READ_LEDGER, READ_BALANCE, RECONCILE and PUBLISH_LEDGER_EVENT — deliberately not
REQUEST_POSTING or REQUEST_SETTLEMENT. A worker that could post autonomously
would mean a bank message is sufficient authority to move KoreNet's book, which
is exactly the property this architecture exists to prevent. Posting stays behind
the gated runbook executor; this worker produces the evidence that a posting
would be based on.

PEEK-LOCK DISCIPLINE
--------------------
Every received message is settled exactly once — complete, abandon, or
dead-letter — within the lock duration. Letting a lock expire silently returns
the message to the queue and counts as suppressed error handling, so the
settlement path has no branch that simply returns.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Mapping, Optional, Tuple

sys.path.insert(0, os.path.dirname(__file__))

import shadow_ledger
import sqlserver
from eventbus import EventPublisher, PublishError

import schemas
from config import BANK_ID, FnbNodeConfig, load_config

SERVICE = os.environ.get("KORENET_SERVICE_NAME", "").strip() or (
    f"{BANK_ID.lower().replace('_', '-')}-ledger-sync-worker"
)
VERSION = "1.0.0"

# Poison-message threshold. After this many delivery attempts the message is
# dead-lettered rather than cycled forever: an event that cannot be processed is
# an operator problem, and hiding it in a redelivery loop delays the diagnosis.
# Must match the subscription's maxDeliveryCount.
MAX_DELIVERY_ATTEMPTS = 5

DEPENDENCY_RETRY_S = 30
READINESS_MAX_AGE_S = 90

# Bounded dependency wait. A worker that cannot reach its dependencies stays
# up and consumes nothing — but only for this long. Past the limit it exits
# non-zero so the kubelet replaces the pod: a process stuck in the dependency
# wait this long is more likely holding stale state (dead connections, expired
# tokens) than waiting on a genuine provisioning gap, and an unready pod is
# never restarted on its own.
DEPENDENCY_WAIT_LIMIT_S = 30 * 60

_LOOKUP_UETR = """SELECT TOP (2) [Id], [Amount], [Currency], [EntryType], CONVERT(nvarchar(40), [CreatedAtUtc], 127),
    [Uetr], [CorrelationId], [ExternalReference], [KoreId], [TargetAccountId], [DestinationVaultId]
    FROM ledger.LedgerEntries WHERE [Uetr] COLLATE Latin1_General_100_BIN2 = ? AND [IsDeleted] = 0"""
_LOOKUP_CORRELATION = """SELECT TOP (2) [Id], [Amount], [Currency], [EntryType], CONVERT(nvarchar(40), [CreatedAtUtc], 127),
    [Uetr], [CorrelationId], [ExternalReference], [KoreId], [TargetAccountId], [DestinationVaultId]
    FROM ledger.LedgerEntries WHERE [CorrelationId] COLLATE Latin1_General_100_BIN2 = ? AND [IsDeleted] = 0"""
_LOOKUP_EXTERNAL = """SELECT TOP (2) [Id], [Amount], [Currency], [EntryType], CONVERT(nvarchar(40), [CreatedAtUtc], 127),
    [Uetr], [CorrelationId], [ExternalReference], [KoreId], [TargetAccountId], [DestinationVaultId]
    FROM ledger.LedgerEntries WHERE [ExternalReference] COLLATE Latin1_General_100_BIN2 = ? AND [IsDeleted] = 0"""


def _readiness_path() -> Path:
    slug = BANK_ID.lower().replace("_", "-")
    return Path(tempfile.gettempdir()) / f"{slug}-ledger-sync-ready.json"


def _set_ready(ready: bool) -> None:
    marker = _readiness_path()
    if not ready:
        marker.unlink(missing_ok=True)
        return
    pending = marker.with_suffix(".pending")
    pending.write_text(
        json.dumps({"ready": True, "updatedAt": time.time()}), encoding="utf-8"
    )
    os.replace(pending, marker)


def is_ready() -> bool:
    try:
        marker = json.loads(_readiness_path().read_text(encoding="utf-8"))
        updated = marker["updatedAt"]
        return (
            marker.get("ready") is True
            and type(updated) in (int, float)
            and 0 <= time.time() - updated < READINESS_MAX_AGE_S
        )
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return False


def _ec(config: FnbNodeConfig, code: str) -> str:
    """Bank-scoped error code — an event must name the bank that raised it."""
    return f"{getattr(config, 'bank_id', None) or BANK_ID}_{code}"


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
            },
            default=str,
        )
        + "\n"
    )
    sys.stdout.flush()


class LedgerReferenceError(RuntimeError):
    """The configured primary-ledger reference is not the canonical relation.

    Separate from a transient outage: redelivery cannot repair configuration, so
    treating it as "the ledger may come back" burns the delivery budget and then
    dead-letters under a reason that sends the operator looking at the database
    instead of at the ConfigMap.
    """


class PrimaryLedgerReader:
    """Read-only lookup of the canonical KoreNet ledger.

    A separate SELECT-only principal is checked before reads. SQL Server's
    ApplicationIntent is routing metadata, not a write-authorization boundary.
    """

    def __init__(self, connection_string: str = "", reference: str = "") -> None:
        self._conn_string = sqlserver.connection_string(
            connection_string, read_only=True
        )
        self._reference = (
            reference
            or os.environ.get(f"{BANK_ID}_LEDGER_REFERENCE", "").strip()
            or os.environ.get("BANK_LEDGER_REFERENCE", "").strip()
            or os.environ.get("FNB_LEDGER_REFERENCE", "").strip()
            or "KoreNetProd:ledger.LedgerEntries"
        )

    def configured(self) -> bool:
        return bool(self._conn_string)

    @property
    def reference(self) -> str:
        return self._reference

    def verify(self) -> Tuple[bool, str]:
        dependency = "ledger.LedgerEntries"
        try:
            self.find({"uetr": "__ledger_readiness_probe__"})
            with self._connect() as conn, conn.cursor() as cur:
                for dependency, statement in (
                    (
                        "fabric.linked_bank_accounts",
                        """SELECT id, kore_id, vault_id,
                        account_number, currency FROM fabric.linked_bank_accounts WHERE 1=0""",
                    ),
                    (
                        "fabric.Vaults",
                        "SELECT [Id], [Currency] FROM fabric.Vaults WHERE 1=0",
                    ),
                    (
                        "railsync.bank_vault_binding",
                        """SELECT vault_id, bank_id, environment,
                        node_id, currency, revoked_at, permissions
                        FROM railsync.bank_vault_binding WHERE 1=0""",
                    ),
                ):
                    cur.execute(statement)
            return True, "canonical ledger and destination bindings readable"
        except Exception as exc:
            return (
                False,
                f"canonical ledger dependency {dependency} unavailable: {type(exc).__name__}",
            )

    def _connect(self):
        return sqlserver.connect(self._conn_string, read_only=True)

    def find(self, canonical: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], int]:
        """Return (primary entry, occurrence count).

        A count above 1 means the primary ledger already holds the same bank
        event more than once — reported as DUPLICATE, never collapsed.
        """
        if not self.configured():
            raise RuntimeError("primary ledger not configured")

        if canonical.get("uetrAsStated") and canonical.get("uetrValid") is False:
            return None, 0

        supplied = [
            (field, column, canonical[field])
            for field, column in (
                ("uetr", "Uetr"),
                ("correlationId", "CorrelationId"),
                ("externalReference", "ExternalReference"),
            )
            if canonical.get(field)
        ]
        if not supplied:
            return None, 0

        if self._reference not in (
            "KoreNetProd:ledger.LedgerEntries",
            "ledger.LedgerEntries",
        ):
            raise LedgerReferenceError(
                "primary ledger reference is not the canonical LedgerEntries relation"
            )

        with (
            self._connect() as conn,
            conn.cursor() as cur,
        ):  # pragma: no cover - live DB
            cur.execute("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
            cur.execute(
                "SELECT DB_NAME(), OBJECT_ID(?, 'U')",
                ("ledger.LedgerEntries",),
            )
            database, relation = cur.fetchone()
            if database != "KoreNetProd" or relation is None:
                raise RuntimeError("canonical ledger database or relation unavailable")
            rows = []
            unresolved_fields = set()
            for matched_by, column, reference in supplied:
                cur.execute(
                    {
                        "Uetr": _LOOKUP_UETR,
                        "CorrelationId": _LOOKUP_CORRELATION,
                        "ExternalReference": _LOOKUP_EXTERNAL,
                    }[column],
                    (reference,),
                )
                rows = cur.fetchall()
                if rows:
                    break
                unresolved_fields.add(matched_by)
            exception = None
            if len(rows) == 1:
                selected = rows[0]
                identifier_positions = {
                    "uetr": 5,
                    "correlationId": 6,
                    "externalReference": 7,
                }
                for field, other_column, value in supplied:
                    if field == matched_by:
                        continue
                    if (
                        field in unresolved_fields
                        and not selected[identifier_positions[field]]
                    ):
                        continue
                    cur.execute(
                        {
                            "Uetr": "SELECT TOP (2) [Id] FROM ledger.LedgerEntries WHERE [Uetr] COLLATE Latin1_General_100_BIN2 = ? AND [IsDeleted] = 0",
                            "CorrelationId": "SELECT TOP (2) [Id] FROM ledger.LedgerEntries WHERE [CorrelationId] COLLATE Latin1_General_100_BIN2 = ? AND [IsDeleted] = 0",
                            "ExternalReference": "SELECT TOP (2) [Id] FROM ledger.LedgerEntries WHERE [ExternalReference] COLLATE Latin1_General_100_BIN2 = ? AND [IsDeleted] = 0",
                        }[other_column],
                        (value,),
                    )
                    candidates = cur.fetchall()
                    if len(candidates) != 1 or candidates[0][0] != selected[0]:
                        exception = {"reason": "IDENTIFIER_CONFLICT", "fields": [field]}
                        break
                if exception is None:
                    exception = self._destination_exception(cur, canonical, selected)

        if not rows:
            return None, 0

        (
            entry_id,
            amount,
            currency,
            direction,
            created_at,
            uetr,
            transaction_correlation,
            external_reference,
            kore_id,
            target_account_id,
            destination_vault_id,
        ) = rows[0]
        entry = {
            "entryId": str(entry_id),
            "amount": str(sqlserver.exact_amount(amount)),
            "currency": currency,
            "direction": direction,
            "eventTimestamp": (
                shadow_ledger.normalise_timestamp(created_at).isoformat()
                if created_at is not None
                else None
            ),
            "uetr": uetr,
            "correlationId": transaction_correlation,
            "externalReference": external_reference,
            "koreId": kore_id,
            "targetAccountId": target_account_id,
            "destinationVaultId": destination_vault_id,
            "matchedBy": matched_by,
        }
        conflicts = [
            field
            for field, _, value in supplied
            if entry.get(field) != value
            and not (field in unresolved_fields and not entry.get(field))
        ]
        if conflicts:
            entry["reconciliationException"] = {
                "reason": "IDENTIFIER_CONFLICT",
                "fields": conflicts,
            }
        elif exception:
            entry["reconciliationException"] = exception
        return (
            entry,
            len(rows),
        )

    @staticmethod
    def _destination_exception(cur, canonical, entry):
        _, _, currency, entry_type, _, _, _, _, kore_id, account_id, vault_id = entry
        if canonical.get("direction") != "CREDIT" or entry_type != "CREDIT":
            return {"reason": "INBOUND_CREDIT_REQUIRED"}
        if not all(
            (
                kore_id,
                account_id,
                vault_id,
                canonical.get("accountId"),
                canonical.get("bankId"),
                canonical.get("environment"),
                canonical.get("destinationNodeId"),
            )
        ):
            return {"reason": "DESTINATION_UNRESOLVED"}
        cur.execute(
            """SELECT TOP (2) linked.id
                    FROM fabric.linked_bank_accounts linked
                    JOIN fabric.Vaults vault ON vault.[Id] = linked.vault_id
               JOIN railsync.bank_vault_binding binding
                 ON binding.vault_id = linked.vault_id
                             WHERE linked.kore_id COLLATE Latin1_General_100_BIN2 = ? AND linked.vault_id = ?
                                                                 AND linked.id = ?
                                 AND linked.account_number COLLATE Latin1_General_100_BIN2 = ? AND linked.currency = ?
                                 AND vault.[Currency] = linked.currency
                                 AND binding.bank_id COLLATE Latin1_General_100_BIN2 = ? AND binding.environment COLLATE Latin1_General_100_BIN2 = ?
                                 AND binding.node_id COLLATE Latin1_General_100_BIN2 = ? AND binding.currency = linked.currency
                 AND binding.revoked_at IS NULL
                                 AND ISJSON(binding.permissions) = 1
                                 AND EXISTS (SELECT 1 FROM OPENJSON(binding.permissions)
                                                         WHERE [type]=1 AND [value] COLLATE Latin1_General_100_BIN2 = 'RECONCILE')""",
            (
                kore_id,
                vault_id,
                account_id,
                canonical["accountId"],
                currency,
                canonical["bankId"],
                canonical["environment"],
                canonical["destinationNodeId"],
            ),
        )
        if len(cur.fetchall()) != 1:
            return {"reason": "DESTINATION_UNRESOLVED_OR_AMBIGUOUS"}
        return None


class SequenceTracker:
    def __init__(self, resolver: Optional[Any] = None) -> None:
        self._highest: Dict[str, int] = {}
        self._resolver = resolver

    def highest(self, stream_id: str) -> Optional[int]:
        if stream_id not in self._highest and self._resolver is not None:
            recorded = self._resolver(stream_id)
            if recorded is not None:
                self._highest[stream_id] = recorded
        return self._highest.get(stream_id)

    def inspect(self, event: Mapping[str, Any]) -> Dict[str, Any]:
        stream_id = event.get("streamId")
        sequence = event.get("sequenceNumber")
        if sequence is None or not stream_id:
            return {"verdict": "unsequenced"}
        seen = self.highest(stream_id)
        if seen is None:
            return {"verdict": "ok", "expected": sequence, "received": sequence}
        expected = seen + 1
        if sequence == expected:
            return {"verdict": "ok", "expected": expected, "received": sequence}
        if sequence <= seen:
            return {"verdict": "replay", "expected": expected, "received": sequence}
        return {
            "verdict": "gap",
            "expected": expected,
            "received": sequence,
            "missing": list(range(expected, sequence)),
        }

    def record(self, event: Mapping[str, Any]) -> None:
        stream_id = event.get("streamId")
        sequence = event.get("sequenceNumber")
        if sequence is None or not stream_id:
            return
        if sequence > self._highest.get(stream_id, 0):
            self._highest[stream_id] = sequence


def shadow_ledger_watermark(store: Any) -> Any:
    def resolve(stream_id: str) -> Optional[int]:
        return store.highest_sequence(stream_id)

    return resolve


class LedgerSyncWorker:
    def __init__(
        self,
        config: FnbNodeConfig,
        *,
        publisher: EventPublisher,
        store: shadow_ledger.LedgerStore,
        primary: PrimaryLedgerReader,
        sequences: Optional[SequenceTracker] = None,
    ) -> None:
        self._config = config
        self._publisher = publisher
        self._store = store
        self._primary = primary
        self._sequences = sequences or SequenceTracker()

    # ------------------------------------------------------------- processing
    def process(
        self, event: Dict[str, Any], *, delivery_count: int = 1
    ) -> Dict[str, Any]:
        """Reconcile one canonicalised observation.

        Returns a settlement instruction: {"action": complete|abandon|deadletter}.
        Raises nothing — an unhandled exception here would leave the lock to
        expire, which is the silent-failure mode this design forbids.
        """
        correlation_id = event.get("correlationId") or str(uuid.uuid4())

        try:
            schemas.verify_event(event)
        except schemas.SchemaViolation as exc:
            # Malformed or tampered. Redelivery cannot fix it.
            self._publisher.publish_error(
                correlation_id=correlation_id,
                error_code=_ec(self._config, "SYNC_SCHEMA_VIOLATION"),
                message=str(exc),
                category="settlement",
                severity="HIGH",
                context={"eventId": event.get("eventId")},
            )
            return {
                "action": "deadletter",
                "reason": "schema-violation",
                "detail": str(exc),
            }

        if event["eventType"] != schemas.LEDGER_TRANSACTION_CANONICALIZED:
            return {"action": "complete", "reason": "not-a-sync-event"}

        if event.get("bankId") != self._config.bank_id:
            return {"action": "complete", "reason": "different-bank"}

        payload = event["payload"]
        shadow_id = payload.get("shadowId")
        idempotency_key = payload.get("idempotencyKey")
        canonical = dict(payload.get("canonical") or {})

        if not shadow_id or not idempotency_key or not canonical:
            return {
                "action": "deadletter",
                "reason": "incomplete-payload",
                "detail": "shadowId, idempotencyKey and canonical are all required",
            }

        if (
            event.get("environment") != self._config.environment
            or canonical.get("environment") != self._config.environment
            or canonical.get("bankId") != self._config.bank_id
        ):
            self._publisher.publish_error(
                correlation_id=correlation_id,
                error_code="BANK_EVENT_SCOPE_MISMATCH",
                message="bank observation does not match the configured bank and environment",
                category="settlement",
                severity="HIGH",
                context={"eventId": event.get("eventId"), "shadowId": shadow_id},
            )
            return {"action": "deadletter", "reason": "bank-event-scope-mismatch"}

        sequence = self._sequences.inspect(event)
        if sequence["verdict"] == "gap":
            self._publisher.publish_error(
                correlation_id=correlation_id,
                error_code=_ec(self._config, "SYNC_SEQUENCE_GAP"),
                message=(
                    f"stream {event['streamId']} expected sequence "
                    f"{sequence['expected']}, received {sequence['received']}"
                ),
                category="settlement",
                severity="HIGH",
                context={
                    "shadowId": shadow_id,
                    "streamId": event["streamId"],
                    "expected": sequence["expected"],
                    "received": sequence["received"],
                    "missing": sequence["missing"],
                },
            )
            return {
                "action": "abandon",
                "reason": "sequence-gap",
                "detail": f"expected {sequence['expected']}, received {sequence['received']}",
            }
        if sequence["verdict"] == "replay":
            return {"action": "complete", "reason": "sequence-replay"}

        if delivery_count > MAX_DELIVERY_ATTEMPTS:
            self._publisher.publish_error(
                correlation_id=correlation_id,
                error_code=_ec(self._config, "SYNC_POISON_MESSAGE"),
                message=f"message exceeded {MAX_DELIVERY_ATTEMPTS} delivery attempts",
                category="settlement",
                severity="HIGH",
                context={"shadowId": shadow_id},
            )
            self._record_failure(
                shadow_id,
                idempotency_key,
                delivery_count,
                correlation_id,
                "POISON_MESSAGE",
                "exceeded maximum delivery attempts",
            )
            return {"action": "deadletter", "reason": "poison-message"}

        try:
            canonical["eventTimestamp"] = shadow_ledger.normalise_timestamp(
                canonical.get("eventTimestamp")
            )
        except shadow_ledger.CanonicalisationError as exc:
            return {
                "action": "deadletter",
                "reason": "bad-timestamp",
                "detail": str(exc),
            }

        try:
            primary_entry, occurrences = self._primary.find(canonical)
        except LedgerReferenceError as exc:
            _log(
                correlation_id,
                "HIGH",
                "primary ledger reference misconfigured",
                error=str(exc),
            )
            self._publisher.publish_error(
                correlation_id=correlation_id,
                error_code=_ec(self._config, "SYNC_LEDGER_REFERENCE_INVALID"),
                message=f"{type(exc).__name__}: {exc}",
                category="settlement",
                severity="HIGH",
                context={
                    "shadowId": shadow_id,
                    "configuredReference": self._primary.reference,
                },
            )
            self._record_failure(
                shadow_id,
                idempotency_key,
                delivery_count,
                correlation_id,
                "LEDGER_REFERENCE_INVALID",
                str(exc),
            )
            return {"action": "deadletter", "reason": "ledger-reference-misconfigured"}
        except Exception as exc:  # noqa: BLE001
            # Transient: the ledger may come back. Abandon so it is redelivered
            # rather than dead-lettered on an infrastructure blip.
            _log(correlation_id, "HIGH", "primary ledger lookup failed", error=str(exc))
            self._publisher.publish_error(
                correlation_id=correlation_id,
                error_code=_ec(self._config, "SYNC_LEDGER_UNAVAILABLE"),
                message=f"{type(exc).__name__}: {exc}",
                category="settlement",
                severity="HIGH",
                context={"shadowId": shadow_id},
            )
            self._record_failure(
                shadow_id,
                idempotency_key,
                delivery_count,
                correlation_id,
                "LEDGER_UNAVAILABLE",
                str(exc),
            )
            return {"action": "abandon", "reason": "ledger-unavailable"}

        verdict, difference = shadow_ledger.reconcile(
            canonical, primary_entry, duplicates=occurrences
        )

        try:
            self._store.record_reconciliation(
                shadow_id=shadow_id,
                bank_id=self._config.bank_id,
                environment=self._config.environment,
                verdict=verdict,
                source_side={
                    k: v for k, v in canonical.items() if k != "eventTimestamp"
                }
                | {"eventTimestamp": canonical["eventTimestamp"].isoformat()},
                primary_side=primary_entry,
                difference=difference or None,
                correlation_id=correlation_id,
            )
        except Exception as exc:  # noqa: BLE001
            _log(
                correlation_id,
                "HIGH",
                "reconciliation verdict not persisted",
                error=str(exc),
            )
            return {"action": "abandon", "reason": "verdict-not-persisted"}

        # MATCHED means the bank's statement and our book agree. It does NOT mean
        # a posting occurred — no posting is performed by this worker.
        if verdict != "MATCHED":
            self._store.record_sync_attempt(
                shadow_id=shadow_id,
                idempotency_key=idempotency_key,
                bank_id=self._config.bank_id,
                attempt=delivery_count,
                outcome="REJECTED",
                correlation_id=correlation_id,
                primary_ledger_ref=(primary_entry or {}).get("entryId"),
                failure_code=verdict,
                failure_detail=json.dumps(difference, default=str),
                causation_id=event.get("eventId"),
            )

        self._emit_verdict(event, verdict, difference, correlation_id, shadow_id)
        self._sequences.record(event)
        _log(
            correlation_id,
            "INFO",
            "reconciliation recorded",
            shadowId=shadow_id,
            verdict=verdict,
        )
        return {"action": "complete", "reason": "reconciled", "verdict": verdict}

    # --------------------------------------------------------------- emission
    def _emit_verdict(
        self,
        event: Dict[str, Any],
        verdict: str,
        difference: Dict[str, Any],
        correlation_id: str,
        shadow_id: str,
    ) -> None:
        event_type = (
            schemas.LEDGER_TRANSACTION_RECONCILED
            if verdict == "MATCHED"
            else schemas.LEDGER_RECONCILIATION_MISMATCH
        )
        try:
            self._publisher.publish(
                schemas.build_event(
                    event_type=event_type,
                    producer=SERVICE,
                    environment=self._config.environment,
                    bank_id=self._config.bank_id,
                    node_id=self._config.agent_node_id,
                    correlation_id=correlation_id,
                    causation_id=event.get("eventId"),
                    payload={
                        "shadowId": shadow_id,
                        "verdict": verdict,
                        "difference": difference or {},
                        "posted": False,
                        "note": "reconciliation evidence only; no primary ledger "
                        "posting was performed and no funds moved",
                    },
                )
            )
        except (PublishError, schemas.SchemaViolation) as exc:
            # The verdict is already durable in the database, so this is a
            # notification failure, not a data-loss event.
            _log(
                correlation_id, "MEDIUM", "verdict event not published", error=str(exc)
            )

    def _record_failure(
        self,
        shadow_id: str,
        idempotency_key: str,
        attempt: int,
        correlation_id: str,
        code: str,
        detail: str,
    ) -> None:
        try:
            self._store.record_sync_attempt(
                shadow_id=shadow_id,
                idempotency_key=idempotency_key,
                bank_id=self._config.bank_id,
                attempt=attempt,
                outcome=(
                    "DEAD_LETTERED"
                    if code in ("POISON_MESSAGE", "LEDGER_REFERENCE_INVALID")
                    else "RETRYABLE_FAILURE"
                ),
                correlation_id=correlation_id,
                failure_code=code,
                failure_detail=detail,
            )
        except Exception as exc:  # noqa: BLE001
            _log(correlation_id, "MEDIUM", "sync failure not persisted", error=str(exc))


def _dependency_wait_exceeded(started: float) -> bool:
    return time.monotonic() - started > DEPENDENCY_WAIT_LIMIT_S


def _abandon_for_restart(config, publisher, startup: str, gaps: list) -> int:
    """Emit the terminal dependency-gap signal, then exit non-zero.

    An unready pod is never restarted by Kubernetes, so waiting forever on a
    dependency the process may never recover from leaves the worker dead in
    the water. Exiting lets the kubelet replace it; the replacement re-runs
    the same gate and either consumes or waits again.
    """
    _log(
        startup,
        "CRITICAL",
        "worker exiting: dependencies unmet beyond wait limit",
        unmetRequirements=gaps,
    )
    publisher.publish_error(
        correlation_id=startup,
        error_code=_ec(config, "SYNC_DEPENDENCY_WAIT_EXCEEDED"),
        message="ledger-sync worker exceeded dependency wait limit; exiting for pod restart",
        category="settlement",
        severity="HIGH",
        context={"unmetRequirements": gaps},
    )
    return 1


# ---------------------------------------------------------------------------
# Service Bus receive loop
# ---------------------------------------------------------------------------
def _dependency_gaps(
    publisher: EventPublisher,
    store: shadow_ledger.LedgerStore,
    primary: PrimaryLedgerReader,
) -> list:
    """Gaps that prevent consumption.

    Service Bus is checked by actually establishing the link, not by reading
    config. ``enabled()`` is true as soon as a namespace is set and the SDK is
    importable — which is exactly the state that passed this gate and then
    crash-looped on a failed Entra token exchange. A gate that admits a
    dependency it cannot reach is not a gate.
    """
    gaps = []
    if not publisher.enabled():
        gaps.append("Service Bus not configured (SERVICE_BUS_NAMESPACE_FQDN)")
    else:
        reachable, detail = publisher.verify()
        if not reachable:
            gaps.append(f"Service Bus unreachable: {detail.splitlines()[0][:160]}")
    if not store.configured():
        gaps.append(
            "shadow ledger datastore unavailable (KORENET_SQL_CONNECTION_STRING)"
        )
    if not primary.configured():
        gaps.append(
            "primary ledger datastore unavailable (KORENET_SQL_READ_CONNECTION_STRING)"
        )
    else:
        reachable, detail = primary.verify()
        if not reachable:
            gaps.append(detail)
    return gaps


def run(config: Optional[FnbNodeConfig] = None) -> int:  # pragma: no cover - live Azure
    _set_ready(False)
    config = config or load_config()
    publisher = EventPublisher(config.service_bus_namespace, source=SERVICE)
    store = shadow_ledger.LedgerStore()
    primary = PrimaryLedgerReader()
    worker = LedgerSyncWorker(
        config,
        publisher=publisher,
        store=store,
        primary=primary,
        sequences=SequenceTracker(resolver=shadow_ledger_watermark(store)),
    )

    startup = str(uuid.uuid4())

    # Wait for dependencies rather than exiting immediately. A crash-looping
    # pod makes "the datastore has not been provisioned yet" look identical to
    # "the worker is broken", and CrashLoopBackOff hides the log line that says
    # which. The worker stays up, consumes nothing, and states the gap on every
    # cycle — but the wait is bounded (DEPENDENCY_WAIT_LIMIT_S) so a wedged
    # process is eventually replaced by a fresh pod.
    announced = False
    wait_started = time.monotonic()
    while True:
        gaps = _dependency_gaps(publisher, store, primary)
        if not gaps:
            break
        if _dependency_wait_exceeded(wait_started):
            return _abandon_for_restart(config, publisher, startup, gaps)
        if not announced:
            _log(
                startup,
                "CRITICAL",
                "worker idle: dependencies not provisioned; consuming nothing",
                unmetRequirements=gaps,
            )
            publisher.publish_error(
                correlation_id=startup,
                error_code=_ec(config, "SYNC_WORKER_IDLE"),
                message="ledger-sync worker cannot consume; dependencies unprovisioned",
                category="settlement",
                severity="HIGH",
                context={"unmetRequirements": gaps},
            )
            announced = True
        time.sleep(DEPENDENCY_RETRY_S)

    topic = schemas.TOPIC_LEDGER
    subscription = config.service_bus_subscription
    _log(startup, "INFO", "worker starting", topic=topic, subscription=subscription)

    # A dropped connection returns to the dependency wait rather than exiting
    # immediately. Exiting would CrashLoopBackOff, which hides the reason behind
    # a restart count and makes a transient broker outage look like a broken
    # worker. The wait is still bounded — a dependency outage that outlasts
    # DEPENDENCY_WAIT_LIMIT_S exits so the pod is replaced.
    while True:
        try:
            _consume(config, worker, topic, subscription)
        except Exception as exc:  # noqa: BLE001
            _set_ready(False)
            _log(
                startup,
                "HIGH",
                "receive loop failed; returning to dependency wait",
                error=f"{type(exc).__name__}: {exc}",
            )
            publisher.publish_error(
                correlation_id=startup,
                error_code=_ec(config, "SYNC_RECEIVE_LOOP_FAILED"),
                message=f"{type(exc).__name__}: {exc}",
                category="settlement",
                severity="HIGH",
            )
            time.sleep(DEPENDENCY_RETRY_S)
            wait_started = time.monotonic()
            gaps = _dependency_gaps(publisher, store, primary)
            while gaps:
                if _dependency_wait_exceeded(wait_started):
                    return _abandon_for_restart(config, publisher, startup, gaps)
                time.sleep(DEPENDENCY_RETRY_S)
                gaps = _dependency_gaps(publisher, store, primary)


def _consume(  # pragma: no cover - live Azure
    config: FnbNodeConfig,
    worker: "LedgerSyncWorker",
    topic: str,
    subscription: str,
) -> None:
    from azure.identity import DefaultAzureCredential
    from azure.servicebus import ServiceBusClient

    client = ServiceBusClient(config.service_bus_namespace, DefaultAzureCredential())
    with client:
        receiver = client.get_subscription_receiver(
            topic_name=topic, subscription_name=subscription, max_wait_time=30
        )
        with receiver:
            while True:
                messages = receiver.receive_messages(
                    max_message_count=10, max_wait_time=30
                )
                _set_ready(True)
                if not messages:
                    time.sleep(1)
                    continue
                for message in messages:
                    correlation_id = message.correlation_id or str(uuid.uuid4())
                    try:
                        event = json.loads(str(message))
                    except (TypeError, ValueError) as exc:
                        receiver.dead_letter_message(
                            message, reason="malformed-json", error_description=str(exc)
                        )
                        continue

                    result = worker.process(
                        event, delivery_count=message.delivery_count or 1
                    )
                    action = result["action"]
                    # Exactly one settlement per message. No fall-through.
                    if action == "complete":
                        receiver.complete_message(message)
                    elif action == "abandon":
                        receiver.abandon_message(message)
                    else:
                        receiver.dead_letter_message(
                            message,
                            reason=result.get("reason", "unprocessable"),
                            error_description=result.get("detail", "")[:4096],
                        )
                    _log(
                        correlation_id,
                        "INFO",
                        "message settled",
                        action=action,
                        reason=result.get("reason"),
                    )
                    if result.get("reason") in (
                        "ledger-unavailable",
                        "verdict-not-persisted",
                    ):
                        _set_ready(False)
                        raise RuntimeError(
                            "ledger dependency failed during consumption"
                        )


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(
        (0 if is_ready() else 1) if sys.argv[1:] == ["--check-ready"] else run()
    )
