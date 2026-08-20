import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "deploy" / "k8s" / "kcm1-frontend" / "deployment.yaml"
INGRESS = ROOT / "deploy" / "k8s" / "ingress" / "korenet-kcm1.ingress.json"
WORKFLOW = ROOT / ".github" / "workflows" / "kcm1-frontend-bootstrap.yml"
DOCKERFILE = ROOT / "frontend" / "Dockerfile"
KCM1_NGINX = ROOT / "frontend" / "nginx.kcm1.conf"
APP = ROOT / "frontend" / "src" / "App.tsx"
KCM1_DASHBOARD = ROOT / "frontend" / "src" / "components" / "Kcm1OperationsDashboard.tsx"
BUILD_WORKFLOW = ROOT / ".github" / "workflows" / "kcm1-frontend-build.yml"


def test_kcm1_manifest_is_digest_pinned_and_two_replica() -> None:
    documents = [item for item in yaml.safe_load_all(MANIFEST.read_text(encoding="utf-8")) if item]
    deployment = next(item for item in documents if item["kind"] == "Deployment")
    service = next(item for item in documents if item["kind"] == "Service")

    assert deployment["metadata"] == {"name": "kcm1-frontend", "namespace": "default", "labels": deployment["metadata"]["labels"]}
    assert deployment["spec"]["replicas"] == 2
    image = deployment["spec"]["template"]["spec"]["containers"][0]["image"]
    assert image.startswith("korenetsacr.azurecr.io/korenet/kcm1-frontend@sha256:")
    assert service["metadata"]["name"] == "kcm1-frontend"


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

    assert "KoreNet VIP Portal" in command
    assert "grep -qi 'KCM1'" in command


def test_kcm1_desired_ingress_targets_dedicated_service() -> None:
    ingress = json.loads(INGRESS.read_text(encoding="utf-8"))
    backend = ingress["spec"]["rules"][0]["http"]["paths"][0]["backend"]["service"]

    assert backend == {"name": "kcm1-frontend", "port": {"number": 80}}


def test_kcm1_image_selects_kcm_proxy_and_keeps_other_api_paths_closed() -> None:
    dockerfile = DOCKERFILE.read_text(encoding="utf-8")
    nginx = KCM1_NGINX.read_text(encoding="utf-8")

    assert "ARG PORTAL_VARIANT=default" in dockerfile
    assert 'if [ "$PORTAL_VARIANT" = "kcm1" ]' in dockerfile
    assert "cp /tmp/nginx.kcm1.conf /etc/nginx/conf.d/default.conf" in dockerfile
    assert "location = /api/korenet/orchestrator/kcm1-go-live/health" in nginx
    assert "proxy_pass https://api.korenet.cloud;" in nginx
    assert "location /api/" in nginx
    assert "KCM1_DEPENDENCY_API_NOT_CONFIGURED" in nginx


def test_kcm1_exposes_only_canonical_read_only_trading_panels() -> None:
    nginx = KCM1_NGINX.read_text(encoding="utf-8")

    assert "location = /api/trading/panels" in nginx
    assert "limit_except GET HEAD { deny all; }" in nginx
    assert (
        "(markets|orders|positions|risk|custody|tokenization|mint-proposals|settlement|audit)"
        in nginx
    )
    assert "tier-one-trading.default.svc.cluster.local/api/panels/$1" in nginx
    assert "/api/trading/proposals" not in nginx
    assert "/api/trading/workspace" not in nginx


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
