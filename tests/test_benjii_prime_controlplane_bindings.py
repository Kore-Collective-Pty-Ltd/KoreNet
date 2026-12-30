from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest
import yaml

_REPO = Path(__file__).resolve().parents[1]
_SHARED = _REPO / "services" / "shared"
_SERVICE = _REPO / "services" / "benjii-prime"
_APP = _SERVICE / "app.py"


def _load_app():
    """Load services/benjii-prime/app.py under a unique module name.

    Avoids colliding with other top-level `app` modules in the test session and
    keeps the service self-contained (gate/quest disabled, no external deps)."""
    if str(_SHARED) not in sys.path:
        sys.path.insert(0, str(_SHARED))
    if str(_SERVICE) not in sys.path:
        sys.path.insert(0, str(_SERVICE))
    os.environ.setdefault("QUEST_ENFORCE", "false")
    os.environ.setdefault("BENJII_GATE_ENFORCE", "false")
    spec = importlib.util.spec_from_file_location("benjii_prime_app", _APP)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def client_and_app():
    fastapi_testclient = pytest.importorskip("fastapi.testclient")
    bpa = _load_app()
    return fastapi_testclient.TestClient(bpa.app), bpa


def test_bindings_report_all_declared_targets(client_and_app) -> None:
    client, bpa = client_and_app
    r = client.get("/api/v1/controlplane/bindings", params={"correlationId": "COR-X"})
    assert r.status_code == 200
    d = r.json()
    assert d["correlationId"] == "COR-X"
    assert d["declaredTargets"] == bpa._CONTROL_PLANE_TARGETS
    reported = {b["target"] for b in d["bindings"]}
    assert reported == set(bpa._CONTROL_PLANE_TARGETS)
    assert d["missingFromReport"] == []


def test_bindings_are_honest_and_well_formed(client_and_app) -> None:
    client, _bpa = client_and_app
    d = client.get("/api/v1/controlplane/bindings").json()
    for b in d["bindings"]:
        assert {"target", "role", "inProcess", "status", "detail"} <= set(b)
        assert b["status"] in {"bound", "degraded", "not-wired"}
        assert isinstance(b["inProcess"], bool)
    targets = {b["target"]: b for b in d["bindings"]}
    # These surfaces live inside the control-plane process itself.
    for t in (
        "VectorMesh",
        "fabric-proxy-mcp",
        "EventBus",
        "queryFleet",
        "routeToAgent",
    ):
        assert targets[t]["inProcess"] is True
    # correlationId is always present (contract: end-to-end correlation).
    assert d["correlationId"]


def test_bindings_endpoint_is_read_only_open_path(client_and_app) -> None:
    _client, bpa = client_and_app
    # Must be an observability-open path so it stays diagnosable under the gate.
    assert "/api/v1/controlplane/bindings" in bpa._QUEST_OPEN_PATHS
    assert "/api/v1/koreid/verify-lineage" in bpa._QUEST_OPEN_PATHS
    assert "/api/v1/prime/autonomy-policy" in bpa._QUEST_OPEN_PATHS
    assert "/api/v1/prime/orchestrate" not in bpa._QUEST_OPEN_PATHS


def test_benjii_autonomy_policy_is_bounded_and_machine_readable(
    client_and_app,
) -> None:
    client, _bpa = client_and_app
    response = client.get("/api/v1/prime/autonomy-policy")

    assert response.status_code == 200
    policy = response.json()
    assert policy["enabled"] is True
    assert policy["mode"] == "BOUNDED_LIVE_GATED_AUTONOMY"
    assert "diagnose" in policy["autonomousCapabilities"]
    assert "money-movement" in policy["gatedCapabilities"]
    assert policy["stateChangeGate"] == {
        "confirmationPhraseRequired": True,
        "pnrPreflightRequired": True,
        "killSwitchSupreme": True,
        "selfConfirmationForbidden": True,
    }


