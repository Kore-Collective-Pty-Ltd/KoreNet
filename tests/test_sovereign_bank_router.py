import json
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from korenet_infrastructure.api import sovereign_bank_router
from korenet_infrastructure.api.app import create_app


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
    assert any(
        "sovereignControlPlane" in reason for reason in result["blockingReasons"]
    )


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
        [
            sys.executable,
            "Scripts/rb_sovereign_bank_go_live_777.py",
            str(parameter_file),
        ],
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


def _actions_module():
    import importlib

    scripts_dir = str(Path(__file__).resolve().parents[1] / "Scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    return importlib.import_module("rb_sovereign_bank_action_777")


_SUB = "/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/korenetprod/providers"


def test_action_runbook_exits_nonzero_when_operation_fails(monkeypatch, capsys):
    actions = _actions_module()
    pem = "-----BEGIN CERTIFICATE-----\nMIIB\n-----END CERTIFICATE-----\n"
    monkeypatch.setattr(
        actions, "_vault_data_plane", lambda *args, **kwargs: {"status": 403}
    )
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS",
        json.dumps(
            {
                "runbookId": "RB-SOVEREIGN-BANK-TRUST-777",
                "correlationId": "corr-trust-403",
                "certificateKeyVaultResourceId": f"{_SUB}/Microsoft.KeyVault/vaults/korenet-kv",
                "bankTrustBundleRef": pem,
                "bankClientTrustRef": pem,
                "confirmationPhrase": "CONFIRM RUNBOOK EXECUTION: RB-SOVEREIGN-BANK-TRUST-777",
            }
        ),
    )

    exit_code = actions.main()

    result = json.loads(capsys.readouterr().out)
    assert result["decision"] == "FAILED"
    assert exit_code != 0


def test_keyvault_name_rejects_managed_hsm_and_prefers_certificate_vault():
    import pytest

    actions = _actions_module()
    hsm = f"{_SUB}/Microsoft.KeyVault/managedHSMs/mhsm-korenet-prod"
    with pytest.raises(ValueError, match="Managed HSM"):
        actions._keyvault_name({"azureKeyVaultResourceId": hsm})
    assert (
        actions._keyvault_name(
            {
                "azureKeyVaultResourceId": hsm,
                "certificateKeyVaultResourceId": f"{_SUB}/Microsoft.KeyVault/vaults/korenet-kv",
            }
        )
        == "korenet-kv"
    )


def test_cert_import_sends_pem_with_generated_private_key(tmp_path, monkeypatch):
    actions = _actions_module()
    (tmp_path / "tls.key").write_text(
        ("-----BEGIN " + "PRIVATE KEY-----\nAAAA\n-----END " + "PRIVATE KEY-----\n"),
        encoding="ascii",
    )
    captured = {}

    def fake_vault(method, vault_name, path, body=None):
        captured.update(method=method, vault=vault_name, path=path, body=body)
        return {
            "status": 200,
            "body": {"id": "https://korenet-kv.vault.azure.net/certificates/fnb/1"},
        }

    monkeypatch.setattr(actions, "_vault_data_plane", fake_vault)
    result = actions.op_cert_import(
        {
            "certificateKeyVaultResourceId": f"{_SUB}/Microsoft.KeyVault/vaults/korenet-kv",
            "certificateName": "fnb",
            "signedCertificatePem": "-----BEGIN CERTIFICATE-----\nBBBB\n-----END CERTIFICATE-----\n",
        },
        tmp_path,
    )
    assert result["decision"] == "EXECUTED"
    assert captured["vault"] == "korenet-kv"
    assert (
        captured["body"]["policy"]["secret_props"]["contentType"]
        == "application/x-pem-file"
    )
    assert "BEGIN CERTIFICATE" in captured["body"]["value"]
    assert "BEGIN PRIVATE KEY" in captured["body"]["value"]


def test_cert_import_fails_explicitly_without_private_key(tmp_path, monkeypatch):
    import pytest

    actions = _actions_module()
    monkeypatch.setattr(
        actions, "_vault_data_plane", lambda *a, **k: {"status": 200, "body": {}}
    )
    with pytest.raises(ValueError, match="no private key"):
        actions.op_cert_import(
            {
                "keyVaultName": "korenet-kv",
                "signedCertificatePem": "-----BEGIN CERTIFICATE-----\nBBBB\n-----END CERTIFICATE-----\n",
            },
            tmp_path,
        )


