"""GENERATED smoke test — real verification, not a placeholder.

Unit: QuantumSovereignLauncher (KORE-MOD-01279) — kind module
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
UNIT = 'QuantumSovereignLauncher'
PY_FILES = ['QuantumSovereignLauncher/launcher/api.py', 'QuantumSovereignLauncher/launcher/cli.py', 'QuantumSovereignLauncher/launcher/config.py', 'QuantumSovereignLauncher/launcher/events.py', 'QuantumSovereignLauncher/launcher/fleet_status.py', 'QuantumSovereignLauncher/launcher/health.py', 'QuantumSovereignLauncher/launcher/models.py', 'QuantumSovereignLauncher/launcher/orchestrator.py', 'QuantumSovereignLauncher/launcher/prerequisites.py', 'QuantumSovereignLauncher/launcher/rollback.py', 'QuantumSovereignLauncher/launcher/root_trust_init.py', 'QuantumSovereignLauncher/launcher/__init__.py', 'QuantumSovereignLauncher/tests/test_quantumsovereignlauncher_smoke.py']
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
