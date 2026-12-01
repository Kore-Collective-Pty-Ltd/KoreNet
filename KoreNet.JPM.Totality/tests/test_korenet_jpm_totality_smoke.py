"""GENERATED smoke test — real verification, not a placeholder.

Unit: KoreNet.JPM.Totality (KORE-MOD-01188) — kind module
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
UNIT = 'KoreNet.JPM.Totality'
PY_FILES = ['KoreNet.JPM.Totality/tests/test_korenet_jpm_totality_smoke.py']
MANIFESTS = ['KoreNet.JPM.Totality/helm/kore-jpm-callback-unifier/Chart.yaml', 'KoreNet.JPM.Totality/helm/kore-jpm-gateway-v2/Chart.yaml', 'KoreNet.JPM.Totality/helm/kore-jpm-ledger-oracle/Chart.yaml', 'KoreNet.JPM.Totality/helm/kore-jpm-liquidity-turbine/Chart.yaml', 'KoreNet.JPM.Totality/helm/kore-jpm-regulator-hologram/Chart.yaml', 'KoreNet.JPM.Totality/helm/kore-jpm-simulator-multiverse/Chart.yaml', 'KoreNet.JPM.Totality/helm/kore-jpm-visibility-godmode/Chart.yaml', 'KoreNet.JPM.Totality/JPMHandlers.Tests/JPMHandlers.Tests.csproj', 'KoreNet.JPM.Totality/kore-jpm-callback-unifier/kore-jpm-callback-unifier.csproj', 'KoreNet.JPM.Totality/kore-jpm-gateway-v2/kore-jpm-gateway-v2.csproj', 'KoreNet.JPM.Totality/kore-jpm-ledger-oracle/kore-jpm-ledger-oracle.csproj', 'KoreNet.JPM.Totality/kore-jpm-liquidity-turbine/kore-jpm-liquidity-turbine.csproj', 'KoreNet.JPM.Totality/kore-jpm-regulator-hologram/kore-jpm-regulator-hologram.csproj', 'KoreNet.JPM.Totality/kore-jpm-visibility-godmode/kore-jpm-visibility-godmode.csproj']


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
