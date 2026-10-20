#!/usr/bin/env python3
"""Governed vault ownership and custody backfill.

Dry-run by default. Cannot move money. Writes only ownership/custody metadata on
the Vaults table; balance, currency, limit, signer and lock columns are never
touched and a checksum over them is verified before and after.

Parameters come from CLI flags or, when the runbook executor spawns this script
with no argv, from KORENET_RUNBOOK_PARAMETERS. Both paths must stay supported.

Two independently gated phases:
  1 EVIDENCED_TIERS - records whose governing instrument is on file. A record
    without an instrument is never written in this phase.
  2 SLUG_RESOLUTION - records whose OwnerId held a platform tenant slug instead
    of a legal entity. Requires --include-slug-resolution. These rows are
    written with an empty OwnershipEvidenceRef and are flagged in AuditTrail as
    entity-level evidenced only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RUNBOOK_ID = "RB-VAULT-OWNERSHIP-BACKFILL-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "BACKFILL_VAULT_OWNERSHIP_AND_CUSTODY"
REQUIRED_MIGRATION = "20260813000001_AddVaultOwnershipStructure"
SNAPSHOT_MIGRATION = "20260814000001_AddVaultOwnershipSnapshots"
SNAPSHOT_TABLE = "VaultOwnershipSnapshots"

KORE_COLLECTIVE = "Kore Collective Pty Ltd"
FOUR_ONE_SEVEN = "The 4one7 Movement"
JULIUS = "Julius Bazan Divinagracia"
CUSTODIAN_PRIMARY = "Bryan Wayne Maiden"
CUSTODIAN_SECONDARY = "Thabiso Morrison Mokoena"

EVIDENCE_INVESTEC = "INVESTEC-CERT-103.357.777 (2025-11-15)"
EVIDENCE_NPO = "JD-AUTH-INFINITY-GLOBAL-2025 / 228-159 NPO"

OWNERSHIP_COLUMNS = (
    "OwnerId", "JointOwners", "Custodian", "SecondaryCustodians",
    "OwnershipTier", "OwnershipEvidenceRef", "AuditTrail", "LastModified",
)
# Any drift in these aborts the run.
IMMUTABLE_COLUMNS = (
    "Balance", "Currency", "IsLocked", "AuthorizedSigners",
    "MultiSigThreshold", "WeeklyLimit", "DailyLimit", "PerTxLimit",
    "EncryptedOwnerId",
)

PHASE1_TIERS = {"InfinityVault", "InfinityFoundationAccount"}
PHASE2_TIERS = {"Unassigned", "SystemInternal", "Corporate", "TenantCustodied"}

TIER_ENUM = {
    "Unassigned": 0, "InfinityAccount": 1, "InfinityVault": 2,
    "InfinityFoundationAccount": 3, "Corporate": 4, "TenantCustodied": 5,
    "SystemInternal": 6,
}

PLATFORM_SLUGS = {
    "system", "standard", "exchange", "crypto", "fiat", "mirror",
    "institutional", "infrastructure", "settlement", "liquidity", "treasury",
    "sovereign", "master", "korenet", "eternal-dragon-kingdom",
    "kore society sovereign dao cooperative",
}
PLATFORM_RE = re.compile(r"^(korenet|kore)[-_]|^kore\s*society|^korenation", re.I)

BANK_SLUGS = {
    "fnb": "First National Bank",
    "fnb-sovereign": "First National Bank",
    "fnb-treasury": "First National Bank",
    "boc": "Bank of China",
    "boc-hk": "Bank of China (Hong Kong)",
    "deutsche-bank-kore-usdt": "Deutsche Bank",
    "deutsche-bank-treasury": "Deutsche Bank",
    "investec-nostro": "Investec Bank Limited",
    "investec": "Investec Bank Limited",
}
PERSON_SLUGS = {
    "bryan-maiden": CUSTODIAN_PRIMARY,
    "bw-maiden": CUSTODIAN_PRIMARY,
    "bwmaiden": CUSTODIAN_PRIMARY,
    "bw maiden": CUSTODIAN_PRIMARY,
}
TENANT_SLUGS = {"vector-zulu": "Vector Zulu", "vz": "Vector Zulu"}

SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
BLANKS = {"", "(blank)", "blank", "none", "null", "-"}


def emit(status: str, correlation_id: str, reason: str, **extra: Any) -> None:
    print(json.dumps({
        "eventType": "vault.ownership.backfill",
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "auditId": f"VAULT-OWNERSHIP-BACKFILL-{correlation_id}",
        "status": status,
        "reason": reason,
        "movesMoney": False,
        "mutatesBalance": False,
        **extra,
    }, indent=2))


def fail(correlation_id: str, reason: str, **extra: Any) -> None:
    emit("FAILED", correlation_id, reason, **extra)
    sys.exit(1)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def normalise(slug: str) -> str:
    value = (slug or "").strip()
    return "" if value.lower() in BLANKS else value


def resolve_slug(slug: str) -> tuple[str, str, str]:
    """Map an OwnerId slug to (owner, custodian, basis)."""
    value = normalise(slug)
    key = value.lower()
    if not value:
        return KORE_COLLECTIVE, "", "no owner recorded"
    if key in PLATFORM_SLUGS or PLATFORM_RE.match(key):
        return KORE_COLLECTIVE, "", "platform / trading-name slug"
    if "kore collective" in key:
        return KORE_COLLECTIVE, "", "already the legal entity"
    if key in BANK_SLUGS:
        return KORE_COLLECTIVE, BANK_SLUGS[key], "bank moved to custodian"
    if key in PERSON_SLUGS:
        return KORE_COLLECTIVE, PERSON_SLUGS[key], "natural person moved to custodian"
    if key in TENANT_SLUGS:
        return KORE_COLLECTIVE, TENANT_SLUGS[key], "tenant moved to custodian"
    return KORE_COLLECTIVE, value, "unrecognised name moved to custodian"


def plan_row(vault_id: str, tier: str, owner_now: str,
             phase2_enabled: bool) -> dict[str, Any] | None:
    """Build the intended write for one vault, or None if out of scope."""
    if tier in PHASE1_TIERS:
        if tier == "InfinityVault":
            return {
                "vaultId": vault_id, "phase": "EVIDENCED_TIERS", "tier": tier,
                "OwnerId": FOUR_ONE_SEVEN, "JointOwners": [JULIUS],
                "Custodian": CUSTODIAN_PRIMARY,
                "SecondaryCustodians": [CUSTODIAN_SECONDARY],
                "OwnershipTier": TIER_ENUM[tier],
                "OwnershipEvidenceRef": EVIDENCE_INVESTEC,
                "basis": "Investec certificate 103.357.777",
            }
        return {
            "vaultId": vault_id, "phase": "EVIDENCED_TIERS", "tier": tier,
            "OwnerId": FOUR_ONE_SEVEN, "JointOwners": [], "Custodian": "",
            "SecondaryCustodians": [], "OwnershipTier": TIER_ENUM[tier],
            "OwnershipEvidenceRef": EVIDENCE_NPO,
            "basis": "SA NPO registration 228-159 NPO",
        }

    if tier not in PHASE2_TIERS or not phase2_enabled:
        return None

    owner, custodian, basis = resolve_slug(owner_now)
    return {
        "vaultId": vault_id, "phase": "SLUG_RESOLUTION", "tier": tier,
        "OwnerId": owner, "JointOwners": [], "Custodian": custodian,
        "SecondaryCustodians": [], "OwnershipTier": TIER_ENUM.get(tier, 0),
        # Entity-level evidenced only: the company registration proves the entity
        # exists, not that it owns this vault. Left empty so the record can never
        # be presented externally as proof of ownership.
        "OwnershipEvidenceRef": "",
        "basis": "slug resolution: " + basis,
    }


def load_mapping(path: Path) -> list[dict[str, str]]:
    import openpyxl

    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    sheet = workbook["All_Vaults"]
    rows = sheet.iter_rows(values_only=True)
    header = [str(cell or "").strip() for cell in next(rows)]
    index = {name: position for position, name in enumerate(header)}
    for required in ("Vault ID", "Owner slug RECORDED", "Tier"):
        if required not in index:
            raise KeyError(f"mapping workbook missing column: {required}")
    records = []
    for row in rows:
        values = ["" if cell is None else str(cell).strip() for cell in row]
        records.append({
            "vaultId": values[index["Vault ID"]],
            "ownerNow": values[index["Owner slug RECORDED"]],
            "tier": values[index["Tier"]],
        })
    return records


def build_plan(records: list[dict[str, str]], phase2: bool) -> list[dict[str, Any]]:
    seen: set[str] = set()
    plan: list[dict[str, Any]] = []
    for record in records:
        vault_id = record["vaultId"]
        if not vault_id or vault_id in seen:
            continue
        seen.add(vault_id)
        entry = plan_row(vault_id, record["tier"], record["ownerNow"], phase2)
        if entry:
            plan.append(entry)
    return plan


IMMUTABLE_CHECKSUM_SQL = f"""
    SELECT md5(string_agg(row_signature, '|' ORDER BY row_signature))
    FROM (
        SELECT concat_ws(char(31), "Id", {', '.join(f'"{c}"' for c in IMMUTABLE_COLUMNS)})
            AS row_signature
        FROM "Vaults"
    ) AS signatures
