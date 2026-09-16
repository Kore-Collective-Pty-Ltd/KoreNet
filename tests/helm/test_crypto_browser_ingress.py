import re
import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
CHART = ROOT / "deploy/helm/crypto-browser-access"


def render(*arguments):
    return subprocess.run(
        ["helm", "template", "crypto-browser-access", str(CHART), *arguments],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )


def test_disabled_chart_changes_nothing():
    result = render("--namespace", "default")
    assert result.returncode == 0, result.stderr
    assert not list(filter(None, yaml.safe_load_all(result.stdout)))


def test_dex_image_packages_canonical_auth_module():
    dockerfile = (ROOT / "services/dex-dashboard/Dockerfile").read_text()
    assert "COPY services/shared/ /shared/" in dockerfile
    assert "COPY services/dex-dashboard/ ." in dockerfile
    workflow = yaml.safe_load(
        (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8-sig")
    )
    matching = []

    def visit(value):
        if isinstance(value, dict):
            if value.get("dockerfile") == "services/dex-dashboard/Dockerfile":
                matching.append(value)
            for child in value.values():
                visit(child)
        elif isinstance(value, list):
            for child in value:
                visit(child)

    visit(workflow)
    assert matching and all(item["context"] == "." for item in matching)


def test_missing_session_service_fails_closed():
    result = render("--namespace", "default", "--set", "enabled=true")
    assert result.returncode != 0
    assert "sessionService must name" in result.stderr


def test_unapproved_namespace_is_rejected():
    result = render(
        "--namespace", "korenet", "--set", "enabled=true,sessionService=dex-dashboard"
    )
    assert result.returncode != 0
    assert "limited to namespace default" in result.stderr


def test_browser_login_and_api_validation_are_separate():
    result = render(
        "--namespace", "default", "--set", "enabled=true,sessionService=dex-dashboard"
    )
    assert result.returncode == 0, result.stderr
    documents = list(filter(None, yaml.safe_load_all(result.stdout)))
    assert len(documents) == 9
    expected = {
        "cryptohost.korenet.cloud": "korenet-cryptohost",
        "cryptohostservice.korenet.cloud": "cryptohostservice",
        "crypto.korenet.cloud": "dex-dashboard",
    }
    observed = set()
    prefix = "nginx.ingress.kubernetes.io/"
    session_url = "http://dex-dashboard.default.svc.cluster.local:80/auth/ingress"
    machine_url = "http://korenet-korenet-api.default.svc.cluster.local:8080/api/v1/fleet/zero-trust/validate"
    for document in documents:
        assert document["kind"] == "Ingress"
        assert document["metadata"]["namespace"] == "default"
        annotations = document["metadata"]["annotations"]
        rule = document["spec"]["rules"][0]
        host = rule["host"]
        path = rule["http"]["paths"][0]
        observed.add((host, path["path"]))
        assert annotations[prefix + "force-ssl-redirect"] == "true"
        assert annotations[prefix + "enable-modsecurity"] == "true"
        assert document["spec"]["tls"][0]["hosts"] == [host]
        assert annotations[prefix + "use-regex"] == "true"
        assert path["pathType"] == "ImplementationSpecific"
        if path["path"] == "/auth(/|$)":
            assert prefix + "auth-url" not in annotations
            assert path["backend"]["service"]["name"] == "dex-dashboard"
            assert annotations[prefix + "session-cookie-name"] == "KORENET_AUTH_AFFINITY"
            assert annotations[prefix + "session-cookie-path"] == "/auth"
        else:
            assert annotations[prefix + "session-cookie-name"] == "KORENET_AFFINITY"
            assert path["backend"]["service"]["name"] == expected[host]
            if path["path"] == "/":
                assert annotations[prefix + "auth-url"] == session_url
                assert (
                    annotations[prefix + "auth-signin"]
                    == "https://$host/auth/login?next=$escaped_request_uri"
                )
            else:
                assert path["path"] == "/api(/|$)"
                for variant in ("/API/quantum/status", "/Api", "/api/v1/cryptohost"):
                    assert re.match(path["path"], variant, re.IGNORECASE)
                assert not re.match(path["path"], "/apiculture", re.IGNORECASE)
                assert prefix + "auth-signin" not in annotations
                assert annotations[prefix + "auth-url"] == (
                    session_url if host == "crypto.korenet.cloud" else machine_url
                )
    assert observed == {
        (host, path) for host in expected for path in ("/", "/auth(/|$)", "/api(/|$)")
    }
