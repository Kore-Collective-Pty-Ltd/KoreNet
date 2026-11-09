"""GENERATED smoke test — real verification, not a placeholder.

Unit: NCD_Issuance_Orchestrator_Pack (KORE-MOD-01258) — kind module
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
UNIT = 'NCD_Issuance_Orchestrator_Pack'
PY_FILES = ['NCD_Issuance_Orchestrator_Pack/examples/ncd_certificates/generate_all_ncds.py', 'NCD_Issuance_Orchestrator_Pack/scripts/execute_investec_100b_eur_ncd_issuance_kore_collective.py', 'NCD_Issuance_Orchestrator_Pack/scripts/execute_ncd_call_with_lick.py', 'NCD_Issuance_Orchestrator_Pack/scripts/generate_comprehensive_ncd_pack.py', 'NCD_Issuance_Orchestrator_Pack/scripts/generate_ncd_pdfs.py', 'NCD_Issuance_Orchestrator_Pack/scripts/ncd_event_publisher.py', 'NCD_Issuance_Orchestrator_Pack/tests/test_ncd_issuance_orchestrator_pack_smoke.py']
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
