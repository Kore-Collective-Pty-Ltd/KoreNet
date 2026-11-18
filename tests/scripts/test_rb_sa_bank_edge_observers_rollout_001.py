import importlib.util
import json
import os
import stat
from base64 import b64encode
from pathlib import Path
from urllib.request import Request

import pytest

MODULE_PATH = (
    Path(__file__).parents[2] / "Scripts" / "rb_sa_bank_edge_observers_rollout_001.py"
)
SPEC = importlib.util.spec_from_file_location("sa_bank_observers_runbook", MODULE_PATH)
RUNBOOK = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(RUNBOOK)


def valid_parameters():
    bindings = {}
    for index, bank in enumerate(RUNBOOK.BANKS, start=1):
        bindings[bank] = {
            "workloadIdentityClientId": f"00000000-0000-4000-8000-{index:012d}",
            "bankServerWorkloadIdentityClientId": f"10000000-0000-4000-8000-{index:012d}",
            "sarbLicenseReference": f"BANK-VERIFIED-{bank.upper()}",
            "sqlServerFqdn": "korenet-sql-san-prod.database.windows.net",
            "sqlUsername": f"edge-{bank.replace('_', '-')}-observer",
            "mtlsClientCaSecret": f"{bank.replace('_', '-')}-client-ca",
            "tlsSecret": f"{bank.replace('_', '-')}-edge-tls",
            "bankApiTokenSecret": f"{bank.replace('_', '-')}-bank-api-token",
            "bankAgentIngestorSecret": f"{bank.replace('_', '-')}-agent-ingestor",
        }
    return {
        "image": "korenetsacr.azurecr.io/korenet-edge@sha256:" + "a" * 64,
        "bankServerImage": "korenetsacr.azurecr.io/mcp/bank@sha256:" + "b" * 64,
        "bankAgentImage": "korenetsacr.azurecr.io/bank-agent-node@sha256:" + "d" * 64,
        "gatewayImage": "korenetsacr.azurecr.io/korenet-edge-gateway@sha256:"
        + "c" * 64,
        "serviceBusNamespaceFqdn": "testbus.servicebus.windows.net",
        "dnsZoneResourceId": (
            "/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/"
            "resourceGroups/korenetprod/providers/Microsoft.Network/dnsZones/korenet.cloud"
        ),
        "bindings": bindings,
        "execute": False,
        "publishExternal": False,
    }


def test_accepts_exact_seven_bank_immutable_plan():
    (
        image,
        bank_server_image,
        bank_agent_image,
        gateway_image,
        service_bus_fqdn,
        dns_zone_resource_id,
        bindings,
        execute,
        publish_external,
    ) = RUNBOOK.validate_parameters(valid_parameters())

    assert image.endswith("a" * 64)
    assert bank_server_image.endswith("b" * 64)
    assert bank_agent_image.endswith("d" * 64)
    assert gateway_image.endswith("c" * 64)
    assert service_bus_fqdn == "testbus.servicebus.windows.net"
    assert dns_zone_resource_id == ""
    assert set(bindings) == set(RUNBOOK.BANKS)
    assert execute is False
    assert publish_external is False


def test_publish_external_requires_and_returns_dns_zone():
    parameters = valid_parameters()
    parameters["publishExternal"] = True

    result = RUNBOOK.validate_parameters(parameters)

    assert result[5].endswith("/dnsZones/korenet.cloud")
    assert result[8] is True


def test_rejects_missing_bank_binding():
    parameters = valid_parameters()
    parameters["bindings"].pop("absa")

    with pytest.raises(RUNBOOK.ValidationError, match="exactly the seven"):
        RUNBOOK.validate_parameters(parameters)


@pytest.mark.parametrize(
    "field,value,match",
    [
        ("sarbLicenseReference", "PENDING_BANK_CAPTURE", "not verified"),
        ("sarbLicenseReference", "THISISATESTVALUE", "not verified"),
        ("sqlServerFqdn", "localhost", "Azure SQL"),
        ("sqlUsername", "THISISATESTVALUE", "not verified"),
        ("workloadIdentityClientId", "not-a-guid", "not a GUID"),
    ],
)
def test_rejects_unverified_external_bindings(field, value, match):
    parameters = valid_parameters()
    parameters["bindings"]["fnb"][field] = value

    with pytest.raises(RUNBOOK.ValidationError, match=match):
        RUNBOOK.validate_parameters(parameters)


def test_rejects_mutable_image():
    parameters = valid_parameters()
    parameters["image"] = "korenetsacr.azurecr.io/korenet-edge:latest"

    with pytest.raises(RUNBOOK.ValidationError, match="immutable"):
        RUNBOOK.validate_parameters(parameters)


def test_rejects_mutable_bank_server_image():
    parameters = valid_parameters()
    parameters["bankServerImage"] = "korenetsacr.azurecr.io/mcp/bank:latest"

    with pytest.raises(RUNBOOK.ValidationError, match="bankServerImage"):
        RUNBOOK.validate_parameters(parameters)


