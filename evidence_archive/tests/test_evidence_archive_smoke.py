"""GENERATED smoke test — real verification, not a placeholder.

Unit: evidence_archive (KORE-MOD-01373) — kind module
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
UNIT = 'evidence_archive'
PY_FILES = ['evidence_archive/fabricated_scripts/adverse_media_fund_mirroring_analyzer.py', 'evidence_archive/fabricated_scripts/fnb_4b_maiden_forensic_analyzer.py', 'evidence_archive/fabricated_scripts/generate_dixon_attorneys_forensic_packs.py', 'evidence_archive/tests/test_evidence_archive_smoke.py', 'evidence_archive/threat_detection_snapshots/enhanced_threat_detection_system_BEFORE_CLEANUP.py']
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
