"""Isolated migration/rollout tests. No SQL, bank or Kubernetes writes occur."""

from __future__ import annotations

import copy
import hashlib
import importlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def modules(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "Scripts"))
    return importlib.import_module("chip_sql_migration"), importlib.import_module(
        "rb_koreone_chip_sql_sync_001"
    )


def row(version=1, event_id="event-1", aggregate="chip-1"):
    stamp = datetime(2026, 10, 1, 8, 0, tzinfo=timezone(timedelta(hours=2)))
    envelope = {
        "aggregateId": aggregate,
        "eventId": event_id,
        "eventType": "korenet.chip.chip_provisioned.v1",
        "correlationId": "corr-1",
        "occurredAt": stamp.isoformat(),
        "source": "koreone-chip",
        "payload": {"value": "0.123456789012345678901234567890"},
    }
    raw = json.dumps(envelope, indent=2) + "\n"
    return (aggregate, version, event_id, envelope["eventType"], "corr-1", stamp, raw)


def params(modules, **overrides):
    migration, runbook = modules
    data = {
        "sqlServer": "fixture.database.windows.net",
        "database": "Fixture",
        "migrationSha256": migration.migration_hashes(ROOT),
        "stage": "migration",
        "executionIntentObject": {
            "runbookId": runbook.RUNBOOK_ID,
            "requestedAction": "MIGRATE_AND_ROLLOUT_CHIP_SQL_SYNC",
            "movesMoney": False,
            "setsCustomerVisible": False,
        },
    }
    data.update(overrides)
    return data


def full_params(modules, **overrides):
    data = params(
        modules,
        stage="full",
        chipImage="korenetsacr.azurecr.io/koreone-chip@sha256:" + "a" * 64,
        chipRollbackImage="korenetsacr.azurecr.io/koreone-chip@sha256:" + "b" * 64,
        koreNowImage="korenetsacr.azurecr.io/korenow@sha256:" + "c" * 64,
        koreNowRollbackImage="korenetsacr.azurecr.io/korenow@sha256:" + "d" * 64,
        koreNowNamespace="default",
        evidenceUrl="https://evidence.korenet.cloud",
        verificationChipId="chip-1",
        chipAuditUrl="https://chips.korenet.cloud/audit/chip-1",
        ledgerReceiptUrl="https://ledger.korenet.cloud/receipt/chip-1",
        meshReceiptUrl="https://mesh.korenet.cloud/receipt/chip-1",
        ledgerConsumerId="ledger-consumer",
        meshConsumerId="mesh-consumer",
    )
    data.update(overrides)
    return data


class SqlFixture:
    def __init__(self, rows=(), *, fail_commit=False):
        self.rows = list(rows)
        self.pending = None
        self.fail_commit = fail_commit
        self.closed = False
        self.commands = []

    def cursor(self):
        fixture = self

        class Cursor:
            def execute(self, sql, values=()):
                fixture.commands.append((sql, values))
                self.sql = sql
                if "BEGIN TRANSACTION" in sql:
                    fixture.pending = list(fixture.rows)
                elif sql.startswith("INSERT INTO dbo.chip_events"):
                    fixture.pending.append(
                        (*values[:5], datetime.fromisoformat(values[5]), values[6])
                    )
                elif sql == "COMMIT TRANSACTION":
                    fixture.rows = fixture.pending
                    fixture.pending = None
                    if fixture.fail_commit:
                        raise TimeoutError("commit response lost")
                elif "ROLLBACK TRANSACTION" in sql:
                    fixture.pending = None

            def fetchall(self):
                return fixture.pending if fixture.pending is not None else fixture.rows

            def fetchone(self):
                return ("fixture", "Fixture")

            def close(self):
                pass

        return Cursor()

    def close(self):
        self.closed = True


