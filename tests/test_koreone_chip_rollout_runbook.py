"""Offline tests of the fixed SQL-only deployment path; no infrastructure writes."""

from __future__ import annotations

import copy
import importlib
import json
import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
IMAGE = "korenetsacr.azurecr.io/koreone-chip@sha256:" + "a" * 64
ROLLBACK = "korenetsacr.azurecr.io/koreone-chip@sha256:" + "b" * 64


@pytest.fixture
def modules(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "Scripts"))
    return importlib.import_module("koreone_chip_sql_server"), importlib.import_module(
        "rb_koreone_chip_rollout_001"
    )


def parameters(modules, **overrides):
    sql, runbook = modules
    value = {
        "image": IMAGE,
        "rollbackImage": ROLLBACK,
        "migrationSha256": sql.artifact_hashes(ROOT),
        "executionIntentObject": {
            "runbookId": runbook.RUNBOOK_ID,
            "requestedAction": "DEPLOY_KOREONE_CHIP_SQL_ONLY",
            "verificationOnly": False,
        },
    }
    value.update(overrides)
    return value


class SqlFixture:
    def __init__(self, sql, *, tables=True, count=4, visible=1, ddl=1):
        self.sql = sql
        self.tables = set(sql.EXPECTED_COLUMNS) if tables else set()
        self.count = count
        self.visible = visible
        self.ddl = ddl
        self.closed = False
        self.statements = []
        self.wrong_scale = False
        self.wrong_collation = False
        self.missing_event_unique_key = False

    def cursor(self):
        fixture = self

        class Cursor:
            def execute(self, statement, values=()):
                self.statement, self.values = statement, values
                fixture.statements.append((statement, values))
                for table in fixture.sql.EXPECTED_COLUMNS:
                    if "CREATE TABLE dbo." + table + " " in statement:
                        fixture.tables.add(table)

            def fetchone(self):
                if "COUNT_BIG" in self.statement:
                    return (fixture.count,)
                return (
                    "korenet-sql-san-prod",
                    "KoreNetProd",
                    fixture.visible,
                    fixture.ddl,
                    fixture.ddl,
                )

            def fetchall(self):
                if "FROM sys.columns c" in self.statement:
                    name = self.values[0].split(".")[-1]
                    rows = (
                        copy.deepcopy(fixture.sql.EXPECTED_COLUMNS[name])
                        if name in fixture.tables
                        else []
                    )
                    rows = [
                        (
                            *row,
                            (
                                "Latin1_General_100_BIN2"
                                if row[0] in {"aggregate_id", "event_id", "topic"}
                                else None
                            ),
                        )
                        for row in rows
                    ]
                    if fixture.wrong_collation and rows:
                        rows[0] = (*rows[0][:5], "case-insensitive")
                    if fixture.wrong_scale and rows:
                        rows[-1] = (*rows[-1][:4], 6, rows[-1][5])
                    return rows
                if "i.is_primary_key" in self.statement:
                    return [
                        (name,)
                        for name in (
                            ["aggregate_id", "version"]
                            if self.values[0] == "dbo.chip_events"
                            else ["event_id", "topic"]
                        )
                    ]
                if "i.is_unique=1" in self.statement:
                    if fixture.missing_event_unique_key:
                        return [(1, "aggregate_id", 1), (1, "version", 2)]
                    return [
                        (1, "aggregate_id", 1),
                        (1, "version", 2),
                        (2, "event_id", 1),
                    ]
                if "sys.foreign_key_columns" in self.statement:
                    return [("event_id", "event_id")]
                raise AssertionError("Unexpected SQL query")

            def nextset(self):
                return False

            def close(self):
                pass

        return Cursor()

    def close(self):
        self.closed = True


