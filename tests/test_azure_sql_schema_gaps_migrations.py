"""Static checks for the azure-sql-schema-gaps remediation migrations.

No database is touched. Each new ``db/azure-sql`` file must be re-runnable:
every batch is an ``IF``-guarded statement (``OBJECT_ID(...) IS NULL`` for
creates; ``COL_LENGTH`` + ``sys.columns`` NOT-NULL/no-default probes for
DEFAULT constraints), so applying it twice changes nothing. The tests also
pin the evidence-bound content: 186 only adds defaults to columns the model
declares NOT NULL and never touches the vault-limit CHECK policy; 187 is the
exact dc17 translation of the PostgreSQL governance-pool tables; and no
``db/azure-sql`` file authors DDL for ``ledger.accounts`` (owned solely by the
KoreNetSqlDbContext EF migrations).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
AZURE_SQL = REPO / "db" / "azure-sql"
VAULT_DEFAULTS = AZURE_SQL / "186_fabric_vaults_defaults.sql"
GOVERNANCE_POOLS = AZURE_SQL / "187_fabric_governance_pools.sql"
NEW_MIGRATIONS = (VAULT_DEFAULTS, GOVERNANCE_POOLS)
MODEL_FABRIC = AZURE_SQL / "_model_fabric.sql"
DC17 = REPO / "migrations-sql" / "dc17-governance-tables.sql"

_GO = re.compile(r"(?im)^\s*GO\s*$")
_PG_ISMS = re.compile(
    r"\bSERIAL\b|\bBIGSERIAL\b|\bTIMESTAMPTZ\b|\bNOW\(\)|::|\bIF NOT EXISTS\s+\w+\s*\(|"
    r"\bON CONFLICT\b|\bRETURNING\b|\btext\[\]|\bboolean\b|\bFALSE\b|\bTRUE\b|\"",
    re.I,
)


def _strip_comments(sql: str) -> str:
    return "\n".join(
        line for line in sql.splitlines() if not line.lstrip().startswith("--")
    )


def _batches(path: Path) -> list[str]:
    body = _strip_comments(path.read_text(encoding="utf-8-sig"))
    return [b.strip() for b in _GO.split(body) if b.strip()]


@pytest.mark.parametrize("path", NEW_MIGRATIONS, ids=lambda p: p.name)
def test_every_batch_is_idempotency_guarded(path: Path) -> None:
    batches = _batches(path)
    assert batches, f"{path.name} has no statements"
    for batch in batches:
        assert batch.upper().startswith(
            "IF "
        ), f"unguarded batch in {path.name}: {batch[:80]}"
        if re.search(r"\bCREATE\s+TABLE\b", batch, re.I):
            assert re.match(
                r"IF\s+OBJECT_ID\(N'[\w.]+',\s*N'U'\)\s+IS\s+NULL\s", batch, re.I
            ), batch[:120]
        elif re.search(r"\bADD\s+CONSTRAINT\b.*\bDEFAULT\b", batch, re.I | re.S):
            assert "COL_LENGTH(" in batch and "default_object_id = 0" in batch, batch[
                :120
            ]
            assert "is_nullable = 0" in batch, batch[:120]
        else:
            pytest.fail(f"{path.name}: unexpected statement kind: {batch[:120]}")


@pytest.mark.parametrize("path", NEW_MIGRATIONS, ids=lambda p: p.name)
def test_no_postgres_constructs_or_destructive_ddl(path: Path) -> None:
    body = _strip_comments(path.read_text(encoding="utf-8-sig"))
    assert not _PG_ISMS.search(body), f"PostgreSQL construct in {path.name}"
    for forbidden in (
        r"\bDROP\b",
        r"\bUPDATE\b",
        r"\bDELETE\b",
        r"\bINSERT\b",
        r"\bTRUNCATE\b",
        r"\bALTER\s+COLUMN\b",
        r"\bCHECK\b",
    ):
        assert not re.search(forbidden, body, re.I), f"{forbidden} in {path.name}"


def _model_vault_columns() -> dict[str, str]:
    text = MODEL_FABRIC.read_text(encoding="utf-8-sig")
    match = re.search(r"CREATE TABLE \[fabric\]\.\[Vaults\] \((.*?)\n\);", text, re.S)
    assert match, "fabric.Vaults missing from _model_fabric.sql"
    return {
        m.group(1): m.group(2)
        for m in re.finditer(r"^\s*\[(\w+)\]\s+([^,\n]+)", match.group(1), re.M)
    }


EXPECTED_VAULT_DEFAULTS = {
    # column -> default expression (each is the PG default cited in 186's header)
    "EnableInfinityFeatures": "CAST(0 AS bit)",
    "EnableDrawdownManagement": "CAST(0 AS bit)",
    "EnableImmediateSettlement": "CAST(0 AS bit)",
    "Custodian": "N''",
    "SecondaryCustodians": "N'[]'",
    "JointOwners": "N'[]'",
    "OwnershipTier": "0",
    "OwnershipEvidenceRef": "N''",
    "EncryptedOwnerId": "N''",
    "CallableInsuranceBondId": "N''",
}


def test_vault_defaults_are_exactly_the_evidenced_set() -> None:
    body = _strip_comments(VAULT_DEFAULTS.read_text(encoding="utf-8"))
    found = {
        m.group(2): m.group(1)
        for m in re.finditer(r"DEFAULT \((.+?)\) FOR \[(\w+)\];", body)
    }
    assert found == EXPECTED_VAULT_DEFAULTS
    model = _model_vault_columns()
    for column in found:
        assert column in model, f"{column} not in fabric.Vaults model"
        assert "NOT NULL" in model[column], f"{column} is nullable in the model"
    for name in ("SecondaryCustodians", "JointOwners"):
        # the model snapshot already carries these defaults: same value
        assert "DEFAULT ('[]')" in model[name]
    # every default names the column it is bound to, once
    names = re.findall(r"ADD CONSTRAINT \[(DF_Vaults_\w+)\]", body)
    assert sorted(names) == sorted(f"DF_Vaults_{c}" for c in EXPECTED_VAULT_DEFAULTS)


def test_vault_limit_check_policy_is_not_altered() -> None:
    body = _strip_comments(VAULT_DEFAULTS.read_text(encoding="utf-8"))
    for column in ("WeeklyLimit", "DailyLimit", "PerTxLimit", "Balance", "IsLocked"):
        assert f"[{column}]" not in body, f"{column} must not be defaulted or altered"
    assert "CK_Vault_Limits_Positive" not in body


def test_governance_pools_match_dc17_translation() -> None:
    if not DC17.is_file():
        pytest.skip(
            "migrations-sql/dc17-governance-tables.sql not present in this checkout"
        )
    dc17 = [
        b.strip()
        for b in _GO.split(_strip_comments(DC17.read_text(encoding="utf-8-sig")))
    ]
    wanted = {"liquidity_pools", "reserve_pools", "vault_reserve_backing"}
    reference = [
        b
        for b in dc17
        if (m := re.search(r"CREATE TABLE fabric\.(\w+)", b)) and m.group(1) in wanted
    ]
    assert len(reference) == 3
    assert _batches(GOVERNANCE_POOLS) == reference
    for batch in _batches(GOVERNANCE_POOLS):
        assert re.search(
            r"\bnumeric\(28,8\)", batch
        ), "pool amounts must stay exact numeric(28,8)"
        assert not re.search(r"\b(float|real|money)\b", batch, re.I)


def test_ledger_accounts_has_a_single_ddl_author() -> None:
    # src/KoreNet.AzureSql/KoreNetSqlDbContext.cs: "One DDL author per object ...
    # Nothing else may issue DDL against these tables." ledger.accounts is created by
    # migration 20260921030150_LedgerDoubleEntryJournal; a hand-SQL copy would collide
    # with it on a greenfield `database update`.
    pattern = re.compile(r"CREATE\s+TABLE\s+\[?ledger\]?\.\[?accounts\]?\s*\(", re.I)
    offenders = [
        p.name
        for p in AZURE_SQL.glob("*.sql")
        if pattern.search(
            _strip_comments(p.read_text(encoding="utf-8-sig", errors="replace"))
        )
    ]
    assert offenders == []
