import importlib.util
import json
from pathlib import Path

import pytest

MODULE_PATH = Path(__file__).parents[2] / "Scripts" / "deploy_sa_bank_edge_stacks.py"
SPEC = importlib.util.spec_from_file_location("deploy_sa_bank_edge_stacks", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


def digest(letter="a"):
    return "sha256:" + letter * 64


def valid_values():
    return {
        "auth": {"authority": "https://login.microsoftonline.com/tenant/v2.0"},
        "bank": {
            "slug": "absa",
            "code": "ABSA",
            "name": "ABSA Bank",
            "swiftBic": "ABSAZAJJ",
            "sarbLicense": "SARB/PA/BL/2026/verified",
        },
        "image": {"digest": digest("a")},
        "bankServer": {
            "image": {"digest": digest("b")},
            "apiTokenSecret": "absa-bank-api-token",
            "apiTokenSecretKey": "api-token",
            "serviceBusNamespaceFqdn": "korenet-servicebus.servicebus.windows.net",
            "workloadIdentityClientId": "00000000-0000-4000-8000-000000000001",
        },
        "bankAgent": {
            "image": {"digest": digest("d")},
            "ingestorSecret": "edge-gateway-secrets",
            "ingestorSecretKey": "webhook-secret",
            "serviceBusConnectionSecret": "edge-gateway-secrets",
            "serviceBusConnectionSecretKey": "serviceBusConnection",
            "serviceBusSubscription": "absa-ledger-sync",
            "universalSettlementUrl": "http://universal-settlement.korenet.svc.cluster.local:8080",
        },
        "gateway": {"image": {"digest": digest("c")}},
        "database": {
            "host": "sql.example.database.windows.net",
            "username": "edge-absa",
        },
        "ingress": {
            "mtls": {"clientCaSecret": "absa-client-ca"},
            "tls": [{"secretName": "absa-edge-tls"}],
        },
        "serviceAccount": {
            "annotations": {
                "azure.workload.identity/client-id": "00000000-0000-4000-8000-000000000002"
            }
        },
    }


def deployment(name, image, env=None, replicas=2, ready=2):
    return {
        "metadata": {"name": name},
        "spec": {
            "replicas": replicas,
            "template": {
                "spec": {
                    "containers": [
                        {
                            "name": name,
                            "image": image,
                            "env": [
                                {"name": key, "value": value}
                                for key, value in (env or {}).items()
                            ],
                        }
                    ]
                }
            },
        },
        "status": {"readyReplicas": ready},
    }


def workload_documents():
    deployments = {
        "items": [
            deployment("korenet-edge", "korenetsacr.azurecr.io/korenet-edge:7.7.8"),
            deployment(
                "korenet-edge-bank-server", "korenetsacr.azurecr.io/mcp/bank:7.7.8"
            ),
            deployment(
                "korenet-edge-bank-agent",
                "korenetsacr.azurecr.io/bank-agent-node:7.7.7",
                {
                    "BANK_SERVICE_BUS_SUBSCRIPTION": "absa-ledger-sync",
                    "UNIVERSAL_SETTLEMENT_URL": "http://universal-settlement.korenet.svc.cluster.local:8080",
                },
            ),
            deployment(
                "korenet-edge-gateway",
                "korenetsacr.azurecr.io/korenet-edge-gateway:7.7.8",
            ),
        ]
    }
    image_ids = {
        "korenet-edge": digest("a"),
        "korenet-edge-bank-server": digest("b"),
        "korenet-edge-bank-agent": digest("d"),
        "korenet-edge-gateway": digest("c"),
    }
    repositories = {
        "korenet-edge": "korenetsacr.azurecr.io/korenet-edge",
        "korenet-edge-bank-server": "korenetsacr.azurecr.io/mcp/bank",
        "korenet-edge-bank-agent": "korenetsacr.azurecr.io/bank-agent-node",
        "korenet-edge-gateway": "korenetsacr.azurecr.io/korenet-edge-gateway",
    }
    tags = {
        "korenet-edge": "7.7.8",
        "korenet-edge-bank-server": "7.7.8",
        "korenet-edge-bank-agent": "7.7.7",
        "korenet-edge-gateway": "7.7.8",
    }
    pods = {
        "items": [
            {
                "status": {
                    "containerStatuses": [
                        {
                            "image": repositories[name] + ":" + tags[name],
                            "imageID": repositories[name] + "@" + image_ids[name],
                        }
                    ]
                }
            }
            for name in image_ids
        ]
    }
    return deployments, pods


def test_scope_contains_exact_twenty_one_south_african_bank_namespaces():
    assert len(MODULE.BANKS) == 21
    assert MODULE.BANKS["absa"] == "bank-absazajj"
    assert MODULE.BANKS["zerobank"] == "bank-zermzajj"
    assert all(namespace.startswith("bank-") for namespace in MODULE.BANKS.values())
    assert "cbe_eswatini" not in MODULE.BANKS
    assert "sbs_eswatini" not in MODULE.BANKS


def test_validate_accepts_complete_digest_pinned_values():
    MODULE.validate_values(valid_values(), "bank-absazajj")


@pytest.mark.parametrize("component,path", MODULE.VALUE_DIGEST_PATHS.items())
def test_validate_rejects_mutable_or_missing_digest(component, path):
    values = valid_values()
    MODULE.deep_set(values, path, "")
    with pytest.raises(MODULE.DeploymentError, match="immutable digest"):
        MODULE.validate_values(values, "bank-absazajj")


def test_validate_rejects_missing_bank_license():
    values = valid_values()
    values["bank"]["sarbLicense"] = ""
    with pytest.raises(MODULE.DeploymentError, match="sarbLicense"):
        MODULE.validate_values(values, "bank-absazajj")


def test_workload_state_resolves_mutable_tags_from_pod_image_ids():
    deployments, pods = workload_documents()
    state = MODULE.workload_state("bank-absazajj", deployments, pods)
    assert state["edge"]["digest"] == digest("a")
    assert state["bankServer"]["digest"] == digest("b")
    assert state["bankAgent"]["digest"] == digest("d")
    assert state["gateway"]["digest"] == digest("c")


def test_normalize_preserves_live_rail_subscription_and_settlement_url():
    deployments, pods = workload_documents()
    state = MODULE.workload_state("bank-absazajj", deployments, pods)
    values = valid_values()
    values["bankAgent"]["serviceBusSubscription"] = "wrong"
    values["bankAgent"]["universalSettlementUrl"] = "http://wrong"
    normalized = MODULE.normalize_values(values, state, "bank-absazajj")
    assert normalized["bankAgent"]["serviceBusSubscription"] == "absa-ledger-sync"
    assert normalized["bankAgent"]["universalSettlementUrl"].endswith(":8080")
    assert normalized["bankAgent"]["image"]["digest"] == digest("d")


def test_normalize_rejects_empty_live_subscription():
    deployments, pods = workload_documents()
    state = MODULE.workload_state("bank-absazajj", deployments, pods)
    state["bankAgent"]["env"]["BANK_SERVICE_BUS_SUBSCRIPTION"] = ""
    with pytest.raises(MODULE.DeploymentError, match="subscription is empty"):
        MODULE.normalize_values(valid_values(), state, "bank-absazajj")


def test_secret_requirements_cover_runtime_secret_keys_without_values():
    requirements = MODULE.secret_requirements(valid_values())
    assert requirements["absa-bank-api-token"] == {"api-token"}
    assert requirements["edge-gateway-secrets"] == {
        "webhook-secret",
        "serviceBusConnection",
    }
    assert requirements["absa-client-ca"] == {"ca.crt"}
    assert requirements["absa-edge-tls"] == {"tls.crt", "tls.key"}


def test_helm_commands_force_configmap_release_driver(monkeypatch):
    captured = {}

    def fake_run(args, **kwargs):
        captured["args"] = args
        captured["env"] = kwargs["env"]
        return type("Result", (), {"returncode": 0, "stdout": "[]", "stderr": ""})()

    monkeypatch.setattr(MODULE, "run_cmd", fake_run)
    MODULE.helm("ctx", "list", "-n", "bank-absazajj")
    assert captured["env"]["HELM_DRIVER"] == "configmap"


def test_helm_v4_upgrade_uses_rollback_wait_server_side_and_force(
    monkeypatch, tmp_path
):
    captured = {}

    def fake_run(args, **kwargs):
        captured["args"] = args
        captured["env"] = kwargs["env"]
        return type("Result", (), {"returncode": 0, "stdout": "", "stderr": ""})()

    monkeypatch.setattr(MODULE, "run_cmd", fake_run)
    monkeypatch.setattr(MODULE, "helm_major_version", lambda: 4)
    MODULE.helm_upgrade("ctx", "absa", tmp_path / "absa.yaml", take_ownership=True)
    args = captured["args"]
    assert "--rollback-on-failure" in args
    assert "--atomic" not in args
    assert "--server-side=true" in args
    assert "--force-conflicts" in args
    assert "--take-ownership" in args
    assert captured["env"]["HELM_DRIVER"] == "configmap"


def test_release_state_prefers_configmap_and_falls_back_to_secret(monkeypatch):
    calls = []

    def fake_helm(context, *args, **kwargs):
        calls.append(kwargs.get("driver", "configmap"))
        stdout = (
            "[]"
            if len(calls) == 1
            else json.dumps(
                [{"name": "korenet-edge", "revision": "6", "status": "deployed"}]
            )
        )
        return type("Result", (), {"returncode": 0, "stdout": stdout, "stderr": ""})()

    monkeypatch.setattr(MODULE, "helm", fake_helm)
    state = MODULE.helm_release_state("ctx", "bank-afrczajj")
    assert calls == ["configmap", "secret"]
    assert state["storageDriver"] == "secret"


def test_absent_release_can_bootstrap_when_not_required(monkeypatch):
    monkeypatch.setattr(
        MODULE,
        "helm",
        lambda *args, **kwargs: type(
            "Result", (), {"returncode": 0, "stdout": "[]", "stderr": ""}
        )(),
    )
    state = MODULE.helm_release_state("ctx", "bank-new", required=False)
    assert state["storageDriver"] == "none"
    assert state["revision"] == "0"


def test_render_rejects_forbidden_manifest_content(monkeypatch, tmp_path):
    monkeypatch.setattr(
        MODULE,
        "helm",
        lambda *args, **kwargs: type(
            "Result",
            (),
            {"returncode": 0, "stdout": "image: repo:latest", "stderr": ""},
        )(),
    )
    values_path = tmp_path / "values.yaml"
    values_path.write_text("image: {}\n", encoding="utf-8")
    with pytest.raises(MODULE.DeploymentError, match="forbidden"):
        MODULE.render_manifest("ctx", "absa", values_path)


def test_event_envelope_contains_audit_fields(capsys):
    MODULE.emit_event("PREPARED", "corr", detail="ok")
    event = json.loads(capsys.readouterr().out)
    assert event["eventType"] == "bank.edge.sa_stacks.deployment"
    assert event["correlationId"] == "corr"
    assert event["causationId"] == "corr"
    assert event["timestampUtc"].endswith("+00:00")
    assert event["movesMoney"] is False
    assert event["bankInstructionSent"] is False