@pytest.mark.parametrize(
    ("action", "declared_kind", "expected_kind"),
    [
        ("monitor settlement health", "read", "read"),
        ("dispatch", None, "dispatch"),
        ("dispatch", "shadow", "shadow"),
        ("dispatch", "sandbox", "sandbox"),
        ("sandbox probe", "read", "sandbox"),
        ("simulate route", "read", "shadow"),
        ("deploy service", "sandbox", "commit"),
        ("dispatch", "commit", "commit"),
        ("dispatch", "arm", "arm"),
        ("unknown action", None, "shadow"),
        ("dispatch payment", None, "shadow"),
        ("simulate liquidity rebalance", "shadow", "shadow"),
        ("create evidence report", "shadow", "shadow"),
        ("mint KORE assets", "read", "commit"),
        ("deploy treasury service", "read", "commit"),
        ("update settlement ledger", "read", "commit"),
        ("rotate vault credentials", "shadow", "commit"),
        ("arm live-fire corridor", "read", "arm"),
    ],
)
def test_declared_kind_cannot_downgrade_sensitive_actions(
    client_and_app, action: str, declared_kind: str, expected_kind: str
) -> None:
    _client, bpa = client_and_app
    assert bpa._classify_step(action, declared_kind) == expected_kind


def test_orchestration_keeps_sensitive_steps_proposal_only(client_and_app) -> None:
    client, _bpa = client_and_app
    response = client.post(
        "/api/v1/prime/orchestrate",
        json={
            "objective": "Observe and propose remediation",
            "correlation_id": "COR-BOUNDED-AUTONOMY",
            "steps": [
                {"action": "diagnose payment latency", "kind": "read"},
                {"action": "settle payment", "kind": "read"},
                {"action": "self arm live-fire corridor", "kind": "read"},
            ],
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "LIVE_GATED"
    assert body["gatedStepCount"] == 2
    assert body["plan"][0]["autoExecutable"] is True
    for step in body["plan"][1:]:
        assert step["autoExecutable"] is False
        assert step["status"] == "PROPOSED_AWAITING_CONFIRMATION"
        assert step["pnrPreflightRequired"] is True


def test_orchestration_separates_live_dispatch_from_nonproduction(
    client_and_app,
) -> None:
    client, _bpa = client_and_app
    response = client.post(
        "/api/v1/prime/orchestrate",
        json={
            "objective": "Classification regression",
            "steps": [
                {"action": "dispatch", "agent": "ops"},
                {"action": "dispatch", "kind": "shadow"},
                {"action": "sandbox probe"},
                {"action": "unknown action"},
            ],
        },
    )
    assert response.status_code == 200
    plan = response.json()["plan"]
    assert plan[0]["kind"] == "dispatch"
    assert plan[0]["status"] == "DISPATCH_PLAN_ONLY"
    assert plan[0]["autoExecutable"] is False
    assert response.json()["executionVerified"] is False
    assert [step["kind"] for step in plan[1:]] == ["shadow", "sandbox", "shadow"]
    for step in plan[1:]:
        assert step["status"] == "NON_PRODUCTION_ONLY"
        assert step["autoExecutable"] is False


def test_service_index_is_honest_and_read_only(client_and_app) -> None:
    client, _bpa = client_and_app
    response = client.get("/")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "<h1>Benjii Prime</h1>" in response.text
    assert "benjii-prime.korenet.cloud" in response.text
    assert "benjiiprime.korenet.cloud" in response.text
    assert "https://benjii.korenet.cloud" in response.text
    assert "Public mutations</dt><dd>Disabled" in response.text
    assert "/api/v1/controlplane/bindings" in response.text


def test_public_ingress_contains_only_real_safe_routes() -> None:
    import yaml

    root = Path(__file__).resolve().parents[1]
    manifest = yaml.safe_load(
        (root / "services" / "benjii-prime" / "ingress.yaml").read_text(
            encoding="utf-8"
        )
    )
    rules = manifest["spec"]["rules"]
    assert [rule["host"] for rule in rules] == [
        "benjii-prime.korenet.cloud",
        "benjiiprime.korenet.cloud",
        "benjiimirror.korenet.cloud",
    ]
    paths = {path["path"]: path["pathType"] for path in rules[0]["http"]["paths"]}
    assert paths["/"] == "Exact"
    assert paths["/healthz"] == "Exact"
    assert paths["/api/v1/controlplane/bindings"] == "Exact"
    assert paths["/api/v1/prime/autonomy-policy"] == "Exact"
    assert paths["/api/v1/prime/orchestrate"] == "Prefix"
    assert "/api/v1/prime/desks" not in paths
    assert "/api/v1/prime/desk-brief" not in paths
    assert "/api/v1/docs/sync" not in paths
    assert "/api/v1/crm" not in paths


def test_production_chart_owns_the_same_path_restricted_ingress() -> None:
    import yaml

    root = Path(__file__).resolve().parents[1]
    values = yaml.safe_load(
        (root / "Infrastructure" / "helm" / "benjii-prime" / "values.yaml").read_text(
            encoding="utf-8"
        )
    )
    production = yaml.safe_load(
        (
            root / "Infrastructure" / "helm" / "benjii-prime" / "values-production.yaml"
        ).read_text(encoding="utf-8")
    )
    chart_paths = {
        item["path"]: item["pathType"] for item in values["ingress"]["paths"]
    }

    assert production["ingress"]["enabled"] is True
    assert values["replicaCount"] == 1
    assert values["strategy"]["type"] == "Recreate"
    assert production["canary"]["weight"] == 100
    assert production["canary"]["steps"] == [100]
    assert values["ingress"]["enabled"] is False
    assert values["ingress"]["hosts"] == [
        "benjii-prime.korenet.cloud",
        "benjiiprime.korenet.cloud",
        "benjiimirror.korenet.cloud",
    ]
    assert chart_paths["/api/v1/prime/autonomy-policy"] == "Exact"
    assert chart_paths["/api/v1/prime/orchestrate"] == "Prefix"
    assert "/api/v1/prime/instances" not in chart_paths
    assert "/api/v1/runtime/command" not in chart_paths


def test_chart_renders_config_as_authoritative_container_environment() -> None:
    root = Path(__file__).resolve().parents[1]
    deployment = (
        root
        / "Infrastructure"
        / "helm"
        / "benjii-prime"
        / "templates"
        / "deployment.yaml"
    ).read_text(encoding="utf-8")

    assert "range $envName, $envValue := .Values.config" in deployment
    assert "value: {{ $envValue | quote }}" in deployment


def test_release_workflow_isolates_staging_from_production() -> None:
    root = Path(__file__).resolve().parents[1]
    workflow = (root / ".github" / "workflows" / "benjii-prime-release.yml").read_text(
        encoding="utf-8"
    )
    staging_values = yaml.safe_load(
        (
            root / "Infrastructure" / "helm" / "benjii-prime" / "values-staging.yaml"
        ).read_text(encoding="utf-8")
    )
    production_values = yaml.safe_load(
        (
            root / "Infrastructure" / "helm" / "benjii-prime" / "values-production.yaml"
        ).read_text(encoding="utf-8")
    )

    assert "STAGING_NAMESPACE: benjii-prime-staging" in workflow
    assert "STAGING_RELEASE_NAME: benjii-prime-staging" in workflow
    assert "helm upgrade --install ${{ env.STAGING_RELEASE_NAME }}" in workflow
    assert "-n ${{ env.STAGING_NAMESPACE }}" in workflow
    assert "--set config.AKS_NAMESPACE=${{ env.STAGING_NAMESPACE }}" in workflow
    assert "--set config.AKS_RELEASE_NAME=${{ env.STAGING_RELEASE_NAME }}" in workflow
    assert "rollout status deploy/benjii-prime --timeout=600s" in workflow
    assert "rollout status deploy/${{ env.STAGING_RELEASE_NAME }}" not in workflow
    assert 'echo "build_required=true" >> "$GITHUB_OUTPUT"' in workflow
    assert 'echo "build_required=false" >> "$GITHUB_OUTPUT"' in workflow
    assert "if: steps.tag.outputs.build_required == 'true'" in workflow
    assert "if: steps.tag.outputs.build_required == 'false'" in workflow
    assert "Verify prebuilt release image" in workflow
    assert "az acr repository show" in workflow
    assert "probe_json()" in workflow
    assert "probe_status()" in workflow
    assert "for attempt in $(seq 1 24)" in workflow
    assert "Canary JSON probe failed after ingress reconciliation" in workflow
    assert "Canary status probe failed" in workflow
    assert (
        "services/http:${{ env.RELEASE_NAME }}:80/proxy/api/v1/runtime/health"
        in workflow
    )
    assert '| grep -q \'"status":"ok"\'' in workflow
    assert staging_values["config"]["RUNTIME_ENV"] == "staging"
    assert staging_values["config"]["BENJII_REQUIRE_SERVICE_BUS"] == "false"
    assert production_values["config"]["RUNTIME_ENV"] == "production"
    assert production_values["config"]["BENJII_REQUIRE_SERVICE_BUS"] == "true"


def test_verify_lineage_accepts_direct_genesis_anchor(client_and_app) -> None:
    client, bpa = client_and_app
    payload = {"tenant": "vector-zulu", "purpose": "agent-lineage"}
    kore_id = bpa.koreid.mint("AGT", "VZ", payload)

    response = client.post(
        "/api/v1/koreid/verify-lineage",
        headers={"X-Correlation-Id": "corr-vz-lineage-001"},
        json={
            "kore_id": kore_id,
            "type": "AGT",
            "domain": "VZ",
            "payload": payload,
            "parent": "GENESIS-07",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["correlationId"] == "corr-vz-lineage-001"
    assert body["structurally_valid"] is True
    assert body["routing"]["type"] == "AGT"
    assert body["routing"]["domain"] == "VZ"
    assert body["integrity_checked"] is True
    assert body["integrity_verified"] is True
    assert body["genesis_anchored"] is True


def test_verify_lineage_distinguishes_parent_and_tampering(client_and_app) -> None:
    client, bpa = client_and_app
    parent = bpa.koreid.mint("AGT", "PRIME", {"authority": "parent"})
    payload = {"tenant": "vector-zulu"}
    child = bpa.koreid.mint("AGT", "VZ", payload, parent=parent)

    verified = client.post(
        "/api/v1/koreid/verify-lineage",
        json={
            "kore_id": child,
            "type": "AGT",
            "domain": "VZ",
            "payload": payload,
            "parent": parent,
        },
    ).json()
    tampered = client.post(
        "/api/v1/koreid/verify-lineage",
        json={
            "kore_id": child,
            "type": "AGT",
            "domain": "VZ",
            "payload": {"tenant": "other"},
            "parent": parent,
        },
    ).json()

    assert verified["integrity_verified"] is True
    assert verified["genesis_anchored"] is False
    assert tampered["integrity_verified"] is False
    assert tampered["genesis_anchored"] is False


def test_verify_lineage_fails_closed_for_missing_or_malformed_inputs(
    client_and_app,
) -> None:
    client, bpa = client_and_app
    kore_id = bpa.koreid.mint("AGT", "VZ", {"tenant": "vector-zulu"})

    structure_only = client.post(
        "/api/v1/koreid/verify-lineage", json={"kore_id": kore_id}
    ).json()
    incomplete = client.post(
        "/api/v1/koreid/verify-lineage",
        json={"kore_id": kore_id, "type": "AGT"},
    ).json()
    malformed = client.post(
        "/api/v1/koreid/verify-lineage", json={"kore_id": "not-a-koreid"}
    ).json()

    assert structure_only["integrity_checked"] is False
    assert structure_only["genesis_anchored"] is None
    assert incomplete["integrity_verified"] is False
    assert incomplete["genesis_anchored"] is None
    assert malformed["structurally_valid"] is False


def test_vector_zulu_agent_bootstrap_is_stable_and_genesis_linked(
    client_and_app,
) -> None:
    client, bpa = client_and_app
    config = (
        '[{"instance_id":"vector-zulu","type":"AGT","domain":"VZ",'
        '"payload":{"tenant":"vector-zulu","subject":"tenant:vector-zulu",'
        '"role":"integration-partner"},"parent":"GENESIS-07",'
        '"created_at":"2026-07-15T00:00:00Z"}]'
    )

    first = bpa._bootstrap_partner_agents(config)
    second = bpa._bootstrap_partner_agents(config)
    instances = client.get("/api/v1/prime/instances").json()
    vector_zulu = next(
        item for item in instances if item["instance_id"] == "vector-zulu"
    )

    assert first == second
    assert first["vector-zulu"].startswith("KID-AGT-VZ-20260715-")
    assert vector_zulu["kore_id"] == first["vector-zulu"]
    assert vector_zulu["status"] == "aligned"


def test_dispatch_plan_identity_is_stable_and_not_worker_execution(client_and_app):
    client, _bpa = client_and_app
    cid = "29047744-de6a-4213-a6bd-8fbfd79606e4"
    body = {
        "objective": "Dispatch an evidence request",
        "correlation_id": cid,
        "steps": [{
            "action": "dispatch",
            "kind": "dispatch",
            "agent": "benjii-prime",
            "params": {"messageId": "a" * 32, "correlationId": cid},
        }],
    }
    first = client.post("/api/v1/prime/orchestrate", json=body).json()
    second = client.post("/api/v1/prime/orchestrate", json=body).json()
    other = client.post(
        "/api/v1/prime/orchestrate", json={**body, "objective": "Different intent"}
    ).json()
    assert first["planId"] == second["planId"]
    assert first["planId"] != other["planId"]
    assert first["correlationId"] == cid
    assert first["executionVerified"] is False
    assert first["plan"][0]["status"] == "DISPATCH_PLAN_ONLY"
    assert first["plan"][0]["autoExecutable"] is False
