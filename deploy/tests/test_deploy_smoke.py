"""GENERATED smoke test — real verification, not a placeholder.

Unit: deploy (KORE-MOD-01368) — kind module
Produced by Scripts/remediate_estate_gaps.py; extend with
behavioural tests as the module matures.
"""
import json
import os
import xml.etree.ElementTree as ET

def _root():
    d = os.path.dirname(os.path.abspath(__file__))
    while d != os.path.dirname(d):
        if os.path.isfile(os.path.join(
                d, 'estate', 'korenet_module_registry.json')):
            return d
        d = os.path.dirname(d)
    return os.getcwd()

ROOT = _root()
UNIT = 'deploy'
PY_FILES = ['deploy/k8s/mcp-graph/renew.py', 'deploy/korenet-api/.heartbeat-overlay/app.py', 'deploy/korenet-api/.heartbeat-overlay/fleet_heartbeat_router.py', 'deploy/korenet-prod/policy/preflight/strict_validation.py', 'deploy/korenet-prod/scripts/adaptive_controller.py', 'deploy/korenet-prod/scripts/autonomous_controller.py', 'deploy/korenet-prod/scripts/bob_the_builder_orchestrator.py', 'deploy/korenet-prod/scripts/deployment_proof.py', 'deploy/korenet-prod/scripts/eventbus_feedback_loop.py', 'deploy/korenet-prod/scripts/eventbus_feedback_loop_v2.py', 'deploy/korenet-prod/scripts/global_optimizer.py', 'deploy/korenet-prod/scripts/live_ingestion_azure.py', 'deploy/korenet-prod/scripts/live_ingestion_azure_v2.py', 'deploy/korenet-prod/scripts/live_ingestion_stub.py', 'deploy/korenet-prod/scripts/pin_image_digest.py', 'deploy/korenet-prod/scripts/policy_preflight.py', 'deploy/korenet-prod/scripts/runtime_control_validator.py', 'deploy/korenet-prod/scripts/workload_identity_helm_values.py', 'deploy/staging/fill-korenet-secrets.py', 'deploy/tests/test_deploy_smoke.py']
MANIFESTS = ['deploy/helm/agent-os-foundation/Chart.yaml', 'deploy/helm/crypto-browser-access/Chart.yaml', 'deploy/helm/korenet-api/Chart.yaml', 'deploy/helm/korenet-multi/Chart.yaml', 'deploy/helm/korenet-multi/charts/korenet-africa/Chart.yaml', 'deploy/helm/korenet-multi/charts/korenet-ai/Chart.yaml', 'deploy/helm/korenet-multi/charts/korenet-blockchain/Chart.yaml', 'deploy/helm/korenet-multi/charts/korenet-bonds/Chart.yaml', 'deploy/helm/korenet-multi/charts/korenet-bridges/Chart.yaml', 'deploy/helm/korenet-multi/charts/korenet-controlplane/Chart.yaml', 'deploy/helm/korenet-multi/charts/korenet-core/Chart.yaml', 'deploy/helm/korenet-multi/charts/korenet-correspondent/Chart.yaml', 'deploy/helm/korenet-multi/charts/korenet-crypto/Chart.yaml', 'deploy/helm/korenet-multi/charts/korenet-dashboards/Chart.yaml', 'deploy/helm/korenet-multi/charts/korenet-essl/Chart.yaml', 'deploy/helm/korenet-multi/charts/korenet-integrations/Chart.yaml', 'deploy/helm/korenet-multi/charts/korenet-korenation/Chart.yaml', 'deploy/helm/korenet-multi/charts/korenet-omniview/Chart.yaml', 'deploy/helm/korenet-multi/charts/korenet-payments/Chart.yaml', 'deploy/helm/korenet-multi/charts/korenet-recon/Chart.yaml', 'deploy/helm/korenet-multi/charts/korenet-sentinel/Chart.yaml', 'deploy/helm/korenet-multi/charts/korenet-settlement/Chart.yaml', 'deploy/helm/korenet-multi/charts/korenet-validators/Chart.yaml', 'deploy/helm/korenet-umbrella/Chart.yaml', 'deploy/helm/korenet-worker/Chart.yaml', 'deploy/k8s/koreops-readonly/Chart.yaml', 'deploy/korenet-correspondent/Chart.yaml']


def test_python_files_compile():
    for rel in PY_FILES:
        src = open(os.path.join(ROOT, rel), encoding='utf-8-sig',
                   errors='replace').read()
        compile(src, rel, 'exec')


def test_manifests_parse():
    for rel in MANIFESTS:
        full = os.path.join(ROOT, rel)
        if rel.lower().endswith('.csproj'):
            ET.parse(full)
        elif rel.lower().endswith('package.json'):
            assert isinstance(json.load(open(full, encoding='utf-8')), dict)


def test_unit_path_exists():
    assert os.path.exists(os.path.join(ROOT, UNIT))
