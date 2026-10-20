"""GENERATED smoke test — real verification, not a placeholder.

Unit: Fabric.Data (KORE-MOD-01106) — kind module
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
UNIT = 'Fabric.Data'
PY_FILES = ['Fabric.Data/Migrations/20260801000001_CreateMissingKoreNetDatabases.py', 'Fabric.Data/Protos/card_operations_pb2.py', 'Fabric.Data/Protos/card_operations_pb2_grpc.py', 'Fabric.Data/Protos/card_operations_servicer.py', 'Fabric.Data/Protos/omniversal_integration_pb2.py', 'Fabric.Data/Protos/omniversal_integration_pb2_grpc.py', 'Fabric.Data/Protos/omniversal_integration_servicer.py', 'Fabric.Data/Protos/payments_pb2.py', 'Fabric.Data/Protos/payments_pb2_grpc.py', 'Fabric.Data/Protos/payments_servicer.py', 'Fabric.Data/tests/test_fabric_data_smoke.py']
MANIFESTS = ['Fabric.Data/Fabric.Data.csproj']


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
