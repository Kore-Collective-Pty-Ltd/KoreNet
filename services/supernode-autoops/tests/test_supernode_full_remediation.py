"""Registry-wide, fail-closed certification-remediation regression tests."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pytest
import yaml
from supernode_autoops.controller import (
    RegistryInvalid,
    certification_gap_findings,
    external_dependencies,
    load_matrix,
    load_registry,
    reconcile_matrix,
    to_work_order,
    work_order_id,
)

ROOT = Path(__file__).resolve().parents[3]
REGISTRY = ROOT / "config/supernodes/supernode-registry.v1.yaml"
MATRIX = ROOT / "config/supernodes/certification-matrix.v1.json"


@pytest.fixture
def canonical():
    return load_registry(REGISTRY), load_matrix(MATRIX)


def test_full_node_inventory_is_reconciled_without_evidence_invention(canonical):
    registry, matrix = canonical
    expected_ids = {n["id"] for n in registry["nodes"]}
    assert len(registry["nodes"]) == len(matrix["nodes"]) == len(expected_ids)
    assert {n["id"] for n in matrix["nodes"]} == expected_ids
    assert matrix["summary"]["byCertification"] == {"NOT_CERTIFIED": len(expected_ids)}
    assert reconcile_matrix(registry, matrix) == []
    findings = certification_gap_findings(registry, matrix)
    external_nodes = {
        n["id"] for n in registry["nodes"] if n.get("hosting") == "EXTERNAL_OPERATOR"
    }
    internal_nodes = {n["id"] for n in registry["nodes"]} - external_nodes
    assert {f.nodeId for f in findings} == internal_nodes
    assert all(f.workOrder and f.data["engineeringDimensions"] for f in findings)
    assert not any(f.nodeId in external_nodes for f in findings)
    assert all("Banking" not in f.data["engineeringDimensions"] for f in findings)
    assert all("Settlement" not in f.data["engineeringDimensions"] for f in findings)
    assert all("Federation" not in f.data["engineeringDimensions"] for f in findings)


def test_work_orders_carry_dimensions_without_claiming_acceptance(canonical):
    registry, matrix = canonical
    findings = certification_gap_findings(registry, matrix)
    orders = [to_work_order(f, registry) for f in findings]
    assert len({o["workOrderId"] for o in orders}) == len(orders)
    assert all(o["state"] == "PENDING" for o in orders)
    assert all("independent" in o["acceptance"] for o in orders)
    assert all(
        o["evidenceRequirements"]["certification"] == "NOT_CERTIFIED" for o in orders
    )
    assert all("requires human approval" in o["description"] for o in orders)


def test_status_or_hosting_drift_is_detected_even_if_node_ids_match(canonical):
    registry, matrix = canonical
    copy = json.loads(json.dumps(matrix))
    copy["nodes"][0]["status"] = "LIVE_HTTP"
    findings = reconcile_matrix(registry, copy)
    assert len(findings) == 1
    assert findings[0].code == "CERTIFICATION_MATRIX_STALE"
    assert any(x["field"] == "status" for x in findings[0].data["drift"])


def test_duplicate_row_and_certification_summary_drift_fail_closed(canonical):
    registry, matrix = canonical
    changed = json.loads(json.dumps(matrix))
    changed["nodes"][1] = dict(changed["nodes"][0])
    findings = reconcile_matrix(registry, changed)
    assert findings[0].code == "CERTIFICATION_MATRIX_STALE"
    changed = json.loads(json.dumps(matrix))
    changed["summary"]["byCertification"] = {"CERTIFIED": len(registry["nodes"])}
    assert reconcile_matrix(registry, changed)[0].code == "CERTIFICATION_MATRIX_STALE"


def test_invalid_matrix_json_fails_closed(tmp_path):
    path = tmp_path / "matrix.json"
    path.write_text("{bad json", encoding="utf-8")
    with pytest.raises(RegistryInvalid):
        load_matrix(path)


def test_multiple_engineering_blockers_get_distinct_work_order_ids(canonical):
    registry, _ = canonical
    node = next(n for n in registry["nodes"] if n["category"] != "INSTITUTIONAL")
    from supernode_autoops.controller import Finding

    a = Finding(
        "ENGINEERING_BLOCKER_OPEN",
        node["id"],
        "LOW",
        "first blocker",
        True,
        {"requirement": "first"},
    )
    b = Finding(
        "ENGINEERING_BLOCKER_OPEN",
        node["id"],
        "LOW",
        "second blocker",
        True,
        {"requirement": "second"},
    )
    assert (
        to_work_order(a, registry)["workOrderId"]
        != to_work_order(b, registry)["workOrderId"]
    )
    assert work_order_id("A", "B") == work_order_id("A", "B")


def test_external_dependences_remain_explicit(canonical):
    registry, _ = canonical
    deps = external_dependencies(registry)
    assert any(
        d["nodeId"] == "SN-AI-GENERAL-BENJII-EXTERNAL"
        and d["internallyActionable"] is False
        for d in deps
    )


def test_all_internal_backlogs_are_reachable_under_bounded_repeated_cycles(canonical):
    from supernode_autoops.controller import Settings, run_cycle
    from supernode_autoops.gates import CLEAR, GateState
    from supernode_autoops.omegaprime import CREATED, EXISTS

    class Sink:
        def __init__(self):
            self.ids = set()

        def configured(self):
            return True

        def register(self, wo, correlation):
            if wo["workOrderId"] in self.ids:
                return EXISTS, wo["workOrderId"]
            self.ids.add(wo["workOrderId"])
            return CREATED, wo["workOrderId"]

    class Publisher:
        def posture(self):
            return "TEST"

        def publish(self, topic, event):
            return True

    sink = Sink()
    settings = Settings(
        registry_path=REGISTRY,
        matrix_path=MATRIX,
        probe_enabled=False,
        max_work_orders=25,
    )
    registry, _ = canonical
    expected = {f.nodeId for f in certification_gap_findings(*canonical)}
    seen = set()
    for _ in range(3):
        cycle = run_cycle(
            settings,
            gate=lambda: GateState(CLEAR, "test"),
            probe_fn=lambda _: (_ for _ in ()).throw(AssertionError("no probes")),
            sink=sink,
            publisher=Publisher(),
            correlation_id="integration-corr",
        )
        assert cycle.exit_code == 0
        assert cycle.report["registry"]["nodes"] == len(registry["nodes"])
        assert cycle.report["mode"] == "FULL"
        assert sum(w["state"] == CREATED for w in cycle.report["workOrders"]) <= 25
        seen.update(
            w["nodeId"]
            for w in cycle.report["workOrders"]
            if w["code"] == "SUPERNODE_EVIDENCE_BACKLOG"
            and w["state"] in (CREATED, EXISTS)
        )
    assert seen == expected
    assert "SN-AI-GENERAL-BENJII-EXTERNAL" not in seen


def test_mqsga_work_orders_and_matrix_are_independently_gated(canonical):
    registry, matrix = canonical
    count = len(registry["nodes"])
    assert matrix["mqsga"]["summary"] == {
        "required": count,
        "notEvidenced": count,
        "independentlyVerified": 0,
    }
    orders = [
        to_work_order(f, registry) for f in certification_gap_findings(*canonical)
    ]
    expected_ids = {
        n["id"] for n in registry["nodes"] if n["hosting"] != "EXTERNAL_OPERATOR"
    }
    assert len(orders) == len(expected_ids)
    assert {w["nodeId"] for w in orders} == expected_ids
    assert all(w["mqsga"]["required"] for w in orders)
    assert all(len(w["mqsga"]["requiredGates"]) == 16 for w in orders)
    assert all(
        w["mqsga"]["auditId"] is None and not w["mqsga"]["sealVerified"] for w in orders
    )
    assert all("ControlsVerified" in w["mqsga"]["releaseCondition"] for w in orders)


def test_offline_matrix_cannot_forge_mqsga_verification(canonical):
    registry, matrix = canonical
    forged = json.loads(json.dumps(matrix))
    node = forged["nodes"][0]["mqsga"]
    node["status"] = "ControlsVerified"
    node["auditId"] = "mqsga-forged"
    node["sealVerified"] = True
    result = reconcile_matrix(registry, forged)
    assert len(result) == 1
    assert result[0].code == "CERTIFICATION_MATRIX_STALE"
    assert any(d["field"] == "mqsgaUntrustedAssertion" for d in result[0].data["drift"])


def test_mqsga_still_requires_audit_when_engineering_gaps_are_filled(canonical):
    registry, matrix = canonical
    completed_engineering = json.loads(json.dumps(matrix))
    row = next(n for n in completed_engineering["nodes"] if n["id"] == "SN-CORE-KOREID")
    row["outstandingDimensions"] = []
    row["certification"] = "NOT_CERTIFIED"
    audit_work = [
        f
        for f in certification_gap_findings(registry, completed_engineering)
        if f.nodeId == "SN-CORE-KOREID"
    ]
    assert len(audit_work) == 1
    assert audit_work[0].data["engineeringDimensions"] == []
    assert audit_work[0].data["mqsga"]["status"] == "NOT_EVIDENCED"
    assert to_work_order(audit_work[0], registry)["mqsga"]["auditId"] is None


def test_certified_claim_and_rebalanced_summary_cannot_bypass_mqsga(canonical):
    registry, matrix = canonical
    forged = json.loads(json.dumps(matrix))
    forged["nodes"][0]["certification"] = "CERTIFIED"
    forged["summary"]["byCertification"] = {
        "CERTIFIED": 1,
        "NOT_CERTIFIED": len(registry["nodes"]) - 1,
    }
    findings = reconcile_matrix(registry, forged)
    assert len(findings) == 1
    assert findings[0].code == "CERTIFICATION_MATRIX_STALE"
    assert any(
        d["field"] == "mqsgaUntrustedAssertion" for d in findings[0].data["drift"]
    )
