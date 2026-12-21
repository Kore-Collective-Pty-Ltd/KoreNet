from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Scripts" / "rb_swift_confirmation_escalation_tx_001.py"
DIGEST = "a" * 64


def _load_module():
    spec = importlib.util.spec_from_file_location("swift_confirmation_runbook", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _valid_parameters(module):
    return {
        "senderBic": "KOREZAJJXXX",
        "ackMessageFormat": "mt199",
        "mxReceiverBics": "",
        "koreSwiftNetImage": f"korenetsacr.azurecr.io/koreswiftnet@sha256:{DIGEST}",
        "swiftGatewayImage": f"korenetsacr.azurecr.io/swift-gateway@sha256:{DIGEST}",
        "paymentConfirmationImage": (
            "korenetsacr.azurecr.io/payment-confirmation-reconciler" f"@sha256:{DIGEST}"
        ),
        "swiftEndpointSecretName": "koreswiftnet-secrets",
        "swiftEndpointSecretKey": "SWIFT_ENDPOINT",
        "execute": True,
        "executionFlag": True,
        "executionIntentObject": {
            "runbookId": module.RUNBOOK_ID,
            "requestedAction": "ENABLE_NON_VALUE_SWIFT_CONFIRMATIONS",
            "valueBearingOutbound": False,
        },
    }


def test_registered_non_value_parameters_are_accepted():
    module = _load_module()
    assert module.validate_parameters(_valid_parameters(module)) is None


def test_sender_bic_is_required_and_validated():
    module = _load_module()
    parameters = _valid_parameters(module)
    parameters["senderBic"] = ""
    assert "senderBic" in module.validate_parameters(parameters)

    parameters["senderBic"] = "NOT-A-BIC"
    assert "senderBic" in module.validate_parameters(parameters)


def test_images_must_be_repository_matched_and_digest_pinned():
    module = _load_module()
    parameters = _valid_parameters(module)
    parameters["koreSwiftNetImage"] = "korenetsacr.azurecr.io/koreswiftnet:latest"
    assert "immutable" in module.validate_parameters(parameters)

    parameters = _valid_parameters(module)
    parameters["swiftGatewayImage"] = parameters["koreSwiftNetImage"]
    assert "swiftGatewayImage" in module.validate_parameters(parameters)


def test_auto_format_requires_explicit_mx_corridors():
    module = _load_module()
    parameters = _valid_parameters(module)
    parameters["ackMessageFormat"] = "auto"
    assert "mxReceiverBics" in module.validate_parameters(parameters)


def test_value_bearing_intent_is_rejected():
    module = _load_module()
    parameters = _valid_parameters(module)
    parameters["executionIntentObject"]["valueBearingOutbound"] = True
    assert "valueBearingOutbound" in module.validate_parameters(parameters)


def test_endpoint_must_use_valid_secret_reference():
    module = _load_module()
    parameters = _valid_parameters(module)
    parameters["swiftEndpointSecretName"] = "INVALID/SECRET"
    assert "swiftEndpointSecretName" in module.validate_parameters(parameters)

    parameters = _valid_parameters(module)
    parameters["swiftEndpointSecretKey"] = "INVALID KEY"
    assert "swiftEndpointSecretKey" in module.validate_parameters(parameters)


def test_dispatcher_contains_no_literal_swift_network_endpoint():
    source = SCRIPT.read_text(encoding="utf-8")
    assert "dserver.internal" not in source
    assert '"valueFrom": endpoint_value_from' in source
