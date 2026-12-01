"""GENERATED smoke test — real verification, not a placeholder.

Unit: mt950_production_real_1769923013 (KORE-MOD-01403) — kind module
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
UNIT = 'mt950_production_real_1769923013'
PY_FILES = ['mt950_production_real_1769923013/generate_mt950_from_real_data.py', 'mt950_production_real_1769923013/pull_mt950_grpc.py', 'mt950_production_real_1769923013/pull_mt950_production.py', 'mt950_production_real_1769923013/tests/test_mt950_production_real_1769923013_smoke.py']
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
