import json
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from korenet_infrastructure.api.app import create_app
from korenet_infrastructure.api import sovereign_bank_router


def test_sovereign_bank_card_contract_is_valid():
    card = json.loads(sovereign_bank_router.CARD_PATH.read_text(encoding="utf-8"))
    assert card["type"] == "AdaptiveCard"
    assert card["version"] == "1.5"
    assert card["metadata"]["noSyntheticPass"] is True


def _card_actions(card):
    actions = []

    def walk(node):
        if isinstance(node, dict):
            if str(node.get("type", "")).startswith("Action."):
                actions.append(node)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(card)
    return actions


def test_sovereign_bank_card_actions_are_execute_verbs():
    card = json.loads(sovereign_bank_router.CARD_PATH.read_text(encoding="utf-8"))
    actions = _card_actions(card)
    execute_verbs = {
        "korenet.sovereign.bank.install",
        "korenet.sovereign.bank.go_live",
    }
    section_actions = [
        action
        for action in actions
        if (action.get("data") or {}).get("action") not in execute_verbs
        and action.get("verb") not in execute_verbs
    ]
    assert len(section_actions) == len(sovereign_bank_router.ACTION_SPECS)
    for action in section_actions:
        assert action["type"] == "Action.Execute"
        assert action["verb"] == action["data"]["action"]
        assert action["verb"] in sovereign_bank_router.CARD_ACTION_VERBS


def test_card_action_validate_holds_when_required_inputs_missing():
    result = sovereign_bank_router._evaluate({"verb": "SOVEREIGN_PLANE_VALIDATE"})
    assert result["decision"] == "HOLD"
    assert result["executionPerformed"] is False
    assert result["action"] == "SOVEREIGN_PLANE_VALIDATE"
    assert any("sovereignControlPlane" in reason for reason in result["blockingReasons"])


def test_card_action_validate_passes_with_required_inputs():
    result = sovereign_bank_router._evaluate(
        {
            "verb": "MS_PAIRING_VALIDATE",
            "azureApimResourceId": "/subscriptions/x/resourceGroups/rg/providers/Microsoft.ApiManagement/service/apim",
            "azureApimGatewayUrl": "https://apim.example.invalid",
            "azureKeyVaultResourceId": "/subscriptions/x/resourceGroups/rg/providers/Microsoft.KeyVault/vaults/kv",
            "azureManagedIdentityId": "mi-123",
        }
    )
    assert result["decision"] == "VALIDATED"
    assert result["executionPerformed"] is False


def test_card_action_propose_returns_runbook_without_executing():
    result = sovereign_bank_router._evaluate(
        {
            "verb": "CERTIFICATE_FACTORY_GENERATE",
            "profiles": "kore-collective-ov-v1",
            "certificateEnvironment": "uat",
            "legalOrganizationName": "Kore Collective",
            "country": "ZA",
            "csrSubjectDN": "CN=kore-collective-ov",
        }
    )
    assert result["decision"] == "PROPOSED"
    assert result["runbookId"] == "RB-SOVEREIGN-BANK-CERT-GENERATE-777"
    assert result["confirmationPhrase"].startswith("CONFIRM RUNBOOK EXECUTION:")
    assert result["executionPerformed"] is False


def test_card_action_propose_holds_without_evidence_gate():
    result = sovereign_bank_router._evaluate(
        {
            "verb": "BANK_GATEWAY_PROVISION",
            "bankProfile": "korenet-fnb-mtls-v1",
            "bankEnvironment": "uat",
            "evidenceReferences": [],
        }
    )
    assert result["decision"] == "HOLD"
    assert result["runbookId"] is None
    assert any("apim" in reason for reason in result["blockingReasons"])


def test_card_action_propose_passes_with_evidence_gate():
    evidence = [
        {
            "evidenceId": "ev-apim-1",
            "sha256": "b" * 64,
            "issuer": "bank-issued",
            "status": "verified",
            "gate": "apim",
        }
    ]
    result = sovereign_bank_router._evaluate(
        {
            "verb": "BANK_GATEWAY_PROVISION",
            "bankProfile": "korenet-fnb-mtls-v1",
            "bankEnvironment": "uat",
            "evidenceReferences": evidence,
        }
    )
    assert result["decision"] == "PROPOSED"
    assert result["runbookId"] == "RB-SOVEREIGN-BANK-GATEWAY-777"


def test_production_certify_holds_until_all_gates_and_evidence_present():
    result = sovereign_bank_router._evaluate(
        {
            "verb": "PRODUCTION_CERTIFY",
            "bankProfile": "korenet-fnb-mtls-v1",
            "bankEnvironment": "production",
            "gates": {gate: True for gate in sovereign_bank_router.PRODUCTION_GATES},
            "evidenceReferences": [],
        }
    )
    assert result["decision"] == "HOLD"
    assert result["executionPerformed"] is False