def test_rejects_mutable_bank_agent_image():
    parameters = valid_parameters()
    parameters["bankAgentImage"] = "korenetsacr.azurecr.io/bank-agent-node:latest"

    with pytest.raises(RUNBOOK.ValidationError, match="bankAgentImage"):
        RUNBOOK.validate_parameters(parameters)


def test_rejects_mutable_gateway_image():
    parameters = valid_parameters()
    parameters["gatewayImage"] = "korenetsacr.azurecr.io/korenet-edge-gateway:latest"

    with pytest.raises(RUNBOOK.ValidationError, match="gatewayImage"):
        RUNBOOK.validate_parameters(parameters)


def test_rejects_invalid_service_bus_namespace():
    parameters = valid_parameters()
    parameters["serviceBusNamespaceFqdn"] = "THISISATESTVALUE"

    with pytest.raises(RUNBOOK.ValidationError, match="serviceBusNamespaceFqdn"):
        RUNBOOK.validate_parameters(parameters)


def test_rejects_non_authoritative_dns_zone():
    parameters = valid_parameters()
    parameters["publishExternal"] = True
    parameters["dnsZoneResourceId"] = parameters["dnsZoneResourceId"].replace(
        "korenet.cloud", "example.net"
    )

    with pytest.raises(RUNBOOK.ValidationError, match="dnsZoneResourceId"):
        RUNBOOK.validate_parameters(parameters)


def test_kubectl_arguments_always_pin_explicit_kubeconfig(tmp_path):
    kubeconfig = tmp_path / "remote.kubeconfig"

    assert RUNBOOK.kubectl_arguments(kubeconfig, "get", "pods") == [
        "kubectl",
        "--kubeconfig",
        str(kubeconfig),
        "get",
        "pods",
    ]


def test_helm_upgrade_always_pins_explicit_kubeconfig(tmp_path):
    parameters = valid_parameters()
    binding = parameters["bindings"]["absa"]
    kubeconfig = tmp_path / "remote.kubeconfig"

    command = RUNBOOK.helm_arguments(
        tmp_path,
        "absa",
        parameters["image"],
        parameters["bankServerImage"],
        parameters["bankAgentImage"],
        parameters["gatewayImage"],
        parameters["serviceBusNamespaceFqdn"],
        binding,
        template=False,
        kubeconfig=kubeconfig,
    )

    assert command[:4] == ["helm", "--kubeconfig", str(kubeconfig), "upgrade"]
    assert "gateway.serviceType=ClusterIP" in command
    assert f"database.host={binding['sqlServerFqdn']}" in command
    assert f"database.username={binding['sqlUsername']}" in command


def test_helm_uses_configmap_release_state_without_secret_access(monkeypatch):
    captured = {}

    def fake_run(args, **kwargs):
        captured["args"] = args
        captured["env"] = kwargs["env"]
        return type("Result", (), {"returncode": 0})()

    monkeypatch.setattr(RUNBOOK, "run", fake_run)

    RUNBOOK.run_helm(["helm", "history", "korenet-edge"])

    assert captured["env"]["HELM_DRIVER"] == "configmap"


def test_secret_preflight_verifies_required_keys_without_values(monkeypatch, tmp_path):
    parameters = valid_parameters()
    requested = []

    def fake_run(args, **_):
        secret_name = args[args.index("secret") + 1]
        requested.append(secret_name)
        if secret_name.endswith("bank-api-token"):
            keys = {"api-token": "redacted"}
        elif secret_name.endswith("edge-tls"):
            keys = {"tls.crt": "redacted", "tls.key": "redacted"}
        elif secret_name.endswith("agent-ingestor"):
            keys = {"webhook-secret": "redacted"}
        else:
            keys = {"ca.crt": "redacted"}
        return type(
            "Result",
            (),
            {"returncode": 0, "stdout": json.dumps({"data": keys}), "stderr": ""},
        )()

    monkeypatch.setattr(RUNBOOK, "run", fake_run)

    evidence = RUNBOOK.verify_secret_prerequisites(
        tmp_path / "kubeconfig", parameters["bindings"]
    )

    assert len(requested) == 28
    assert len(evidence) == 28
    assert "redacted" not in json.dumps(evidence)


def test_secret_preflight_rejects_missing_key(monkeypatch, tmp_path):
    parameters = valid_parameters()

    monkeypatch.setattr(
        RUNBOOK,
        "run",
        lambda *_args, **_kwargs: type(
            "Result", (), {"returncode": 0, "stdout": '{"data": {}}', "stderr": ""}
        )(),
    )

    with pytest.raises(RuntimeError, match="missing keys"):
        RUNBOOK.verify_secret_prerequisites(
            tmp_path / "kubeconfig", parameters["bindings"]
        )


