"""Tests for RB-VAULT-OWNERSHIP-BACKFILL-001."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

MODULE_PATH = (
    Path(__file__).resolve().parents[2]
    / "Scripts"
    / "rb_vault_ownership_backfill_001.py"
)

spec = importlib.util.spec_from_file_location(
    "rb_vault_ownership_backfill", MODULE_PATH
)
assert spec and spec.loader
rb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rb)


def test_runbook_identity_matches_confirmation_phrase():
    assert rb.RUNBOOK_ID == "RB-VAULT-OWNERSHIP-BACKFILL-001"
    assert rb.EXPECTED_PHRASE == f"CONFIRM RUNBOOK EXECUTION: {rb.RUNBOOK_ID}"


def test_balance_and_lock_columns_are_immutable():
    for column in (
        "Balance",
        "Currency",
        "IsLocked",
        "AuthorizedSigners",
        "MultiSigThreshold",
        "WeeklyLimit",
        "DailyLimit",
        "PerTxLimit",
        "EncryptedOwnerId",
    ):
        assert column in rb.IMMUTABLE_COLUMNS
        assert column not in rb.OWNERSHIP_COLUMNS


@pytest.mark.parametrize(
    "slug",
    [
        "system",
        "korenet-sovereign",
        "korenet-master",
        "korenet-treasury",
        "korenet",
        "standard",
        "exchange",
        "crypto",
        "fiat",
        "mirror",
        "institutional",
        "eternal-dragon-kingdom",
        "Kore Society Sovereign DAO Cooperative",
    ],
)
def test_platform_slugs_resolve_to_operating_entity_without_custodian(slug):
    owner, custodian, _ = rb.resolve_slug(slug)
    assert owner == rb.KORE_COLLECTIVE
    assert custodian == ""


@pytest.mark.parametrize(
    "slug,expected",
    [
        ("fnb", "First National Bank"),
        ("investec-nostro", "Investec Bank Limited"),
        ("boc-hk", "Bank of China (Hong Kong)"),
    ],
)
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


def test_infinity_vault_is_entity_owned_with_custodians_retained():
    """Owner directive 2026-11-19: ALL vaults are owned by Kore Collective Pty
    Ltd. The 4one7/NPO instruments evidence the foundation's own title, not
    Kore Collective's, so no OwnershipEvidenceRef is written; custodians are
    retained."""
    row = rb.plan_row("VLT-1", "InfinityVault", "", phase2_enabled=True)
    assert row["OwnerId"] == rb.KORE_COLLECTIVE
    assert row["JointOwners"] == []
    assert row["Custodian"] == rb.CUSTODIAN_PRIMARY
    assert row["SecondaryCustodians"] == [rb.CUSTODIAN_SECONDARY]
    assert row["phase"] == "ENTITY_LEVEL"
    assert row["OwnershipEvidenceRef"] == ""


def test_foundation_account_is_entity_owned_without_a_custodian():
    row = rb.plan_row("VLT-2", "InfinityFoundationAccount", "", phase2_enabled=True)
    assert row["OwnerId"] == rb.KORE_COLLECTIVE
    assert row["JointOwners"] == []
    assert row["Custodian"] == ""
    assert row["phase"] == "ENTITY_LEVEL"
    assert row["OwnershipEvidenceRef"] == ""


def test_entity_tiers_are_gated_behind_the_slug_resolution_opt_in():
    """Entity-level rows are unevidenced, so they are written only under the
    same include-slug-resolution gate as phase 2."""
    assert rb.plan_row("VLT-1", "InfinityVault", "", phase2_enabled=False) is None
    assert (
        rb.plan_row("VLT-2", "InfinityFoundationAccount", "", phase2_enabled=False)
        is None
    )


def test_phase2_rows_are_skipped_unless_slug_resolution_enabled():
    assert rb.plan_row("VLT-3", "Unassigned", "system", phase2_enabled=False) is None
    enabled = rb.plan_row("VLT-3", "Unassigned", "system", phase2_enabled=True)
    assert enabled["OwnerId"] == rb.KORE_COLLECTIVE


def test_phase2_rows_never_claim_evidence():
    row = rb.plan_row("VLT-4", "SystemInternal", "korenet-master", phase2_enabled=True)
    assert row["phase"] == "SLUG_RESOLUTION"
    assert row["OwnershipEvidenceRef"] == ""


def test_verify_plan_rejects_owner_that_is_not_a_registered_entity():
    plan = [
        {
            "vaultId": "VLT-5",
            "phase": "SLUG_RESOLUTION",
            "OwnerId": "vector-zulu",
            "OwnershipEvidenceRef": "",
        }
    ]
    with pytest.raises(SystemExit):
        rb.verify_plan(plan, "corr-1")


def test_verify_plan_rejects_phase1_row_without_evidence():
    plan = [
        {
            "vaultId": "VLT-6",
            "phase": "EVIDENCED_TIERS",
            "OwnerId": rb.FOUR_ONE_SEVEN,
            "OwnershipEvidenceRef": "",
        }
    ]
    with pytest.raises(SystemExit):
        rb.verify_plan(plan, "corr-2")


def test_verify_plan_accepts_a_well_formed_plan():
    plan = [
        {
            "vaultId": "VLT-7",
            "phase": "EVIDENCED_TIERS",
            "OwnerId": rb.FOUR_ONE_SEVEN,
            "OwnershipEvidenceRef": rb.EVIDENCE_NPO,
        },
        {
            "vaultId": "VLT-8",
            "phase": "SLUG_RESOLUTION",
            "OwnerId": rb.KORE_COLLECTIVE,
            "OwnershipEvidenceRef": "",
        },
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
    assert (
        json.loads(json.dumps(intent))["requestedAction"]
        == "BACKFILL_VAULT_OWNERSHIP_AND_CUSTODY"
    )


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


def _checksum_sql():
    cursor = FakeCursor([[]])
    rb.immutable_checksum(cursor)
    return cursor.executed[0][0]


def test_checksum_sql_covers_every_immutable_column():
    sql = _checksum_sql()
    for column in rb.IMMUTABLE_COLUMNS:
        assert f'"{column}"' in sql


def test_checksum_sql_never_reads_a_mutable_ownership_column():
    sql = _checksum_sql()
    for column in ("OwnerId", "JointOwners", "Custodian", "OwnershipEvidenceRef"):
        assert f'"{column}"' not in sql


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
    return [
        {
            "vaultId": "VLT-1",
            "phase": "SLUG_RESOLUTION",
            "tier": "Unassigned",
            "OwnerId": rb.KORE_COLLECTIVE,
            "JointOwners": [],
            "Custodian": "",
            "SecondaryCustodians": [],
            "OwnershipTier": 0,
            "OwnershipEvidenceRef": "",
            "basis": "slug resolution: test",
        }
    ]


IMMUTABLE_ROWS = [("VLT-1", 0, "ZAR", 0, "enc")]


def _checksum_before():
    """The post-write checksum is computed client-side over the immutable
    columns, so the before-value must come through the same function."""
    cursor = FakeCursor([list(IMMUTABLE_ROWS)])
    return rb.immutable_checksum(cursor)


def test_verify_after_write_rejects_immutable_checksum_drift():
    cursor = FakeCursor([list(IMMUTABLE_ROWS)])
    with pytest.raises(RuntimeError, match="immutable column checksum changed"):
        rb.verify_after_write(cursor, _plan(), "corr-d", "checksum-before", 10)


def test_verify_after_write_rejects_row_count_change():
    cursor = FakeCursor([list(IMMUTABLE_ROWS), (11,)])
    with pytest.raises(RuntimeError, match="row count changed"):
        rb.verify_after_write(cursor, _plan(), "corr-e", _checksum_before(), 10)


def test_verify_after_write_rejects_empty_owner_or_audit_trail():
    cursor = FakeCursor([list(IMMUTABLE_ROWS), (10,), (1,)])
    with pytest.raises(RuntimeError, match="empty OwnerId or AuditTrail"):
        rb.verify_after_write(cursor, _plan(), "corr-f", _checksum_before(), 10)


def test_verify_after_write_rejects_unregistered_owner():
    cursor = FakeCursor([list(IMMUTABLE_ROWS), (10,), (0,), (1,)])
    with pytest.raises(RuntimeError, match="not a registered legal entity"):
        rb.verify_after_write(cursor, _plan(), "corr-g", _checksum_before(), 10)


def test_verify_after_write_passes_a_clean_run():
    cursor = FakeCursor([list(IMMUTABLE_ROWS), (10,), (0,), (0,)])
    rb.verify_after_write(cursor, _plan(), "corr-h", _checksum_before(), 10)


def test_apply_plan_never_writes_an_immutable_column():
    cursor = FakeCursor([])
    rb.apply_plan(cursor, _plan(), "corr-i")
    statement = cursor.executed[0][0]
    assert statement.startswith(f"UPDATE {rb.VAULTS_TABLE} SET")
    for column in rb.IMMUTABLE_COLUMNS:
        assert f'"{column}" =' not in statement


def test_apply_plan_appends_rather_than_replaces_audit_trail():
    cursor = FakeCursor([])
    rb.apply_plan(cursor, _plan(), "corr-j")
    assert 'CONCAT(COALESCE("AuditTrail"' in cursor.executed[0][0]


def test_snapshot_is_captured_before_any_update():
    cursor = FakeCursor([])
    rb.capture_snapshot(cursor, _plan(), "11111111-1111-1111-1111-111111111111", "sum")
    assert cursor.executed[0][0].startswith(f"INSERT INTO {rb.SNAPSHOT_TABLE}")


def test_env_parameters_reads_the_executor_contract(monkeypatch):
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", '{"execute": true}')
    assert rb.env_parameters("corr-k") == {"execute": True}


def test_env_parameters_is_empty_when_unset(monkeypatch):
    monkeypatch.delenv("KORENET_RUNBOOK_PARAMETERS", raising=False)
    assert rb.env_parameters("corr-l") == {}


@pytest.mark.parametrize("raw", ["not json", '"a string"', "[1, 2]"])
def test_env_parameters_fails_closed_on_a_non_object(monkeypatch, raw):
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", raw)
    with pytest.raises(SystemExit):
        rb.env_parameters("corr-m")


def test_verified_artifact_accepts_a_matching_digest(tmp_path):
    artifact = tmp_path / "evidence.json"
    artifact.write_bytes(b"evidence")
    digest = rb.sha256_file(artifact)
    assert (
        rb.verified_artifact("corr-n", "evidenceManifest", artifact, digest) == artifact
    )


@pytest.mark.parametrize("digest", ["", "not-a-digest", "0" * 63, "z" * 64])
def test_verified_artifact_rejects_a_malformed_digest(tmp_path, digest):
    artifact = tmp_path / "evidence.json"
    artifact.write_bytes(b"evidence")
    with pytest.raises(SystemExit):
        rb.verified_artifact("corr-o", "evidenceManifest", artifact, digest)


def test_verified_artifact_rejects_a_tampered_artifact(tmp_path):
    artifact = tmp_path / "evidence.json"
    artifact.write_bytes(b"evidence")
    with pytest.raises(SystemExit):
        rb.verified_artifact("corr-p", "evidenceManifest", artifact, "0" * 64)


def test_verified_artifact_requires_the_named_artifact(tmp_path):
    with pytest.raises(SystemExit):
        rb.verified_artifact("corr-q", "evidenceManifest", None, "0" * 64)
    with pytest.raises(SystemExit):
        rb.verified_artifact(
            "corr-r", "evidenceManifest", tmp_path / "absent.json", "0" * 64
        )


def _dispatch(tmp_path, overrides=None, phrase=""):
    """Invoke the script the way the executor does: env only, no argv."""
    openpyxl = pytest.importorskip("openpyxl")
    workbook_path = tmp_path / "mapping.xlsx"
    book = openpyxl.Workbook()
    sheet = book.active
    sheet.title = "ALL_Vaults"
    sheet.append(["Vault ID", "Owner NOW", "Tier"])
    sheet.append(["VLT-INF-001", "korenet-sovereign", "InfinityVault"])
    sheet.append(["VLT-FND-001", "the-4one7-movement", "InfinityFoundationAccount"])
    sheet.append(["VLT-SYS-001", "korenet-system", "SystemInternal"])
    book.save(workbook_path)

    evidence_path = tmp_path / "evidence-manifest.json"
    evidence_path.write_text(
        json.dumps({"instruments": ["228-159 NPO"]}), encoding="utf-8"
    )

    parameters = {
        "mappingWorkbook": str(workbook_path),
        "mappingWorkbookSha256": rb.sha256_file(workbook_path),
        "evidenceManifest": str(evidence_path),
        "evidenceManifestSha256": rb.sha256_file(evidence_path),
        "executionIntentObject": {
            "runbookId": rb.RUNBOOK_ID,
            "requestedAction": rb.REQUESTED_ACTION,
        },
    }
    parameters.update(overrides or {})

    env = {
        **os.environ,
        "KORENET_RUNBOOK_ID": rb.RUNBOOK_ID,
        "KORENET_CORRELATION_ID": "corr-dispatch",
        "KORENET_CONFIRMATION_PHRASE": phrase,
        "KORENET_RUNBOOK_PARAMETERS": json.dumps(parameters),
    }
    env.pop("KORENET_PG_CONNECTION_STRING", None)

    done = subprocess.run(
        [sys.executable, str(MODULE_PATH)],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    return done, json.loads(done.stdout) if done.stdout.strip() else {}


def test_executor_dispatch_without_argv_reaches_dry_run(tmp_path):
    """Guards the defect where argparse rejected the executor's env-only call."""
    done, payload = _dispatch(tmp_path)
    assert done.returncode == 0
    assert payload["status"] == "DRY_RUN"
    assert payload["plannedWrites"] == 0
    assert payload["phase2SlugResolution"] == 0
    assert payload["phaseEntityLevelOwnerDirective"] == 0


