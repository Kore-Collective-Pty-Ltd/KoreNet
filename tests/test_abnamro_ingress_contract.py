from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
API_MANIFEST = ROOT / "Infrastructure" / "k8s" / "abnamro-api.yaml"
PAGE_MANIFEST = ROOT / "Infrastructure" / "k8s" / "abnamro-credentials-page.yaml"
INGRESS_MANIFEST = ROOT / "Infrastructure" / "k8s" / "abnamro-ingress.yaml"


def _documents(path: Path):
    return [
        item
        for item in yaml.safe_load_all(path.read_text(encoding="utf-8"))
        if isinstance(item, dict) and isinstance(item.get("kind"), str)
    ]


def test_abnamro_ingress_has_one_owner_and_both_hostnames():
    api = _documents(API_MANIFEST)
    page = _documents(PAGE_MANIFEST)
    ingress_documents = _documents(INGRESS_MANIFEST)

    assert all(item["kind"] != "Ingress" for item in [*api, *page])
    assert len(ingress_documents) == 1
    ingress = ingress_documents[0]
    assert ingress["metadata"] == {
        "name": "abnamro-tenant",
        "namespace": "korenet",
        "annotations": ingress["metadata"]["annotations"],
    }
    assert {rule["host"] for rule in ingress["spec"]["rules"]} == {
        "abn-amro.korenet.cloud",
        "abnamro.korenet.cloud",
    }
    assert set(ingress["spec"]["tls"][0]["hosts"]) == {
        "abn-amro.korenet.cloud",
        "abnamro.korenet.cloud",
    }


def test_each_host_routes_api_and_credentials_ui_to_real_services():
    ingress = _documents(INGRESS_MANIFEST)[0]
    expected = {
        "/api/v1/abnamro/iso20022": ("korenet-api-abnamro", 8080),
        "/api/v1/abnamro/account-information": ("korenet-api-abnamro", 8080),
        "/iso20022-credentials": ("abnamro-iso20022-credentials-page", 80),
    }

    for rule in ingress["spec"]["rules"]:
        routes = {
            path["path"]: (
                path["backend"]["service"]["name"],
                path["backend"]["service"]["port"]["number"],
            )
            for path in rule["http"]["paths"]
        }
        assert routes == expected