def test_production_certify_ready_with_complete_evidence():
    gates = {gate: True for gate in sovereign_bank_router.PRODUCTION_GATES}
    evidence = [
        {
            "evidenceId": f"evidence-{gate}",
            "sha256": "c" * 64,
            "issuer": "bank-issued",
            "status": "verified",
            "gate": gate,
        }
        for gate in sovereign_bank_router.PRODUCTION_GATES
    ]
    result = sovereign_bank_router._evaluate(
        {
            "verb": "PRODUCTION_CERTIFY",
            "bankProfile": "korenet-fnb-mtls-v1",
            "bankEnvironment": "production",
            "gates": gates,
            "evidenceReferences": evidence,
        }
    )
    assert result["decision"] == "READY_FOR_HUMAN_CONFIRMATION"
    assert result["runbookId"] == "RB-SOVEREIGN-BANK-PRODUCTION-CERTIFY-777"
    assert result["executionPerformed"] is False


def test_sovereign_evidence_verify_requires_well_formed_references():
    bad = sovereign_bank_router._evaluate({"verb": "SOVEREIGN_EVIDENCE_VERIFY"})
    assert bad["decision"] == "HOLD"

    good = sovereign_bank_router._evaluate(
        {
            "verb": "SOVEREIGN_EVIDENCE_VERIFY",
            "evidenceReferences": [
                {
                    "evidenceId": "ev-1",
                    "sha256": "d" * 64,
                    "issuer": "bank-issued",
                    "status": "verified",
                    "gate": "sovereignPlane",
                }
            ],
        }
    )
    assert good["decision"] == "VALIDATED"


def test_go_live_holds_when_external_evidence_is_missing():
    gates = {gate: True for gate in sovereign_bank_router.PRODUCTION_GATES}
    result = sovereign_bank_router._evaluate(
        {
            "verb": "korenet.sovereign.bank.go_live",
            "bankProfile": "FNB",
            "bankEnvironment": "production",
            "gates": gates,
            "evidenceReferences": [],
        }
    )
    assert result["decision"] == "HOLD"
    assert result["executionPerformed"] is False
    assert result["runbookId"] is None


def test_go_live_requires_confirmation_for_complete_evidence():
    gates = {gate: True for gate in sovereign_bank_router.PRODUCTION_GATES}
    evidence = [
        {
            "evidenceId": f"evidence-{gate}",
            "sha256": "a" * 64,
            "issuer": "bank-issued",
            "status": "verified",
            "gate": gate,
        }
        for gate in sovereign_bank_router.PRODUCTION_GATES
    ]
    result = sovereign_bank_router._evaluate(
        {
            "verb": "korenet.sovereign.bank.go_live",
            "bankProfile": "FNB",
            "bankEnvironment": "production",
            "gates": gates,
            "evidenceReferences": evidence,
        }
    )
    assert result["decision"] == "READY_FOR_HUMAN_CONFIRMATION"
    assert result["runbookId"] == "RB-SOVEREIGN-BANK-GO-LIVE-777"
    assert result["confirmationPhrase"].startswith("CONFIRM RUNBOOK EXECUTION:")
    assert result["executionPerformed"] is False


def test_go_live_runbook_script_holds_when_evidence_is_missing(tmp_path):
    parameter_file = tmp_path / "parameters.json"
    parameter_file.write_text(
        json.dumps(
            {
                "correlationId": "5eac987f-6f8d-4f2e-a0ab-9fb240ac95df",
                "bankProfile": "FNB",
                "bankEnvironment": "production",
                "gates": {},
                "evidenceReferences": [],
                "confirmationPhrase": "CONFIRM RUNBOOK EXECUTION: RB-SOVEREIGN-BANK-GO-LIVE-777",
            }
        ),
        encoding="utf-8",
    )
    completed = subprocess.run(
        [sys.executable, "Scripts/rb_sovereign_bank_go_live_777.py", str(parameter_file)],
        check=True,
        capture_output=True,
        text=True,
    )
    result = json.loads(completed.stdout)
    assert result["runbookId"] == "RB-SOVEREIGN-BANK-GO-LIVE-777"
    assert result["decision"] == "HOLD"
    assert result["executionPerformed"] is False