def test_reconcile_reuses_healthy_steps_and_stops_when_input_missing(
    tmp_path, monkeypatch
):
    actions = _actions_module()
    healthy = {"RB-SOVEREIGN-BANK-CERT-GENERATE-777"}
    monkeypatch.setattr(
        actions, "discover", lambda rb, p, w: {"healthy": rb in healthy}
    )
    calls = []
    monkeypatch.setitem(
        actions.OPERATIONS,
        "RB-SOVEREIGN-BANK-GATEWAY-777",
        lambda p, w: calls.append("gateway")
        or {"decision": "EXECUTED", "executionPerformed": True},
    )
    result = actions.reconcile(
        {
            "legalOrganizationName": "KoreNet",
            "csrSubjectDN": "CN=k",
            "bankProfile": "fnb",
            "bankEnvironment": "uat",
        },
        tmp_path,
        steps=(
            "RB-SOVEREIGN-BANK-CERT-GENERATE-777",
            "RB-SOVEREIGN-BANK-CA-SUBMIT-777",
            "RB-SOVEREIGN-BANK-GATEWAY-777",
        ),
    )
    statuses = [step["status"] for step in result["steps"]]
    assert statuses == ["REUSED", "AWAITING_INPUT"]
    assert result["outcome"] == "AWAITING_INPUT"
    assert result["steps"][1]["result"]["missingInputs"] == ["caSubmissionEndpoint"]
    assert calls == []


def test_go_live_does_not_switch_routes_when_certification_unverified(
    tmp_path, monkeypatch
):
    actions = _actions_module()
    monkeypatch.setitem(
        actions.OPERATIONS,
        "RB-SOVEREIGN-BANK-PRODUCTION-CERTIFY-777",
        lambda p, w: {
            "decision": "EXECUTED",
            "executionPerformed": True,
            "allGatesVerified": False,
            "probes": {},
        },
    )
    calls = []
    monkeypatch.setitem(
        actions.OPERATIONS,
        "RB-SOVEREIGN-BANK-APIM-ROUTES-777",
        lambda p, w: calls.append("routes") or {"decision": "EXECUTED"},
    )
    result = actions.go_live_execute(
        {"bankProfile": "fnb", "bankEnvironment": "production"}, tmp_path
    )
    assert result["decision"] == "FAILED"
    assert "traffic switch not performed" in result["error"]
    assert calls == []


def test_go_live_script_holds_without_verified_evidence_per_gate(tmp_path):
    gates = {gate: True for gate in _actions_module().PRODUCTION_GATES}
    parameter_file = tmp_path / "parameters.json"
    parameter_file.write_text(
        json.dumps(
            {
                "correlationId": "c0c0a1b2-0000-4000-8000-000000000777",
                "bankProfile": "fnb",
                "bankEnvironment": "production",
                "azureApimResourceId": f"{_SUB}/Microsoft.ApiManagement/service/korenet-apim",
                "operations": [
                    {"name": "status", "method": "GET", "urlTemplate": "/status"}
                ],
                "gates": gates,
                "evidenceReferences": [
                    {
                        "evidenceId": "ev-1",
                        "sha256": "a" * 64,
                        "issuer": "bank",
                        "status": "verified",
                        "gate": "apim",
                    }
                ],
                "confirmationPhrase": "CONFIRM RUNBOOK EXECUTION: RB-SOVEREIGN-BANK-GO-LIVE-777",
            }
        ),
        encoding="utf-8",
    )
    completed = subprocess.run(
        [
            sys.executable,
            "Scripts/rb_sovereign_bank_go_live_777.py",
            str(parameter_file),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    result = json.loads(completed.stdout)
    assert result["decision"] == "HOLD"
    assert result["executionPerformed"] is False
    assert "Missing verified external evidence for gate: bankPKI" in result["blockers"]
    assert not any("gate: apim" in blocker for blocker in result["blockers"])
