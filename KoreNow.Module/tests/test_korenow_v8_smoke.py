"""KoreNow v8.0.0-omniverse surface — structural smoke tests.

Verifies the v8 implementation surface exists, the module manifest parses,
and every declared-spec config the IKoreNowSpecProvider depends on is present
and parseable. Extend with behavioural tests as the surface matures.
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
UNIT = 'KoreNow.Module'

V8_SOURCES = [
    'KoreNow.Module/Services/IKoreNowSpecProvider.cs',
    'KoreNow.Module/Services/KoreNowSpecProvider.cs',
    'KoreNow.Module/Services/LickRequestAuth.cs',
    'KoreNow.Module/Services/V8Envelope.cs',
    'KoreNow.Module/Services/V8ComplianceService.cs',
    'KoreNow.Module/Services/V8GatewayRailsService.cs',
    'KoreNow.Module/Controllers/V8SystemController.cs',
    'KoreNow.Module/Controllers/V8RegistryController.cs',
    'KoreNow.Module/Controllers/V8GatewayController.cs',
    'KoreNow.Module/Controllers/V8VaultController.cs',
    'KoreNow.Module/Controllers/V8NetworkController.cs',
    'KoreNow.Module/Controllers/V8ComplianceController.cs',
    'KoreNow.Module/Controllers/V8SimulationController.cs',
    'KoreNow.Module/Controllers/V8KoreIdController.cs',
    'KoreNow.Module/wwwroot/v8/dashboard.html',
]

V8_SPECS = [
    'config/korenow/korenow-system.v8.yaml',
    'config/korenow/banking-gateway-infrastructure.v8.yaml',
    'config/korenow/node-execution-map.v8.yaml',
    'config/korenow/codex-dashboard.v8.yaml',
    'config/korenow/koreid-test-wallet.v8.yaml',
    'config/korenow/simulation-graphs.v8.yaml',
    'config/korenow/gateway-onboardings.v8.yaml',
    'config/vaults/sovereign-vault-asset-allocation.v1.yaml',
    'config/vaults/sovereign-vault-wallets.v1.yaml',
    'config/koreos/koreos-platform-spec.v1.yaml',
    'config/koresphere/project-koresphere-spec.v1.yaml',
]


def test_v8_sources_exist():
    missing = [rel for rel in V8_SOURCES
               if not os.path.isfile(os.path.join(ROOT, rel))]
    assert not missing, f'missing v8 sources: {missing}'


def test_v8_specs_exist_and_parse():
    import yaml
    for rel in V8_SPECS:
        full = os.path.join(ROOT, rel)
        assert os.path.isfile(full), f'missing spec: {rel}'
        with open(full, encoding='utf-8') as fh:
            assert yaml.safe_load(fh) is not None, f'spec empty: {rel}'


def test_csproj_links_specs_into_output():
    csproj = os.path.join(ROOT, UNIT, 'KoreNow.Module.csproj')
    tree = ET.parse(csproj)
    text = open(csproj, encoding='utf-8').read()
    assert 'Specs' in text and 'config' in text
    assert tree.getroot() is not None


def test_module_manifest_parses():
    ET.parse(os.path.join(ROOT, UNIT, 'KoreNow.Module.csproj'))
