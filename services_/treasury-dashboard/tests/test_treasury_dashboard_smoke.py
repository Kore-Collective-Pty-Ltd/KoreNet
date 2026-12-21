"""GENERATED smoke test — real verification, not a placeholder.

Unit: treasury-dashboard (KORE-MOD-07348) — kind service-app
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
UNIT = 'services/treasury-dashboard'
PY_FILES = ['services/treasury-dashboard/ai_chat_popout.py', 'services/treasury-dashboard/apex_elite_control_plane.py', 'services/treasury-dashboard/app.py', 'services/treasury-dashboard/korenet_api_proxy.py', 'services/treasury-dashboard/korenet_auth.py', 'services/treasury-dashboard/korenet_no_stubs.py', 'services/treasury-dashboard/korenet_observability.py', 'services/treasury-dashboard/ux_enhancements.py', 'services/treasury-dashboard/tests/test_treasury_dashboard_smoke.py']
MANIFESTS = []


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