def test_executor_dispatch_honours_slug_resolution_opt_in(tmp_path):
    _, payload = _dispatch(tmp_path, {"includeSlugResolution": True})
    assert payload["slugResolutionEnabled"] is True
    assert payload["phase2SlugResolution"] == 1
    assert payload["phaseEntityLevelOwnerDirective"] == 2
    assert payload["plannedWrites"] == 3


def test_tier_filter_restricts_the_plan(tmp_path):
    _, payload = _dispatch(
        tmp_path,
        {"tierFilter": "InfinityFoundationAccount", "includeSlugResolution": True},
    )
    assert payload["plannedWrites"] == 1
    assert payload["tierFilter"] == ["InfinityFoundationAccount"]


def test_tier_filter_rejects_a_tier_this_runbook_never_writes(tmp_path):
    done, payload = _dispatch(tmp_path, {"tierFilter": "Corporate,NoSuchTier"})
    assert done.returncode == 1
    assert payload["status"] == "FAILED"
    assert payload["unknownTiers"] == ["NoSuchTier"]


def test_execute_without_the_confirmation_phrase_writes_nothing(tmp_path):
    done, payload = _dispatch(tmp_path, {"execute": True})
    assert done.returncode == 1
    assert "confirmation phrase" in payload["reason"]


def test_execute_refuses_when_the_evidence_manifest_is_absent(tmp_path):
    done, payload = _dispatch(
        tmp_path, {"evidenceManifest": None, "evidenceManifestSha256": None}
    )
    assert done.returncode == 1
    assert "evidenceManifestSha256" in payload["reason"]
