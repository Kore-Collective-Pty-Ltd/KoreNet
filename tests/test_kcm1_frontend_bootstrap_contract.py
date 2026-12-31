import ast
import json
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "deploy" / "k8s" / "kcm1-frontend" / "deployment.yaml"
INGRESS = ROOT / "deploy" / "k8s" / "ingress" / "korenet-kcm1.ingress.json"
WORKFLOW = ROOT / ".github" / "workflows" / "kcm1-frontend-bootstrap.yml"
DOCKERFILE = ROOT / "frontend" / "Dockerfile"
KCM1_NGINX = ROOT / "frontend" / "nginx.kcm1.conf"
APP = ROOT / "frontend" / "src" / "App.tsx"
KCM1_DASHBOARD = (
    ROOT / "frontend" / "src" / "components" / "Kcm1OperationsDashboard.tsx"
)
BUILD_WORKFLOW = ROOT / ".github" / "workflows" / "kcm1-frontend-build.yml"
UNIFY_INGRESS = ROOT / "deploy" / "k8s" / "unify-commandcenter-ingress.yaml"
TIER_ONE_CONTRACTS = ROOT / "services" / "tier-one-trading" / "contracts.py"


def test_kcm1_manifest_is_digest_pinned_and_two_replica() -> None:
    documents = [
        item
        for item in yaml.safe_load_all(MANIFEST.read_text(encoding="utf-8"))
        if item
    ]
    deployment = next(item for item in documents if item["kind"] == "Deployment")
    service = next(item for item in documents if item["kind"] == "Service")

    # 79443ce60c added durable scale-control annotations (approved replica
    # count + human-gated scale-down) — pin them explicitly so the guard
    # cannot be silently removed.
    assert deployment["metadata"] == {
        "name": "kcm1-frontend",
        "namespace": "default",
        "labels": deployment["metadata"]["labels"],
        "annotations": {
            "korenet.io/approved-replicas": "2",
            "korenet.io/scale-down-requires": "authenticated-human-instruction",
        },
    }
    assert deployment["spec"]["replicas"] == 2
    image = deployment["spec"]["template"]["spec"]["containers"][0]["image"]
    assert image.startswith("korenetsacr.azurecr.io/korenet/kcm1-frontend@sha256:")
    assert service["metadata"]["name"] == "kcm1-frontend"


def test_kcm1_has_least_privilege_accounts_orchestrator_network_access() -> None:
    documents = [
        item
        for item in yaml.safe_load_all(MANIFEST.read_text(encoding="utf-8"))
        if item
    ]
    policy = next(item for item in documents if item["kind"] == "NetworkPolicy")

    assert policy["metadata"] == {
        "name": "allow-kcm1-to-accounts-orchestrator",
        "namespace": "korenet",
    }
    assert policy["spec"]["podSelector"]["matchLabels"] == {
        "app.kubernetes.io/instance": "korenet-akskoreneet",
        "app.kubernetes.io/name": "accounts-orchestrator",
    }
    ingress = policy["spec"]["ingress"][0]
    assert ingress["from"] == [
        {
            "namespaceSelector": {
                "matchLabels": {"kubernetes.io/metadata.name": "default"}
            },
            "podSelector": {"matchLabels": {"app": "kcm1-frontend"}},
        }
    ]
    assert ingress["ports"] == [{"protocol": "TCP", "port": 8081}]


def test_kcm1_readiness_rejects_generic_vip_portal_content() -> None:
    documents = [
        item
        for item in yaml.safe_load_all(MANIFEST.read_text(encoding="utf-8"))
        if item
    ]
    deployment = next(item for item in documents if item["kind"] == "Deployment")
    readiness = deployment["spec"]["template"]["spec"]["containers"][0][
        "readinessProbe"
    ]
    command = " ".join(readiness["exec"]["command"])

    assert "kcm1-build-identity" in command
    assert "KCM1 | Monetary Operations Platform" in command
    assert "/api/unify/health" in command


def test_kcm1_desired_ingress_targets_dedicated_service() -> None:
    ingress = json.loads(INGRESS.read_text(encoding="utf-8"))
    backend = ingress["spec"]["rules"][0]["http"]["paths"][0]["backend"]["service"]

    assert backend == {"name": "kcm1-frontend", "port": {"number": 80}}


def test_unify_public_host_has_one_canonical_command_center_backend() -> None:
    ingress = yaml.safe_load(UNIFY_INGRESS.read_text(encoding="utf-8"))
    rules = ingress["spec"]["rules"]

    assert [item["host"] for item in rules] == ["unify.korenet.cloud"]
    assert rules[0]["http"]["paths"][0]["backend"]["service"] == {
        "name": "command-dashboard",
        "port": {"number": 8080},
    }


