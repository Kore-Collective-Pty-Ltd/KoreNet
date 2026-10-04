"""GENERATED smoke test — real verification, not a placeholder.

Unit: external_integrations (KORE-MOD-07268) — kind service-app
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
UNIT = 'services/external_integrations'
PY_FILES = ['services/external_integrations/fabric_first_external_integration_service.py', 'services/external_integrations/vale_webhook_endpoint.py', 'services/external_integrations/diagnostics/comprehensive_orchestrator.py', 'services/external_integrations/diagnostics/enterprise_orchestrator.py', 'services/external_integrations/diagnostics/military_orchestrator.py', 'services/external_integrations/diagnostics/military_security.py', 'services/external_integrations/diagnostics/payment_processor_diagnostics.py', 'services/external_integrations/diagnostics/stripe_diagnostic.py', 'services/external_integrations/diagnostics/__init__.py', 'services/external_integrations/providers/card_networks.py', 'services/external_integrations/providers/crypto_exchanges.py', 'services/external_integrations/providers/financial_services.py', 'services/external_integrations/providers/muntaha_deposit_rail.py', 'services/external_integrations/providers/muntaha_deposit_rail_pb2.py', 'services/external_integrations/providers/muntaha_deposit_rail_pb2_grpc.py', 'services/external_integrations/providers/muntaha_grpc_service.py', 'services/external_integrations/providers/muntaha_vale_bridge.py', 'services/external_integrations/providers/payment_processors.py', 'services/external_integrations/providers/vale_generic_bridge.py', 'services/external_integrations/security/provider_credential_manager.py', 'services/external_integrations/tests/test_external_integrations_smoke.py', 'services/external_integrations/webhooks/webhook_handler.py']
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
