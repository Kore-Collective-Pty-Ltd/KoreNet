from __future__ import annotations

from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
RUNBOOK_ID = "RB-TEAMS-APPROVALS-PREREQUISITES-001"
CONFIG = REPO / "config" / "runbooks" / f"{RUNBOOK_ID}.yaml"
DOC = REPO / "docs" / "runbooks" / f"{RUNBOOK_ID}.md"
EXECUTOR = REPO / "Tools" / "runbook-executor" / "src" / "index.ts"
SECRET_PROVIDER = (
    REPO
    / "Infrastructure"
    / "k8s"
    / "korenet-infrastructure-fastapi-power-automate-secrets.yaml"
)
DEPLOYMENTS = [
    REPO / "Infrastructure" / "k8s" / "korenet-infrastructure-fastapi-default.yaml",
    REPO / "Infrastructure" / "k8s" / "korenet-infrastructure-fastapi.yaml",
]

EXPECTED_BOARD_IDS = {
    "933009a9-bfb6-4fc2-9d99-dacb7e8d0128",
    "c4ad84b3-7524-413c-a0b6-feb814e3b40c",
    "b4847d85-c1dd-47b0-8dd3-926d0b1b2038",
    "69b0f065-3a97-4fe7-b644-bbfbe25d466e",
    "b612bcc7-33af-45ed-b3c0-3a636d7ef2a6",
    "9ee1fc79-8493-4c43-b5f8-2098a8aa0014",
    "8c1855dd-f895-4431-8e71-b25db4873c26",
}
BRYAN_ID = "b4847d85-c1dd-47b0-8dd3-926d0b1b2038"


def load_spec() -> dict[str, object]:
    payload = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    assert isinstance(payload, dict)
    return payload["spec"]


def test_prerequisite_spec_is_inert_unregistered_and_unbound() -> None:
    spec = load_spec()

    assert spec["registrationStatus"] == "GOVERNANCE_REVIEW"
    assert spec["implementationStatus"] == "INERT"
    assert spec["registered"] is False
    assert spec["executable"] is False
    assert spec["disabledForExecutionByDefault"] is True
    assert spec["proposeOnly"] is True
    assert spec["dryRunDefault"] is True
    assert spec["movesMoney"] is False
    assert spec["implementation"] == {
        "executionPath": "none",
        "scriptPath": None,
        "dispatcherBound": False,
        "note": (
            "This specification is inert and registration-only. No agent may "
            "create OAuth connections, grant Graph permissions, write Key Vault "
            "values, register the runbook, or execute it."
        ),
    }
    assert RUNBOOK_ID not in EXECUTOR.read_text(encoding="utf-8")


def test_board_quorum_and_sovereign_signer_are_fixed_to_verified_ids() -> None:
    resources = load_spec()["verifiedResources"]
    board = resources["board"]
    members = board["members"]

    assert board["quorumSize"] == 3
    assert board["boardSize"] == 7
    assert {member["entraObjectId"] for member in members} == EXPECTED_BOARD_IDS
    assert len({member["userPrincipalName"] for member in members}) == 7
    assert resources["sovereignSigner"]["entraObjectId"] == BRYAN_ID
    assert resources["sovereignSigner"]["allowedSignatureTypes"] == ["HMAC", "ES"]


def test_scope_is_docs_site_selected_and_no_secret_values_are_embedded() -> None:
    spec = load_spec()
    resources = spec["verifiedResources"]
    identity = resources["fastApiIdentity"]
    serialized = CONFIG.read_text(encoding="utf-8")

    assert resources["powerAutomateEnvironment"]["id"] == (
        "f16984d2-2c06-e037-a29f-c9e0189c314a"
    )
    assert resources["sharePointSite"]["publicAlias"] == "https://docs.korenet.cloud"
    assert identity["requiredGraphApplicationRole"] == "Sites.Selected"
    assert identity["requiredSiteRole"] == "write"
    assert "Files.ReadWrite.All" not in serialized
    assert "Sites.ReadWrite.All" not in serialized
    assert "clientSecret" not in serialized
    assert "accessToken" not in serialized
    assert "sig=" not in serialized


def test_human_connections_and_three_flow_secret_names_are_explicit() -> None:
    spec = load_spec()

    assert [item["connector"] for item in spec["requiredHumanConnections"]] == [
        "Microsoft Teams",
        "Approvals",
        "SharePoint",
    ]
    assert {item["keyVaultSecretName"] for item in spec["requiredFlows"]} == {
        "KORENET-POWER-AUTOMATE-APPROVAL-FLOW-URL",
        "KORENET-POWER-AUTOMATE-BOARD-QUORUM-FLOW-URL",
        "KORENET-POWER-AUTOMATE-SOVEREIGN-SIGNATURE-FLOW-URL",
    }
    assert spec["confirmationPhraseStatus"] == "NOT_YET_VALID_UNREGISTERED"


def test_key_vault_csi_and_deployments_bind_all_runtime_settings() -> None:
    provider_documents = list(
        yaml.safe_load_all(SECRET_PROVIDER.read_text(encoding="utf-8"))
    )
    expected_environment_names = {
        "KORENET_POWER_AUTOMATE_APPROVAL_FLOW_URL",
        "KORENET_POWER_AUTOMATE_BOARD_QUORUM_FLOW_URL",
        "KORENET_POWER_AUTOMATE_SOVEREIGN_SIGNATURE_FLOW_URL",
        "KORENET_BOARD_APPROVERS_JSON",
        "KORENET_SOVEREIGN_SIGNER_ID",
    }

    assert {item["metadata"]["namespace"] for item in provider_documents} == {
        "default",
        "korenet",
    }
    for provider in provider_documents:
        assert provider["kind"] == "SecretProviderClass"
        assert provider["spec"]["parameters"]["clientID"] == (
            "b167a4b0-268b-4c57-bdd2-12f626a16cb0"
        )
        assert provider["spec"]["parameters"]["keyvaultName"] == "koreconfigsa"
        synced_keys = {
            item["key"] for item in provider["spec"]["secretObjects"][0]["data"]
        }
        assert synced_keys == expected_environment_names

    for path in DEPLOYMENTS:
        documents = list(yaml.safe_load_all(path.read_text(encoding="utf-8")))
        deployment = next(item for item in documents if item["kind"] == "Deployment")
        pod = deployment["spec"]["template"]["spec"]
        container = pod["containers"][0]
        environment = {item["name"]: item for item in container["env"]}
        assert expected_environment_names <= environment.keys()
        for name in expected_environment_names:
            reference = environment[name]["valueFrom"]["secretKeyRef"]
            assert reference == {"name": "korenet-power-automate-tools", "key": name}
        assert {
            "name": "power-automate-kv",
            "mountPath": "/mnt/secrets-store/power-automate-tools",
            "readOnly": True,
        } in container["volumeMounts"]
        volume = next(item for item in pod["volumes"] if item["name"] == "power-automate-kv")
        assert volume["csi"]["volumeAttributes"]["secretProviderClass"] == (
            "korenet-infrastructure-fastapi-power-automate"
        )


def test_operator_document_preserves_the_human_authority_boundary() -> None:
    text = DOC.read_text(encoding="utf-8")

    assert "not valid yet" in text
    assert "No agent may create OAuth connections" in text
    assert "three approvals from seven distinct verified Entra identities" in text
    assert "routes only to Bryan's verified identity" in text
