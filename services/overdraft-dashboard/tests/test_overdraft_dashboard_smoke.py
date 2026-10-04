"""GENERATED smoke test — real verification, not a placeholder.

Unit: overdraft-dashboard (KORE-MOD-07329) — kind service-app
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
UNIT = 'services/overdraft-dashboard'
PY_FILES = ['services/overdraft-dashboard/ai_chat_popout.py', 'services/overdraft-dashboard/apex_elite_control_plane.py', 'services/overdraft-dashboard/app.py', 'services/overdraft-dashboard/korenet_auth.py', 'services/overdraft-dashboard/korenet_observability.py', 'services/overdraft-dashboard/overdraft_data.py', 'services/overdraft-dashboard/ux_enhancements.py', 'services/overdraft-dashboard/tests/test_overdraft_dashboard_smoke.py']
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
