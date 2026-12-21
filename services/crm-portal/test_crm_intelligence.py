"""Full behavioural tests for the CRM Modernisation intelligence layer."""

from __future__ import annotations

import json
import asyncio
from contextlib import asynccontextmanager
from decimal import Decimal
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(__file__))

import crm_intelligence as ci  # noqa: E402
from flask import Flask  # noqa: E402


class SqlCollectionConnection:
    def __init__(self):
        self.calls = []
        self.rows = []
        self.failure = None
        self.commits = 0
        self.rollbacks = 0

    @asynccontextmanager
    async def acquire(self):
        yield self

    @asynccontextmanager
    async def transaction(self):
        try:
            yield self
        except Exception:
            self.rollbacks += 1
            raise
        else:
            self.commits += 1

    async def execute(self, sql, *values):
        self.calls.append((sql, values))
        if self.failure:
            raise self.failure
        return "DELETE 1" if sql.startswith("DELETE") else "UPDATE 1"

    async def fetch(self, sql, *values):
        self.calls.append((sql, values))
        return self.rows

    async def fetchrow(self, sql, *values):
        rows = await self.fetch(sql, *values)
        return rows[0] if rows else None


@pytest.fixture
def sql_store():
    connection = SqlCollectionConnection()
    errors = []
    store = ci._SqlStore(
        "Server=tcp:fixture.database.windows.net,1433;Database=fixture;Encrypt=yes;TrustServerCertificate=no;",
        "11111111-1111-1111-1111-111111111111",
        asyncio.run,
        errors.append,
    )
    store._pool = connection
    return store, connection, errors


def test_sql_collection_exact_payload_and_tenant_bound_upsert(sql_store):
    store, connection, _ = sql_store
    record = {
        "id": "fixture",
        "amount": Decimal("9999999999999999.99"),
        "name": "Fixture",
    }
    saved = store.put("opportunities", record)
    sql, values = connection.calls[0]
    assert sql == store.UPSERT and "UPDLOCK, HOLDLOCK" in sql
    assert json.loads(values[0])["amount"] == "9999999999999999.99"
    assert values[1:4] == values[4:7] == (store.tenant_id, "opportunities", "fixture")
    assert values[0] == values[7] and saved is record
    assert connection.commits == 1


def test_sql_collection_reads_and_delete_are_tenant_bound(sql_store):
    store, connection, _ = sql_store
    connection.rows = [
        {"record_id": "fixture", "record_json": '{"id":"fixture","name":"Fixture"}'}
    ]
    assert store.get("customers", "fixture")["name"] == "Fixture"
    assert len(store.find("customers", lambda record: record["name"] == "Fixture")) == 1
    assert store.delete("customers", "fixture")
    assert all(
        values[:2] == (store.tenant_id, "customers") for _, values in connection.calls
    )


def test_sql_collection_uses_the_deferred_host_pool(sql_store):
    store, connection, _ = sql_store
    store._pool = None
    store._pool_provider = lambda: connection
    assert store.get("customers", "missing") is None
    assert len(connection.calls) == 1


def test_sql_collection_failed_write_rolls_back_and_routes_error(sql_store):
    store, connection, errors = sql_store
    failure = RuntimeError("private driver information")
    connection.failure = failure
    record = {"id": "fixture"}
    with pytest.raises(RuntimeError, match="Azure SQL request failed") as raised:
        store.put("customers", record)
    assert connection.rollbacks == 1 and connection.commits == 0
    assert len(errors) == 1 and errors[0]["errorType"] == "RuntimeError"
    assert errors[0]["tenantId"] == store.tenant_id and errors[0]["correlationId"]
    assert "private driver" not in str(raised.value) and "private driver" not in str(
        errors
    )
    assert record == {"id": "fixture"}


def test_sql_collection_rejects_unknown_collection_before_sql(sql_store):
    store, connection, _ = sql_store
    with pytest.raises(ValueError):
        store.list("customers; DROP TABLE crm.crm_customers")
    assert not connection.calls


@pytest.mark.parametrize(
    "record_id",
    [None, "", " fixture", "fixture ", "x" * 257, "\U0001f600" * 129, "bad\x00id"],
)
def test_sql_collection_rejects_invalid_identifier_before_sql(sql_store, record_id):
    store, connection, _ = sql_store
    with pytest.raises(ValueError):
        store.get("customers", record_id)
    assert not connection.calls


