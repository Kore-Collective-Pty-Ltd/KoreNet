"""Populate the canonical payments store from all available sources (idempotent/dry-run).

Per the data-model decision (2026-07-20): ``public.transactions`` is the canonical
payments store and must be populated from every available source
(``settlement_transactions``, ``ledger_finality.transactions``,
``payments_sa.transactions``). This module builds that backfill.

Safety / doctrine:
- **Dry-run by default.** ``PopulationExecutor.execute`` computes the plan and performs
  NO write unless ``dry_run=False`` is explicitly passed by a caller with write creds.
- **Idempotent under concurrency.** Inserts atomically claim a UETR in the
    ``payment_uetr_registry`` primary key before inserting the canonical row.
- **Parameterised** — no dynamic SQL / injection.
- **No fabrication.** ``status`` is taken from the source (or ``UNKNOWN`` when the source
  has none — never a fabricated live state). Provenance is recorded in ``sync_status`` as
  ``BACKFILL:<source-store>``.
- Reads are READ-ONLY (via the shared :class:`PaymentStoreReader`). This module never
  deletes or mutates existing canonical rows.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from korenet_infrastructure.reconciliation.payments_convergence import (
    CANONICAL_STORE,
    InvalidPaymentAmountError,
    PaymentRecord,
    PaymentStoreReader,
    Store,
    _index,
    validate_money,
)

# Preference order when a missing UETR appears in more than one non-canonical store.
# Settlement is richest for settled payments; finality carries anchored truth; SA last.
SOURCE_PRECEDENCE: tuple[Store, ...] = (Store.SETTLEMENT, Store.FINALITY, Store.SA)


@dataclass(frozen=True)
class CanonicalRow:
    """A row to be inserted into public.transactions (only when uetr is absent)."""

    uetr: str
    status: str
    amount: Decimal | None
    currency: str | None
    payment_id: str | None
    kore_id: str | None
    settlement_reference: str | None
    corridor_code: str | None
    source_store: Store

    @property
    def sync_status(self) -> str:
        return f"BACKFILL:{self.source_store.value}"


def _to_canonical(record: PaymentRecord) -> CanonicalRow:
    try:
        if record.amount is not None:
            if not isinstance(record.amount, Decimal):
                raise ValueError("population requires an exact Decimal amount")
            validate_money(record.amount)
    except ValueError as exc:
        raise InvalidPaymentAmountError(
            uetr=record.uetr,
            store=record.store,
            detail=str(exc),
        ) from exc
    return CanonicalRow(
        uetr=record.uetr,
        status=(record.status or "UNKNOWN"),
        amount=record.amount,
        currency=record.currency,
        payment_id=record.payment_id,
        kore_id=record.kore_id,
        settlement_reference=record.settlement_reference,
        corridor_code=record.corridor_code,
        source_store=record.store,
    )


def build_population_plan(reader: PaymentStoreReader) -> list[CanonicalRow]:
    """READ-ONLY. Compute canonical rows for UETRs present in any source but missing
    from the canonical store. Highest-precedence source wins per UETR."""
    canonical = _index(reader.records(CANONICAL_STORE))
    by_source: dict[Store, dict[str, PaymentRecord]] = {
        s: _index(reader.records(s)) for s in SOURCE_PRECEDENCE
    }

    plan: dict[str, CanonicalRow] = {}
    for store in SOURCE_PRECEDENCE:  # precedence order
        for uetr, rec in by_source[store].items():
            if uetr in canonical or uetr in plan:
                continue  # already canonical, or already claimed by a higher-precedence source
            plan[uetr] = _to_canonical(rec)
    return list(plan.values())


@dataclass
class PopulationResult:
    planned: int = 0
    inserted: int = 0
    dry_run: bool = True
    by_source: dict[str, int] = field(default_factory=dict)


_INSERT_SQL = (
    "WITH claimed AS ("
    "INSERT INTO public.payment_uetr_registry (uetr, claimed_by) "
    "VALUES ($1, 'payments-population') "
    "ON CONFLICT (uetr) DO NOTHING RETURNING uetr"
    ") INSERT INTO public.transactions "
    "(uetr, status, amount, currency, payment_id, kore_id, settlement_reference, "
    "corridor_code, sync_status) "
    "SELECT $1, $2, $3, $4, $5, $6, $7, $8, $9 FROM claimed"
)


class PopulationExecutor:
    """Executes the backfill plan into public.transactions. DRY-RUN by default.

    The caller owns the asyncpg connection and must pass ``dry_run=False`` explicitly
    (with write-capable creds) to actually insert. The registry primary key and atomic
    claim/insert CTE make concurrent executions idempotent per UETR.
    """

    def __init__(self, connection) -> None:  # connection: asyncpg.Connection
        self._conn = connection

    async def execute(
        self, plan: list[CanonicalRow], *, dry_run: bool = True
    ) -> PopulationResult:
        result = PopulationResult(planned=len(plan), dry_run=dry_run)
        for row in plan:
            result.by_source[row.source_store.value] = (
                result.by_source.get(row.source_store.value, 0) + 1
            )
            if row.amount is not None:
                validate_money(row.amount)
        if dry_run:
            return result

        for row in plan:
            status = await self._conn.execute(
                _INSERT_SQL,
                row.uetr,
                row.status,
                row.amount,
                row.currency,
                row.payment_id,
                row.kore_id,
                row.settlement_reference,
                row.corridor_code,
                row.sync_status,
            )
            # asyncpg returns "INSERT 0 1" when claimed or "INSERT 0 0" on conflict.
            if status.endswith(" 1"):
                result.inserted += 1
        return result
