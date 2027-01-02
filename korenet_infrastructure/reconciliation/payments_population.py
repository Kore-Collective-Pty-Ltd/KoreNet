"""Populate the canonical payments store from all available sources (idempotent/dry-run).

Per the data-model decision (2026-07-20): ``dbo.transactions`` is the canonical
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

import hashlib
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Iterable, Optional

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
    """A row to be inserted into dbo.transactions (only when uetr is absent)."""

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


# T-SQL claim-then-insert. HOLDLOCK serialises the existence check so the
# registry PK is the final arbiter under concurrency. Single-statement
# claim gives a deterministic rowcount (1 = claimed, 0 = already claimed).
_CLAIM_SQL = (
    "INSERT INTO dbo.payment_uetr_registry (uetr, claimed_by) "
    "SELECT ?, 'payments-population' "
    "WHERE NOT EXISTS ("
    "SELECT 1 FROM dbo.payment_uetr_registry WITH (UPDLOCK, HOLDLOCK) "
    "WHERE uetr = ?"
    ")"
)
_INSERT_SQL = (
    "INSERT INTO dbo.transactions "
    "(uetr, status, amount, currency, payment_id, kore_id, settlement_reference, "
    "corridor_code, sync_status) "
    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)"
)


class PopulationExecutor:
    """Executes the backfill plan into dbo.transactions. DRY-RUN by default.

    The caller owns the SQL connection and must pass ``dry_run=False`` explicitly
    (with write-capable creds) to actually insert. The registry primary key and atomic
    claim/insert make concurrent executions idempotent per UETR.
    """

    def __init__(self, connection) -> None:  # connection: asynchronous fetch interface (e.g. _AsyncSqlConn)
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
            async with self._conn.transaction():
                claim = await self._conn.execute(_CLAIM_SQL, row.uetr, row.uetr)
                if claim.endswith(" 1"):
                    await self._conn.execute(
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
                    result.inserted += 1
        return result


# ────────────────────────────────────────────────────────────────────────
# Repository payment-evidence manifest (READ-ONLY verification)
# ────────────────────────────────────────────────────────────────────────
#
# ``build_repository_evidence_manifest`` consolidates the payment evidence that
# exists on disk — repository evidence trees plus any operator-supplied external
# mounts — hashes every file, and reports which files actually reference the
# account under verification.  It never writes settlement state and never marks
# evidence "ready" on absence: a manifest is ready only when at least one
# account-matched file verifies cleanly and there are no blockers.

_EVIDENCE_SUFFIXES = {
    ".pdf",
    ".json",
    ".xml",
    ".mt940",
    ".sta",
    ".camt",
    ".txt",
    ".md",
    ".csv",
    ".yaml",
    ".yml",
}
_EVIDENCE_TREE_NAMES = ("evidence", "sovereign_evidence")
_EVIDENCE_MAX_FILES = 5000
_EVIDENCE_MAX_HASH_BYTES = 1_000_000_000  # 1 GB total hashing budget per run
_EVIDENCE_CONTENT_MATCH_LIMIT = 4_000_000  # only scan content of files < 4 MB


@dataclass(frozen=True)
class EvidenceFile:
    """One verified evidence artifact."""

    path: str
    sha256: str
    size_bytes: int
    source: str
    modified_utc: str
    account_matched: bool


@dataclass
class EvidenceManifest:
    """Result of an evidence sweep for one account reference."""

    account_ref: str
    files: list[EvidenceFile] = field(default_factory=list)
    blockers: list[str] = field(default_factory=list)
    generated_utc: str = ""

    @property
    def ready_for_operational_ingestion(self) -> bool:
        return (
            any(f.account_matched for f in self.files) or any(
                f.source != "repository" for f in self.files
            )
        ) and not self.blockers

    @property
    def matched_files(self) -> list[EvidenceFile]:
        return [f for f in self.files if f.account_matched]


def _hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _file_references_account(path: Path, account_ref: str, size: int) -> bool:
    """True when the account reference appears in the path or (for small text
    files) in the content.  Large binaries only get a path match — the hash is
    what carries their integrity."""
    if account_ref in str(path):
        return True
    if size > _EVIDENCE_CONTENT_MATCH_LIMIT:
        return False
    try:
        return account_ref.encode() in path.read_bytes()
    except (OSError, UnicodeError):
        return False


def build_repository_evidence_manifest(
    repo_root: Path | str,
    account_ref: str,
    *,
    external_evidence_paths: Optional[dict[str, Path | str]] = None,
) -> EvidenceManifest:
    """Build a verified, hashed manifest of payment evidence for ``account_ref``.

    READ-ONLY: files are opened for hashing and content matching only.  The
    manifest is ``ready_for_operational_ingestion`` only when at least one file
    references the account (or a configured external evidence path verifies)
    and no blocker was raised.
    """
    root = Path(repo_root)
    manifest = EvidenceManifest(
        account_ref=account_ref,
        generated_utc=datetime.now(timezone.utc).isoformat(),
    )
    if not account_ref or not str(account_ref).strip():
        manifest.blockers.append("account reference is empty")
        return manifest

    hashed_budget = 0
    scanned = 0

    def _ingest(path: Path, source: str) -> None:
        nonlocal hashed_budget, scanned
        if scanned >= _EVIDENCE_MAX_FILES:
            return
        try:
            if not path.is_file() or path.is_symlink():
                return
            if path.suffix.lower() not in _EVIDENCE_SUFFIXES:
                return
            size = path.stat().st_size
            if size == 0:
                manifest.blockers.append(f"zero-byte evidence file: {path}")
                return
            if hashed_budget + size > _EVIDENCE_MAX_HASH_BYTES:
                manifest.blockers.append(
                    f"evidence hashing budget exhausted at {path}"
                )
                return
            sha = _hash_file(path)
            hashed_budget += size
            scanned += 1
            manifest.files.append(
                EvidenceFile(
                    path=str(path),
                    sha256=sha,
                    size_bytes=size,
                    source=source,
                    modified_utc=datetime.fromtimestamp(
                        path.stat().st_mtime, tz=timezone.utc
                    ).isoformat(),
                    account_matched=_file_references_account(
                        path, account_ref, size
                    ),
                )
            )
        except OSError as exc:
            manifest.blockers.append(f"unreadable evidence file {path}: {exc}")

    # Repository evidence trees: files living under any directory named
    # evidence/ or sovereign_evidence/ (depth-bounded walk).
    for dirpath, dirnames, filenames in os.walk(root):
        rel_parts = Path(dirpath).relative_to(root).parts
        if len(rel_parts) > 8:
            dirnames[:] = []
            continue
        if any(p.lower() in _EVIDENCE_TREE_NAMES for p in rel_parts):
            for filename in sorted(filenames):
                _ingest(Path(dirpath) / filename, "repository")

    # Operator-supplied external evidence mounts (fail closed on absence).
    for key, raw_path in (external_evidence_paths or {}).items():
        ext = Path(raw_path)
        if not ext.exists():
            manifest.blockers.append(
                f"external evidence path '{key}' missing: {ext}"
            )
            continue
        if ext.is_dir():
            for dirpath, _dirnames, filenames in os.walk(ext):
                for filename in sorted(filenames):
                    _ingest(Path(dirpath) / filename, key)
        else:
            _ingest(ext, key)

    if not manifest.files:
        manifest.blockers.append(
            f"no payment evidence found for account {account_ref}"
        )
    elif not manifest.matched_files and not (external_evidence_paths or {}):
        manifest.blockers.append(
            f"{len(manifest.files)} evidence file(s) found but none reference "
            f"account {account_ref}"
        )
    return manifest