def test_sql_collection_corrupt_record_fails_closed_and_routes_error(sql_store):
    store, connection, errors = sql_store
    connection.rows = [{"record_id": "fixture", "record_json": '{"id":"different"}'}]
    with pytest.raises(RuntimeError, match="Azure SQL request failed"):
        store.get("customers", "fixture")
    assert len(errors) == 1 and errors[0]["errorType"] == "ValueError"


def test_sql_collection_unscheduled_coroutine_is_closed(sql_store):
    import inspect

    store, connection, errors = sql_store
    pending = []

    def unavailable(task):
        pending.append(task)
        raise RuntimeError("Database still initialising")

    store._execute_async = unavailable
    with pytest.raises(RuntimeError, match="Azure SQL request failed"):
        store.list("customers")
    assert inspect.getcoroutinestate(pending[0]) == inspect.CORO_CLOSED
    assert not connection.calls and len(errors) == 1


def test_default_intelligence_registration_selects_sql_without_json_files(
    monkeypatch, tmp_path
):
    monkeypatch.setenv(
        "KORENET_CRM_SQL_CONNECTION_STRING",
        "Driver={ODBC Driver 18 for SQL Server};Server=tcp:fixture.database.windows.net,1433;Database=fixture;Encrypt=yes;TrustServerCertificate=no;",
    )
    monkeypatch.setenv("KORENET_CRM_TENANT_ID", "11111111-1111-1111-1111-111111111111")
    monkeypatch.setenv("KORENET_CRM_DATA_DIR", str(tmp_path))
    store = ci.register_crm_intelligence(
        Flask("sql-default"), execute_async=asyncio.run, report_error=lambda event: None
    )
    assert isinstance(store, ci._SqlStore)
    assert not (tmp_path / "crm-intelligence").exists()


def test_default_intelligence_registration_has_no_missing_config_fallback(monkeypatch):
    monkeypatch.delenv("KORENET_CRM_SQL_CONNECTION_STRING", raising=False)
    with pytest.raises(RuntimeError, match="KORENET_CRM_SQL_CONNECTION_STRING"):
        ci.register_crm_intelligence(Flask("missing-config"))


@pytest.mark.parametrize("tenant", ["", "not-a-uuid"])
def test_sql_intelligence_requires_explicit_valid_tenant(monkeypatch, tenant):
    monkeypatch.setenv(
        "KORENET_CRM_SQL_CONNECTION_STRING",
        "Server=tcp:fixture.database.windows.net,1433;Database=fixture;Encrypt=yes;TrustServerCertificate=no;",
    )
    monkeypatch.setenv("KORENET_CRM_TENANT_ID", tenant)
    with pytest.raises((RuntimeError, ValueError)):
        ci._SqlStore.from_environment(asyncio.run, lambda event: None)


def test_sql_intelligence_rejects_non_azure_connection(monkeypatch):
    monkeypatch.setenv(
        "KORENET_CRM_SQL_CONNECTION_STRING",
        "Server=(localdb)\\MSSQLLocalDB;Database=fixture;",
    )
    monkeypatch.setenv("KORENET_CRM_TENANT_ID", "11111111-1111-1111-1111-111111111111")
    with pytest.raises(ValueError, match="Azure SQL connection"):
        ci._SqlStore.from_environment(asyncio.run, lambda event: None)


def test_sql_intelligence_constructor_cannot_bypass_azure_only_requirement():
    with pytest.raises(ValueError, match="Azure SQL connection"):
        ci._SqlStore(
            "Server=localhost;Database=fixture;",
            "11111111-1111-1111-1111-111111111111",
            asyncio.run,
            lambda event: None,
        )


def test_sql_intelligence_listing_uses_one_snapshot(sql_store):
    store, connection, _ = sql_store
    connection.rows = [
        {"record_id": "fixture", "record_json": '{"id":"fixture","name":"Fixture"}'}
    ]
    app = Flask("sql-listing")
    ci.register_crm_intelligence(app, store=store)
    response = app.test_client().get("/api/crm/customers")
    assert response.status_code == 200
    assert response.get_json()["count"] == len(response.get_json()["items"]) == 1
    assert len(connection.calls) == 1