def _run_action_runbook(parameters):
    import tempfile

    with tempfile.NamedTemporaryFile(
        "w", suffix=".json", delete=False, encoding="utf-8"
    ) as handle:
        json.dump(parameters, handle)
        parameter_file = handle.name
    completed = subprocess.run(
        [sys.executable, "Scripts/rb_sovereign_bank_action_777.py", parameter_file],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(completed.stdout)


def test_action_runbook_holds_without_confirmation_phrase():
    result = _run_action_runbook(
        {
            "runbookId": "RB-SOVEREIGN-BANK-GATEWAY-777",
            "correlationId": "corr-1",
            "bankProfile": "korenet-fnb-mtls-v1",
            "bankEnvironment": "uat",
            "evidenceReferences": [
                {
                    "evidenceId": "ev-1",
                    "sha256": "e" * 64,
                    "issuer": "bank-issued",
                    "status": "verified",
                    "gate": "apim",
                }
            ],
        }
    )
    assert result["runbookId"] == "RB-SOVEREIGN-BANK-GATEWAY-777"
    assert result["decision"] == "HOLD"
    assert result["executionPerformed"] is False
    assert any("confirmation" in b.lower() for b in result["blockers"])


def test_action_runbook_executes_cert_generate_with_inputs_and_confirmation(tmp_path):
    result = _run_action_runbook(
        {
            "runbookId": "RB-SOVEREIGN-BANK-CERT-GENERATE-777",
            "action": "CERTIFICATE_FACTORY_GENERATE",
            "correlationId": "corr-2",
            "profiles": ["server", "client"],
            "certificateEnvironment": "uat",
            "legalOrganizationName": "KoreNet Test Bank",
            "country": "ZA",
            "csrSubjectDN": "CN=korenet-test,O=KoreNet Test Bank,C=ZA",
            "sanDnsNames": ["bank.korenet.example"],
            "outputDir": str(tmp_path),
            "confirmationPhrase": "CONFIRM RUNBOOK EXECUTION: RB-SOVEREIGN-BANK-CERT-GENERATE-777",
        }
    )
    assert result["runbookId"] == "RB-SOVEREIGN-BANK-CERT-GENERATE-777"
    assert result["action"] == "CERTIFICATE_FACTORY_GENERATE"
    assert result["decision"] == "EXECUTED"
    assert result["executionPerformed"] is True
    assert Path(result["keyPath"]).is_file()
    assert Path(result["csrPath"]).is_file()
    assert len(result["csrPemSha256"]) == 64


def test_action_runbook_reads_executor_env_parameters(tmp_path):
    import os

    parameter_file = tmp_path / "unused.json"
    env = {
        "KORENET_RUNBOOK_PARAMETERS": json.dumps(
            {
                "runbookId": "RB-SOVEREIGN-BANK-CERT-GENERATE-777",
                "correlationId": "corr-env",
                "profiles": ["server"],
                "certificateEnvironment": "uat",
                "legalOrganizationName": "KoreNet Test Bank",
                "country": "ZA",
                "csrSubjectDN": "CN=korenet-env,O=KoreNet,C=ZA",
                "outputDir": str(tmp_path),
            }
        ),
        "KORENET_RUNBOOK_ID": "RB-SOVEREIGN-BANK-CERT-GENERATE-777",
        "KORENET_CORRELATION_ID": "corr-env",
        "KORENET_CONFIRMATION_PHRASE": "CONFIRM RUNBOOK EXECUTION: RB-SOVEREIGN-BANK-CERT-GENERATE-777",
    }
    completed = subprocess.run(
        [sys.executable, "Scripts/rb_sovereign_bank_action_777.py"],
        check=True,
        capture_output=True,
        text=True,
        env={**os.environ, **env},
    )
    result = json.loads(completed.stdout)
    assert result["decision"] == "EXECUTED"
    assert result["correlationId"] == "corr-env"
    assert result["executionPerformed"] is True


def test_action_runbook_holds_when_required_input_missing():
    result = _run_action_runbook(
        {
            "runbookId": "RB-SOVEREIGN-BANK-CERT-GENERATE-777",
            "correlationId": "corr-3",
            "confirmationPhrase": "CONFIRM RUNBOOK EXECUTION: RB-SOVEREIGN-BANK-CERT-GENERATE-777",
        }
    )
    assert result["decision"] == "HOLD"
    assert result["executionPerformed"] is False
    assert any("Missing required input" in b for b in result["blockers"])


def test_action_runbook_unknown_action_holds():
    result = _run_action_runbook({"action": "NOT_A_REAL_ACTION"})
    assert result["decision"] == "HOLD"
    assert result["executionPerformed"] is False


def test_sovereign_bank_health_route_is_registered(monkeypatch):
    monkeypatch.setenv("KORENET_ADMIN_PASSWORD", "test-admin-password")
    monkeypatch.setenv("KORENET_JWT_SECRET", "test-jwt-secret")
    app = create_app(
        paypack_output_dir="/tmp/korenet-test-paypacks",
        docs_output_dir="/tmp/korenet-test-docs",
        enable_rail_dispatcher=False,
    )
    with TestClient(app) as client:
        response = client.get("/api/korenet/orchestrator/sovereign-bank/health")
    assert response.status_code == 200
    assert response.json()["omegaCapabilityCount"] == 77
