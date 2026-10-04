"""GENERATED smoke test — real verification, not a placeholder.

Unit: omniview (KORE-MOD-07326) — kind service-app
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
UNIT = 'services/omniview'
PY_FILES = ['services/omniview/tests/test_omniview_smoke.py', 'services/omniview/tools/omniview_cli.py', 'services/omniview/tools/omniview_universal_visibility_cli.py']
MANIFESTS = ['services/omniview/src/OmniView.Api/OmniView.Api.csproj', 'services/omniview/src/OmniView.Core/OmniView.Core.csproj', 'services/omniview/src/OmniView.DemoBank/OmniView.DemoBank.csproj', 'services/omniview/src/OmniView.Krpt/OmniView.Krpt.csproj', 'services/omniview/src/OmniView.Reports/OmniView.Reports.csproj']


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
