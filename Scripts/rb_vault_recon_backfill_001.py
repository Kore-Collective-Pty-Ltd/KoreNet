#!/usr/bin/env python3
# W19-COMPLETED truthNote: "status": "COMPLETED" literals migrated per
# W18-BOOL-CLAIMS section10 - local bookkeeping/infra records relabelled
# COMPLETED_LOCAL, unevidenced money-rail claims UNCONFIRMED, and
# records superseded by an in-file NOT_PERFORMED sweep set to
# NOT_PERFORMED. Same-file status consumers updated atomically; labels
# assert local completion or unconfirmed rail state only.

"""RB-VAULT-RECON-BACKFILL-001 — insert vaults missing from fabric.Vaults, zero balance, insert-only.

The vault set is the sealed manifest config/vaults/vault-recon-backfill.v1.json (reconciled from
korenetprog Postgres, the postgres-0 snapshot and KoreNetProd vault registries). Existing
fabric.Vaults rows are authoritative and are never read for update or modified. Every inserted
vault starts at Balance 0; the source balance is kept only as an unverified claim in AuditTrail.
This runbook moves no money and creates no non-zero balance.
"""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re
import sys
from datetime import datetime, timezone
from typing import Any

for _d in [*pathlib.Path(__file__).resolve().parents, pathlib.Path.cwd()]:
    if (_d / "Scripts" / "_sql_env.py").exists():
        sys.path.insert(0, str(_d / "Scripts"))
        break
from _sql_env import connect as _sql_connect  # noqa: E402
from _sql_env import try_sql_connection_string as _sql_connstr_opt

RUNBOOK_ID = "RB-VAULT-RECON-BACKFILL-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "BACKFILL_MISSING_VAULTS_ZERO_BALANCE"
REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
MANIFEST_PATH = REPO_ROOT / "config" / "vaults" / "vault-recon-backfill.v1.json"
ID_SHAPE = re.compile(r"^[A-Za-z0-9_.:-]{1,200}$")
VALID_VAULT_TYPES = {0, 1, 2, 3, 4, 5, 6, 7}
ALLOWED_PARAMETERS = {"executionIntentObject", "manifestSha256", "execute"}

EXISTS_SQL = "SELECT COUNT(*) FROM fabric.Vaults WITH (UPDLOCK, HOLDLOCK) WHERE Id = ?"
PREEXISTING_FINGERPRINT_SQL = """
SELECT COUNT(*), CHECKSUM_AGG(BINARY_CHECKSUM(Id, Balance, Currency, VaultType, IsLocked, OwnerId, LastModified))
  FROM fabric.Vaults WITH (HOLDLOCK)
"""
INSERT_VAULT_SQL = """
INSERT INTO fabric.Vaults (
    Id, Balance, EncryptedOwnerId, VaultType, IsPayLockXVault, MultiSigThreshold, AuthorizedSigners,
    WeeklyLimit, DailyLimit, PerTxLimit, CallableInsuranceBondId, Jurisdiction, RegulatoryComplianceLevel,
    CreatedAt, LastModified, AuditTrail, IsLocked, Currency, VaultName, PairedWallets, IssuedCards, OwnerId,
    OrganizationType, EnableInfinityFeatures, EnableDrawdownManagement, EnableImmediateSettlement, Custodian,
    IntegrationTags, SecondaryCustodians, JointOwners, OwnershipTier, OwnershipEvidenceRef)
SELECT ?, 0, '', ?, ?, 1, '[]', 0, 0, 0, NULL, NULL, 'RECON_BACKFILL_UNVERIFIED',
       SYSUTCDATETIME(), SYSUTCDATETIME(), ?, 0, ?, ?, '[]', '[]', ?,
       0, 0, 0, 0, '', ?, '[]', '[]', 0, ''
 WHERE NOT EXISTS (SELECT 1 FROM fabric.Vaults WITH (UPDLOCK, HOLDLOCK) WHERE Id = ?)
"""
INSERT_BALANCE_SQL = """
INSERT INTO fabric.VaultBalances (VaultId, Currency, AvailableBalance, ReservedBalance, UpdatedAt)
SELECT ?, ?, 0, 0, SYSUTCDATETIME()
 WHERE NOT EXISTS (SELECT 1 FROM fabric.VaultBalances WITH (UPDLOCK, HOLDLOCK) WHERE VaultId = ?)
"""
VERIFY_INSERTED_SQL = """
SELECT v.Balance, v.IsLocked, (SELECT COUNT(*) FROM fabric.VaultBalances b
                                WHERE b.VaultId = v.Id AND (b.AvailableBalance <> 0 OR b.ReservedBalance <> 0))
  FROM fabric.Vaults v WHERE v.Id = ?
"""