@pytest.fixture
def controlled(modules, monkeypatch):
    sql, runbook = modules
    state = {
        "image": ROLLBACK,
        "patches": [],
        "failHealth": False,
        "losePatchResponse": False,
        "unrelatedPod": False,
        "terminatingPods": False,
        "candidatePodsMissing": False,
    }
    connection = SqlFixture(sql)

    def resource(kind, name):
        assert (kind, name) == ("deployment", "koreone-chip")
        return {
            "metadata": {
                "generation": 4,
                "resourceVersion": "17",
                "uid": "chip-deployment-uid",
            },
            "spec": {
                "replicas": 3,
                "template": {
                    "spec": {
                        "serviceAccountName": "existing-identity",
                        "containers": [
                            {
                                "name": "koreone-chip",
                                "image": state["image"],
                                "env": [
                                    {
                                        "name": "EXISTING",
                                        "valueFrom": {
                                            "secretKeyRef": {
                                                "name": "existing",
                                                "key": "key",
                                            }
                                        },
                                    }
                                ],
                            }
                        ],
                    }
                },
            },
            "status": {
                "observedGeneration": 4,
                "readyReplicas": 3,
                "updatedReplicas": 3,
                "availableReplicas": 3,
            },
        }

    def command(args, *, timeout=60):
        assert args[0:3] == ["kubectl", "-n", "default"]
        if "replicasets" in args:
            return json.dumps(
                {
                    "items": [
                        {
                            "metadata": {
                                "uid": "chip-rs-uid",
                                "ownerReferences": [
                                    {
                                        "kind": "Deployment",
                                        "controller": True,
                                        "uid": "chip-deployment-uid",
                                    }
                                ],
                            }
                        }
                    ]
                }
            )
        if "pods" in args:
            if state["candidatePodsMissing"] and state["image"] == IMAGE:
                return json.dumps({"items": []})
            return json.dumps(
                {
                    "items": [
                        {
                            "metadata": {
                                "deletionTimestamp": (
                                    "2026-10-15T00:00:00Z"
                                    if state["terminatingPods"]
                                    else None
                                ),
                                "ownerReferences": [
                                    {
                                        "kind": "ReplicaSet",
                                        "controller": True,
                                        "uid": (
                                            "unrelated-rs"
                                            if state["unrelatedPod"]
                                            else "chip-rs-uid"
                                        ),
                                    }
                                ],
                            },
                            "spec": {
                                "containers": [
                                    {"name": "koreone-chip", "image": state["image"]}
                                ]
                            },
                            "status": {
                                "conditions": [{"type": "Ready", "status": "True"}],
                                "containerStatuses": [
                                    {
                                        "name": "koreone-chip",
                                        "ready": True,
                                        "imageID": "docker-pullable://"
                                        + state["image"],
                                    }
                                ],
                            },
                        }
                    ]
                    * 3
                }
            )
        if "patch" in args:
            patch = json.loads(args[-1])
            assert patch[0]["path"] == "/metadata/resourceVersion"
            assert patch[2]["value"] == state["image"]
            state["image"] = patch[-1]["value"]
            state["patches"].append(patch)
            if state["losePatchResponse"] and state["image"] == IMAGE:
                raise TimeoutError("Response lost after patch")
            return ""
        if "rollout" in args:
            assert timeout <= 915
            if state["failHealth"] and state["image"] == IMAGE:
                raise runbook.RolloutError("Candidate readiness timed out")
            return ""
        raise AssertionError("Unexpected Kubernetes command")

    monkeypatch.setattr(runbook, "resource", resource)
    monkeypatch.setattr(runbook, "command", command)
    return state, connection


def test_preflight_is_read_only_and_does_not_claim_deployment(modules, controlled):
    _, runbook = modules
    state, connection = controlled
    connection.tables.clear()
    code, result = runbook.run(
        parameters(modules), ROOT, "corr", connect=lambda: (connection, None)
    )
    assert (
        code == 0
        and result["mode"] == "READ_ONLY_PREFLIGHT"
        and result["applied"] is False
    )
    assert state["patches"] == []
    assert connection.tables == set()
    assert connection.closed


def test_schema_only_prepares_both_tables_without_image_change(modules, controlled):
    sql, runbook = modules
    state, connection = controlled
    connection.tables.clear()
    code, result = runbook.run(
        parameters(modules, execute=True, schemaOnly=True),
        ROOT,
        "corr",
        connect=lambda: (connection, None),
    )
    assert code == 0 and result["mode"] == "SQL_SCHEMA_ONLY"
    assert result["deploymentApplied"] is False
    assert connection.tables == set(sql.EXPECTED_COLUMNS)
    assert not state["patches"]


