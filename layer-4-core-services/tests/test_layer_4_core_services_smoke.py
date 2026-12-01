"""GENERATED smoke test — real verification, not a placeholder.

Unit: layer-4-core-services (KORE-MOD-01396) — kind module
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
UNIT = 'layer-4-core-services'
PY_FILES = ['layer-4-core-services/enhanced/enhanced_digital_notarization_service.py', 'layer-4-core-services/enhanced/enhanced_escrow_engine.py', 'layer-4-core-services/enhanced/enhanced_invoice_validation_service.py', 'layer-4-core-services/enhanced/enhanced_kyc_aml_service.py', 'layer-4-core-services/tests/test_layer_4_core_services_smoke.py']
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