@pytest.mark.skipif(
    os.environ.get("CRM_TEST_AZURE_SQL") != "1",
    reason="Opt-in disposable Azure SQL check",
)
def test_sql_intelligence_azure_migration_round_trip_tenant_isolation_and_rollback():
    sys.path.insert(0, str(Path(__file__).parent / "tests"))
    from azure_sql_test import disposable_database
    import pyodbc

    errors = []
    with disposable_database("KoreNetCrmIntelTest") as (dsn, connect):
        migration = (
            Path(__file__).parent / "migrations/003_crm_intelligence.sql"
        ).read_text(encoding="utf-8")
        connection = connect(dsn)

        def execute_script(script):
            cursor = connection.cursor()
            try:
                cursor.execute(script)
                while cursor.nextset():
                    pass
            finally:
                cursor.close()

        try:
            execute_script(migration)
            execute_script(migration)
        finally:
            connection.close()
        first = ci._SqlStore(
            dsn, "11111111-1111-1111-1111-111111111111", asyncio.run, errors.append
        )
        second = ci._SqlStore(
            dsn, "22222222-2222-2222-2222-222222222222", asyncio.run, errors.append
        )
        record = {
            "id": "fixture",
            "amount": Decimal("9999999999999999.99"),
            "notes": "x" * 12000,
        }
        first.put("opportunities", record)
        restarted = ci._SqlStore(dsn, first.tenant_id, asyncio.run, errors.append)
        assert (
            restarted.get("opportunities", "fixture")["amount"] == "9999999999999999.99"
        )
        assert restarted.get("opportunities", "fixture")["notes"] == "x" * 12000
        assert second.get("opportunities", "fixture") is None
        second.put("opportunities", {"id": "fixture", "amount": "1.00"})
        assert first.get("opportunities", "fixture")["amount"] == "9999999999999999.99"
        invalid = '{"id":"different"}'
        scope = first._scope("opportunities", "fixture")
        with pytest.raises(RuntimeError):
            first._query(
                "execute", first.UPSERT, (invalid, *scope, *scope, invalid), write=True
            )
        assert first.get("opportunities", "fixture")["amount"] == "9999999999999999.99"
        assert first.delete("opportunities", "fixture")
        assert not first.delete("opportunities", "fixture")
        assert second.get("opportunities", "fixture")["amount"] == "1.00"
        rollback = (
            Path(__file__).parent / "migrations/rollback/003_crm_intelligence.sql"
        ).read_text(encoding="utf-8")
        connection = connect(dsn)
        try:
            with pytest.raises(pyodbc.Error, match="Refusing to drop populated"):
                execute_script(rollback)
            assert second.get("opportunities", "fixture")["amount"] == "1.00"
            assert second.delete("opportunities", "fixture")
            execute_script(rollback)
            execute_script(rollback)
        finally:
            connection.close()


@pytest.fixture()
def client(tmp_path: Path):
    store = ci._Store(tmp_path)
    app = Flask(__name__)
    ci.register_crm_intelligence(app, store=store)
    app.config["TESTING"] = True
    return app.test_client()


@pytest.fixture
def inventory_module():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        'crm_intelligence_inventory', Path(__file__).parent / 'tools/crm_parity.py'
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_intelligence_inventory_missing_is_not_empty(inventory_module, tmp_path):
    report = inventory_module.intelligence_json_inventory(tmp_path)
    assert report['sourceShapeStatus'] == 'UNKNOWN'
    assert all(entry['recordCount'] is None for entry in report['collections'])
    assert all(entry['errorCode'] == 'SOURCE_MISSING' for entry in report['collections'])


def test_intelligence_inventory_hashes_source_without_exposing_records(inventory_module, tmp_path):
    import hashlib

    for collection in ci._Store.COLLECTIONS:
        (tmp_path / f'{collection}.json').write_text('{}', encoding='utf-8')
    raw = b'{"fixture":{"id":"fixture","name":"PRIVATE FIXTURE NAME","amount":9999999999999999.99}}'
    (tmp_path / 'opportunities.json').write_bytes(raw)
    report = inventory_module.intelligence_json_inventory(tmp_path)
    entry = next(item for item in report['collections'] if item['collection'] == 'opportunities')
    assert report['sourceShapeStatus'] == 'PASS' and report['status'] == 'UNKNOWN'
    assert entry['recordCount'] == 1 and entry['sha256'] == hashlib.sha256(raw).hexdigest()
    assert 'PRIVATE FIXTURE NAME' not in json.dumps(report)
    assert '9999999999999999.99' not in json.dumps(report)
    assert not report['migrationReady'] and not report['tenantOwnershipVerified']
    assert not report['dataEquivalenceVerified']
    assert (tmp_path / 'opportunities.json').read_bytes() == raw