@pytest.mark.parametrize("field", ["image", "rollbackImage"])
def test_digest_pinned_tagged_images_preserve_read_only_preflight(modules, controlled, field):
    _, runbook = modules
    state, connection = controlled
    original = IMAGE if field == "image" else ROLLBACK
    tagged = original.replace("@sha256:", ":rectify-20261016@sha256:")
    spec = yaml.safe_load(
        (ROOT / "config/runbooks/RB-KOREONE-CHIP-ROLLOUT-001.yaml").read_text()
    )
    assert re.fullmatch(spec["parametersSchema"]["properties"][field]["pattern"], tagged)
    if field == "rollbackImage":
        state["image"] = tagged
    code, result = runbook.run(
        parameters(modules, **{field: tagged}),
        ROOT,
        "corr",
        connect=lambda: (connection, None),
    )
    assert code == 0 and result["mode"] == "READ_ONLY_PREFLIGHT"
    assert state["patches"] == []


def test_full_rollout_checks_sql_and_changes_image_only(modules, controlled):
    _, runbook = modules
    state, connection = controlled
    code, result = runbook.run(
        parameters(modules, execute=True),
        ROOT,
        "corr",
        connect=lambda: (connection, None),
    )
    assert code == 0 and result["mode"] == "DEPLOYED"
    assert result["downstreamApplication"] == "NOT_VERIFIED"
    assert state["image"] == IMAGE
    assert state["patches"][0][-1]["path"] == "/spec/template/spec/containers/0/image"
    assert all(
        item["path"].startswith(
            ("/metadata/resourceVersion", "/spec/template/spec/containers/0/")
        )
        for item in state["patches"][0]
    )


@pytest.mark.parametrize("failure", ["failHealth", "losePatchResponse"])
def test_observed_failure_restores_only_the_image(modules, controlled, failure):
    _, runbook = modules
    state, connection = controlled
    state[failure] = True
    code, result = runbook.run(
        parameters(modules, execute=True),
        ROOT,
        "corr",
        connect=lambda: (connection, None),
    )
    assert code != 0 and result["status"] == "FAIL"
    assert result["rollbackError"] is None
    assert result["automaticRetryAllowed"] is False
    assert state["image"] == ROLLBACK and len(state["patches"]) == 2


def test_empty_history_blocks_implicit_cutover(modules, controlled):
    _, runbook = modules
    state, connection = controlled
    connection.count = 0
    code, result = runbook.run(
        parameters(modules, execute=True),
        ROOT,
        "corr",
        connect=lambda: (connection, None),
    )
    assert code != 0 and "history is empty" in result["reason"]
    assert state["patches"] == []


def test_empty_store_requires_explicit_signed_intent(modules):
    _, runbook = modules
    with pytest.raises(runbook.RolloutError, match="explicit signed intent"):
        runbook.validate(parameters(modules, allowEmptyStore=True), ROOT)


@pytest.mark.parametrize(
    "changes",
    [
        {"namespace": "korenow"},
        {"deployment": "other"},
        {"portPostgres": True},
        {"image": "korenetsacr.azurecr.io/koreone-chip:latest"},
        {"rollbackImage": "korenetsacr.azurecr.io/other@sha256:" + "b" * 64},
        {"migrationSha256": ["0" * 64, "0" * 64]},
        {"execute": "true"},
        {"proposedHealthTimeoutSeconds": 901},
    ],
)
def test_unapproved_scope_rejected_before_any_operation(modules, monkeypatch, changes):
    _, runbook = modules
    monkeypatch.setattr(
        runbook, "resource", lambda *a: pytest.fail("Unexpected Kubernetes read")
    )
    code, result = runbook.run(
        parameters(modules, **changes),
        ROOT,
        "corr",
        connect=lambda: pytest.fail("Unexpected SQL connection"),
    )
    assert code != 0 and result["status"] == "FAIL"


def test_metadata_visibility_is_not_confused_with_absence(modules):
    sql, _ = modules
    with pytest.raises(sql.SqlPreparationError, match="visibility"):
        sql.inspect(SqlFixture(sql, visible=0))