"""


def connect(correlation_id: str):
    """Open a database connection from the Workload Identity supplied secret."""
    try:
        import sys as _sqle_sys, pathlib as _sqle_plib
        for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
            if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
                _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
        from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                              try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                              sql_errors as _sql_errors)  # noqa: E402
    except ImportError:
        fail(correlation_id, "psycopg is not installed; cannot open a write path")
    dsn = _sql_connstr_opt("KORENET_SQL_CONNECTION_STRING").strip()
    if not dsn:
        fail(correlation_id,
             "KORENET_SQL_CONNECTION_STRING is not set; refusing to write")
    return _sql_connect(dsn, autocommit=False)


def assert_schema_ready(cursor, correlation_id: str) -> None:
    cursor.execute("""
        SELECT column_name FROM information_schema.columns
        WHERE table_name = 'Vaults'
    """)
    columns = {row[0] for row in cursor.fetchall()}
    missing = [c for c in OWNERSHIP_COLUMNS if c not in columns]
    if missing:
        fail(correlation_id,
             f"required migration {REQUIRED_MIGRATION} is not applied",
             missingColumns=missing)
    cursor.execute("SELECT to_regclass(?)", (f'"{SNAPSHOT_TABLE}"',))
    if cursor.fetchone()[0] is None:
        fail(correlation_id,
             f"required migration {SNAPSHOT_MIGRATION} is not applied",
             missingTable=SNAPSHOT_TABLE)


def immutable_checksum(cursor) -> str:
    cursor.execute(IMMUTABLE_CHECKSUM_SQL)
    return cursor.fetchone()[0] or ""


def row_count(cursor) -> int:
    cursor.execute('SELECT count(*) FROM "Vaults"')
    return int(cursor.fetchone()[0])


def capture_snapshot(cursor, plan: list[dict[str, Any]], correlation_id: str,
                     checksum: str) -> int:
    vault_ids = [entry["vaultId"] for entry in plan]
    cursor.execute(f"""
        INSERT INTO "{SNAPSHOT_TABLE}" (
            "RunCorrelationId", "RunbookId", "VaultId",
            "PriorOwnerId", "PriorJointOwners", "PriorCustodian",
            "PriorSecondaryCustodians", "PriorOwnershipTier",
            "PriorOwnershipEvidenceRef", "PriorAuditTrail",
            "PriorLastModified", "ImmutableChecksum"
        )
        SELECT %s, %s, "Id",
               coalesce("OwnerId", ''), coalesce("JointOwners", '{{}}'),
               coalesce("Custodian", ''), coalesce("SecondaryCustodians", '{{}}'),
               coalesce("OwnershipTier", 0),
               coalesce("OwnershipEvidenceRef", ''), "AuditTrail",
               "LastModified", %s
        FROM "Vaults"
        WHERE "Id" = ANY(%s)
        ON CONFLICT ("RunCorrelationId", "VaultId") DO NOTHING
    """, (correlation_id, RUNBOOK_ID, checksum, vault_ids))
    return cursor.rowcount


def apply_plan(cursor, plan: list[dict[str, Any]], correlation_id: str) -> int:
    stamp = datetime.now(timezone.utc).isoformat()
    written = 0
    for entry in plan:
        note = (f"{RUNBOOK_ID} | {stamp} | correlationId={correlation_id} | "
                f"phase={entry['phase']} | {entry['basis']}")
        cursor.execute("""
            UPDATE "Vaults"
               SET "OwnerId" = ?,
                   "JointOwners" = ?,
                   "Custodian" = ?,
                   "SecondaryCustodians" = ?,
                   "OwnershipTier" = ?,
                   "OwnershipEvidenceRef" = ?,
                   "AuditTrail" = concat_ws(E'\\n', "AuditTrail", ?),
                   "LastModified" = SYSUTCDATETIME()
             WHERE "Id" = ?
        """, (entry["OwnerId"], entry["JointOwners"], entry["Custodian"],
              entry["SecondaryCustodians"], entry["OwnershipTier"],
              entry["OwnershipEvidenceRef"], note, entry["vaultId"]))
        written += cursor.rowcount
    return written


def verify_after_write(cursor, plan: list[dict[str, Any]], correlation_id: str,
                       checksum_before: str, count_before: int) -> None:
    """Any failure here raises, which rolls the whole transaction back."""
    checksum_after = immutable_checksum(cursor)
    if checksum_after != checksum_before:
        raise RuntimeError(
            "immutable column checksum changed during the run: a forbidden "
            "column was mutated")
    count_after = row_count(cursor)
    if count_after != count_before:
        raise RuntimeError(
            f"vault row count changed during the run: {count_before} -> {count_after}")

    vault_ids = [entry["vaultId"] for entry in plan]
    cursor.execute("""
        SELECT count(*) FROM "Vaults"
        WHERE "Id" = ANY(?)
          AND (coalesce("OwnerId", '') = '' OR coalesce("AuditTrail", '') = '')
    """, (vault_ids,))
    if int(cursor.fetchone()[0]) != 0:
        raise RuntimeError(
            "a written row has an empty OwnerId or AuditTrail")

    evidenced = [e["vaultId"] for e in plan if e["phase"] == "EVIDENCED_TIERS"]
    if evidenced:
        cursor.execute("""
            SELECT count(*) FROM "Vaults"
            WHERE "Id" = ANY(?) AND coalesce("OwnershipEvidenceRef", '') = ''
        """, (evidenced,))
        if int(cursor.fetchone()[0]) != 0:
            raise RuntimeError(
                "an evidenced-tier row has an empty OwnershipEvidenceRef")

    cursor.execute("""
        SELECT count(*) FROM "Vaults"
        WHERE "Id" = ANY(?) AND "OwnerId" NOT IN (?, ?)
    """, (vault_ids, KORE_COLLECTIVE, FOUR_ONE_SEVEN))
    if int(cursor.fetchone()[0]) != 0:
        raise RuntimeError(
            "a written row has an OwnerId that is not a registered legal entity")


def execute_backfill(plan: list[dict[str, Any]], correlation_id: str,
                     summary: dict[str, Any]) -> None:
    connection = connect(correlation_id)
    try:
        with connection.cursor() as cursor:
            assert_schema_ready(cursor, correlation_id)
            checksum_before = immutable_checksum(cursor)
            count_before = row_count(cursor)
            snapshot_rows = capture_snapshot(cursor, plan, correlation_id,
                                             checksum_before)
            if snapshot_rows == 0:
                raise RuntimeError(
                    "pre-change snapshot captured no rows; refusing to write")
            written = apply_plan(cursor, plan, correlation_id)
            verify_after_write(cursor, plan, correlation_id, checksum_before,
                               count_before)
        connection.commit()
    except Exception as error:  # noqa: BLE001 - any failure must roll back
        connection.rollback()
        connection.close()
        fail(correlation_id, f"backfill rolled back: {error}", **summary)
        return
    finally:
        if not connection.closed:
            connection.close()

    emit("SUCCESS", correlation_id,
         "vault ownership backfill applied and verified",
         rowsWritten=written, snapshotRows=snapshot_rows,
         immutableChecksum=checksum_before, vaultRowCount=count_before,
         **summary)


def verify_plan(plan: list[dict[str, Any]], correlation_id: str) -> None:
    for entry in plan:
        if not entry["OwnerId"]:
            fail(correlation_id, "verification failed: empty OwnerId in plan",
                 vaultId=entry["vaultId"])
        if entry["phase"] == "EVIDENCED_TIERS" and not entry["OwnershipEvidenceRef"]:
            fail(correlation_id,
                 "verification failed: phase 1 row without OwnershipEvidenceRef",
                 vaultId=entry["vaultId"])
        if entry["OwnerId"] not in (KORE_COLLECTIVE, FOUR_ONE_SEVEN):
            fail(correlation_id,
                 "verification failed: OwnerId is not a registered legal entity",
                 vaultId=entry["vaultId"], ownerId=entry["OwnerId"])


def env_parameters(correlation_id: str) -> dict[str, Any]:
    """Parameters from the runbook executor, which spawns this script with no argv."""
    raw = os.environ.get("KORENET_RUNBOOK_PARAMETERS", "").strip()
    if not raw:
        return {}
    try:
        parameters = json.loads(raw)
    except json.JSONDecodeError as error:
        fail(correlation_id,
             f"KORENET_RUNBOOK_PARAMETERS is not valid JSON: {error}")
    if not isinstance(parameters, dict):
        fail(correlation_id, "KORENET_RUNBOOK_PARAMETERS must be a JSON object")
    return parameters


def verified_artifact(correlation_id: str, label: str, supplied_path: Any,
                      supplied_digest: Any) -> Path:
    """A digest is only a control if the artifact it names is present and matches it."""
    if not isinstance(supplied_digest, str) or not SHA256_RE.match(supplied_digest):
        fail(correlation_id, f"{label}Sha256 is not a sha256 digest")
    if not supplied_path:
        fail(correlation_id, f"{label} is required to verify {label}Sha256")
    path = Path(str(supplied_path))
    if not path.is_file():
        fail(correlation_id, f"{label} not found: {path}")
    actual = sha256_file(path)
    if actual != supplied_digest:
        fail(correlation_id,
             f"{label} sha256 does not match the reviewed artifact",
             expected=supplied_digest, actual=actual)
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description=RUNBOOK_ID)
    parser.add_argument("--correlation-id")
    parser.add_argument("--confirmation-phrase")
    parser.add_argument("--mapping-workbook")
    parser.add_argument("--mapping-workbook-sha256")
    parser.add_argument("--evidence-manifest")
    parser.add_argument("--evidence-manifest-sha256")
    parser.add_argument("--execution-intent", help="JSON execution intent object")
    parser.add_argument("--tier-filter",
                        help="comma separated tiers to restrict the plan to")
    parser.add_argument("--execute", action="store_true",
                        help="apply changes; omit for dry run")
    parser.add_argument("--include-slug-resolution", action="store_true",
                        help="enable phase 2 (unevidenced slug resolution)")
    args = parser.parse_args()

    correlation_id = (args.correlation_id
                      or os.environ.get("KORENET_CORRELATION_ID", "")).strip()
    if not correlation_id:
        fail("unknown", "correlation id was not supplied")

    parameters = env_parameters(correlation_id)

    dispatched_id = os.environ.get("KORENET_RUNBOOK_ID")
    if dispatched_id and dispatched_id != RUNBOOK_ID:
        fail(correlation_id, "runbook id mismatch")

    confirmation_phrase = (args.confirmation_phrase
                           or os.environ.get("KORENET_CONFIRMATION_PHRASE", ""))
    should_execute = bool(args.execute) or parameters.get("execute") is True
    include_slug = (bool(args.include_slug_resolution)
                    or parameters.get("includeSlugResolution") is True)

    intent: Any = parameters.get("executionIntentObject")
    if args.execution_intent:
        try:
            intent = json.loads(args.execution_intent)
        except json.JSONDecodeError as error:
            fail(correlation_id, f"execution intent is not valid JSON: {error}")
    if not isinstance(intent, dict):
        fail(correlation_id, "executionIntentObject is required")
        return 1
    if intent.get("runbookId") != RUNBOOK_ID:
        fail(correlation_id, "execution intent runbookId mismatch")
    if intent.get("requestedAction") != REQUESTED_ACTION:
        fail(correlation_id, "execution intent requestedAction mismatch")

    workbook_path = verified_artifact(
        correlation_id, "mappingWorkbook",
        args.mapping_workbook or parameters.get("mappingWorkbook"),
        args.mapping_workbook_sha256 or parameters.get("mappingWorkbookSha256"))
    actual = sha256_file(workbook_path)

    evidence_path = verified_artifact(
        correlation_id, "evidenceManifest",
        args.evidence_manifest or parameters.get("evidenceManifest"),
        args.evidence_manifest_sha256 or parameters.get("evidenceManifestSha256"))
    evidence_sha = sha256_file(evidence_path)

    tier_filter_raw = args.tier_filter or parameters.get("tierFilter")
    if isinstance(tier_filter_raw, str):
        tier_filter = {t.strip() for t in tier_filter_raw.split(",") if t.strip()}
    elif isinstance(tier_filter_raw, list):
        tier_filter = {str(t).strip() for t in tier_filter_raw if str(t).strip()}
    elif tier_filter_raw is None:
        tier_filter = set()
    else:
        fail(correlation_id, "tierFilter must be a string or a list of tiers")
        return 1
    unknown_tiers = tier_filter - (PHASE1_TIERS | PHASE2_TIERS)
    if unknown_tiers:
        fail(correlation_id, "tierFilter names tiers this runbook does not write",
             unknownTiers=sorted(unknown_tiers))

    try:
        records = load_mapping(workbook_path)
    except (KeyError, OSError, ValueError) as error:
        fail(correlation_id, f"could not read mapping workbook: {error}")
        return 1

    plan = build_plan(records, include_slug)
    if tier_filter:
        plan = [row for row in plan if row["tier"] in tier_filter]
    verify_plan(plan, correlation_id)

    phase1 = [row for row in plan if row["phase"] == "EVIDENCED_TIERS"]
    phase2 = [row for row in plan if row["phase"] == "SLUG_RESOLUTION"]
    moved = [row for row in phase2 if row["Custodian"]]

    summary = {
        "mappingWorkbook": str(workbook_path),
        "mappingWorkbookSha256": actual,
        "evidenceManifest": str(evidence_path),
        "evidenceManifestSha256": evidence_sha,
        "tierFilter": sorted(tier_filter),
        "vaultRecordsRead": len(records),
        "plannedWrites": len(plan),
        "phase1EvidencedTiers": len(phase1),
        "phase2SlugResolution": len(phase2),
        "namesMovedToCustodian": len(moved),
        "slugResolutionEnabled": include_slug,
        "allowedColumns": list(OWNERSHIP_COLUMNS),
        "immutableColumns": list(IMMUTABLE_COLUMNS),
        "requiredMigration": REQUIRED_MIGRATION,
    }

    if not should_execute:
        emit("DRY_RUN", correlation_id,
             "planned ownership backfill; no records were written", **summary)
        return 0

    if confirmation_phrase != EXPECTED_PHRASE:
        fail(correlation_id,
             "confirmation phrase missing or does not match exactly", **summary)

    if not _sql_connstr_opt("KORENET_SQL_CONNECTION_STRING").strip():
        fail(correlation_id,
             "KORENET_SQL_CONNECTION_STRING is not set; refusing to write",
             **summary)

    execute_backfill(plan, correlation_id, summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
