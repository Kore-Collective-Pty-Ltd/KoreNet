"""Tests for RB-VAULT-OWNERSHIP-BACKFILL-001."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

MODULE_PATH = Path(__file__).resolve().parents[2] / "Scripts" / \
    "rb_vault_ownership_backfill_001.py"

spec = importlib.util.spec_from_file_location("rb_vault_ownership_backfill", MODULE_PATH)
assert spec and spec.loader
rb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rb)


def test_runbook_identity_matches_confirmation_phrase():
    assert rb.RUNBOOK_ID == "RB-VAULT-OWNERSHIP-BACKFILL-001"
    assert rb.EXPECTED_PHRASE == f"CONFIRM RUNBOOK EXECUTION: {rb.RUNBOOK_ID}"


def test_balance_and_lock_columns_are_immutable():
    for column in ("Balance", "Currency", "IsLocked", "AuthorizedSigners",
                   "MultiSigThreshold", "WeeklyLimit", "DailyLimit",
                   "PerTxLimit", "EncryptedOwnerId"):
        assert column in rb.IMMUTABLE_COLUMNS
        assert column not in rb.OWNERSHIP_COLUMNS


@pytest.mark.parametrize("slug", [
    "system", "korenet-sovereign", "korenet-master", "korenet-treasury",
    "korenet", "standard", "exchange", "crypto", "fiat", "mirror",
    "institutional", "eternal-dragon-kingdom",
    "Kore Society Sovereign DAO Cooperative",
])
def test_platform_slugs_resolve_to_operating_entity_without_custodian(slug):
    owner, custodian, _ = rb.resolve_slug(slug)
    assert owner == rb.KORE_COLLECTIVE
    assert custodian == ""


@pytest.mark.parametrize("slug,expected", [
    ("fnb", "First National Bank"),
    ("investec-nostro", "Investec Bank Limited"),
    ("boc-hk", "Bank of China (Hong Kong)"),
])
def test_bank_slugs_move_to_custodian(slug, expected):
    owner, custodian, _ = rb.resolve_slug(slug)
    assert owner == rb.KORE_COLLECTIVE
    assert custodian == expected


@pytest.mark.parametrize("slug", ["bryan-maiden", "bw-maiden", "BW Maiden"])
def test_bryan_maiden_variants_resolve_to_one_custodian(slug):
    owner, custodian, _ = rb.resolve_slug(slug)
    assert owner == rb.KORE_COLLECTIVE
    assert custodian == rb.CUSTODIAN_PRIMARY


def test_vector_zulu_is_custodian_never_owner():
    owner, custodian, _ = rb.resolve_slug("vector-zulu")
    assert owner == rb.KORE_COLLECTIVE
    assert custodian == "Vector Zulu"


def test_unrecognised_name_moves_to_custodian_and_never_stays_owner():
    owner, custodian, _ = rb.resolve_slug("Mr NB Mgoza")
    assert owner == rb.KORE_COLLECTIVE
    assert custodian == "Mr NB Mgoza"


@pytest.mark.parametrize("blank", ["", "(blank)", "none", "null", "-"])
def test_blank_owner_placeholders_do_not_become_a_custodian(blank):
    owner, custodian, _ = rb.resolve_slug(blank)
    assert owner == rb.KORE_COLLECTIVE
    assert custodian == ""


def test_infinity_vault_carries_joint_owner_and_both_custodians():
    row = rb.plan_row("VLT-1", "InfinityVault", "", phase2_enabled=False)
    assert row["OwnerId"] == rb.FOUR_ONE_SEVEN
    assert row["JointOwners"] == [rb.JULIUS]
    assert row["Custodian"] == rb.CUSTODIAN_PRIMARY
    assert row["SecondaryCustodians"] == [rb.CUSTODIAN_SECONDARY]
    assert row["OwnershipEvidenceRef"] == rb.EVIDENCE_INVESTEC


def test_foundation_account_has_no_joint_owner():
    row = rb.plan_row("VLT-2", "InfinityFoundationAccount", "", phase2_enabled=False)
    assert row["OwnerId"] == rb.FOUR_ONE_SEVEN
    assert row["JointOwners"] == []
    assert row["OwnershipEvidenceRef"] == rb.EVIDENCE_NPO


def test_phase2_rows_are_skipped_unless_slug_resolution_enabled():
    assert rb.plan_row("VLT-3", "Unassigned", "system", phase2_enabled=False) is None
    enabled = rb.plan_row("VLT-3", "Unassigned", "system", phase2_enabled=True)
    assert enabled["OwnerId"] == rb.KORE_COLLECTIVE


def test_phase2_rows_never_claim_evidence():
    row = rb.plan_row("VLT-4", "SystemInternal", "korenet-master", phase2_enabled=True)
    assert row["phase"] == "SLUG_RESOLUTION"
    assert row["OwnershipEvidenceRef"] == ""


def test_verify_plan_rejects_owner_that_is_not_a_registered_entity():
    plan = [{"vaultId": "VLT-5", "phase": "SLUG_RESOLUTION",
             "OwnerId": "vector-zulu", "OwnershipEvidenceRef": ""}]
    with pytest.raises(SystemExit):
        rb.verify_plan(plan, "corr-1")


def test_verify_plan_rejects_phase1_row_without_evidence():
    plan = [{"vaultId": "VLT-6", "phase": "EVIDENCED_TIERS",
             "OwnerId": rb.FOUR_ONE_SEVEN, "OwnershipEvidenceRef": ""}]
    with pytest.raises(SystemExit):
        rb.verify_plan(plan, "corr-2")


def test_verify_plan_accepts_a_well_formed_plan():
    plan = [
        {"vaultId": "VLT-7", "phase": "EVIDENCED_TIERS",
         "OwnerId": rb.FOUR_ONE_SEVEN, "OwnershipEvidenceRef": rb.EVIDENCE_NPO},
        {"vaultId": "VLT-8", "phase": "SLUG_RESOLUTION",
         "OwnerId": rb.KORE_COLLECTIVE, "OwnershipEvidenceRef": ""},
    ]
    rb.verify_plan(plan, "corr-3")


def test_build_plan_deduplicates_repeated_vault_ids():
    records = [
        {"vaultId": "VLT-9", "ownerNow": "system", "tier": "Unassigned"},
        {"vaultId": "VLT-9", "ownerNow": "system", "tier": "Unassigned"},
    ]
    assert len(rb.build_plan(records, phase2=True)) == 1


def test_execution_intent_action_is_pinned():
    intent = {"runbookId": rb.RUNBOOK_ID, "requestedAction": rb.REQUESTED_ACTION}
    assert json.loads(json.dumps(intent))["requestedAction"] == \
        "BACKFILL_VAULT_OWNERSHIP_AND_CUSTODY"


class FakeCursor:
    """Minimal cursor stub driven by a queue of scripted results."""

    def __init__(self, results):
        self.results = list(results)
        self.executed = []
        self.rowcount = 1

    def execute(self, sql, params=None):
        self.executed.append((" ".join(sql.split()), params))

    def fetchone(self):
        return self.results.pop(0)

    def fetchall(self):
        return self.results.pop(0)


def test_checksum_sql_covers_every_immutable_column():
    for column in rb.IMMUTABLE_COLUMNS:
        assert f'"{column}"' in rb.IMMUTABLE_CHECKSUM_SQL


def test_checksum_sql_never_reads_a_mutable_ownership_column():
    for column in ("OwnerId", "JointOwners", "Custodian", "OwnershipEvidenceRef"):
        assert f'"{column}"' not in rb.IMMUTABLE_CHECKSUM_SQL


def test_schema_check_fails_when_ownership_migration_missing():
    cursor = FakeCursor([[("Id",), ("Balance",)]])
    with pytest.raises(SystemExit):
        rb.assert_schema_ready(cursor, "corr-a")


def test_schema_check_fails_when_snapshot_table_missing():
    columns = [(name,) for name in rb.OWNERSHIP_COLUMNS]
    cursor = FakeCursor([columns, (None,)])
    with pytest.raises(SystemExit):
        rb.assert_schema_ready(cursor, "corr-b")


def test_schema_check_passes_when_both_migrations_applied():
    columns = [(name,) for name in rb.OWNERSHIP_COLUMNS]
    cursor = FakeCursor([columns, ('"VaultOwnershipSnapshots"',)])
    rb.assert_schema_ready(cursor, "corr-c")


def _plan():
    return [{"vaultId": "VLT-1", "phase": "SLUG_RESOLUTION", "tier": "Unassigned",
             "OwnerId": rb.KORE_COLLECTIVE, "JointOwners": [], "Custodian": "",
             "SecondaryCustodians": [], "OwnershipTier": 0,
             "OwnershipEvidenceRef": "", "basis": "slug resolution: test"}]


def test_verify_after_write_rejects_immutable_checksum_drift():
    cursor = FakeCursor([("checksum-after",)])
    with pytest.raises(RuntimeError, match="immutable column checksum changed"):
        rb.verify_after_write(cursor, _plan(), "corr-d", "checksum-before", 10)


def test_verify_after_write_rejects_row_count_change():
    cursor = FakeCursor([("same",), (11,)])
    with pytest.raises(RuntimeError, match="row count changed"):
        rb.verify_after_write(cursor, _plan(), "corr-e", "same", 10)


def test_verify_after_write_rejects_empty_owner_or_audit_trail():
    cursor = FakeCursor([("same",), (10,), (1,)])
    with pytest.raises(RuntimeError, match="empty OwnerId or AuditTrail"):
        rb.verify_after_write(cursor, _plan(), "corr-f", "same", 10)


def test_verify_after_write_rejects_unregistered_owner():
    cursor = FakeCursor([("same",), (10,), (0,), (1,)])
    with pytest.raises(RuntimeError, match="not a registered legal entity"):
        rb.verify_after_write(cursor, _plan(), "corr-g", "same", 10)


def test_verify_after_write_passes_a_clean_run():
    cursor = FakeCursor([("same",), (10,), (0,), (0,)])
    rb.verify_after_write(cursor, _plan(), "corr-h", "same", 10)


def test_apply_plan_never_writes_an_immutable_column():
    cursor = FakeCursor([])
    rb.apply_plan(cursor, _plan(), "corr-i")
    statement = cursor.executed[0][0]
    assert statement.startswith('UPDATE "Vaults" SET')
    for column in rb.IMMUTABLE_COLUMNS:
        assert f'"{column}" =' not in statement


def test_apply_plan_appends_rather_than_replaces_audit_trail():
    cursor = FakeCursor([])
    rb.apply_plan(cursor, _plan(), "corr-j")
    assert 'concat_ws' in cursor.executed[0][0]


def test_snapshot_is_captured_before_any_update():
    cursor = FakeCursor([])
    rb.capture_snapshot(cursor, _plan(), "11111111-1111-1111-1111-111111111111", "sum")
    assert cursor.executed[0][0].startswith(
        'INSERT INTO "VaultOwnershipSnapshots"')
