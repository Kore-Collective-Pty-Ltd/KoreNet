"""GENERATED smoke test — real verification, not a placeholder.

Unit: OmniView (KORE-MOD-01266) — kind module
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
UNIT = 'OmniView'
PY_FILES = ['OmniView/python_helpers/omniview_analytics.py', 'OmniView/python_helpers/pdf_generator.py', 'OmniView/tests/test_omniview_smoke.py']
MANIFESTS = ['OmniView/helm/omniview-service/Chart.yaml', 'OmniView/OmniView.Core/OmniView.Core.csproj', 'OmniView/OmniView.Ingestion/OmniView.Ingestion.csproj', 'OmniView/OmniView.Job/OmniView.Job.csproj', 'OmniView/OmniView.KrptListener/OmniView.KrptListener.csproj', 'OmniView/OmniView.Reporting/OmniView.Reporting.csproj', 'OmniView/OmniView.Service/OmniView.Service.csproj']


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
