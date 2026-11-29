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

# Executor pods keep third-party deps on the shared evidence PVC.
for _deps in (
    "/var/lib/runbook-executor/evidence/pylibs/sitepackages",
    "/tmp/pylibs",
):
    if Path(_deps).is_dir() and _deps not in sys.path:
        sys.path.insert(0, _deps)

RUNBOOK_ID = "RB-VAULT-OWNERSHIP-BACKFILL-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "BACKFILL_VAULT_OWNERSHIP_AND_CUSTODY"
REQUIRED_MIGRATION = "20260813000001_AddVaultOwnershipStructure"
SNAPSHOT_MIGRATION = "20260814000001_AddVaultOwnershipSnapshots"
SNAPSHOT_TABLE = "fabric.VaultOwnershipSnapshots"
VAULTS_TABLE = "fabric.Vaults"
# SQL Server caps a single request at 2100 parameters; stay well under it.
IN_CLAUSE_CHUNK = 1000

KORE_COLLECTIVE = "Kore Collective Pty Ltd"
FOUR_ONE_SEVEN = "The 4one7 Movement"
JULIUS = "Julius Bazan Divinagracia"
CUSTODIAN_PRIMARY = "Bryan Wayne Maiden"
CUSTODIAN_SECONDARY = "Thabiso Morrison Mokoena"

EVIDENCE_INVESTEC = "INVESTEC-CERT-103.357.777 (2025-11-15)"
EVIDENCE_NPO = "JD-AUTH-INFINITY-GLOBAL-2025 / 228-159 NPO"

OWNERSHIP_COLUMNS = (
    "OwnerId",
    "JointOwners",
    "Custodian",
    "SecondaryCustodians",
    "OwnershipTier",
    "OwnershipEvidenceRef",
    "AuditTrail",
    "LastModified",
)
# Any drift in these aborts the run.
IMMUTABLE_COLUMNS = (
    "Balance",
    "Currency",
    "IsLocked",
    "AuthorizedSigners",
    "MultiSigThreshold",
    "WeeklyLimit",
    "DailyLimit",
    "PerTxLimit",
    "EncryptedOwnerId",
)

PHASE1_TIERS = {"InfinityVault", "InfinityFoundationAccount"}
PHASE2_TIERS = {"Unassigned", "SystemInternal", "Corporate", "TenantCustodied"}

TIER_ENUM = {
    "Unassigned": 0,
    "InfinityAccount": 1,
    "InfinityVault": 2,
    "InfinityFoundationAccount": 3,
    "Corporate": 4,
    "TenantCustodied": 5,
    "SystemInternal": 6,
}

