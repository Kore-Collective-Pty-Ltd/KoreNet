from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).parents[1]
MODULE_PATH = (
    ROOT / "deploy" / "korenet-prod" / "scripts" / "workload_identity_helm_values.py"
)
SPEC = importlib.util.spec_from_file_location(
    "workload_identity_helm_values", MODULE_PATH
)
assert SPEC is not None and SPEC.loader is not None
state_values = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(state_values)


def _outputs(namespace: str = "korenet-prod") -> dict[str, dict[str, str]]:
    return {
        "kubernetesNamespace": {"value": namespace},
        "tableEndpoint": {"value": "https://korenetstate.table.core.windows.net"},
        "messageIdentityClientId": {"value": "00000000-0000-4000-8000-000000000001"},
        "messageReplayTableName": {"value": "KoreMessagesReplay"},
        "tradingIdentityClientId": {"value": "00000000-0000-4000-8000-000000000002"},
        "serviceBusNamespaceFqdn": {
            "value": "korenet-sbus-alias.servicebus.windows.net"
        },
    }


def test_build_values_maps_only_non_secret_koremessages_outputs() -> None:
    values = state_values.build_values(_outputs(), "koremessages", "korenet-prod")

    assert values == {
        "serviceAccount": {"clientId": "00000000-0000-4000-8000-000000000001"},
        "replayTable": {
            "endpoint": "https://korenetstate.table.core.windows.net",
            "name": "KoreMessagesReplay",
        },
    }
    assert "secret" not in json.dumps(values).lower()


def test_build_values_rejects_namespace_mismatch() -> None:
    with pytest.raises(ValueError, match="does not match deployment namespace"):
        state_values.build_values(_outputs("korenet"), "koremessages", "korenet-prod")


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("tableEndpoint", "http://account.table.core.windows.net"),
        ("messageIdentityClientId", "not-a-client-id"),
        ("messageReplayTableName", "invalid-table-name"),
    ],
)
def test_build_values_rejects_malformed_outputs(field: str, value: str) -> None:
    outputs = _outputs()
    outputs[field]["value"] = value

    with pytest.raises(ValueError):
        state_values.build_values(outputs, "koremessages", "korenet-prod")


def test_generated_values_render_koremessages_chart(tmp_path: Path) -> None:
    helm = shutil.which("helm")
    assert helm is not None, "helm is required for deployment contract validation"
    values_path = tmp_path / "state-values.json"
    values_path.write_text(
        json.dumps(
            state_values.build_values(_outputs(), "koremessages", "korenet-prod")
        ),
        encoding="utf-8",
    )
    chart = ROOT / "KoreEcoSystem" / "repos" / "KoreMessages" / "deploy" / "helm"

    result = subprocess.run(
        [
            helm,
            "template",
            "koremessages",
            str(chart),
            "--namespace",
            "korenet-prod",
            "-f",
            str(values_path),
        ],
        cwd=ROOT,
        capture_output=True,
        check=False,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    documents = [
        document
        for document in yaml.safe_load_all(result.stdout)
        if isinstance(document, dict)
    ]
    deployment = next(
        document for document in documents if document.get("kind") == "Deployment"
    )
    assert (
        deployment["spec"]["template"]["spec"]["serviceAccountName"] == "koremessages"
    )


def test_build_values_maps_only_non_secret_koretradex_outputs() -> None:
    values = state_values.build_values(_outputs(), "koretradex", "korenet-prod")

    assert values == {
        "serviceAccount": {"clientId": "00000000-0000-4000-8000-000000000002"},
        "serviceBus": {"namespaceFqdn": "korenet-sbus-alias.servicebus.windows.net"},
    }
    assert "connection" not in json.dumps(values).lower()
    assert "secret" not in json.dumps(values).lower()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("tradingIdentityClientId", "not-a-client-id"),
        ("serviceBusNamespaceFqdn", "https://not-a-service-bus.example.com"),
    ],
)
def test_build_values_rejects_malformed_koretradex_outputs(
    field: str, value: str
) -> None:
    outputs = _outputs()
    outputs[field]["value"] = value

    with pytest.raises(
        ValueError, match="KoreTradeX identity or Service Bus output is invalid"
    ):
        state_values.build_values(outputs, "koretradex", "korenet-prod")


def test_generated_values_render_koretradex_chart(tmp_path: Path) -> None:
    helm = shutil.which("helm")
    assert helm is not None, "helm is required for deployment contract validation"
    values_path = tmp_path / "state-values.json"
    values_path.write_text(
        json.dumps(state_values.build_values(_outputs(), "koretradex", "korenet-prod")),
        encoding="utf-8",
    )
    chart = (
        ROOT / "Infrastructure" / "helm" / "korenet-umbrella" / "charts" / "koretradex"
    )

    result = subprocess.run(
        [
            helm,
            "template",
            "koretradex",
            str(chart),
            "--namespace",
            "korenet-prod",
            "-f",
            str(values_path),
        ],
        cwd=ROOT,
        capture_output=True,
        check=False,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    assert "SERVICE_BUS_NAMESPACE_FQDN" in result.stdout
    assert "SERVICEBUS_CONNECTION_STRING" not in result.stdout