class RunbookFailure(Exception):
    def __init__(self, reason: str, **extra: Any) -> None:
        super().__init__(reason)
        self.reason = reason
        self.extra = extra


def emit(status: str, correlation_id: str, reason: str, **extra: Any) -> None:
    print(
        json.dumps(
            {
                "eventType": "vault.recon.backfill",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "createsNonZeroBalance": False,
                **extra,
            },
            indent=2,
            default=str,
        )
    )


def vaults_sha256(vaults: list[dict[str, Any]]) -> str:
    return hashlib.sha256(
        json.dumps(vaults, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def load_manifest(path: pathlib.Path = MANIFEST_PATH) -> dict[str, Any]:
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RunbookFailure("manifest unreadable", error=str(exc)) from exc
    vaults = manifest.get("vaults")
    if (
        manifest.get("runbookId") != RUNBOOK_ID
        or not isinstance(vaults, list)
        or not vaults
    ):
        raise RunbookFailure("manifest is not bound to this runbook or is empty")
    if vaults_sha256(vaults) != manifest.get("vaultsSha256"):
        raise RunbookFailure("manifest vaults do not match their sealed vaultsSha256")
    seen: set[str] = set()
    for entry in vaults:
        vid = entry.get("id")
        if not isinstance(vid, str) or not ID_SHAPE.match(vid):
            raise RunbookFailure("manifest vault id is not usable", vaultId=vid)
        if vid.lower() in seen:
            raise RunbookFailure("manifest contains a duplicate vault id", vaultId=vid)
        seen.add(vid.lower())
        if entry.get("vaultType") not in VALID_VAULT_TYPES:
            raise RunbookFailure(
                "manifest vault type is not a VaultType enum value", vaultId=vid
            )
        if not isinstance(entry.get("currency"), str) or not entry["currency"]:
            raise RunbookFailure("manifest vault currency is missing", vaultId=vid)
    return manifest


def validate_gate(parameters: dict[str, Any], manifest: dict[str, Any]) -> bool:
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        raise RunbookFailure("runbook id mismatch")
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        raise RunbookFailure("confirmation phrase mismatch")
    unknown = set(parameters) - ALLOWED_PARAMETERS
    if unknown:
        raise RunbookFailure("unknown parameters", parameters=sorted(unknown))
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict) or intent != {
        "runbookId": RUNBOOK_ID,
        "requestedAction": REQUESTED_ACTION,
        "movesMoney": False,
    }:
        raise RunbookFailure("execution intent mismatch")
    if parameters.get("manifestSha256") != manifest["vaultsSha256"]:
        raise RunbookFailure("manifestSha256 does not match the shipped manifest")
    execute = parameters.get("execute", False)
    if not isinstance(execute, bool):
        raise RunbookFailure("execute must be a boolean")
    return execute


def audit_trail(entry: dict[str, Any], correlation_id: str, manifest_sha: str) -> str:
    return json.dumps(
        {
            "event": "VAULT_RECON_BACKFILLED_ZERO_BALANCE",
            "runbookId": RUNBOOK_ID,
            "correlationId": correlation_id,
            "manifestSha256": manifest_sha,
            "source": entry.get("source"),
            "sourceKey": entry.get("sourceKey"),
            "alsoSeenIn": entry.get("alsoSeenIn") or [],
            "originalType": entry.get("originalType"),
            "sourceBalanceClaim": entry.get("sourceBalanceClaim"),
            "sourceBalanceClaimStatus": "UNVERIFIED_NOT_CREDITED",
        },
        separators=(",", ":"),
    )


def integration_tags(entry: dict[str, Any]) -> str:
    tags = ["recon-backfill", "zero-balance"]
    if entry.get("sourceBalanceClaim") not in (None, "", "0", "0.0"):
        tags.append("unverified-balance-claim")
    if entry["currency"] == "XXX":
        tags.append("quarantined-currency")
    return json.dumps(tags)


def run(
    connection, manifest: dict[str, Any], execute: bool, correlation_id: str
) -> dict[str, Any]:
    vaults = manifest["vaults"]
    manifest_sha = manifest["vaultsSha256"]
    cursor = connection.cursor()
    cursor.execute("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
    cursor.execute(PREEXISTING_FINGERPRINT_SQL)
    count_before, fingerprint_before = cursor.fetchone()
    missing, present = [], []
    for entry in vaults:
        cursor.execute(EXISTS_SQL, (entry["id"],))
        (missing if cursor.fetchone()[0] == 0 else present).append(entry["id"])
    plan = {
        "manifestSha256": manifest_sha,
        "manifestVaults": len(vaults),
        "wouldInsert": len(missing),
        "alreadyPresent": len(present),
        "insertIds": missing,
        "alreadyPresentIds": present,
    }
    if not execute:
        connection.rollback()
        return {"status": "DRY_RUN" if missing else "NO_CHANGE", **plan}
    if not missing:
        connection.rollback()
        return {"status": "NO_CHANGE", **plan}

    by_id = {e["id"]: e for e in vaults}
    inserted, balance_rows = [], 0
    for vid in missing:
        entry = by_id[vid]
        cursor.execute(
            INSERT_VAULT_SQL,
            (
                vid,
                entry["vaultType"],
                entry.get("isPayLockXVault") is True,
                audit_trail(entry, correlation_id, manifest_sha),
                entry["currency"],
                entry["vaultName"][:255],
                (entry.get("ownerId") or "")[:255],
                integration_tags(entry),
                vid,
            ),
        )
        if cursor.rowcount != 1:
            raise RunbookFailure(
                "vault insert did not affect exactly one row",
                vaultId=vid,
                rowcount=cursor.rowcount,
            )
        inserted.append(vid)
        cursor.execute(INSERT_BALANCE_SQL, (vid, entry["currency"], vid))
        balance_rows += max(cursor.rowcount, 0)

    for vid in inserted:
        cursor.execute(VERIFY_INSERTED_SQL, (vid,))
        row = cursor.fetchone()
        if row is None or row[0] != 0 or row[2] != 0:
            raise RunbookFailure(
                "inserted vault is missing or has a non-zero balance", vaultId=vid
            )
    cursor.execute("SELECT COUNT(*) FROM fabric.Vaults")
    count_after = cursor.fetchone()[0]
    if count_after != count_before + len(inserted):
        raise RunbookFailure(
            "vault count delta does not equal inserted rows",
            countBefore=count_before,
            countAfter=count_after,
            inserted=len(inserted),
        )
    placeholders = ",".join("?" for _ in inserted)
    cursor.execute(
        f"SELECT CHECKSUM_AGG(BINARY_CHECKSUM(Id, Balance, Currency, VaultType, IsLocked, OwnerId, LastModified)) "
        f"FROM fabric.Vaults WHERE Id NOT IN ({placeholders})",
        tuple(inserted),
    )
    if cursor.fetchone()[0] != fingerprint_before:
        raise RunbookFailure(
            "pre-existing fabric.Vaults rows changed during the backfill"
        )
    connection.commit()
    return {
        "status": "COMPLETED_LOCAL",
        **plan,
        "inserted": len(inserted),
        "insertedIds": inserted,
        "insertedBalanceRows": balance_rows,
        "countBefore": count_before,
        "countAfter": count_after,
    }


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "missing")
    try:
        try:
            parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
        except json.JSONDecodeError as exc:
            raise RunbookFailure("invalid runbook parameters", error=str(exc)) from exc
        if not isinstance(parameters, dict):
            raise RunbookFailure("runbook parameters must be an object")
        manifest = load_manifest()
        execute = validate_gate(parameters, manifest)
        connection_string = _sql_connstr_opt("KORENET_SQL_CONNECTION_STRING")
        if not connection_string:
            raise RunbookFailure("KORENET_SQL_CONNECTION_STRING is required")
        connection = _sql_connect(connection_string)
        try:
            result = run(connection, manifest, execute, correlation_id)
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
    except RunbookFailure as exc:
        emit("FAILED", correlation_id, exc.reason, **exc.extra)
        return 1
    except (
        Exception
    ) as exc:  # unexpected database or driver error: report, never swallow
        emit(
            "FAILED",
            correlation_id,
            "unexpected error; transaction rolled back",
            error=f"{type(exc).__name__}: {exc}",
        )
        return 1
    status = result.pop("status")
    emit(
        status,
        correlation_id,
        {
            "DRY_RUN": "backfill plan generated",
            "NO_CHANGE": "all manifest vaults already present",
            "COMPLETED": "vault backfill committed",
            "COMPLETED_LOCAL": "vault backfill committed",
        }[status],
        **result,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
