"""Runbook amendment A1-A42 tests — data authority, cutover, gates."""

import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pcf import dataestate  # noqa: E402
from pcf.dataestate import (  # noqa: E402
    CutoverStateMachine,
    DataStoreRecord,
    PostgresDependencyWatcher,
    ProductionDataAuthorityRegistry,
    data_dependency_graph,
    data_estate_inventory,
    detect_dual_authority,
    genesis_gate,
    migration_reconciliation,
    pre_migration_proof,
    production_data_authority_gate,
)

CFG = os.path.join(
    os.path.dirname(__file__),
    "../../../config/omegafinal/data-authority.v1.yaml",
)


def test_image_packages_authority_registry_and_source_revision():
    dockerfile = (Path(__file__).parents[1] / "Dockerfile").read_text(encoding="utf-8")
    assert "COPY config/omegafinal/data-authority.v1.yaml ./config/omegafinal/data-authority.v1.yaml" in dockerfile
    assert "ARG SOURCE_SHA" in dockerfile
    assert "LABEL org.opencontainers.image.revision=${SOURCE_SHA}" in dockerfile
    assert "groupadd --gid 1000 korenet" in dockerfile
    assert "useradd --uid 1000 --gid korenet" in dockerfile
    assert "USER 1000:1000" in dockerfile
    assert dockerfile.index("USER 1000:1000") < dockerfile.index('CMD ["uvicorn"')
    assert Path(CFG).is_file()


def test_registry_loads_declared_sql_authority_and_remaining_pending():
    reg = ProductionDataAuthorityRegistry.load(CFG)
    d = reg.for_domain("PAYMENT_LIFECYCLE")
    assert d.current_authority.startswith("SQL")
    assert d.target_authority.startswith("SQL")
    assert not d.migration_required
    # EVENT_HISTORY deliberately stays on Service Bus (A6)
    assert not reg.for_domain("EVENT_HISTORY").migration_required
    pending = reg.migration_pending()
    assert "TRANSACTION_TWIN" in pending
    assert "PAYMENT_LIFECYCLE" not in pending and "EVENT_HISTORY" not in pending


def test_storage_readiness_preserves_explicit_exceptions_and_reports_unconverted_domains():
    report = ProductionDataAuthorityRegistry.load(CFG).storage_readiness()
    assert not report["declarationsAligned"]
    assert not report["runtimeVerified"]
    pending = {entry["domain"] for entry in report["blockers"]}
    assert {"TRANSACTION_TWIN", "CASE_STATE", "KSSCP_REGISTRY"} <= pending
    exceptions = {entry["domain"]: entry["targetAuthority"] for entry in report["explicitExceptions"]}
    assert exceptions["EVENT_HISTORY"] == "SERVICEBUS"
    assert exceptions["EVIDENCE_VAULT"] == "BLOB_IMMUTABLE"
    assert exceptions["AUDIT_TRAIL"] == "APPEND_ONLY_AUDIT_STORE"


def test_storage_readiness_rejects_empty_unknown_and_duplicate_registry_entries():
    assert not ProductionDataAuthorityRegistry([], "fixture").storage_readiness()["declarationsAligned"]
    unknown = dataestate.DataAuthorityEntry("unknown", "OPERATIONAL", "UNKNOWN", "UNKNOWN", False)
    assert not ProductionDataAuthorityRegistry([unknown], "fixture").storage_readiness()["declarationsAligned"]
    sql = dataestate.DataAuthorityEntry("sql", "OPERATIONAL", "SQL:korenet-sql", "SQL:korenet-sql", False)
    assert not ProductionDataAuthorityRegistry([sql, sql], "fixture").storage_readiness()["declarationsAligned"]


def test_storage_readiness_accepts_aligned_sql_and_specced_non_sql_without_claiming_runtime_verification():
    sql = dataestate.DataAuthorityEntry("sql", "OPERATIONAL", "SQL:korenet-sql", "SQL:korenet-sql", False)
    evidence = dataestate.DataAuthorityEntry("evidence", "EVIDENCE", "BLOB_IMMUTABLE", "BLOB_IMMUTABLE", False)
    registry = ProductionDataAuthorityRegistry([sql, evidence], "fixture")
    report = registry.storage_readiness()
    assert report["declarationsAligned"]
    assert not report["runtimeVerified"]
    assert registry.entries == [sql, evidence]
    assert report["explicitExceptions"] == [{"domain": "evidence", "targetAuthority": "BLOB_IMMUTABLE"}]


def test_inventory_and_dependency_graph():
    recs = [
        DataStoreRecord(service="pcf", database="korenetprog",
                        schema_name="settlement", store="canonical_payment",
                        domain="PAYMENT_LIFECYCLE", access="READ",
                        platform="POSTGRESQL", data_class="AUTHORITATIVE_TRANSACTIONAL",
                        authority="AUTHORITATIVE", secret_ref="KORENET_PG_CONNECTION_STRING"),
        DataStoreRecord(service="ksscp-sidecar", database="korenetprog",
                        schema_name="ksscp", store="registry",
                        domain="KSSCP_REGISTRY", access="READ_WRITE",
                        platform="POSTGRESQL", data_class="CONFIGURATION",
                        authority="AUTHORITATIVE"),
    ]
    inv = data_estate_inventory(recs)
    assert inv["recordCount"] == 2 and inv["platforms"]["POSTGRESQL"] == 2
    g = data_dependency_graph(recs)
    assert "pcf" in g["services"] and g["graphHash"]


def test_dual_authority_detection():
    v = detect_dual_authority("PAYMENT_LIFECYCLE",
                              ["POSTGRESQL:korenetprog", "SQL:korenet-sql"])
    assert v and v["exception"] == "DATA_AUTHORITY_VIOLATION"
    assert detect_dual_authority("PAYMENT_LIFECYCLE", ["SQL:korenet-sql"]) is None


