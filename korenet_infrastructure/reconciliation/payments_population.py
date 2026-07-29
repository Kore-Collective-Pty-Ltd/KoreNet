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

<<<<<<< HEAD
from dataclasses import dataclass, field
from decimal import Decimal
=======
import hashlib
import json
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any
>>>>>>> origin/main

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
<<<<<<< HEAD
=======
class EvidenceFile:
    path: str
    sha256: str
    exists: bool
    declared_sha256: str | None = None
    hash_matches: bool | None = None
    classification: str = "SOURCE"
    independent: bool = False


@dataclass
class EvidenceIngestionManifest:
    """Read-only consolidation result for a repository-backed payment record."""

    kore_id: str
    uetr: str
    transfer_id: str
    amount: Decimal
    currency: str
    beneficiary_name: str
    beneficiary_account: str
    bank_name: str
    bank_swift: str
    trust_status: str
    settlement_rail: str = ""
    uetr_lookup_eligible: bool = False
    operational_bank_reference: str | None = None
    source_vault_id: str | None = None
    source_vault_binding_verified: bool = False
    files: list[EvidenceFile] = field(default_factory=list)
    blockers: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)

    @property
    def ready_for_operational_ingestion(self) -> bool:
        return not self.blockers


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as stream:
        value = json.load(stream)
    if not isinstance(value, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return value


def verify_external_evidence(
    path: Path,
    declared_sha256: str,
    *,
    classification: str = "EXTERNAL_DOCUMENT",
    independent: bool = True,
) -> EvidenceFile:
    """Verify one external evidence file without copying or reading its contents."""
    exists = path.is_file()
    actual = _sha256(path) if exists else ""
    declared = declared_sha256.strip().lower()
    return EvidenceFile(
        path=str(path),
        sha256=actual,
        exists=exists,
        declared_sha256=declared,
        hash_matches=(actual.lower() == declared) if exists and declared else None,
        classification=classification,
        independent=independent,
    )


def build_repository_evidence_manifest(
    repo_root: Path,
    kore_id: str,
    external_evidence_paths: dict[str, Path] | None = None,
) -> EvidenceIngestionManifest:
    """Consolidate all approved repository evidence without writing payment state.

    The canonical registry controls transaction identity and exact money values. The
    source transfer artifact must agree with it. Supporting-document hashes are checked
    against the actual files when present. Missing compliance evidence, payment enablement,
    bank confirmation, or source-vault binding remains a hard blocker.
    """
    registry_path = repo_root / "config" / "koreid" / "current-koreid-records.json"
    registry = _load_json(registry_path)
    record = (registry.get("records") or {}).get(kore_id)
    if not isinstance(record, dict) or not isinstance(record.get("payment"), dict):
        raise ValueError(f"canonical payment record not found for {kore_id}")

    payment = record["payment"]
    amount = Decimal(str(payment.get("amount", "")))
    validate_money(amount)
    source_rel = str(record.get("source", "")).strip()
    if not source_rel:
        raise ValueError("canonical payment record has no source evidence path")
    source_path = repo_root / source_rel
    source = _load_json(source_path)
    transfer = source.get("transfer_config")
    if not isinstance(transfer, dict):
        raise ValueError("source evidence has no transfer_config")

    source_amount = Decimal(str((transfer.get("amount") or {}).get("value", "")))
    validate_money(source_amount)
    checks = {
        "koreId": (str(transfer.get("kore_id", "")), kore_id),
        "uetr": (str(transfer.get("uetr", "")), str(payment.get("uetr", ""))),
        "transferId": (
            str(transfer.get("transfer_id", "")),
            str(payment.get("transferId", "")),
        ),
        "amount": (str(source_amount), str(amount)),
        "currency": (
            str((transfer.get("amount") or {}).get("currency", "")),
            str(payment.get("currency", "")),
        ),
    }
    mismatches = [name for name, values in checks.items() if values[0] != values[1]]
    if mismatches:
        raise ValueError(
            "canonical/source evidence mismatch: " + ", ".join(sorted(mismatches))
        )

    manifest = EvidenceIngestionManifest(
        kore_id=kore_id,
        uetr=str(payment["uetr"]),
        transfer_id=str(payment["transferId"]),
        amount=amount,
        currency=str(payment["currency"]),
        beneficiary_name=str(payment.get("beneficiaryName", "")),
        beneficiary_account=str(payment.get("beneficiaryAccount", "")),
        bank_name=str(payment.get("bankName", "")),
        bank_swift=str(payment.get("bankSwift", "")),
        trust_status=str(payment.get("trustStatus", "")),
        settlement_rail="/".join(
            value
            for value in (
                str((source.get("ssi") or {}).get("settlement_method", "")),
                str((source.get("ssi") or {}).get("clearing_system", "")),
            )
            if value
        ),
        uetr_lookup_eligible=(
            str((source.get("ssi") or {}).get("clearing_system", "")).upper() != "SAMOS"
        ),
    )
    manifest.files.extend(
        [
            EvidenceFile(
                str(registry_path.relative_to(repo_root)),
                _sha256(registry_path),
                True,
                classification="CANONICAL_REGISTRY",
            ),
            EvidenceFile(
                source_rel,
                _sha256(source_path),
                True,
                classification="GENERATED_EXECUTION_ARTIFACT",
            ),
        ]
    )

    support_index_path = (
        repo_root / "korenet_portal" / "app" / "data" / "deal_supporting_docs.json"
    )
    support_index = _load_json(support_index_path)
    manifest.files.append(
        EvidenceFile(
            str(support_index_path.relative_to(repo_root)),
            _sha256(support_index_path),
            True,
            classification="SUPPORTING_DOCUMENT_INDEX",
        )
    )
    for document in (support_index.get(kore_id) or {}).get("documents", []):
        filename = str(document.get("filename", ""))
        declared = str(document.get("sha256", "")).lower() or None
        path = (
            repo_root
            / "korenet_portal"
            / "app"
            / "static"
            / "deal-docs"
            / kore_id
            / filename
        )
        exists = path.is_file()
        actual = _sha256(path) if exists else ""
        matches = actual.lower() == declared if exists and declared else None
        manifest.files.append(
            EvidenceFile(
                str(path.relative_to(repo_root)),
                actual,
                exists,
                declared_sha256=declared,
                hash_matches=matches,
                classification="SUPPORTING_DOCUMENT",
                independent=True,
            )
        )
        if not exists:
            manifest.blockers.append(f"supporting document missing: {filename}")
        elif matches is False:
            manifest.blockers.append(f"supporting document hash mismatch: {filename}")

    beneficiary_source = (repo_root / "_bank_accounts_standard_bank.py").read_text(
        encoding="utf-8"
    )
    required_states = {
        '"payment_enabled": False': "beneficiary payment enablement is false",
        '"kyc_status": "EVIDENCE_RECEIVED_PENDING_REVIEW"': "KYC review is pending",
        '"aml_status": "SELF_DECLARED_PENDING_SCREENING"': "AML screening is pending",
        '"sanctions_status": "PENDING"': "sanctions screening is pending",
    }
    for marker, blocker in required_states.items():
        if marker in beneficiary_source:
            manifest.blockers.append(blocker)

    onboarding_path = (
        repo_root
        / "config"
        / "runbooks"
        / "RB-INOTRAH-TRUSTED-BENEFICIARY-ONBOARD-001.yaml"
    )
    try:
        import yaml

        onboarding = yaml.safe_load(onboarding_path.read_text(encoding="utf-8"))
        declared_evidence = onboarding.get("evidence") or {}
    except (OSError, ValueError, TypeError) as exc:
        raise ValueError(
            f"beneficiary onboarding evidence is unreadable: {exc}"
        ) from exc

    external_evidence_paths = external_evidence_paths or {}
    external_specs = {
        "cis": (
            "cisSha256",
            "CIS file is not present in the configured evidence workspace",
        ),
        "bank_confirmation": (
            "bankConfirmationSha256",
            "bank confirmation file is not present in the configured evidence workspace",
        ),
    }
    for kind, (hash_key, missing_message) in external_specs.items():
        path = external_evidence_paths.get(kind)
        declared = str(declared_evidence.get(hash_key, ""))
        if path is None:
            manifest.blockers.append(missing_message)
            continue
        evidence = verify_external_evidence(
            path,
            declared,
            classification=(
                "BANK_ACCOUNT_CONFIRMATION_LETTER"
                if kind == "bank_confirmation"
                else "CUSTOMER_INFORMATION_SHEET"
            ),
        )
        manifest.files.append(evidence)
        if not evidence.exists:
            manifest.blockers.append(missing_message)
        elif evidence.hash_matches is not True:
            manifest.blockers.append(
                f"{kind} SHA-256 does not match onboarding evidence"
            )

    refreshed_pack = external_evidence_paths.get("payment_pack_refresh")
    if refreshed_pack is not None:
        exists = refreshed_pack.is_file()
        manifest.files.append(
            EvidenceFile(
                path=str(refreshed_pack),
                sha256=_sha256(refreshed_pack) if exists else "",
                exists=exists,
                classification="GENERATED_PAYMENT_PACK_REFRESH",
                independent=False,
            )
        )
        if not exists:
            manifest.blockers.append(
                "refreshed payment pack is not present in the configured evidence workspace"
            )

    manifest.blockers.extend(
        [
            "source vault is not transaction-bound to the payment evidence",
            "receiving-bank final posting/settlement acknowledgement is pending",
        ]
    )
    manifest.limitations.extend(
        [
            "National Treasury confirmation is operator-reported; written reference is not attached",
            "Standard Bank location by KoreID is operator-reported; KoreID is audit-only for SAMOS",
            "UETR is not an operational locator for this SAMOS payment",
            "genuine SAMOS/RTGS settlement reference is pending bank handling",
        ]
    )
    return manifest


@dataclass(frozen=True)
>>>>>>> origin/main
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