@pytest.mark.parametrize('raw', [
    '{"fixture":{"id":"fixture"},"fixture":{"id":"fixture"}}',
    '{"fixture":{"id":"fixture","name":"first","name":"second"}}',
    '{"fixture":{"id":"different"}}', '[]', '{"fixture":null}',
    '{"fixture":{"id":"fixture","amount":NaN}}', '{',
])
def test_intelligence_inventory_rejects_invalid_sources(inventory_module, tmp_path, raw):
    (tmp_path / 'customers.json').write_text(raw, encoding='utf-8')
    report = inventory_module.intelligence_json_inventory(tmp_path)
    entry = next(item for item in report['collections'] if item['collection'] == 'customers')
    assert report['status'] == 'FAIL' and entry['status'] == 'FAIL'
    assert entry['recordCount'] is None


def test_intelligence_inventory_cli_never_connects_to_sql(inventory_module, tmp_path, monkeypatch, capsys):
    def forbidden_connection():
        pytest.fail('JSON inventory must not connect to a database')

    monkeypatch.setattr(inventory_module, 'sql_connection', forbidden_connection)
    monkeypatch.setattr(inventory_module, 'pg_connection', forbidden_connection)
    report_path = tmp_path / 'inventory-report.json'
    result = inventory_module.main(['--intelligence-json', str(tmp_path), '--out', str(report_path)])
    assert result == 2
    assert json.loads(report_path.read_text(encoding='utf-8'))['status'] == 'UNKNOWN'
    assert json.loads(capsys.readouterr().out)['migrationReady'] is False


def test_intelligence_inventory_rejects_oversized_input(inventory_module, tmp_path):
    (tmp_path / 'customers.json').write_text('{"fixture":{"id":"fixture"}}', encoding='utf-8')
    report = inventory_module.intelligence_json_inventory(tmp_path, max_file_bytes=8)
    assert report['status'] == 'FAIL'
    assert report['collections'][0]['recordCount'] is None
    assert report['collections'][0]['sha256'] is None


def test_intelligence_inventory_rejects_source_changes(inventory_module, tmp_path, monkeypatch):
    source = tmp_path / 'customers.json'
    source.write_text('{"fixture":{"id":"fixture"}}', encoding='utf-8')
    original_loads = inventory_module.json.loads

    def source_changes_after_read(*args, **kwargs):
        records = original_loads(*args, **kwargs)
        source.write_text('{"fixture":{"id":"fixture","note":"changed"}}', encoding='utf-8')
        return records

    monkeypatch.setattr(inventory_module.json, 'loads', source_changes_after_read)
    report = inventory_module.intelligence_json_inventory(tmp_path)
    assert report['status'] == 'FAIL'
    assert report['collections'][0]['errorCode'] == 'SOURCE_CHANGED'


@pytest.mark.parametrize('name', ['customers.json', 'existing-report.json'])
def test_intelligence_inventory_cli_refuses_to_overwrite_files(inventory_module, tmp_path, name):
    output = tmp_path / name
    original = b'{"fixture":{"id":"fixture"}}'
    output.write_bytes(original)
    with pytest.raises(SystemExit) as raised:
        inventory_module.main(['--intelligence-json', str(tmp_path), '--out', str(output)])
    assert raised.value.code == 2
    assert output.read_bytes() == original


def _post(client, path, payload):
    return client.post(path, data=json.dumps(payload), content_type="application/json")


def _seed(client):
    cust = _post(
        client, "/api/crm/customers", {"name": "Sovereign Bank of Kore"}
    ).get_json()["customer"]
    acc = _post(
        client,
        "/api/crm/accounts",
        {"name": "SBK Treasury", "customer_id": cust["id"], "tier": "strategic"},
    ).get_json()["account"]
    con = _post(
        client,
        "/api/crm/contacts",
        {
            "name": "Ada Kore",
            "account_id": acc["id"],
            "title": "CTO",
            "is_primary": True,
            "email": "ada@sbk.example",
        },
    ).get_json()["contact"]
    opp = _post(
        client,
        "/api/crm/opportunities",
        {
            "name": "Platform rollout",
            "account_id": acc["id"],
            "amount": "1500000.00",
            "currency": "USD",
            "stage": "proposal",
            "champion_identified": True,
            "primary_contact_id": con["id"],
            "expected_close": "2026-09-15",
        },
    ).get_json()["opportunity"]
    return cust, acc, con, opp