def test_schema_drift_and_missing_permissions_fail_before_ddl(modules):
    sql, _ = modules
    fixture = SqlFixture(sql)
    fixture.wrong_scale = True
    with pytest.raises(sql.SqlPreparationError, match="column contract"):
        sql.prepare(
            fixture, sql.approved_scripts(ROOT, sql.artifact_hashes(ROOT)), execute=True
        )
    assert not any(
        "CREATE TABLE dbo." in statement for statement, _ in fixture.statements
    )
    with pytest.raises(sql.SqlPreparationError, match="permissions"):
        sql.inspect(SqlFixture(sql, tables=False, ddl=0))


def test_identity_collation_cannot_silently_fold_distinct_records(modules):
    sql, _ = modules
    fixture = SqlFixture(sql)
    fixture.wrong_collation = True
    with pytest.raises(sql.SqlPreparationError, match="collation"):
        sql.inspect(fixture)


def test_existing_schema_without_unique_event_identity_is_rejected(modules):
    sql, _ = modules
    fixture = SqlFixture(sql)
    fixture.missing_event_unique_key = True
    with pytest.raises(sql.SqlPreparationError, match="unique key"):
        sql.prepare(
            fixture, sql.approved_scripts(ROOT, sql.artifact_hashes(ROOT)), execute=True
        )
    assert not any(
        "CREATE TABLE dbo." in statement for statement, _ in fixture.statements
    )


def test_sql_only_path_has_no_legacy_runtime_or_retired_imports():
    script = (ROOT / "Scripts" / "rb_koreone_chip_rollout_001.py").read_text()
    helper = (ROOT / "Scripts" / "koreone_chip_sql_server.py").read_text()
    candidate = (
        ROOT / "Tools" / "runbook-executor" / "Dockerfile.chip-sql-sync"
    ).read_text()
    spec = yaml.safe_load(
        (ROOT / "config" / "runbooks" / "RB-KOREONE-CHIP-ROLLOUT-001.yaml").read_text()
    )
    for text in (script, helper, candidate):
        assert "psycopg" not in text
        assert "import chip_sql_migration" not in text
    assert "pip install" not in candidate
    assert "RUNBOOK_DISABLE_KOREONE_CHIP_SQL_SYNC=true" in candidate
    assert "RUNBOOK_DISABLE_KOREONE_CHIP_ROLLOUT=false" in candidate
    assert spec["effects"]["sqlServerOnly"] is True
    assert spec["gate"]["approvalEnvelopeRequired"] is True


def test_registration_and_proposal_use_same_fixed_target():
    executor = (ROOT / "Tools" / "runbook-executor" / "src" / "index.ts").read_text(
        encoding="utf-8"
    )
    mapping = (
        ROOT / "Tools" / "mcp-golive-server" / "src" / "registeredRolloutRunbooks.ts"
    ).read_text()
    assert "else if (runbookId === KOREONE_CHIP_ROLLOUT_RUNBOOK_ID)" in executor
    assert "path.join('Scripts', 'rb_koreone_chip_rollout_001.py')" in executor
    assert "'default/koreone-chip'" in mapping
    assert "'RB-KOREONE-CHIP-ROLLOUT-001'" in mapping
    assert "'DEPLOY_KOREONE_CHIP_SQL_ONLY'" in mapping


@pytest.mark.parametrize("flag", ["unrelatedPod", "terminatingPods"])
def test_unrelated_or_terminating_pods_cannot_attest_rollback(
    modules, controlled, flag
):
    _, runbook = modules
    state, connection = controlled
    state[flag] = True
    code, result = runbook.run(
        parameters(modules, execute=True),
        ROOT,
        "corr",
        connect=lambda: pytest.fail(
            "SQL must not open before rollback ownership is verified"
        ),
    )
    assert code != 0 and result["sqlMutationAttempted"] is False
    assert not state["patches"]


def test_deployment_counters_without_owned_candidate_pods_fail_and_roll_back(
    modules, controlled
):
    _, runbook = modules
    state, connection = controlled
    state["candidatePodsMissing"] = True
    code, result = runbook.run(
        parameters(modules, execute=True),
        ROOT,
        "corr",
        connect=lambda: (connection, None),
    )
    assert code != 0
    assert state["image"] == ROLLBACK
    assert result["rollbackError"] is None
    assert "corroborated" in result["reason"]
