import json
import os
import shutil
import subprocess
import sys
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def main():
    base = "https://api.korenet.cloud"
    az = shutil.which("az") or shutil.which("az.cmd")
    if not az:
        raise SystemExit("Azure CLI is required")
    secret_name = os.environ.get("HEALTH_PROBE_SECRET")
    if not secret_name:
        raise SystemExit(
            "HEALTH_PROBE_SECRET is required (Key Vault secret name for the probe key)"
        )
    key = subprocess.run(
        [
            az,
            "keyvault",
            "secret",
            "show",
            "--vault-name",
            os.environ.get("HEALTH_PROBE_VAULT", "koreconfigsa"),
            "--name",
            secret_name,
            "--query",
            "value",
            "-o",
            "tsv",
            "--only-show-errors",
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    if len(key) < 32:
        raise SystemExit("Probe credential missing or invalid")
    opener = build_opener(NoRedirect())
    health_path = "/api/v1/sovereign/stack/health"
    cases = [
        ("missing-key", health_path, None, {401, 403}),
        ("wrong-key", health_path, "invalid-health-probe-key", {401, 403}),
        ("out-of-scope-root", "/api/v1/sovereign/stack", key, {401, 403}),
        (
            "out-of-scope-readiness",
            "/api/v1/sovereign/stack/readiness",
            key,
            {401, 403},
        ),
        ("authenticated-health", health_path, key, {200}),
    ]
    passed = True
    for name, path, presented, allowed in cases:
        headers = {"Accept": "application/json"}
        if presented is not None:
            headers["X-Sovereign-Health-Probe-Key"] = presented
        request = Request(base + path, headers=headers, method="GET")
        try:
            response = opener.open(request, timeout=60)
        except HTTPError as error:
            response = error
        with response:
            status = response.code
            raw = response.read(65536)
        ok = status in allowed
        if name == "authenticated-health" and status == 200:
            body = json.loads(raw)
            ok = (
                body.get("service") == "SovereignGlobalStack"
                and body.get("success") is True
            )
        print(json.dumps({"check": name, "httpStatus": status, "passed": ok}))
        passed &= ok
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
