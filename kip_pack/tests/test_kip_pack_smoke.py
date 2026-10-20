"""GENERATED smoke test — real verification, not a placeholder.

Unit: kip_pack (KORE-MOD-01384) — kind module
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
UNIT = 'kip_pack'
PY_FILES = ['kip_pack/bank_request_slip.py', 'kip_pack/cli.py', 'kip_pack/docx_writer.py', 'kip_pack/identifiers.py', 'kip_pack/letterhead.py', 'kip_pack/pack_builder.py', 'kip_pack/pdf_writer.py', 'kip_pack/traces.py', 'kip_pack/validators.py', 'kip_pack/__init__.py', 'kip_pack/messages/iso_pacs008.py', 'kip_pack/messages/swift_mt103.py', 'kip_pack/messages/__init__.py', 'kip_pack/tests/test_kip_pack_smoke.py']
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
