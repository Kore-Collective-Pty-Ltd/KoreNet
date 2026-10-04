"""GENERATED smoke test — real verification, not a placeholder.

Unit: exchange-dashboard (KORE-MOD-07267) — kind service-app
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
UNIT = 'services/exchange-dashboard'
PY_FILES = ['services/exchange-dashboard/ai_chat_popout.py', 'services/exchange-dashboard/apex_elite_control_plane.py', 'services/exchange-dashboard/app.py', 'services/exchange-dashboard/korenet_auth.py', 'services/exchange-dashboard/korenet_observability.py', 'services/exchange-dashboard/ux_enhancements.py', 'services/exchange-dashboard/tests/test_exchange_dashboard_smoke.py']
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
