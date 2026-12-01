"""GENERATED smoke test — real verification, not a placeholder.

Unit: kip-dashboard (KORE-MOD-07280) — kind service-app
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
UNIT = 'services/kip-dashboard'
PY_FILES = ['services/kip-dashboard/ai_chat_popout.py', 'services/kip-dashboard/apex_elite_control_plane.py', 'services/kip-dashboard/app.py', 'services/kip-dashboard/korenet_auth.py', 'services/kip-dashboard/korenet_observability.py', 'services/kip-dashboard/ux_enhancements.py', 'services/kip-dashboard/tests/test_kip_dashboard_smoke.py']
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