def receipt(target="ledger"):
    event = json.loads(row()[6])
    digest = hashlib.sha256(
        json.dumps(
            event, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode()
    ).hexdigest()
    return {
        "chipId": "chip-1",
        "target": target,
        "consumerId": target + "-consumer",
        "receiptId": target + "-receipt-1",
        "status": "APPLIED",
        "events": [
            {
                "eventId": "event-1",
                "eventSha256": digest,
                "correlationId": "corr-1",
                "projectionRef": target + "/projection/1",
                "appliedAtUtc": "2026-10-01T06:01:00+00:00",
            }
        ],
    }


def test_plan_only_never_opens_sql_or_deploys(modules, monkeypatch):
    _, runbook = modules
    monkeypatch.setattr(
        runbook, "command", lambda *a, **k: pytest.fail("Kubernetes invoked")
    )
    code, report = runbook.run(
        params(modules),
        ROOT,
        "corr",
        sql_connect=lambda *a: pytest.fail("SQL connected"),
    )
    assert code == 0 and report["mode"] == "PLAN_ONLY"
    assert report["applied"] is False
    assert report["liveReadiness"] == "NOT_EVALUATED"


def test_migration_only_is_independent_of_rollout_prerequisites(modules, monkeypatch):
    migration, runbook = modules
    connection = SqlFixture()
    monkeypatch.setattr(migration, "apply_schema", lambda *a: None)
    monkeypatch.setattr(migration, "verify_schema", lambda *a: None)
    monkeypatch.setattr(
        runbook, "command", lambda *a, **k: pytest.fail("Kubernetes invoked")
    )
    code, report = runbook.run(
        params(modules, execute=True),
        ROOT,
        "corr",
        sql_connect=lambda *a: (connection, None),
    )
    assert code == 0 and report["mode"] == "MIGRATION_ONLY"
    assert report["deploymentApplied"] is False
    assert report["downstreamApplication"] == "NOT_EVALUATED"
    assert connection.closed


@pytest.mark.parametrize(
    "changes",
    [
        {"migrationSha256": ["0" * 64, "0" * 64]},
        {"sqlServer": "postgres.database.windows.net;Database=elsewhere"},
        {"database": "Fixture;DROP TABLE dbo.chip_events"},
        {"stage": "global"},
        {"execute": "true"},
        {"unknown": True},
        {"sourceHost": "pg.example"},
    ],
)
def test_invalid_scope_fails_before_connections(modules, changes):
    _, runbook = modules
    code, report = runbook.run(
        params(modules, **changes),
        ROOT,
        "corr",
        sql_connect=lambda *a: pytest.fail("SQL connected"),
    )
    assert code != 0 and report["status"] == "FAIL"


def test_postgres_snapshot_drift_is_rejected_before_sql(modules):
    _, runbook = modules
    config = params(
        modules,
        execute=True,
        portPostgres=True,
        sourceHost="source",
        sourceDatabase="legacy",
        sourceSnapshotSha256="0" * 64,
        sourceFreezeEvidenceRef="reviewed-freeze",
        maxSourceEvents=5,
    )
    code, report = runbook.run(
        config,
        ROOT,
        "corr",
        pg_read=lambda *a: [row()],
        sql_connect=lambda *a: pytest.fail("SQL connected"),
    )
    assert code != 0 and report["sqlMutationAttempted"] is False


def test_import_preserves_envelope_identity_precision_and_timezone(modules):
    migration, _ = modules
    source = [row()]
    connection = SqlFixture()
    report = migration.import_rows(connection, source)
    assert report == {
        "sourceEvents": 1,
        "verifiedEvents": 1,
        "targetEvents": 1,
        "insertedEvents": 1,
    }
    assert connection.rows == source
    assert connection.rows[0][6].endswith("\n")
    assert "0.123456789012345678901234567890" in connection.rows[0][6]
    assert migration.import_rows(connection, source)["insertedEvents"] == 0


def test_existing_conflict_does_not_overwrite_source_or_target(modules):
    migration, _ = modules
    source = row()
    existing = (
        *source[:6],
        source[6].replace("0.123456789012345678901234567890", "9.0"),
    )
    connection = SqlFixture([existing])
    with pytest.raises(migration.MigrationError, match="conflicts"):
        migration.import_rows(connection, [source])
    assert connection.rows == [existing]
    assert connection.pending is None


def test_unknown_commit_is_not_retried_or_reported_success(modules):
    migration, _ = modules
    connection = SqlFixture(fail_commit=True)
    with pytest.raises(migration.CommitOutcomeUnknown):
        migration.import_rows(connection, [row()])
    assert sum(sql == "COMMIT TRANSACTION" for sql, _ in connection.commands) == 1
    assert not any("ROLLBACK TRANSACTION" in sql for sql, _ in connection.commands)
    assert migration.verify_import([row()], connection.rows)["verifiedEvents"] == 1


def test_source_drift_after_import_does_not_claim_complete_port(modules, monkeypatch):
    migration, runbook = modules
    original = [row()]
    source_reads = iter([original, original + [row(version=2, event_id="event-2")]])
    connection = SqlFixture()
    monkeypatch.setattr(migration, "apply_schema", lambda *a: None)
    monkeypatch.setattr(migration, "verify_schema", lambda *a: None)
    config = params(
        modules,
        execute=True,
        portPostgres=True,
        sourceHost="source",
        sourceDatabase="legacy",
        sourceSnapshotSha256=migration.snapshot_hash(original),
        sourceFreezeEvidenceRef="reviewed-freeze",
    )
    code, report = runbook.run(
        config,
        ROOT,
        "corr",
        pg_read=lambda *a: next(source_reads),
        sql_connect=lambda *a: (connection, None),
    )
    assert code != 0 and report["status"] == "FAIL"
    assert "changed during" in report["reason"]
    assert connection.rows == original
    assert connection.closed


@pytest.mark.parametrize(
    "rows",
    [
        [row(version=2)],
        [row(), row(version=2)],
        [row(), row()],
    ],
)
def test_version_gaps_and_duplicate_event_ids_are_rejected(modules, rows):
    migration, _ = modules
    with pytest.raises(migration.MigrationError):
        migration.validate_rows(rows)


def test_schema_identity_and_receipt_metadata_are_verified(modules):
    migration, _ = modules
    queries = []

    class Cursor:
        def execute(self, sql):
            self.sql = sql
            queries.append(sql)

        def fetchall(self):
            if "sys.columns c WHERE" in self.sql:
                return [
                    ("event_id", "nvarchar", 256, False, "Latin1_General_100_BIN2"),
                    ("topic", "nvarchar", 512, False, "Latin1_General_100_BIN2"),
                    ("published_at", "datetimeoffset", 10, False, None),
                ]
            if "sys.foreign_key_columns" in self.sql:
                return [("event_id", "event_id")]
            return [("event_id",), ("topic",)]

        def close(self):
            pass

    class Connection:
        def cursor(self):
            return Cursor()

    migration.verify_schema(Connection())
    assert len(queries) == 3
    with pytest.raises(migration.MigrationError, match="identity"):
        migration.assert_identity(SqlFixture(), "other.database.windows.net", "Fixture")


@pytest.mark.parametrize(
    "fault",
    [
        "broker_only",
        "hash",
        "correlation",
        "consumer",
        "receipt_id",
        "missing",
        "duplicate",
        "projection",
        "timestamp",
        "chip",
    ],
)
def test_downstream_application_requires_independent_source_linked_receipts(
    modules, fault
):
    _, runbook = modules
    evidence = receipt()
    if fault == "broker_only":
        evidence["status"] = "BROKER_ACCEPTED"
    elif fault == "hash":
        evidence["events"][0]["eventSha256"] = "0" * 64
    elif fault == "correlation":
        evidence["events"][0]["correlationId"] = "other"
    elif fault == "consumer":
        evidence["consumerId"] = "koreone-chip"
    elif fault == "receipt_id":
        evidence.pop("receiptId")
    elif fault == "missing":
        evidence["events"] = []
    elif fault == "duplicate":
        evidence["events"] *= 2
    elif fault == "projection":
        evidence["events"][0]["projectionRef"] = ""
    elif fault == "timestamp":
        evidence["events"][0]["appliedAtUtc"] = "2026-10-01"
    elif fault == "chip":
        evidence["chipId"] = "other"
    with pytest.raises(runbook.RolloutError):
        runbook.verify_application(
            "chip-1",
            {"chipId": "chip-1", "events": [json.loads(row()[6])]},
            evidence,
            "ledger",
            "ledger-consumer",
        )


def test_application_receipt_retains_receipt_and_source_scope(modules):
    _, runbook = modules
    report = runbook.verify_application(
        "chip-1",
        {"chipId": "chip-1", "events": [json.loads(row()[6])]},
        receipt(),
        "ledger",
        "ledger-consumer",
    )
    assert report == {
        "status": "PASS",
        "target": "ledger",
        "consumerId": "ledger-consumer",
        "receiptId": "ledger-receipt-1",
        "verifiedEvents": 1,
        "chipId": "chip-1",
    }


def test_duplicate_ingress_owners_block_every_mutation(modules, monkeypatch):
    _, runbook = modules
    monkeypatch.setattr(
        runbook,
        "command",
        lambda *a, **k: json.dumps(
            {
                "items": [
                    {
                        "metadata": {"namespace": namespace},
                        "spec": {"rules": [{"host": "korenow.korenet.cloud"}]},
                    }
                    for namespace in ("default", "korenow")
                ]
            }
        ),
    )
    code, report = runbook.run(
        full_params(modules, execute=True),
        ROOT,
        "corr",
        sql_connect=lambda *a: pytest.fail("SQL connected"),
    )
    assert code != 0 and report["sqlMutationAttempted"] is False


@pytest.mark.parametrize(
    "url",
    [
        "http://evidence.korenet.cloud",
        "https://outside.example",
        "https://korenet.cloud.attacker.example",
        "https://user:credential@evidence.korenet.cloud",
        "https://evidence.korenet.cloud/#fragment",
    ],
)
def test_unapproved_or_unencrypted_evidence_routes_are_rejected(modules, url):
    _, runbook = modules
    with pytest.raises(runbook.RolloutError):
        runbook.validate(full_params(modules, evidenceUrl=url), ROOT)


def test_template_patch_preserves_unrelated_settings(modules):
    _, runbook = modules
    resource = {
        "spec": {
            "template": {
                "metadata": {"labels": {"owner": "unchanged"}},
                "spec": {
                    "serviceAccountName": "unchanged",
                    "containers": [
                        {
                            "name": "korenow",
                            "image": "old",
                            "env": [
                                {
                                    "name": "EXISTING",
                                    "valueFrom": {
                                        "secretKeyRef": {
                                            "name": "projected",
                                            "key": "key",
                                        }
                                    },
                                }
                            ],
                        }
                    ],
                },
            }
        }
    }
    before = copy.deepcopy(resource)
    desired = runbook.template_for(
        resource,
        "korenow",
        "new",
        {"KORENOW_EVIDENCE_URL": "https://evidence.korenet.cloud"},
    )
    assert resource == before
    assert desired["spec"]["serviceAccountName"] == "unchanged"
    assert (
        desired["spec"]["containers"][0]["env"][0]
        == before["spec"]["template"]["spec"]["containers"][0]["env"][0]
    )


def test_registration_specs_and_image_packaging_are_consistent(modules):
    _, runbook = modules
    document = yaml.safe_load(
        (ROOT / "config" / "runbooks" / (runbook.RUNBOOK_ID + ".yaml")).read_text()
    )
    index = (ROOT / "Tools" / "runbook-executor" / "src" / "index.ts").read_text(
        encoding="utf-8"
    )
    dockerfile = (ROOT / "Tools" / "runbook-executor" / "Dockerfile").read_text()
    assert document["gate"]["confirmationPhrase"] == runbook.CONFIRMATION
    assert document["gate"]["pnrPreflightRequired"] is True
    assert "const KOREONE_CHIP_SQL_SYNC_RUNBOOK_ID" in index
    assert "else if (runbookId === KOREONE_CHIP_SQL_SYNC_RUNBOOK_ID)" in index
    assert "path.join('Scripts', 'rb_koreone_chip_sql_sync_001.py')" in index
    assert "RUNBOOK_DISABLE_KOREONE_CHIP_SQL_SYNC', true" in index
    assert "COPY Scripts/ ./Scripts/" in dockerfile
    assert "services/koreone-chip/schema/V002__chip_event_deliveries.sql" in dockerfile


def test_plain_confirmation_is_not_an_executor_handoff(modules, monkeypatch):
    _, runbook = modules
    monkeypatch.setenv("KORENET_RUNBOOK_ID", runbook.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", "confirmed")
    monkeypatch.setattr(runbook, "run", lambda *a: pytest.fail("Runbook executed"))
    assert runbook.main() == 2


def test_scoped_executor_candidate_preserves_runtime_and_discloses_activation():
    directory = ROOT / "Tools" / "runbook-executor"
    candidate = (directory / "Dockerfile.chip-sql-sync").read_text()
    ignore = (directory / "Dockerfile.chip-sql-sync.dockerignore").read_text()
    spec = yaml.safe_load(
        (ROOT / "config" / "runbooks" / "RB-KOREONE-CHIP-SQL-SYNC-001.yaml").read_text()
    )
    assert "FROM ${EXECUTOR_BASE_IMAGE}" in candidate
    assert "@sha256:" in candidate.splitlines()[0]
    assert "RUN npm ci --ignore-scripts" in candidate
    assert "RUN npm run build" in candidate
    assert "runtime/chip-sql-sync-requirements.txt" in candidate
    assert "python -m pip install" in candidate
    assert candidate.rstrip().endswith("USER mcpuser")
    assert (
        "COPY Scripts/chip_sql_migration.py Scripts/rb_koreone_chip_sql_sync_001.py"
        in candidate
    )
    assert "COPY Scripts/ " not in candidate
    assert "COPY . ." not in candidate
    assert "ENV RUNBOOK_DISABLE_KOREONE_CHIP_SQL_SYNC=false" in candidate
    assert ignore.splitlines()[0] == "**"
    assert "!Scripts/chip_sql_migration.py" in ignore
    assert "!Scripts/**" not in ignore
    assert (
        "Enables only this scoped handler"
        in spec["implementation"]["executorCandidateEffect"]
    )


@pytest.mark.parametrize("failure", [None, "mesh_receipt", "config_response"])
def test_full_rollout_verifies_application_or_restores_exact_baselines(
    modules, monkeypatch, failure
):
    migration, runbook = modules
    config = full_params(modules, execute=True)
    resources = {}
    originals = {}
    changes = []
    connection = SqlFixture()
    for name, image in (
        ("koreone-chip", config["chipRollbackImage"]),
        ("korenow", config["koreNowRollbackImage"]),
    ):
        resource = {
            "metadata": {"uid": name + "-uid", "namespace": "default"},
            "spec": {
                "template": {
                    "metadata": {"labels": {"app": name}},
                    "spec": {
                        "serviceAccountName": "original-identity",
                        "containers": [{"name": name, "image": image, "env": []}],
                    },
                }
            },
        }
        resources[("deployment", "default", name)] = resource
        originals[name] = copy.deepcopy(resource["spec"]["template"])

    def get(kind, name, namespace, optional=False):
        result = resources.get((kind, namespace, name))
        if result is None and not optional:
            raise runbook.RolloutError("Fixture resource missing")
        return copy.deepcopy(result)

    def command(args, body=None):
        if args == ["kubectl", "get", "ingress", "-A", "-o", "json"]:
            return json.dumps(
                {
                    "items": [
                        {
                            "metadata": {"namespace": "default"},
                            "spec": {"rules": [{"host": "korenow.korenet.cloud"}]},
                        }
                    ]
                }
            )
        if args[:3] == ["kubectl", "delete", "--raw"]:
            name = args[3].split("/")[-1]
            current = resources[("configmap", "default", name)]
            assert body["preconditions"]["uid"] == current["metadata"]["uid"]
            del resources[("configmap", "default", name)]
            changes.append(("config-restored", name))
            return ""
        pytest.fail(f"Unexpected Kubernetes operation: {args}")

    def write(namespace, name, data, old, correlation_id):
        assert old is None
        resources[("configmap", namespace, name)] = {
            "metadata": {
                "uid": name + "-uid",
                "resourceVersion": "1",
                "annotations": {"korenet.io/sql-sync-correlation-id": correlation_id},
            },
            "data": data,
        }
        changes.append(("config-applied", name))
        if failure == "config_response":
            raise TimeoutError("Created object response lost")

    def replace(namespace, name, before, after):
        assert resources[("deployment", namespace, name)]["spec"]["template"] == before
        resources[("deployment", namespace, name)]["spec"]["template"] = copy.deepcopy(
            after
        )
        changes.append(("template", name))

    def fetch(url):
        if url == config["evidenceUrl"] + "/readyz":
            return {"status": "ready"}
        if url == config["chipAuditUrl"]:
            return {"chipId": "chip-1", "events": [json.loads(row()[6])]}
        target = "ledger" if url == config["ledgerReceiptUrl"] else "mesh"
        document = receipt(target)
        if failure == "mesh_receipt" and target == "mesh":
            document["events"] = []
        return document

    monkeypatch.setattr(runbook, "get_resource", get)
    monkeypatch.setattr(runbook, "command", command)
    monkeypatch.setattr(runbook, "write_config", write)
    monkeypatch.setattr(runbook, "replace_template", replace)
    monkeypatch.setattr(runbook, "fetch", fetch)
    monkeypatch.setattr(
        migration, "apply_schema", lambda *a: changes.append(("sql", "schema"))
    )
    monkeypatch.setattr(migration, "verify_schema", lambda *a: None)
    code, report = runbook.run(
        config, ROOT, "corr", sql_connect=lambda *a: (connection, None)
    )
    assert connection.closed
    if failure is None:
        assert code == 0 and report["mode"] == "APPLIED"
        assert [item["receiptId"] for item in report["downstreamApplication"]] == [
            "ledger-receipt-1",
            "mesh-receipt-1",
        ]
        assert resources[("configmap", "default", "korenet-eventbus")]["data"] == {
            "namespaceFqdn": runbook.BUS_FQDN
        }
    else:
        assert code != 0 and report["status"] == "FAIL"
        assert report["rollbackErrors"] == []
        assert (
            report["sqlRollbackPolicy"] == "RETAIN_ADDITIVE_OBJECTS_AND_ORIGINAL_EVENTS"
        )
        assert not any(key[0] == "configmap" for key in resources)
        for name, original in originals.items():
            assert (
                resources[("deployment", "default", name)]["spec"]["template"]
                == original
            )


def test_rollback_does_not_overwrite_an_independent_deployment_change(
    modules, monkeypatch
):
    _, runbook = modules
    monkeypatch.setattr(
        runbook,
        "get_resource",
        lambda *a, **k: {"spec": {"template": {"owner": "another-session"}}},
    )
    monkeypatch.setattr(
        runbook,
        "replace_template",
        lambda *a: pytest.fail("Independent change overwritten"),
    )
    with pytest.raises(runbook.RolloutError, match="independently"):
        runbook.restore_template(
            "default", "korenow", {"owner": "old"}, {"owner": "ours"}
        )
