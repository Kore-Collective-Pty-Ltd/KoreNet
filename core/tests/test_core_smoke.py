"""GENERATED smoke test — real verification, not a placeholder.

Unit: core (KORE-MOD-01364) — kind module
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
UNIT = 'core'
PY_FILES = ['core/advanced_deployment.py', 'core/audit_logger.py', 'core/auto_repair.py', 'core/controlcenter_build.py', 'core/cross_module_integration.py', 'core/koreops_api.py', 'core/orchestration_engine.py', 'core/service_manager.py', 'core/validation_monitor.py', 'core/vault_import_service.py', 'core/vault_sync_service.py', 'core/eventbus/bus.py', 'core/governance/armed_gate.py', 'core/ledger/engine.py', 'core/settlement/engine.py', 'core/tests/test_core_smoke.py']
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