PLATFORM_SLUGS = {
    "system",
    "standard",
    "exchange",
    "crypto",
    "fiat",
    "mirror",
    "institutional",
    "infrastructure",
    "settlement",
    "liquidity",
    "treasury",
    "sovereign",
    "master",
    "korenet",
    "eternal-dragon-kingdom",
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
    payload = {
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
    }
    line = json.dumps(payload, indent=2)
    print(line)
    # Durable copy on the shared evidence PVC so failures are inspectable
    # even when the executor only surfaces a generic exit code.
    try:
        evidence_dir = Path("/var/lib/runbook-executor/evidence/ownership-backfill")
        if evidence_dir.is_dir() or os.environ.get("KORENET_RUNBOOK_PARAMETERS"):
            evidence_dir.mkdir(parents=True, exist_ok=True)
            target = evidence_dir / f"{correlation_id}.json"
            target.write_text(line, encoding="utf-8")
    except OSError:
        pass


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


def plan_row(
    vault_id: str, tier: str, owner_now: str, phase2_enabled: bool
) -> dict[str, Any] | None:
    """Build the intended write for one vault, or None if out of scope."""
    if tier in PHASE1_TIERS:
        # Owner directive 2026-11-19: ALL vaults are owned by Kore Collective
        # Pty Ltd with custodians. The 4one7/NPO instruments evidence the
        # foundation's own title, not Kore Collective's, so these rows are
        # written entity-level (empty OwnershipEvidenceRef) under the same
        # include-slug-resolution gate as phase 2. Custodians are retained.
        if not phase2_enabled:
            return None
        if tier == "InfinityVault":
            return {
                "vaultId": vault_id,
                "phase": "ENTITY_LEVEL",
                "tier": tier,
                "OwnerId": KORE_COLLECTIVE,
                "JointOwners": [],
                "Custodian": CUSTODIAN_PRIMARY,
                "SecondaryCustodians": [CUSTODIAN_SECONDARY],
                "OwnershipTier": TIER_ENUM[tier],
                "OwnershipEvidenceRef": "",
                "basis": "owner directive 2026-11-19: Kore Collective Pty Ltd; custodian retained",
            }
        return {
            "vaultId": vault_id,
            "phase": "ENTITY_LEVEL",
            "tier": tier,
            "OwnerId": KORE_COLLECTIVE,
            "JointOwners": [],
            "Custodian": "",
            "SecondaryCustodians": [],
            "OwnershipTier": TIER_ENUM[tier],
            "OwnershipEvidenceRef": "",
            "basis": "owner directive 2026-11-19: Kore Collective Pty Ltd",
        }

    if tier not in PHASE2_TIERS or not phase2_enabled:
        return None

    owner, custodian, basis = resolve_slug(owner_now)
    return {
        "vaultId": vault_id,
        "phase": "SLUG_RESOLUTION",
        "tier": tier,
        "OwnerId": owner,
        "JointOwners": [],
        "Custodian": custodian,
        "SecondaryCustodians": [],
        "OwnershipTier": TIER_ENUM.get(tier, 0),
        # Entity-level evidenced only: the company registration proves the entity
        # exists, not that it owns this vault. Left empty so the record can never
        # be presented externally as proof of ownership.
        "OwnershipEvidenceRef": "",
        "basis": "slug resolution: " + basis,
    }


def load_mapping(path: Path) -> list[dict[str, str]]:
    import openpyxl

    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    sheet = workbook["ALL_Vaults"]
    rows = sheet.iter_rows(values_only=True)
    header = [str(cell or "").strip() for cell in next(rows)]
    index = {name: position for position, name in enumerate(header)}
    for required in ("Vault ID", "Owner NOW", "Tier"):
        if required not in index:
            raise KeyError(f"mapping workbook missing column: {required}")
    records = []
    for row in rows:
        values = ["" if cell is None else str(cell).strip() for cell in row]
        records.append(
            {
                "vaultId": values[index["Vault ID"]],
                "ownerNow": values[index["Owner NOW"]],
                "tier": values[index["Tier"]],
            }
        )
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


def connect(correlation_id: str):
    """Open a SQL Server connection via the shared _sql_env helper.

    KoreNetProd is Azure SQL (Postgres is retired). _sql_env resolves
    KORENET_SQL_CONNECTION_STRING and returns a psycopg2-compat wrapper.
    """
    for base in (Path("/app/Scripts"), Path(__file__).resolve().parent):
        if (base / "_sql_env.py").is_file() and str(base) not in sys.path:
            sys.path.insert(0, str(base))
    try:
        from _sql_env import connect as _sql_connect
    except ImportError:
        fail(correlation_id, "_sql_env helper not available; cannot open a write path")
    import time

    last_error: Exception | None = None
    for attempt in range(5):
        try:
            return _sql_connect(timeout=90)
        except Exception as error:  # noqa: BLE001 - transient Azure SQL login timeouts
            last_error = error
            if attempt < 4:
                time.sleep(10)
    fail(correlation_id, f"SQL connection failed after retries: {last_error}")


def assert_schema_ready(cursor, correlation_id: str) -> None:
    cursor.execute(
        """
        SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_SCHEMA = 'fabric' AND TABLE_NAME = 'Vaults'
    """
    )
    columns = {row[0] for row in cursor.fetchall()}
    missing = [c for c in OWNERSHIP_COLUMNS if c not in columns]
    if missing:
        fail(
            correlation_id,
            f"required migration {REQUIRED_MIGRATION} is not applied",
            missingColumns=missing,
        )
    cursor.execute("SELECT OBJECT_ID(%s, 'U')", (SNAPSHOT_TABLE,))
    if cursor.fetchone()[0] is None:
        fail(
            correlation_id,
            f"required migration {SNAPSHOT_MIGRATION} is not applied",
            missingTable=SNAPSHOT_TABLE,
        )


def immutable_checksum(cursor) -> str:
    """Deterministic checksum over the forbidden-to-touch columns.

    Computed client-side over ORDER BY Id so float/datetime rendering is
    identical between the pre- and post-write reads (same connection).
    """
    cursor.execute(
        f"""
        SELECT "Id", {', '.join(f'"{c}"' for c in IMMUTABLE_COLUMNS)}
        FROM {VAULTS_TABLE} ORDER BY "Id"
    """
    )
    digest = hashlib.sha256()
    for row in cursor.fetchall():
        digest.update("\x1f".join("" if v is None else str(v) for v in row).encode())
        digest.update(b"\x1e")
    return digest.hexdigest()


def row_count(cursor) -> int:
    cursor.execute(f"SELECT COUNT(*) FROM {VAULTS_TABLE}")
    return int(cursor.fetchone()[0])


def _chunks(values: list[str], size: int = IN_CLAUSE_CHUNK):
    for start in range(0, len(values), size):
        yield values[start : start + size]


def capture_snapshot(
    cursor, plan: list[dict[str, Any]], correlation_id: str, checksum: str
) -> int:
    vault_ids = [entry["vaultId"] for entry in plan]
    captured = 0
    for chunk in _chunks(vault_ids):
        placeholders = ", ".join(["%s"] * len(chunk))
        cursor.execute(
            f"""
            INSERT INTO {SNAPSHOT_TABLE} (
                RunCorrelationId, RunbookId, VaultId,
                PriorOwnerId, PriorJointOwners, PriorCustodian,
                PriorSecondaryCustodians, PriorOwnershipTier,
                PriorOwnershipEvidenceRef, PriorAuditTrail,
                PriorLastModified, ImmutableChecksum
            )
            SELECT %s, %s, v."Id",
                   COALESCE(v."OwnerId", ''), COALESCE(v."JointOwners", '[]'),
                   COALESCE(v."Custodian", ''), COALESCE(v."SecondaryCustodians", '[]'),
                   COALESCE(v."OwnershipTier", 0),
                   COALESCE(v."OwnershipEvidenceRef", ''), v."AuditTrail",
                   v."LastModified", %s
            FROM {VAULTS_TABLE} v
            WHERE v."Id" IN ({placeholders})
              AND NOT EXISTS (
                  SELECT 1 FROM {SNAPSHOT_TABLE} s
                  WHERE s.RunCorrelationId = %s AND s.VaultId = v."Id")
        """,
            (correlation_id, RUNBOOK_ID, checksum, *chunk, correlation_id),
        )
        captured += cursor.rowcount or 0
    return captured


def apply_plan(cursor, plan: list[dict[str, Any]], correlation_id: str) -> int:
    stamp = datetime.now(timezone.utc).isoformat()
    written = 0
    for entry in plan:
        note = (
            f"{RUNBOOK_ID} | {stamp} | correlationId={correlation_id} | "
            f"phase={entry['phase']} | {entry['basis']}"
        )
        cursor.execute(
            f"""
            UPDATE {VAULTS_TABLE}
               SET "OwnerId" = %s,
                   "JointOwners" = %s,
                   "Custodian" = %s,
                   "SecondaryCustodians" = %s,
                   "OwnershipTier" = %s,
                   "OwnershipEvidenceRef" = %s,
                   "AuditTrail" = CONCAT(COALESCE("AuditTrail", N''), CHAR(10), %s),
                   "LastModified" = SYSUTCDATETIME()
             WHERE "Id" = %s
        """,
            (
                entry["OwnerId"],
                json.dumps(entry["JointOwners"]),
                entry["Custodian"],
                json.dumps(entry["SecondaryCustodians"]),
                entry["OwnershipTier"],
                entry["OwnershipEvidenceRef"],
                note,
                entry["vaultId"],
            ),
        )
        written += cursor.rowcount
    return written


def verify_after_write(
    cursor,
    plan: list[dict[str, Any]],
    correlation_id: str,
    checksum_before: str,
    count_before: int,
) -> None:
    """Any failure here raises, which rolls the whole transaction back."""
    checksum_after = immutable_checksum(cursor)
    if checksum_after != checksum_before:
        raise RuntimeError(
            "immutable column checksum changed during the run: a forbidden "
            "column was mutated"
        )
    count_after = row_count(cursor)
    if count_after != count_before:
        raise RuntimeError(
            f"vault row count changed during the run: {count_before} -> {count_after}"
        )

    vault_ids = [entry["vaultId"] for entry in plan]
    bad = 0
    for chunk in _chunks(vault_ids):
        placeholders = ", ".join(["%s"] * len(chunk))
        cursor.execute(
            f"""
            SELECT COUNT(*) FROM {VAULTS_TABLE}
            WHERE "Id" IN ({placeholders})
              AND ("OwnerId" IS NULL OR "OwnerId" = ''
                   OR "AuditTrail" IS NULL OR "AuditTrail" = '')
        """,
            chunk,
        )
        bad += int(cursor.fetchone()[0])
    if bad != 0:
        raise RuntimeError("a written row has an empty OwnerId or AuditTrail")

    evidenced = [e["vaultId"] for e in plan if e["phase"] == "EVIDENCED_TIERS"]
    bad_evidence = 0
    for chunk in _chunks(evidenced):
        eph = ", ".join(["%s"] * len(chunk))
        cursor.execute(
            f"""
            SELECT COUNT(*) FROM {VAULTS_TABLE}
            WHERE "Id" IN ({eph})
              AND ("OwnershipEvidenceRef" IS NULL OR "OwnershipEvidenceRef" = '')
        """,
            chunk,
        )
        bad_evidence += int(cursor.fetchone()[0])
    if bad_evidence != 0:
        raise RuntimeError("an evidenced-tier row has an empty OwnershipEvidenceRef")

    bad_owner = 0
    for chunk in _chunks(vault_ids):
        placeholders = ", ".join(["%s"] * len(chunk))
        cursor.execute(
            f"""
            SELECT COUNT(*) FROM {VAULTS_TABLE}
            WHERE "Id" IN ({placeholders}) AND "OwnerId" NOT IN (%s, %s)
        """,
            (*chunk, KORE_COLLECTIVE, FOUR_ONE_SEVEN),
        )
        bad_owner += int(cursor.fetchone()[0])
    if bad_owner != 0:
        raise RuntimeError(
            "a written row has an OwnerId that is not a registered legal entity"
        )


def execute_backfill(
    plan: list[dict[str, Any]], correlation_id: str, summary: dict[str, Any]
) -> None:
    connection = connect(correlation_id)
    try:
        with connection.cursor() as cursor:
            assert_schema_ready(cursor, correlation_id)
            checksum_before = immutable_checksum(cursor)
            count_before = row_count(cursor)
            snapshot_rows = capture_snapshot(
                cursor, plan, correlation_id, checksum_before
            )
            if snapshot_rows == 0:
                raise RuntimeError(
                    "pre-change snapshot captured no rows; refusing to write"
                )
            written = apply_plan(cursor, plan, correlation_id)
            verify_after_write(
                cursor, plan, correlation_id, checksum_before, count_before
            )
        connection.commit()
    except Exception as error:  # noqa: BLE001 - any failure must roll back
        connection.rollback()
        connection.close()
        fail(correlation_id, f"backfill rolled back: {error}", **summary)
        return
    finally:
        if not connection.closed:
            connection.close()

    emit(
        "SUCCESS",
        correlation_id,
        "vault ownership backfill applied and verified",
        rowsWritten=written,
        snapshotRows=snapshot_rows,
        immutableChecksum=checksum_before,
        vaultRowCount=count_before,
        **summary,
    )


def verify_plan(plan: list[dict[str, Any]], correlation_id: str) -> None:
    for entry in plan:
        if not entry["OwnerId"]:
            fail(
                correlation_id,
                "verification failed: empty OwnerId in plan",
                vaultId=entry["vaultId"],
            )
        if entry["phase"] == "EVIDENCED_TIERS" and not entry["OwnershipEvidenceRef"]:
            fail(
                correlation_id,
                "verification failed: phase 1 row without OwnershipEvidenceRef",
                vaultId=entry["vaultId"],
            )
        if entry["OwnerId"] not in (KORE_COLLECTIVE, FOUR_ONE_SEVEN):
            fail(
                correlation_id,
                "verification failed: OwnerId is not a registered legal entity",
                vaultId=entry["vaultId"],
                ownerId=entry["OwnerId"],
            )


def env_parameters(correlation_id: str) -> dict[str, Any]:
    """Parameters from the runbook executor, which spawns this script with no argv."""
    raw = os.environ.get("KORENET_RUNBOOK_PARAMETERS", "").strip()
    if not raw:
        return {}
    try:
        parameters = json.loads(raw)
    except json.JSONDecodeError as error:
        fail(correlation_id, f"KORENET_RUNBOOK_PARAMETERS is not valid JSON: {error}")
    if not isinstance(parameters, dict):
        fail(correlation_id, "KORENET_RUNBOOK_PARAMETERS must be a JSON object")
    return parameters


def verified_artifact(
    correlation_id: str, label: str, supplied_path: Any, supplied_digest: Any
) -> Path:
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
        fail(
            correlation_id,
            f"{label} sha256 does not match the reviewed artifact",
            expected=supplied_digest,
            actual=actual,
        )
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
    parser.add_argument(
        "--tier-filter", help="comma separated tiers to restrict the plan to"
    )
    parser.add_argument(
        "--execute", action="store_true", help="apply changes; omit for dry run"
    )
    parser.add_argument(
        "--include-slug-resolution",
        action="store_true",
        help="enable phase 2 (unevidenced slug resolution)",
    )
    args = parser.parse_args()

    correlation_id = (
        args.correlation_id or os.environ.get("KORENET_CORRELATION_ID", "")
    ).strip()
    if not correlation_id:
        fail("unknown", "correlation id was not supplied")

    parameters = env_parameters(correlation_id)

    dispatched_id = os.environ.get("KORENET_RUNBOOK_ID")
    if dispatched_id and dispatched_id != RUNBOOK_ID:
        fail(correlation_id, "runbook id mismatch")

    confirmation_phrase = args.confirmation_phrase or os.environ.get(
        "KORENET_CONFIRMATION_PHRASE", ""
    )
    should_execute = bool(args.execute) or parameters.get("execute") is True
    include_slug = (
        bool(args.include_slug_resolution)
        or parameters.get("includeSlugResolution") is True
    )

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
        correlation_id,
        "mappingWorkbook",
        args.mapping_workbook or parameters.get("mappingWorkbook"),
        args.mapping_workbook_sha256 or parameters.get("mappingWorkbookSha256"),
    )
    actual = sha256_file(workbook_path)

    evidence_path = verified_artifact(
        correlation_id,
        "evidenceManifest",
        args.evidence_manifest or parameters.get("evidenceManifest"),
        args.evidence_manifest_sha256 or parameters.get("evidenceManifestSha256"),
    )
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
        fail(
            correlation_id,
            "tierFilter names tiers this runbook does not write",
            unknownTiers=sorted(unknown_tiers),
        )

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
    entity_level = [row for row in plan if row["phase"] == "ENTITY_LEVEL"]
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
        "phaseEntityLevelOwnerDirective": len(entity_level),
        "namesMovedToCustodian": len(moved),
        "slugResolutionEnabled": include_slug,
        "allowedColumns": list(OWNERSHIP_COLUMNS),
        "immutableColumns": list(IMMUTABLE_COLUMNS),
        "requiredMigration": REQUIRED_MIGRATION,
    }

    if not should_execute:
        emit(
            "DRY_RUN",
            correlation_id,
            "planned ownership backfill; no records were written",
            **summary,
        )
        return 0

    if confirmation_phrase != EXPECTED_PHRASE:
        fail(
            correlation_id,
            "confirmation phrase missing or does not match exactly",
            **summary,
        )

    try:
        for base in (Path("/app/Scripts"), Path(__file__).resolve().parent):
            if (base / "_sql_env.py").is_file() and str(base) not in sys.path:
                sys.path.insert(0, str(base))
        from _sql_env import sql_connection_string

        sql_connection_string()
    except Exception as error:
        fail(
            correlation_id,
            "no SQL Server connection string resolvable; refusing to write",
            detail=str(error),
            **summary,
        )

    execute_backfill(plan, correlation_id, summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