def test_pre_migration_proof_and_reconciliation():
    proof = pre_migration_proof(
        domain="LEDGER_ENTRIES", source="POSTGRESQL:korenetprog",
        row_counts={"ledger_entries": 1000},
        identifier_counts={"uetr": 1000},
        control_totals={"debits": "5000.00"},
    )
    assert proof["type"] == "POSTGRES_PRE_MIGRATION_PROOF" and proof["proofHash"]
    ok = migration_reconciliation(domain="LEDGER_ENTRIES", migration_id="M1",
                                  checks=[{"name": "rows", "match": True}])
    assert ok["result"] == "PASS" and ok["cutoverPermitted"]
    bad = migration_reconciliation(domain="LEDGER_ENTRIES", migration_id="M1",
                                   checks=[{"name": "rows", "match": False}])
    assert bad["exception"] == "SQL_MIGRATION_RECONCILIATION_EXCEPTION"
    assert not bad["cutoverPermitted"]  # A18 — do not cut over


def test_cutover_state_machine_gates():
    sm = CutoverStateMachine()
    sm.advance("PAYMENT_LIFECYCLE", "MIGRATING", migration_id="M1")
    # A18 — cannot mark reconciled/authoritative without PASS proof
    try:
        sm.advance("PAYMENT_LIFECYCLE", "SQL_AUTHORITATIVE")
        assert False
    except PermissionError:
        pass
    proof = migration_reconciliation(domain="PAYMENT_LIFECYCLE", migration_id="M1",
                                     checks=[{"name": "all", "match": True}])
    sm.advance("PAYMENT_LIFECYCLE", "RECONCILED", proof=proof, migration_id="M1")
    sm.advance("PAYMENT_LIFECYCLE", "SQL_ONLY_VALIDATED", proof=proof)
    st = sm.advance("PAYMENT_LIFECYCLE", "SQL_AUTHORITATIVE", proof=proof)
    assert st["state"] == "SQL_AUTHORITATIVE"
    assert st["history"][-1]["authorityCutoverTimestamp"]  # A23
    # A24 — quarantine follows authority
    sm.advance("PAYMENT_LIFECYCLE", "POSTGRES_QUARANTINED")
    # A28 — decommission gate requires all six
    gate = sm.can_decommission_postgres(
        "PAYMENT_LIFECYCLE", reconciliation_pass=True, sql_only_pass=True,
        dependencies_zero=True, dr_validated=True,
        rollback_window_complete=False, retention_satisfied=True)
    assert not gate["decommissionPermitted"]


def test_postgres_dependency_watcher():
    sm = CutoverStateMachine()
    watcher = PostgresDependencyWatcher(sm)
    rec = watcher.observe(domain="PAYMENT_LIFECYCLE", workload="pcf",
                          operation="READ")
    assert rec["alert"] is None  # still postgres-authoritative — expected
    sm.advance("PAYMENT_LIFECYCLE", "MIGRATING")
    proof = migration_reconciliation(domain="PAYMENT_LIFECYCLE", migration_id="M",
                                     checks=[{"name": "x", "match": True}])
    sm.advance("PAYMENT_LIFECYCLE", "RECONCILED", proof=proof)
    sm.advance("PAYMENT_LIFECYCLE", "SQL_ONLY_VALIDATED", proof=proof)
    sm.advance("PAYMENT_LIFECYCLE", "SQL_AUTHORITATIVE", proof=proof)
    w = watcher.observe(domain="PAYMENT_LIFECYCLE", workload="old-report",
                        operation="WRITE")
    assert w["alert"] == "KRPT_POSTGRES_WRITE_AFTER_CUTOVER"  # A38
    assert watcher.unresolved()


def test_production_data_authority_gate_no_go():
    reg = ProductionDataAuthorityRegistry.load(CFG)
    sm = CutoverStateMachine()
    watcher = PostgresDependencyWatcher(sm)
    gate = production_data_authority_gate(reg, sm, watcher)
    assert gate["result"] == "NO_GO"
    assert not gate["genesisFinalisationPermitted"]  # A34
    assert "TRANSACTION_TWIN" in gate["migrationPending"]
    assert not gate["conditions"]["sourceTargetReconciliationPass"]


def test_a38_observer_exceptions():
    reg = ProductionDataAuthorityRegistry.load(CFG)
    sm = CutoverStateMachine()
    watcher = PostgresDependencyWatcher(sm)
    exc = dataestate.data_authority_exceptions(
        reg, sm, watcher,
        writable_by_domain={
            "LEDGER_ENTRIES": ["POSTGRESQL:korenetprog", "SQL:korenet-sql"]},
        recon_results={"LEDGER_ENTRIES": "FAIL"},
        schema_hashes={"PAYMENT_LIFECYCLE": "DRIFTED"},
    )
    kinds = {e["exception"] for e in exc}
    assert "DATA_AUTHORITY_VIOLATION" in kinds       # A38 multi-writable
    assert "SQL_RECONCILIATION_BREAK" in kinds
    assert "KRPT_SQL_SCHEMA_DRIFT" in kinds
    assert "MIGRATION_PENDING" in kinds              # honest pending state


def test_genesis_gate_requires_data_authority():
    g = genesis_gate(data_authority_verified=False,
                     omegafinal_post_sql_recon="PASS",
                     genesis_sql_recon="PASS")
    assert not g["genesisFinalisationPermitted"]  # A34/A42 — never seal early
    g2 = genesis_gate(data_authority_verified=True,
                      omegafinal_post_sql_recon="PASS",
                      genesis_sql_recon="PASS")
    assert g2["genesisFinalisationPermitted"]