def test_kcm1_image_selects_kcm_proxy_and_keeps_other_api_paths_closed() -> None:
    dockerfile = DOCKERFILE.read_text(encoding="utf-8")
    nginx = KCM1_NGINX.read_text(encoding="utf-8")

    assert "ARG PORTAL_VARIANT=default" in dockerfile
    assert 'if [ "$PORTAL_VARIANT" = "kcm1" ]' in dockerfile
    assert "cp /tmp/nginx.kcm1.conf /etc/nginx/conf.d/default.conf" in dockerfile
    assert "location = /api/korenet/orchestrator/kcm1-go-live/health" in nginx
    assert "location = /api/unify/health" in nginx
    assert (
        "korenet-akskoreneet-accounts-orchestrator.korenet.svc.cluster.local:8080/health"
        in nginx
    )
    assert (
        "proxy_pass http://korenet-infrastructure-fastapi.default.svc.cluster.local:8000;"
        in nginx
    )
    assert "location /api/" in nginx
    assert "KCM1_DEPENDENCY_API_NOT_CONFIGURED" in nginx


def test_kcm1_exposes_only_canonical_read_only_trading_panels() -> None:
    nginx = KCM1_NGINX.read_text(encoding="utf-8")

    assert "location = /api/trading/panels" in nginx
    assert "location = /api/trading/readiness" in nginx
    assert "tier-one-trading.default.svc.cluster.local/readyz" in nginx
    assert "limit_except GET HEAD { deny all; }" in nginx
    # Allow-list must carry every hardcoded key in tier-one-trading contracts.PANELS.
    assert (
        "(data-sources|markets|signals|trunks|lights|orders|positions|risk"
        "|custody|tokenization|mint-proposals|settlement|audit)"
    ) in nginx
    assert "tier-one-trading.default.svc.cluster.local/api/panels/$1" in nginx
    assert "/api/trading/proposals" not in nginx
    assert "/api/trading/workspace" not in nginx

    dashboard = KCM1_DASHBOARD.read_text(encoding="utf-8")
    assert "fetch('/api/trading/readiness'" in dashboard
    assert "configuredPanels" in dashboard
    assert "authenticated records remain in the Trading Platform" in dashboard


def test_kcm1_panel_allowlist_does_not_drift_from_tier_one_contract() -> None:
    tier_one = ast.parse(TIER_ONE_CONTRACTS.read_text(encoding="utf-8"))

    contract_keys: set[str] = set()
    for node in tier_one.body:
        if not isinstance(node, ast.AnnAssign) or not isinstance(node.target, ast.Name):
            continue
        if node.target.id != "PANELS":
            continue
        for element in getattr(node.value, "elts", []):
            if (
                isinstance(element, ast.Call)
                and isinstance(element.func, ast.Name)
                and element.func.id == "PanelContract"
                and element.args
                and isinstance(element.args[0], ast.Constant)
            ):
                contract_keys.add(element.args[0].value)

    assert contract_keys, "no PanelContract keys found in contracts.PANELS"

    nginx = KCM1_NGINX.read_text(encoding="utf-8")
    allowlist = nginx.split("^/api/trading/panels/(", 1)[1].split(")$", 1)[0]

    # A key in the contract but absent here is served upstream yet 503s at KCM1.
    assert contract_keys == set(allowlist.split("|"))


def test_kcm1_image_has_an_explicit_build_identity_marker() -> None:
    dockerfile = DOCKERFILE.read_text(encoding="utf-8")

    assert "KCM1 & KCM2 Payroll Readiness" in dockerfile
    assert "KCM1 | Monetary Operations Platform" in dockerfile
    assert "KCM1 monetary operations and payroll readiness platform" in dockerfile
    assert "kcm1-build-identity" in dockerfile


def test_kcm1_build_contains_the_complete_operational_route_surface() -> None:
    app = APP.read_text(encoding="utf-8")
    dashboard = KCM1_DASHBOARD.read_text(encoding="utf-8")
    workflow = BUILD_WORKFLOW.read_text(encoding="utf-8")

    for route in (
        "/monetary-aggregates",
        "/issuance-controls",
        "/apex-operations",
        "/payroll-readiness",
    ):
        assert f'path="{route}"' in app

    for marker in (
        "Monetary operations, treasury and workforce control",
        "M0-M4 aggregate register",
        "Mint, burn and tokenization proposals",
        "Apex Elite operational catalogue",
        "CryptoHost operations",
        "Liquidity and positions",
        "Approvals and audit",
    ):
        assert marker in dashboard
        assert marker in workflow

    assert "fetch('/api/unify/health'" in dashboard
    assert "Unify accounts orchestrator verified" in dashboard


def test_kcm1_bootstrap_is_hash_bound_pnr_gated_and_rolls_back() -> None:
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    text = WORKFLOW.read_text(encoding="utf-8")

    assert workflow["permissions"] == {"contents": "read", "id-token": "write"}
    assert "CONFIRM RUNBOOK EXECUTION: RB-KCM1-FRONTEND-BOOTSTRAP-001" in text
    assert 'sha256sum "${MANIFEST}"' in text
    assert "killSwitchArmed" in text
    assert "Authorization: Bearer ${PNR_TOKEN}" in text
    assert "correlationId" in text
    assert "causationId" in text
    assert "kubectl apply --dry-run=server" in text
    assert 'delete deployment "${DEPLOYMENT}" --ignore-not-found' in text
    assert "routingChanged" in text
    assert "false" in text