def test_customer_360(client):
    cust, acc, con, opp = _seed(client)
    resp = client.get(f"/api/crm/customers/{cust['id']}/360")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["summary"]["account_count"] == 1
    assert data["summary"]["contact_count"] == 1
    assert data["summary"]["open_opportunities"] == 1
    assert data["summary"]["pipeline_value"] == "1500000.00"


def test_relationship_graph_and_neighbours(client):
    cust, acc, con, opp = _seed(client)
    graph = client.get("/api/crm/graph").get_json()
    assert graph["node_count"] >= 4
    assert any(e["relationship"] == "owns" for e in graph["edges"])
    neigh = client.get(f"/api/crm/graph/{acc['id']}?depth=2").get_json()
    ids = {n["id"] for n in neigh["neighbours"]}
    assert cust["id"] in ids and opp["id"] in ids


def test_account_intelligence(client):
    _, acc, _, _ = _seed(client)
    intel = client.get(f"/api/crm/accounts/{acc['id']}/intelligence").get_json()[
        "intelligence"
    ]
    assert 0 <= intel["health_score"] <= 100
    assert intel["open_opportunities"] == 1
    assert intel["pipeline_value"] == "1500000.00"


def test_opportunity_prediction_expected_value(client):
    _, _, _, opp = _seed(client)
    pred = client.get(f"/api/crm/opportunities/{opp['id']}/prediction").get_json()[
        "prediction"
    ]
    assert 0.0 < float(pred["win_probability"]) <= 1.0
    # expected value = amount * probability, computed with Decimal
    assert float(pred["expected_value"]) == pytest.approx(
        1500000.0 * float(pred["win_probability"]), rel=0, abs=0.01
    )


def test_lead_scoring_deterministic(client):
    lead = {
        "name": "Jax",
        "company": "MegaBank",
        "seniority": "c_level",
        "company_employees": 8000,
        "industry": "banking",
        "has_budget": True,
        "timeline_days": 45,
        "engagement": {"demo_requests": 2, "site_visits": 5},
    }
    r1 = _post(client, "/api/crm/leads", lead).get_json()["lead"]["scoring"]
    r2 = ci.score_lead(lead)
    assert r1["score"] == r2["score"]
    assert r1["grade"] == "A"
    assert r1["qualified"] is True


def test_proposal_generation(client):
    _, _, _, opp = _seed(client)
    prop = client.post(f"/api/crm/opportunities/{opp['id']}/proposal").get_json()[
        "proposal"
    ]
    assert prop["total"] == "1500000.00"
    assert prop["prepared_for"]["email"] == "ada@sbk.example"
    assert len(prop["sections"]) == 5


def test_contract_lifecycle_state_machine(client):
    _, acc, _, opp = _seed(client)
    ctr = _post(
        client,
        "/api/crm/contracts",
        {"title": "MSA", "account_id": acc["id"], "opportunity_id": opp["id"]},
    ).get_json()["contract"]
    assert ctr["state"] == "draft"
    # legal path
    ok = _post(
        client, f"/api/crm/contracts/{ctr['id']}/transition", {"to": "in_review"}
    )
    assert ok.status_code == 200
    # illegal jump draft->active is blocked
    bad = _post(client, f"/api/crm/contracts/{ctr['id']}/transition", {"to": "active"})
    assert bad.status_code == 409


def test_revenue_forecast(client):
    _seed(client)
    fc = client.get("/api/crm/forecast/revenue?horizon_months=12").get_json()
    assert float(fc["best_case"]) == 1500000.00
    assert float(fc["weighted_pipeline"]) > 0
    assert "2026-09" in fc["by_month"]


def test_communication_timeline(client):
    cust, acc, _, _ = _seed(client)
    _post(
        client,
        "/api/crm/communications",
        {
            "channel": "email",
            "account_id": acc["id"],
            "subject": "Kickoff",
            "direction": "outbound",
        },
    )
    tl = client.get(f"/api/crm/customers/{cust['id']}/timeline").get_json()["timeline"]
    assert any(ev["type"] == "communication" for ev in tl)
    assert any(ev["type"] == "opportunity" for ev in tl)
