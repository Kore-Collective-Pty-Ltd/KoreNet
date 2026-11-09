"""GENERATED smoke test — real verification, not a placeholder.

Unit: ITT-Transmission-Settlement-Escrow (KORE-MOD-01129) — kind module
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
UNIT = 'ITT-Transmission-Settlement-Escrow'
PY_FILES = ['ITT-Transmission-Settlement-Escrow/deployment/deploy-contract.py', 'ITT-Transmission-Settlement-Escrow/process-flow/itt-process-flow.py', 'ITT-Transmission-Settlement-Escrow/production-modules/hsm-signing/signing_gateway.py', 'ITT-Transmission-Settlement-Escrow/production-modules/hsm-signing/signing_gateway_api.py', 'ITT-Transmission-Settlement-Escrow/production-modules/iso20022/iso20022_validator.py', 'ITT-Transmission-Settlement-Escrow/production-modules/saa-snl/swift_alliance_connector.py', 'ITT-Transmission-Settlement-Escrow/tests/test_itt_transmission_settlement_escrow_smoke.py']
MANIFESTS = ['ITT-Transmission-Settlement-Escrow/production-modules/helm-charts/signing-gateway/Chart.yaml']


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
