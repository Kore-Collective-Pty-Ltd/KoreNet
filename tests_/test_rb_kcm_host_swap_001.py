import copy
import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[1] / "Scripts" / "rb_kcm_host_swap_001.py"
SPEC = importlib.util.spec_from_file_location("rb_kcm_host_swap_001", SCRIPT)
assert SPEC and SPEC.loader
runbook = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runbook)


def ingress(name, routes):
    return {
        "apiVersion": "networking.k8s.io/v1",
        "kind": "Ingress",
        "metadata": {"name": name, "namespace": "default"},
        "spec": {
            "rules": [
                {
                    "host": host,
                    "http": {
                        "paths": [
                            {
                                "path": "/",
                                "pathType": "Prefix",
                                "backend": {
                                    "service": {
                                        "name": service,
                                        "port": {"number": port},
                                    }
                                },
                            }
                        ]
                    },
                }
                for host, (service, port) in routes.items()
            ],
            "tls": [
                {"hosts": list(routes), "secretName": "wildcardcloudcert-fullchain"}
            ],
        },
    }


@pytest.mark.parametrize("name", [runbook.CRM_INGRESS, runbook.CARD_INGRESS])
def test_accepts_only_the_expected_routes(name):
    document = ingress(name, runbook.EXPECTED_ROUTES[name])
    runbook.validate_ingress_document(document, name)

    wrong = copy.deepcopy(document)
    wrong["spec"]["rules"][0]["http"]["paths"][0]["backend"]["service"][
        "name"
    ] = "wrong"
    with pytest.raises(runbook.RunbookError, match="Unexpected routes"):
        runbook.validate_ingress_document(wrong, name)


def test_rejects_retired_nested_kcm_hostname():
    routes = dict(runbook.EXPECTED_ROUTES[runbook.CRM_INGRESS])
    routes["crm.1.korenet.cloud"] = routes.pop("crm.korenet.cloud")
    with pytest.raises(runbook.RunbookError, match="Unexpected routes"):
        runbook.validate_ingress_document(
            ingress(runbook.CRM_INGRESS, routes), runbook.CRM_INGRESS
        )


def test_kcm1_route_is_permanently_retired_from_crm_portal():
    assert "kcm1.korenet.cloud" not in runbook.EXPECTED_ROUTES[runbook.CRM_INGRESS]


def test_snapshot_sanitization_preserves_spec_and_removes_server_fields():
    document = ingress(
        runbook.CARD_INGRESS, runbook.EXPECTED_ROUTES[runbook.CARD_INGRESS]
    )
    document["metadata"].update(
        {
            "uid": "uid",
            "resourceVersion": "123",
            "generation": 4,
            "creationTimestamp": "2026-01-01T00:00:00Z",
            "managedFields": [{"manager": "kubectl"}],
        }
    )
    document["status"] = {"loadBalancer": {}}

    snapshot = runbook.sanitize_snapshot(document)

    assert snapshot["spec"] == document["spec"]
    assert "status" not in snapshot
    for key in (
        "uid",
        "resourceVersion",
        "generation",
        "creationTimestamp",
        "managedFields",
    ):
        assert key not in snapshot["metadata"]


def test_main_rejects_direct_invocation(monkeypatch):
    monkeypatch.delenv("KORENET_RUNBOOK_ID", raising=False)
    monkeypatch.delenv("KORENET_CONFIRMATION_PHRASE", raising=False)

    with pytest.raises(runbook.RunbookError, match="KORENET_RUNBOOK_ID"):
        runbook.main()
