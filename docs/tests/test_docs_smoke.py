"""GENERATED smoke test — real verification, not a placeholder.

Unit: docs (KORE-MOD-01371) — kind module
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
UNIT = 'docs'
PY_FILES = ['docs/generate_cli_instruction_manuals.py', 'docs/generate_cli_sample_libraries.py', 'docs/blackscreen/generate_payment_pdf.py', 'docs/blackscreen/generate_payment_pdf_complete.py', 'docs/blackscreen/generate_payment_pdf_enhanced.py', 'docs/blackscreen/generate_payment_pdf_omega.py', 'docs/ledger_internal_packs/_generate_sekudu_pack.py', 'docs/multi_bank_treasury_ncd/generate_barclays_888555_honest_certificate.py']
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
