"""Payments source-of-truth convergence + shadow CRM projection (READ-ONLY / SHADOW).

KoreNet payment/settlement state is fragmented across multiple stores (verified
2026-07-20: of 1,184 distinct UETRs only ~12% reconcile across all four populated
transaction tables). This module provides a **read-only** reconciliation/convergence
reporter over those stores and a **dry-run** CRM projection.

Design principles (fail-closed, doctrine-compliant):
- The source stores are read ONLY. This module never writes to any settlement/payment
  store and never moves money.
- The canonical store is ``public.transactions`` + ``transaction_legs`` (the populated,
  operational pair). Other stores are reconciled against it.
- Drift is emitted as structured events routed to ``korenet-settlement-errors`` — logged,
  never silenced.
- The CRM projection is SHADOW/dry-run: it computes the rows that *would* be written to a
  ``crm_payments_shadow`` table but performs no write here. Activation of any real write is
  a separate, gated, reviewed step.
- All monetary values use :class:`decimal.Decimal` (never float); parsing fails closed.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from enum import Enum
from typing import Iterable, Mapping, Protocol, Sequence


class Store(str, Enum):
    """The populated payment/transaction stores reconciled by this module."""

    CORE = "public.transactions"  # canonical
    SETTLEMENT = "public.settlement_transactions"
    FINALITY = "ledger_finality.transactions"
    SA = "payments_sa.transactions"


CANONICAL_STORE = Store.CORE

# Non-canonical stores that must reconcile into the canonical store.
PROJECTED_STORES: tuple[Store, ...] = (Store.SETTLEMENT, Store.FINALITY, Store.SA)

ERROR_TOPIC = "korenet-settlement-errors"
INVALID_AMOUNT_ERROR_CODE = "PAYMENT_AMOUNT_INVALID"

CANONICAL_AMOUNT_PRECISION = 24
CANONICAL_AMOUNT_SCALE = 4


def validate_money(
    value: Decimal,
    *,
    precision: int = CANONICAL_AMOUNT_PRECISION,
    scale: int = CANONICAL_AMOUNT_SCALE,
) -> Decimal:
    """Validate exact Decimal semantics without rounding or normalising."""
    if not value.is_finite():
        raise ValueError(f"non-finite monetary value: {value!r}")
    if "e" in str(value).lower():
        raise ValueError(f"exponent-style monetary value: {value!r}")

    decimal_tuple = value.as_tuple()
    fractional_digits = max(-decimal_tuple.exponent, 0)
    integer_digits = max(value.adjusted() + 1, 0) if value else 0
    if fractional_digits > scale:
        raise ValueError(f"monetary value exceeds scale {scale}: {value!r}")
    if integer_digits > precision - scale:
        raise ValueError(f"monetary value exceeds precision {precision}: {value!r}")
    return value


def parse_money(value: object) -> Decimal:
    """Parse a monetary value to Decimal, failing closed on anything non-exact.

    Never accepts float (IEEE-754) input — that would silently lose precision.
    """
    parsed: Decimal
    if isinstance(value, bool):
        raise ValueError(f"invalid monetary value (no exact representation): {value!r}")
    if isinstance(value, Decimal):
        parsed = value
    elif isinstance(value, int):
        parsed = Decimal(value)
    elif isinstance(value, str) and value.strip():
        if "e" in value.lower():
            raise ValueError(f"exponent-style monetary value: {value!r}")
        try:
            parsed = Decimal(value.strip())
        except (InvalidOperation, ValueError) as exc:  # pragma: no cover - defensive
            raise ValueError(f"non-parseable monetary value: {value!r}") from exc
    else:
        raise ValueError(f"invalid monetary value (no exact representation): {value!r}")
    return validate_money(parsed)


@dataclass(frozen=True)
class PaymentRecord:
    """A single payment as observed in one store, keyed by UETR."""

    uetr: str
    store: Store
    status: str | None = None
    amount: Decimal | None = None
    currency: str | None = None
    payment_id: str | None = None
    kore_id: str | None = None
    settlement_reference: str | None = None
    corridor_code: str | None = None


@dataclass(frozen=True)
class QuarantinedPaymentRecord:
    """A source row rejected before reconciliation or population."""

    store: Store
    uetr: str
    metadata: dict[str, str]

    def to_event(self) -> dict[str, str]:
        return {"topic": ERROR_TOPIC, **self.metadata, "uetr": self.uetr}


def settlement_error_metadata(
    *,
    component: str,
    error_code: str,
    event: str,
    source_store: Store,
    correlation_id: str | None = None,
    causation_id: str | None = None,
) -> dict[str, str]:
    """Build the mandatory settlement-error metadata envelope."""
    correlation_id = correlation_id or str(uuid.uuid4())
    return {
        "correlationId": correlation_id,
        "causationId": causation_id or correlation_id,
        "severity": "HIGH",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "component": component,
        "errorCode": error_code,
        "event": event,
        "sourceStore": source_store.value,
    }


class InvalidPaymentAmountError(ValueError):
    """Fail-closed rejection carrying routable settlement error metadata."""

    def __init__(self, *, uetr: str, store: Store, detail: str) -> None:
        super().__init__(f"{INVALID_AMOUNT_ERROR_CODE}: {detail} for UETR {uetr}")
        self.metadata = settlement_error_metadata(
            component="payments-population",
            error_code=INVALID_AMOUNT_ERROR_CODE,
            event="PAYMENT_POPULATION_ROW_REJECTED",
            source_store=store,
        )


class PaymentStoreReader(Protocol):
    """Read-only source of payment records per store.

    Implementations MUST perform read-only queries only. The asyncpg-backed adapter
    lives in :class:`AsyncpgPaymentStoreReader`; tests use an in-memory fake.
    """

    def records(self, store: Store) -> Sequence[PaymentRecord]: ...


class Publisher(Protocol):
    """Publishes one event to a topic. ``EventBusConnector.publish`` satisfies this."""

    def __call__(self, topic_name: str, payload: dict) -> object: ...


@dataclass
class DriftItem:
    """A single reconciliation discrepancy for a UETR."""

    uetr: str
    kind: str  # MISSING_IN_STORE | ORPHAN_NOT_IN_CANONICAL | AMOUNT_MISMATCH
    detail: str
    severity: str = "HIGH"


@dataclass
class ConvergenceReport:
    distinct_uetrs: int = 0
    per_store_counts: dict[str, int] = field(default_factory=dict)
    reconciled_all: int = 0
    orphaned_single_store: int = 0
    drift: list[DriftItem] = field(default_factory=list)

    @property
    def orphan_rate(self) -> Decimal:
        """Orphans as a fraction of distinct UETRs, quantised to 4dp.

        Reported so it can be trended; an empty estate is 0, not undefined.
        """
        if self.distinct_uetrs <= 0:
            return Decimal("0.0000")
        return (
            Decimal(self.orphaned_single_store) / Decimal(self.distinct_uetrs)
        ).quantize(Decimal("0.0001"))

    def summary_event(self, correlation_id: str | None = None) -> dict:
        """Convergence position for the settlement-errors topic.

        Emitted on every run, including a clean one — silence is indistinguishable
        from the reconciler never having run.
        """
        return {
            "topic": ERROR_TOPIC,
            "severity": "HIGH" if self.drift else "LOW",
            "source": "payments-convergence",
            "correlationId": correlation_id or str(uuid.uuid4()),
            "event": "PAYMENT_STORE_CONVERGENCE",
            "canonicalStore": CANONICAL_STORE.value,
            "distinctUetrs": self.distinct_uetrs,
            "reconciledAll": self.reconciled_all,
            "orphanedSingleStore": self.orphaned_single_store,
            "orphanRate": str(self.orphan_rate),
            "driftCount": len(self.drift),
            "perStoreCounts": dict(self.per_store_counts),
        }

    def to_events(self, correlation_id: str | None = None) -> list[dict]:
        """Render drift as structured events for the settlement-errors topic."""
        cid = correlation_id or str(uuid.uuid4())
        events: list[dict] = []
        for d in self.drift:
            events.append(
                {
                    "topic": ERROR_TOPIC,
                    "severity": d.severity,
                    "source": "payments-convergence",
                    "correlationId": cid,
                    "event": "PAYMENT_STORE_DRIFT",
                    "uetr": d.uetr,
                    "kind": d.kind,
                    "detail": d.detail,
                }
            )
        return events


def _index(records: Iterable[PaymentRecord]) -> dict[str, PaymentRecord]:
    """Index records by UETR (last write wins for dupes within a store)."""
    out: dict[str, PaymentRecord] = {}
    for r in records:
        if r.uetr:
            out[r.uetr] = r
    return out


def reconcile(reader: PaymentStoreReader) -> ConvergenceReport:
    """Reconcile all stores against the canonical store. READ-ONLY."""
    by_store: dict[Store, dict[str, PaymentRecord]] = {
        store: _index(reader.records(store)) for store in Store
    }

    all_uetrs: set[str] = set()
    for idx in by_store.values():
        all_uetrs.update(idx.keys())

    report = ConvergenceReport(
        distinct_uetrs=len(all_uetrs),
        per_store_counts={s.value: len(by_store[s]) for s in Store},
    )

    canonical = by_store[CANONICAL_STORE]

    for uetr in sorted(all_uetrs):
        present = [s for s in Store if uetr in by_store[s]]
        if len(present) == len(Store):
            report.reconciled_all += 1
        if len(present) == 1:
            report.orphaned_single_store += 1

        if uetr not in canonical:
            # Present somewhere but not in the canonical store.
            stores = ", ".join(s.value for s in present)
            report.drift.append(
                DriftItem(
                    uetr=uetr,
                    kind="ORPHAN_NOT_IN_CANONICAL",
                    detail=f"present in [{stores}] but absent from {CANONICAL_STORE.value}",
                )
            )
            continue

        # In canonical: flag stores it is missing from, and amount mismatches.
        canon = canonical[uetr]
        for store in PROJECTED_STORES:
            other = by_store[store].get(uetr)
            if other is None:
                report.drift.append(
                    DriftItem(
                        uetr=uetr,
                        kind="MISSING_IN_STORE",
                        detail=f"in {CANONICAL_STORE.value} but missing from {store.value}",
                        severity="MEDIUM",
                    )
                )
            elif (
                canon.amount is not None
                and other.amount is not None
                and canon.amount != other.amount
            ):
                report.drift.append(
                    DriftItem(
                        uetr=uetr,
                        kind="AMOUNT_MISMATCH",
                        detail=(
                            f"{CANONICAL_STORE.value}={canon.amount} "
                            f"!= {store.value}={other.amount}"
                        ),
                    )
                )

    return report


class DriftPublishError(RuntimeError):
    """Publishing drift failed. Never swallowed — unreported drift is invisible drift."""

    def __init__(self, *, published: int, total: int, cause: BaseException) -> None:
        super().__init__(
            f"published {published} of {total} convergence events before failing: {cause}"
        )
        self.published = published
        self.total = total
        self.cause = cause


def publish_report(
    report: ConvergenceReport,
    publisher: Publisher,
    correlation_id: str | None = None,
) -> list[dict]:
    """Publish the convergence summary and every drift item, returning what was sent.

    ``publisher`` is injected rather than constructed here so this module keeps no
    broker dependency and stays importable offline; production passes
    ``EventBusConnector.publish``.

    The summary is emitted even when there is no drift, because a silent reconciler
    and a clean one are otherwise indistinguishable.
    """
    cid = correlation_id or str(uuid.uuid4())
    events = [report.summary_event(cid), *report.to_events(cid)]

    for sent, event in enumerate(events):
        try:
            publisher(event["topic"], event)
        except Exception as exc:  # noqa: BLE001 - re-raised, never suppressed
            raise DriftPublishError(published=sent, total=len(events), cause=exc) from exc

    return events


@dataclass(frozen=True)
class ShadowCrmRow:
    """A row that WOULD be upserted into crm_payments_shadow (dry-run; not written)."""

    uetr: str
    status: str | None
    amount: Decimal | None
    currency: str | None


def project_crm_shadow(reader: PaymentStoreReader) -> list[ShadowCrmRow]:
    """Compute the SHADOW CRM projection from the canonical store. DRY-RUN — no write.

    One row per canonical UETR. A separate, gated, reviewed component would upsert these
    into ``crm_payments_shadow`` (never live ``crm_payments``) once approved.
    """
    canonical = _index(reader.records(CANONICAL_STORE))
    rows: list[ShadowCrmRow] = []
    for uetr in sorted(canonical):
        r = canonical[uetr]
        rows.append(
            ShadowCrmRow(
                uetr=uetr, status=r.status, amount=r.amount, currency=r.currency
            )
        )
    return rows


# --------------------------------------------------------------------------- #
#  asyncpg-backed reader (READ-ONLY). Optional dependency; guarded import.     #
# --------------------------------------------------------------------------- #

_STORE_QUERIES: Mapping[Store, str] = {
    Store.CORE: (
        "SELECT uetr, status, amount, currency, payment_id, kore_id, "
        "settlement_reference, corridor_code FROM public.transactions "
        "WHERE uetr IS NOT NULL AND uetr <> ''"
    ),
    Store.SETTLEMENT: (
        "SELECT uetr, settlement_status AS status, amount, currency, payment_id, "
        "NULL AS kore_id, settlement_reference, NULL AS corridor_code "
        "FROM public.settlement_transactions WHERE uetr IS NOT NULL AND uetr <> ''"
    ),
    Store.FINALITY: (
        'SELECT "Uetr" AS uetr, NULL AS status, "AmountMinorUnits" AS amount, '
        '"Currency" AS currency, NULL AS payment_id, "KoreId" AS kore_id, '
        'NULL AS settlement_reference, "Corridor" AS corridor_code '
        "FROM ledger_finality.transactions "
        'WHERE "Uetr" IS NOT NULL AND "Uetr" <> \'\''
    ),
    Store.SA: (
        "SELECT uetr, status, amount, currency, NULL AS payment_id, kore_id, "
        "settlement_reference, NULL AS corridor_code "
        "FROM payments_sa.transactions WHERE uetr IS NOT NULL AND uetr <> ''"
    ),
}


class AsyncpgPaymentStoreReader:
    """Read-only reader that materialises records from Postgres via asyncpg.

    Usage (caller owns the connection lifecycle):
        rows = await reader.load()   # runs the four read-only SELECTs
        report = reconcile(reader)
    """

    def __init__(self, connection) -> None:  # connection: asyncpg.Connection
        self._conn = connection
        self._cache: dict[Store, list[PaymentRecord]] = {}
        self._quarantined: list[QuarantinedPaymentRecord] = []

    async def load(
        self,
        *,
        correlation_id: str | None = None,
        causation_id: str | None = None,
    ) -> None:
        correlation_id = correlation_id or str(uuid.uuid4())
        causation_id = causation_id or correlation_id
        self._quarantined = []
        for store, sql in _STORE_QUERIES.items():
            rows = await self._conn.fetch(sql)
            recs: list[PaymentRecord] = []
            for row in rows:
                amount = None
                if row["amount"] is not None:
                    try:
                        amount = parse_money(row["amount"])
                    except ValueError:
                        self._quarantined.append(
                            QuarantinedPaymentRecord(
                                store=store,
                                uetr=str(row["uetr"]),
                                metadata=settlement_error_metadata(
                                    component="payments-convergence",
                                    error_code=INVALID_AMOUNT_ERROR_CODE,
                                    event="PAYMENT_SOURCE_ROW_QUARANTINED",
                                    source_store=store,
                                    correlation_id=correlation_id,
                                    causation_id=causation_id,
                                ),
                            )
                        )
                        continue

                def _s(col):
                    return str(row[col]) if row[col] is not None else None

                recs.append(
                    PaymentRecord(
                        uetr=str(row["uetr"]),
                        store=store,
                        status=_s("status"),
                        amount=amount,
                        currency=_s("currency"),
                        payment_id=_s("payment_id"),
                        kore_id=_s("kore_id"),
                        settlement_reference=_s("settlement_reference"),
                        corridor_code=_s("corridor_code"),
                    )
                )
            self._cache[store] = recs

    def records(self, store: Store) -> Sequence[PaymentRecord]:
        return self._cache.get(store, [])

    @property
    def quarantined(self) -> tuple[QuarantinedPaymentRecord, ...]:
        return tuple(self._quarantined)
