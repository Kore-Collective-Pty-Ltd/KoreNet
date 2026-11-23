from pathlib import Path

import yaml


REPO_ROOT = Path(__file__).resolve().parents[1]
INGRESS_PATH = REPO_ROOT / "Infrastructure" / "k8s" / "korenet-portal" / "ingress.yaml"
EMIRATES_HOSTS = {"nbd.korenet.cloud", "eib.korenet.cloud"}


def test_emirates_hosts_are_owned_by_the_authenticated_tenant_portal() -> None:
    ingress = yaml.safe_load(INGRESS_PATH.read_text(encoding="utf-8"))
    tls_hosts = set(ingress["spec"]["tls"][0]["hosts"])
    assert EMIRATES_HOSTS <= tls_hosts

    rules = {rule["host"]: rule for rule in ingress["spec"]["rules"]}
    for host in EMIRATES_HOSTS:
        paths = rules[host]["http"]["paths"]
        assert paths == [
            {
                "path": "/",
                "pathType": "Prefix",
                "backend": {
                    "service": {
                        "name": "korenet-portal",
                        "port": {"number": 80},
                    }
                },
            }
        ]

    assert all(
        path["path"] != "/api"
        for rule in ingress["spec"]["rules"]
        for path in rule["http"]["paths"]
    )