def test_acquires_user_kubeconfig_and_converts_to_workload_identity(
    monkeypatch, tmp_path
):
    class FakeCredential:
        def get_token(self, scope):
            assert scope == RUNBOOK.AZURE_MANAGEMENT_SCOPE
            return type("Token", (), {"token": "arm-token"})()

        def close(self):
            return None

    raw_kubeconfig = b"apiVersion: v1\nusers: []\n"
    payload = json.dumps(
        {
            "kubeconfigs": [
                {"name": "clusterUser", "value": b64encode(raw_kubeconfig).decode()}
            ]
        }
    ).encode()

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return None

        def read(self):
            return payload

    requests = []

    def fake_urlopen(request: Request, timeout: int):
        requests.append((request, timeout))
        return FakeResponse()

    def fake_run(args, **_):
        assert args[:4] == [
            "kubelogin",
            "convert-kubeconfig",
            "--login",
            "workloadidentity",
        ]
        destination.write_text(
            "apiVersion: v1\nusers:\n- name: clusterUser\n  user:\n"
            "    exec:\n      command: kubelogin\n",
            encoding="utf-8",
        )
        return type("Result", (), {"returncode": 0, "stderr": ""})()

    monkeypatch.setattr(
        "azure.identity.DefaultAzureCredential", lambda **_: FakeCredential()
    )
    monkeypatch.setattr(RUNBOOK, "urlopen", fake_urlopen)
    monkeypatch.setattr(RUNBOOK, "run", fake_run)
    destination = tmp_path / "aks.kubeconfig"

    result = RUNBOOK.acquire_aks_user_kubeconfig(destination)

    assert result == destination
    if os.name == "posix":
        assert stat.S_IMODE(destination.stat().st_mode) == 0o600
    assert len(requests) == 1
    request, timeout = requests[0]
    assert timeout == 30
    assert request.method == "POST"
    assert request.headers["Authorization"] == "Bearer arm-token"
    assert "listClusterUserCredential" in request.full_url
    assert "listClusterAdminCredential" not in request.full_url


@pytest.mark.parametrize(
    "user",
    [
        {"client-certificate-data": "certificate", "client-key-data": "key"},
        {"token": "static-token"},
        {"exec": {"command": "az"}},
    ],
)
def test_rejects_embedded_or_non_workload_identity_kubeconfig(tmp_path, user):
    kubeconfig = tmp_path / "unsafe.kubeconfig"
    kubeconfig.write_text(
        "apiVersion: v1\nusers:\n- name: unsafe\n  user:\n"
        + "\n".join(f"    {key}: {json.dumps(value)}" for key, value in user.items())
        + "\n",
        encoding="utf-8",
    )

    with pytest.raises(RuntimeError):
        RUNBOOK.validate_user_kubeconfig(kubeconfig)


def test_dns_create_uses_conditional_write_without_exposing_token(monkeypatch):
    captured = {}

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return None

        def read(self):
            return b""

    def fake_urlopen(request, timeout):
        captured["request"] = request
        captured["timeout"] = timeout
        return FakeResponse()

    monkeypatch.setattr(RUNBOOK, "urlopen", fake_urlopen)
    zone = valid_parameters()["dnsZoneResourceId"]

    RUNBOOK.write_dns_a_record(
        "sensitive-token",
        zone,
        "absa.edge.korenet.cloud",
        {"TTL": 300, "ARecords": [{"ipv4Address": "203.0.113.10"}]},
        etag=None,
    )

    request = captured["request"]
    assert captured["timeout"] == 30
    assert request.method == "PUT"
    assert request.headers["If-none-match"] == "*"
    assert request.headers["Authorization"] == "Bearer sensitive-token"
    assert b"sensitive-token" not in request.data
    assert request.full_url.endswith("/A/absa.edge?api-version=2018-05-01")


def test_dns_rollback_restores_existing_and_deletes_new_records(monkeypatch):
    operations = []

    monkeypatch.setattr(
        RUNBOOK,
        "write_dns_a_record",
        lambda token, zone, host, properties, etag: operations.append(
            ("restore", host, properties, etag)
        ),
    )
    monkeypatch.setattr(
        RUNBOOK,
        "delete_dns_a_record",
        lambda token, zone, host: operations.append(("delete", host)),
    )
    existing = {
        "properties": {
            "TTL": 60,
            "ARecords": [{"ipv4Address": "203.0.113.20"}],
        }
    }

    outcomes, complete = RUNBOOK.rollback_dns_records(
        "token",
        valid_parameters()["dnsZoneResourceId"],
        [
            ("absa.edge.korenet.cloud", existing),
            ("fnb.edge.korenet.cloud", None),
        ],
    )

    assert operations == [
        ("delete", "fnb.edge.korenet.cloud"),
        ("restore", "absa.edge.korenet.cloud", existing["properties"], "*"),
    ]
    assert outcomes == [
        "deleted newly-created fnb.edge.korenet.cloud",
        "restored absa.edge.korenet.cloud",
    ]
    assert complete is True


def test_dns_rollback_reports_incomplete_restoration(monkeypatch):
    monkeypatch.setattr(
        RUNBOOK,
        "delete_dns_a_record",
        lambda *_args: (_ for _ in ()).throw(RuntimeError("DNS unavailable")),
    )

    outcomes, complete = RUNBOOK.rollback_dns_records(
        "token",
        valid_parameters()["dnsZoneResourceId"],
        [("absa.edge.korenet.cloud", None)],
    )

    assert complete is False
    assert outcomes == ["FAILED to restore absa.edge.korenet.cloud: DNS unavailable"]
