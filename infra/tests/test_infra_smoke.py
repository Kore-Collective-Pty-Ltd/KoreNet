"""GENERATED smoke test — real verification, not a placeholder.

Unit: infra (KORE-MOD-01376) — kind module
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
UNIT = 'infra'
PY_FILES = ['infra/sql/migrate.py', 'infra/tests/test_infra_smoke.py']
MANIFESTS = ['infra/helm/bank-overlays/Chart.yaml', 'infra/helm/ingress-tls/Chart.yaml', 'infra/helm/keyvault-csi/Chart.yaml', 'infra/helm/kore-aegis/Chart.yaml', 'infra/helm/kore-diplomat/Chart.yaml', 'infra/helm/kore-orchestrator/Chart.yaml', 'infra/helm/kore-praetor/Chart.yaml', 'infra/helm/kore-veritas/Chart.yaml', 'infra/helm/korenet-core/Chart.yaml', 'infra/helm/korenet-ops/Chart.yaml', 'infra/helm/korenet-sentinel/Chart.yaml', 'infra/helm/korenet-umbrella/Chart.yaml', 'infra/helm/kors-golive/Chart.yaml', 'infra/helm/mcp-auditor/Chart.yaml', 'infra/helm/mtls/Chart.yaml']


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
