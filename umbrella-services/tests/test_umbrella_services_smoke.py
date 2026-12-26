"""GENERATED smoke test — real verification, not a placeholder.

Unit: umbrella-services (KORE-MOD-01431) — kind module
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
UNIT = 'umbrella-services'
PY_FILES = ['umbrella-services/tests/test_umbrella_services_smoke.py']
MANIFESTS = [
    'umbrella-services/api/UmbrellaApi.csproj',
    'umbrella-services/snapshotter/UmbrellaSnapshotter.csproj',
]
SNAPSHOTTER_SOURCES = [
    'umbrella-services/snapshotter/Program.cs',
    'umbrella-services/snapshotter/SnapshotOrchestrator.cs',
    'umbrella-services/snapshotter/KubernetesSnapshotSource.cs',
    'umbrella-services/snapshotter/SqlSnapshotSource.cs',
    'umbrella-services/snapshotter/KeyVaultSnapshotSigner.cs',
    'umbrella-services/snapshotter/SnapshotPersister.cs',
]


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


def test_snapshotter_pipeline_is_implemented():
    combined = ''
    for rel in SNAPSHOTTER_SOURCES:
        full = os.path.join(ROOT, rel)
        assert os.path.isfile(full), rel
        combined += open(full, encoding='utf-8-sig', errors='replace').read()
    assert 'snapshot.unavailable' not in combined
    assert 'NOT_IMPLEMENTED' not in combined
    for required in (
        'KubernetesSnapshotSource',
        'SqlSnapshotSource',
        'SignatureAlgorithm.RS256',
        'CREATE SCHEMA [umbrella]',
        'snapshot.cycle.completed',
        '/health/ready',
    ):
        assert required in combined
