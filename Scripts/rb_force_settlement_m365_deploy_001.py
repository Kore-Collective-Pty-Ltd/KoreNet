<<<<<<< HEAD
#!/usr/bin/env python3
"""Deploy Force Settlement M365 BFF authentication through one governed action."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from typing import Any

RUNBOOK_ID = "RB-FORCE-SETTLEMENT-M365-DEPLOY-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
EXPECTED = {
    "entraAppId": "806affba-91cf-427b-b5bd-2442e24b4961",
    "callbackUri": "https://forcesettlement.korenet.cloud/auth/callback",
    "registry": "korenetsacr",
    "repository": "koreid-bank-settlement-control",
    "imageTag": "1.6.2",
    "apiRepository": "korenet-api",
    "apiImageTag": "koreid-force-settlement-1.6.2",
    "namespace": "default",
    "deployment": "koreid-bank-settlement-control",
    "container": "koreid-bank-settlement",
    "apiDeployment": "korenet-api",
    "apiContainer": "korenet-api",
}


def emit(severity: str, message: str, **data: Any) -> None:
    print(json.dumps({
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "source": "force-settlement-m365-deploy-runbook",
        "correlationId": os.getenv("KORENET_CORRELATION_ID", "unknown"),
        "runbookId": RUNBOOK_ID,
        "severity": severity,
        "message": message,
        **data,
    }, sort_keys=True), flush=True)


def fail(message: str, exit_code: int, **data: Any) -> None:
    emit("CRITICAL", message, **data)
    raise SystemExit(exit_code)


def run(command: list[str], timeout: int = 600) -> subprocess.CompletedProcess[str]:
    executable = command[0]
    if executable == "az":
        executable = shutil.which("az") or shutil.which("az.cmd") or "az"
    resolved_command = [executable, *command[1:]]
    result = subprocess.run(resolved_command, text=True, capture_output=True, timeout=timeout, check=False)
    emit(
        "LOW" if result.returncode == 0 else "HIGH",
        "Command completed",
        command=command[:4],
        returnCode=result.returncode,
        stdoutTail=result.stdout[-1500:],
        stderrTail=result.stderr[-1500:],
    )
    return result


def load_parameters() -> dict[str, Any]:
    try:
        value = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as error:
        fail("Invalid parameters JSON", 2, error=str(error))
    if not isinstance(value, dict):
        fail("Parameters must be an object", 2)
    for key, expected in EXPECTED.items():
        if value.get(key) != expected:
            fail("Deployment parameter mismatch", 2, parameter=key)
    intent = value.get("executionIntentObject")
    if not isinstance(intent, dict) or intent.get("runbookId") != RUNBOOK_ID:
        fail("A matching executionIntentObject is required", 2)
    return value


def current_redirects(app_id: str) -> list[str]:
    result = run(["az", "ad", "app", "show", "--id", app_id, "--query", "web.redirectUris", "-o", "json", "--only-show-errors"], 120)
    if result.returncode != 0:
        fail("Unable to read shared Entra application", 3)
    try:
        redirects = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        fail("Entra redirect response was invalid JSON", 3, error=str(error))
    if not isinstance(redirects, list) or not all(isinstance(item, str) for item in redirects):
        fail("Entra redirect response was malformed", 3)
    return redirects


def verify_public_site() -> None:
    script = (
        "import json,urllib.request;"
        "i=json.load(urllib.request.urlopen('https://forcesettlement.korenet.cloud/api/info',timeout=20));"
        "assert i['version']=='1.6.2';"
        "assert i['authentication']=='M365 secure cookie + server-side fleet JWT + LICK';"
        "c=urllib.request.urlopen('https://forcesettlement.korenet.cloud/config.js',timeout=20).read().decode();"
        "assert 'allowedUser' in c and 'Bryan@korenet.cloud' in c"
    )
    result = run([sys.executable, "-c", script], 60)
    if result.returncode != 0:
        fail("Public Force Settlement verification failed", 8)


def main() -> int:
    if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        fail("Runbook ID mismatch", 2)
    if os.getenv("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION:
        fail("Confirmation phrase mismatch", 2)
    parameters = load_parameters()
    redirects = current_redirects(EXPECTED["entraAppId"])
    callback_missing = EXPECTED["callbackUri"] not in redirects

    if parameters.get("execute") is not True:
        emit(
            "LOW",
            "Deployment dry-run completed",
            mode="DRY_RUN",
            callbackChangeRequired=callback_missing,
            targetImage=f"korenetsacr.azurecr.io/{EXPECTED['repository']}:{EXPECTED['imageTag']}",
        )
        return 0

    if callback_missing:
        updated = [*redirects, EXPECTED["callbackUri"]]
        result = run(["az", "ad", "app", "update", "--id", EXPECTED["entraAppId"], "--web-redirect-uris", *updated, "--only-show-errors"], 180)
        if result.returncode != 0:
            fail("Failed to append Force Settlement callback", 4)

    build = run([
        "az", "acr", "build",
        "--registry", EXPECTED["registry"],
        "--image", f"{EXPECTED['repository']}:{EXPECTED['imageTag']}",
        "--file", "KoreIdBankSettlement.Module/Dockerfile",
        ".",
        "--only-show-errors",
    ], 2400)
    if build.returncode != 0:
        fail("ACR build failed", 5)

    api_build = run([
        "az", "acr", "build",
        "--registry", EXPECTED["registry"],
        "--image", f"{EXPECTED['apiRepository']}:{EXPECTED['apiImageTag']}",
        "--file", "KoreNet.API/Dockerfile",
        ".",
        "--only-show-errors",
    ], 3600)
    if api_build.returncode != 0:
        fail("KoreNet API ACR build failed", 5)

    migration_path = "Fabric.Data/Migrations/20260723021000_AddKoreIdForcedSettlementAttempts.sql"
    if not os.path.isfile(migration_path):
        fail("Forced settlement attempt migration is missing", 5, migrationPath=migration_path)

    with open(migration_path, "r", encoding="utf-8") as migration_file:
        migration_sql = migration_file.read()
    if "koreid_control.forced_settlement_attempts" not in migration_sql:
        fail("Forced settlement attempt migration content is invalid", 5)

    migration_job = "koreid-settlement-attempts-migration-162"
    run(["kubectl", "delete", "job", migration_job, "-n", EXPECTED["namespace"], "--ignore-not-found=true"], 120)
    with tempfile.TemporaryDirectory() as temp_dir:
        sql_path = os.path.join(temp_dir, "migration.sql")
        with open(sql_path, "w", encoding="utf-8", newline="\n") as sql_file:
            sql_file.write(migration_sql)

        config_map = run([
            "kubectl", "create", "configmap", f"{migration_job}-sql", "-n", EXPECTED["namespace"],
            f"--from-file=migration.sql={sql_path}", "--dry-run=client", "-o", "yaml",
        ], 120)
        if config_map.returncode != 0:
            fail("Failed to render migration ConfigMap", 5)

        apply_config_map = subprocess.run(
            [shutil.which("kubectl") or "kubectl", "apply", "-f", "-"],
            input=config_map.stdout,
            text=True,
            capture_output=True,
            timeout=120,
            check=False,
        )
        if apply_config_map.returncode != 0:
            fail("Failed to apply migration ConfigMap", 5, stderrTail=apply_config_map.stderr[-1000:])

    job_manifest = {
        "apiVersion": "batch/v1",
        "kind": "Job",
        "metadata": {"name": migration_job, "namespace": EXPECTED["namespace"]},
        "spec": {
            "backoffLimit": 1,
            "ttlSecondsAfterFinished": 3600,
            "template": {
                "spec": {
                    "restartPolicy": "Never",
                    "containers": [{
                        "name": "migration",
                        "image": "korenetsacr.azurecr.io/migration-runner:koreid-settlement-162",
                        "command": [
                            "python3", "-c",
                            "import os,sys,migration_runner as m; "
                            "parts=m.parse_connection_string(os.environ['DATABASE_CONNECTION_STRING']); "
                            "result=m.execute_sql_script('/migration/migration.sql', parts, False); "
                            "print(result['Execution'] if result['Success'] else result['Errors']); "
                            "sys.exit(0 if result['Success'] else 1)",
                        ],
                        "env": [{
                            "name": "DATABASE_CONNECTION_STRING",
                            "valueFrom": {
                                "secretKeyRef": {
                                    "name": "korenet-secrets",
                                    "key": "DATABASE_CONNECTION_STRING",
                                },
                            },
                        }],
                        "volumeMounts": [{"name": "migration", "mountPath": "/migration", "readOnly": True}],
                        "securityContext": {
                            "allowPrivilegeEscalation": False,
                            "capabilities": {"drop": ["ALL"]},
                            "runAsNonRoot": True,
                            "runAsUser": 65534,
                            "seccompProfile": {"type": "RuntimeDefault"},
                        },
                        "resources": {
                            "requests": {"cpu": "25m", "memory": "32Mi"},
                            "limits": {"cpu": "200m", "memory": "128Mi"},
                        },
                    }],
                    "volumes": [{"name": "migration", "configMap": {"name": f"{migration_job}-sql"}}],
                },
            },
        },
    }
    apply_job = subprocess.run(
        [shutil.which("kubectl") or "kubectl", "apply", "-f", "-"],
        input=json.dumps(job_manifest),
        text=True,
        capture_output=True,
        timeout=120,
        check=False,
    )
    if apply_job.returncode != 0:
        fail("Failed to create migration Job", 5, stderrTail=apply_job.stderr[-1000:])
    migration_wait = run([
        "kubectl", "wait", "--for=condition=complete", f"job/{migration_job}",
        "-n", EXPECTED["namespace"], "--timeout=300s",
    ], 330)
    if migration_wait.returncode != 0:
        run(["kubectl", "logs", f"job/{migration_job}", "-n", EXPECTED["namespace"], "--tail=100"], 120)
        fail("Forced settlement attempt migration failed; rollout was not started", 5)

    digest_result = run([
        "az", "acr", "repository", "show",
        "--name", EXPECTED["registry"],
        "--image", f"{EXPECTED['repository']}:{EXPECTED['imageTag']}",
        "--query", "digest", "-o", "tsv", "--only-show-errors",
    ], 120)
    digest = digest_result.stdout.strip()
    if digest_result.returncode != 0 or not digest.startswith("sha256:"):
        fail("Unable to resolve immutable ACR digest", 5)
    immutable_image = f"korenetsacr.azurecr.io/{EXPECTED['repository']}@{digest}"

    api_digest_result = run([
        "az", "acr", "repository", "show",
        "--name", EXPECTED["registry"],
        "--image", f"{EXPECTED['apiRepository']}:{EXPECTED['apiImageTag']}",
        "--query", "digest", "-o", "tsv", "--only-show-errors",
    ], 120)
    api_digest = api_digest_result.stdout.strip()
    if api_digest_result.returncode != 0 or not api_digest.startswith("sha256:"):
        fail("Unable to resolve immutable KoreNet API digest", 5)
    immutable_api_image = f"korenetsacr.azurecr.io/{EXPECTED['apiRepository']}@{api_digest}"

    previous_result = run([
        "kubectl", "get", "deployment", EXPECTED["deployment"], "-n", EXPECTED["namespace"],
        "-o", "jsonpath={.spec.template.spec.containers[?(@.name==\"koreid-bank-settlement\")].image}",
    ], 120)
    previous_image = previous_result.stdout.strip()
    if previous_result.returncode != 0 or not previous_image:
        fail("Unable to resolve rollback image", 6)

    previous_api_result = run([
        "kubectl", "get", "deployment", EXPECTED["apiDeployment"], "-n", EXPECTED["namespace"],
        "-o", f"jsonpath={{.spec.template.spec.containers[?(@.name==\"{EXPECTED['apiContainer']}\")].image}}",
    ], 120)
    previous_api_image = previous_api_result.stdout.strip()
    if previous_api_result.returncode != 0 or not previous_api_image:
        fail("Unable to resolve KoreNet API rollback image", 6)

    api_image_result = run([
        "kubectl", "set", "image", f"deployment/{EXPECTED['apiDeployment']}",
        f"{EXPECTED['apiContainer']}={immutable_api_image}", "-n", EXPECTED["namespace"],
    ], 180)
    if api_image_result.returncode != 0:
        fail("Failed to set immutable KoreNet API image", 6)

    api_rollout = run([
        "kubectl", "rollout", "status", f"deployment/{EXPECTED['apiDeployment']}",
        "-n", EXPECTED["namespace"], "--timeout=900s",
    ], 960)
    if api_rollout.returncode != 0:
        run([
            "kubectl", "set", "image", f"deployment/{EXPECTED['apiDeployment']}",
            f"{EXPECTED['apiContainer']}={previous_api_image}", "-n", EXPECTED["namespace"],
        ], 180)
        run(["kubectl", "rollout", "status", f"deployment/{EXPECTED['apiDeployment']}", "-n", EXPECTED["namespace"], "--timeout=900s"], 960)
        fail("KoreNet API health gate failed; previous image restored", 7, previousApiImage=previous_api_image)

    env_result = run([
        "kubectl", "set", "env", f"deployment/{EXPECTED['deployment']}", "-n", EXPECTED["namespace"],
        f"KoreIdSettlement__CredentialBrokerUrl=https://auth.korenet.cloud/api/v1/identity/session",
        f"KoreIdSettlement__M365RedirectUri={EXPECTED['callbackUri']}",
    ], 180)
    if env_result.returncode != 0:
        run([
            "kubectl", "set", "image", f"deployment/{EXPECTED['apiDeployment']}",
            f"{EXPECTED['apiContainer']}={previous_api_image}", "-n", EXPECTED["namespace"],
        ], 180)
        fail("Failed to apply M365 runtime configuration", 6)

    image_result = run([
        "kubectl", "set", "image", f"deployment/{EXPECTED['deployment']}",
        f"{EXPECTED['container']}={immutable_image}", "-n", EXPECTED["namespace"],
    ], 180)
    if image_result.returncode != 0:
        run([
            "kubectl", "set", "image", f"deployment/{EXPECTED['apiDeployment']}",
            f"{EXPECTED['apiContainer']}={previous_api_image}", "-n", EXPECTED["namespace"],
        ], 180)
        fail("Failed to set immutable deployment image", 6)

    rollout = run([
        "kubectl", "rollout", "status", f"deployment/{EXPECTED['deployment']}",
        "-n", EXPECTED["namespace"], "--timeout=600s",
    ], 660)
    if rollout.returncode != 0:
        run([
            "kubectl", "set", "image", f"deployment/{EXPECTED['deployment']}",
            f"{EXPECTED['container']}={previous_image}", "-n", EXPECTED["namespace"],
        ], 180)
        run(["kubectl", "rollout", "status", f"deployment/{EXPECTED['deployment']}", "-n", EXPECTED["namespace"], "--timeout=600s"], 660)
        run([
            "kubectl", "set", "image", f"deployment/{EXPECTED['apiDeployment']}",
            f"{EXPECTED['apiContainer']}={previous_api_image}", "-n", EXPECTED["namespace"],
        ], 180)
        run(["kubectl", "rollout", "status", f"deployment/{EXPECTED['apiDeployment']}", "-n", EXPECTED["namespace"], "--timeout=900s"], 960)
        fail("Deployment health gate failed; previous site and API images restored", 7, previousImage=previous_image, previousApiImage=previous_api_image)

    verify_public_site()
    emit("HIGH", "Force Settlement M365 deployment completed", image=immutable_image, apiImage=immutable_api_image, callbackUri=EXPECTED["callbackUri"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
=======
#!/usr/bin/env python3
"""Build and deploy the Force Settlement approval surface through one governed action."""

from __future__ import annotations

import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RUNBOOK_ID = "RB-FORCE-SETTLEMENT-M365-DEPLOY-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
SOURCE_REPOSITORY = "https://github.com/Kore-Collective-Pty-Ltd/KoreNet.git"
GITHUB_API_BASE = "https://api.github.com"
GITHUB_REPOSITORY = "Kore-Collective-Pty-Ltd/KoreNet"
MIGRATION_PATH = "Fabric.Data/Migrations/20260723021000_AddKoreIdForcedSettlementAttempts.sql"
GITHUB_API_VERSION = "2022-11-28"
SENSITIVE_COMMAND_FLAGS = frozenset(
    {"--federated-token", "--git-access-token", "--password", "-p"}
)
STATIC_EXPECTED = {
    "entraAppId": "806affba-91cf-427b-b5bd-2442e24b4961",
    "callbackUri": "https://forcesettlement.korenet.cloud/auth/callback",
    "registry": "korenetsacr",
    "repository": "koreid-bank-settlement-control",
    "apiRepository": "korenet-api",
    "namespace": "default",
    "deployment": "koreid-bank-settlement-control",
    "container": "koreid-bank-settlement",
    "apiDeployment": "korenet-api",
    "apiContainer": "korenet-api",
}
REQUIRED_KEYS = {
    *STATIC_EXPECTED,
    "sourceCommit",
    "imageTag",
    "apiImageTag",
    "migrationRunnerImage",
    "executionIntentObject",
    "execute",
}
COMMIT_RE = re.compile(r"^[a-f0-9]{40}$")
TAG_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,127}$")
DIGEST_IMAGE_RE = re.compile(
    r"^korenetsacr\.azurecr\.io/migration-runner@sha256:[a-f0-9]{64}$"
)


def emit(severity: str, message: str, **data: Any) -> None:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "unknown")
    print(
        json.dumps(
            {
                "eventType": "force_settlement.m365_deployment",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "source": "force-settlement-m365-deploy-runbook",
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "runbookId": RUNBOOK_ID,
                "severity": severity,
                "movesMoney": False,
                "message": message,
                **data,
            },
            sort_keys=True,
        ),
        flush=True,
    )


def fail(message: str, exit_code: int, **data: Any) -> None:
    emit("CRITICAL", message, **data)
    raise SystemExit(exit_code)


def _redact(value: str, secrets: tuple[str, ...]) -> str:
    redacted = value
    for secret in sorted({item for item in secrets if item}, key=len, reverse=True):
        redacted = redacted.replace(secret, "[REDACTED]")
    return redacted


def _redacted_command(command: list[str]) -> tuple[list[str], tuple[str, ...]]:
    redacted: list[str] = []
    discovered_secrets: list[str] = []
    redact_next = False
    for argument in command:
        if redact_next:
            discovered_secrets.append(argument)
            redacted.append("[REDACTED]")
            redact_next = False
            continue
        matching_flag = next(
            (
                flag
                for flag in SENSITIVE_COMMAND_FLAGS
                if argument.startswith(f"{flag}=")
            ),
            None,
        )
        if matching_flag is not None:
            discovered_secrets.append(argument.split("=", 1)[1])
            redacted.append(f"{matching_flag}=[REDACTED]")
            continue
        redacted.append(argument)
        redact_next = argument in SENSITIVE_COMMAND_FLAGS
    return redacted, tuple(discovered_secrets)


def run(
    command: list[str],
    timeout: int = 600,
    *,
    sensitive_values: tuple[str, ...] = (),
) -> subprocess.CompletedProcess[str]:
    executable = shutil.which(command[0]) or command[0]
    result = subprocess.run(
        [executable, *command[1:]],
        text=True,
        capture_output=True,
        timeout=timeout,
        check=False,
    )
    safe_command, command_secrets = _redacted_command(command)
    all_secrets = (*sensitive_values, *command_secrets)
    emit(
        "LOW" if result.returncode == 0 else "HIGH",
        "Command completed",
        command=safe_command,
        returnCode=result.returncode,
        stdoutTail=_redact(result.stdout[-1500:], all_secrets),
        stderrTail=_redact(result.stderr[-1500:], all_secrets),
    )
    return result


def _base64url(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def create_github_app_jwt(
    app_id: str, private_key_pem: str, now: int | None = None
) -> str:
    try:
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding, rsa
    except ImportError as error:
        raise RuntimeError(
            "cryptography is required for GitHub App authentication"
        ) from error

    normalized_pem = private_key_pem.replace("\\n", "\n")
    private_key = serialization.load_pem_private_key(
        normalized_pem.encode("utf-8"),
        password=None,
    )
    if not isinstance(private_key, rsa.RSAPrivateKey):
        raise ValueError("GitHub App private key must be RSA")

    issued_at = int(time.time()) if now is None else now
    header = _base64url(
        json.dumps(
            {"alg": "RS256", "typ": "JWT"},
            separators=(",", ":"),
            sort_keys=True,
        ).encode()
    )
    payload = _base64url(
        json.dumps(
            {"exp": issued_at + 540, "iat": issued_at - 60, "iss": app_id},
            separators=(",", ":"),
            sort_keys=True,
        ).encode()
    )
    signing_input = f"{header}.{payload}".encode("ascii")
    signature = private_key.sign(signing_input, padding.PKCS1v15(), hashes.SHA256())
    return f"{header}.{payload}.{_base64url(signature)}"


def require_github_app_credentials() -> tuple[str, str, str]:
    app_id = os.getenv("GITHUB_APP_ID", "").strip()
    installation_id = os.getenv("GITHUB_APP_INSTALLATION_ID", "").strip()
    private_key = os.getenv("GITHUB_APP_PRIVATE_KEY", "")
    if not app_id.isdigit() or not installation_id.isdigit() or not private_key.strip():
        fail("GitHub App credentials are required for runtime source authentication", 3)
    return app_id, installation_id, private_key


def _github_request(
    method: str,
    path: str,
    bearer_token: str,
    body: bytes | None = None,
) -> urllib.request.Request:
    request = urllib.request.Request(
        f"{GITHUB_API_BASE}{path}",
        data=body,
        method=method,
    )
    request.add_header("Accept", "application/vnd.github+json")
    request.add_header("Authorization", f"Bearer {bearer_token}")
    request.add_header("User-Agent", "korenet-runbook-executor")
    request.add_header("X-GitHub-Api-Version", GITHUB_API_VERSION)
    if body is not None:
        request.add_header("Content-Type", "application/json")
    return request


def _github_json(request: urllib.request.Request) -> Any:
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"GitHub API returned HTTP {error.code}") from error
    except (urllib.error.URLError, json.JSONDecodeError) as error:
        raise RuntimeError("GitHub API request failed") from error


def mint_github_installation_token(
    app_id: str, installation_id: str, private_key: str
) -> str:
    app_jwt = create_github_app_jwt(app_id, private_key)
    response = _github_json(
        _github_request(
            "POST",
            f"/app/installations/{installation_id}/access_tokens",
            app_jwt,
            b"{}",
        )
    )
    token = response.get("token") if isinstance(response, dict) else None
    if not isinstance(token, str) or len(token) < 20:
        raise RuntimeError("GitHub installation-token response was malformed")
    return token


def resolve_current_main(github_token: str) -> str:
    response = _github_json(
        _github_request(
            "GET",
            f"/repos/{GITHUB_REPOSITORY}/git/ref/heads/main",
            github_token,
        )
    )
    try:
        commit = response["object"]["sha"]
    except (KeyError, TypeError):
        raise RuntimeError("GitHub main-ref response was malformed") from None
    if not isinstance(commit, str) or not COMMIT_RE.fullmatch(commit):
        raise RuntimeError("GitHub main-ref response contained an invalid commit")
    return commit


@contextmanager
def github_source_context(github_token: str, source_commit: str) -> Iterator[str]:
    with tempfile.TemporaryDirectory(prefix="force-settlement-source-") as temp_dir:
        temp_root = Path(temp_dir)
        archive_path = temp_root / "source.tar.gz"
        extract_root = temp_root / "source"
        extract_root.mkdir()
        request = _github_request(
            "GET",
            f"/repos/{GITHUB_REPOSITORY}/tarball/{source_commit}",
            github_token,
        )
        try:
            with urllib.request.urlopen(
                request, timeout=300
            ) as response, archive_path.open("wb") as archive_file:
                shutil.copyfileobj(response, archive_file, length=1024 * 1024)
            with tarfile.open(archive_path, "r:gz") as archive:
                archive.extractall(extract_root, filter="data")
        except (OSError, tarfile.TarError, urllib.error.URLError) as error:
            raise RuntimeError(
                "Unable to stage authenticated GitHub source archive"
            ) from error

        source_roots = [item for item in extract_root.iterdir() if item.is_dir()]
        if len(source_roots) != 1:
            raise RuntimeError("GitHub source archive had an unexpected layout")
        yield str(source_roots[0])


def initialize_azure_cli() -> None:
    config_dir = Path(os.getenv("AZURE_CONFIG_DIR", "/tmp/.azure"))
    os.environ["AZURE_CONFIG_DIR"] = str(config_dir)
    try:
        config_dir.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            dir=config_dir, prefix="write-check-", delete=True
        ):
            pass
    except OSError as error:
        fail("Azure CLI configuration directory is not writable", 3, error=str(error))

    client_id = os.getenv("AZURE_CLIENT_ID", "").strip()
    tenant_id = os.getenv("AZURE_TENANT_ID", "").strip()
    federated_token_path = os.getenv("AZURE_FEDERATED_TOKEN_FILE", "").strip()
    if not client_id or not tenant_id or not federated_token_path:
        fail("Azure workload identity environment is incomplete", 3)
    try:
        federated_token = Path(federated_token_path).read_text(encoding="utf-8").strip()
    except OSError as error:
        fail("Azure workload identity token file is unreadable", 3, error=str(error))
    if not federated_token:
        fail("Azure workload identity token file is empty", 3)

    login = run(
        [
            "az",
            "login",
            "--service-principal",
            "--username",
            client_id,
            "--tenant",
            tenant_id,
            "--federated-token",
            federated_token,
            "--allow-no-subscriptions",
            "--output",
            "none",
            "--only-show-errors",
        ],
        180,
        sensitive_values=(federated_token,),
    )
    if login.returncode != 0:
        fail("Azure workload identity login failed", 3)

    subscription_id = os.getenv("AZURE_SUBSCRIPTION_ID", "").strip()
    if subscription_id:
        selected = run(
            [
                "az",
                "account",
                "set",
                "--subscription",
                subscription_id,
                "--only-show-errors",
            ],
            120,
        )
    else:
        selected = run(
            [
                "az",
                "account",
                "show",
                "--query",
                "id",
                "--output",
                "tsv",
                "--only-show-errors",
            ],
            120,
        )
    if selected.returncode != 0 or (
        not subscription_id and not selected.stdout.strip()
    ):
        fail("Azure subscription selection failed", 3)
    emit(
        "LOW",
        "Azure CLI authenticated with workload identity",
        azureConfigDir=str(config_dir),
        subscriptionExplicit=bool(subscription_id),
    )


def load_parameters() -> dict[str, Any]:
    try:
        value = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as error:
        fail("Invalid parameters JSON", 2, error=str(error))
    if not isinstance(value, dict):
        fail("Parameters must be an object", 2)
    if set(value) != REQUIRED_KEYS:
        fail(
            "Parameters must match the exact runbook schema",
            2,
            missing=sorted(REQUIRED_KEYS - set(value)),
            unknown=sorted(set(value) - REQUIRED_KEYS),
        )
    for key, expected in STATIC_EXPECTED.items():
        if value.get(key) != expected:
            fail("Deployment parameter mismatch", 2, parameter=key)

    source_commit = value["sourceCommit"]
    image_tag = value["imageTag"]
    api_image_tag = value["apiImageTag"]
    if not isinstance(source_commit, str) or not COMMIT_RE.fullmatch(source_commit):
        fail("sourceCommit must be a lowercase 40-character Git commit", 2)
    commit_suffix = source_commit[:12]
    for key, tag in (("imageTag", image_tag), ("apiImageTag", api_image_tag)):
        if not isinstance(tag, str) or not TAG_RE.fullmatch(tag) or not tag.endswith(commit_suffix):
            fail("Image tags must be valid and derived from sourceCommit", 2, parameter=key)
    if not isinstance(value["migrationRunnerImage"], str) or not DIGEST_IMAGE_RE.fullmatch(
        value["migrationRunnerImage"]
    ):
        fail("migrationRunnerImage must be the approved immutable ACR digest", 2)
    if type(value["execute"]) is not bool:
        fail("execute must be a boolean", 2)

    intent = value["executionIntentObject"]
    expected_intent = {
        "runbookId": RUNBOOK_ID,
        "sourceCommit": source_commit,
        "imageTag": image_tag,
        "apiImageTag": api_image_tag,
        "execute": value["execute"],
    }
    if intent != expected_intent:
        fail("executionIntentObject must exactly match the requested deployment", 2)
    return value


def require_tools() -> None:
    missing = [tool for tool in ("az", "kubectl") if shutil.which(tool) is None]
    if missing:
        fail("Required deployment tools are unavailable", 3, missing=missing)


def require_current_main(source_commit: str, github_token: str) -> None:
    try:
        current_main = resolve_current_main(github_token)
    except RuntimeError as error:
        fail("Unable to resolve the current main commit", 3, error=str(error))
    if current_main != source_commit:
        fail(
            "sourceCommit is not the current main commit",
            3,
            requestedSourceCommit=source_commit,
            currentMainCommit=current_main,
        )


def current_redirects(app_id: str) -> list[str]:
    result = run(
        [
            "az",
            "ad",
            "app",
            "show",
            "--id",
            app_id,
            "--query",
            "web.redirectUris",
            "-o",
            "json",
            "--only-show-errors",
        ],
        120,
    )
    if result.returncode != 0:
        fail("Unable to read shared Entra application", 3)
    try:
        redirects = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        fail("Entra redirect response was invalid JSON", 3, error=str(error))
    if not isinstance(redirects, list) or not all(isinstance(item, str) for item in redirects):
        fail("Entra redirect response was malformed", 3)
    return redirects


def update_redirects(app_id: str, redirects: list[str]) -> subprocess.CompletedProcess[str]:
    return run(
        [
            "az",
            "ad",
            "app",
            "update",
            "--id",
            app_id,
            "--web-redirect-uris",
            *redirects,
            "--only-show-errors",
        ],
        180,
    )


def resolve_digest(registry: str, repository: str, tag: str) -> str:
    result = run(
        [
            "az",
            "acr",
            "repository",
            "show",
            "--name",
            registry,
            "--image",
            f"{repository}:{tag}",
            "--query",
            "digest",
            "-o",
            "tsv",
            "--only-show-errors",
        ],
        120,
    )
    digest = result.stdout.strip()
    if result.returncode != 0 or not re.fullmatch(r"sha256:[a-f0-9]{64}", digest):
        fail("Unable to resolve immutable ACR digest", 5, repository=repository)
    return f"korenetsacr.azurecr.io/{repository}@{digest}"


def deployment_state(name: str, namespace: str, container_name: str) -> tuple[str, dict[str, str]]:
    result = run(["kubectl", "get", "deployment", name, "-n", namespace, "-o", "json"], 120)
    if result.returncode != 0:
        fail("Unable to read deployment for rollback", 6, deployment=name)
    try:
        deployment = json.loads(result.stdout)
        container = next(
            item
            for item in deployment["spec"]["template"]["spec"]["containers"]
            if item["name"] == container_name
        )
        image = container["image"]
        environment = {
            item["name"]: item["value"]
            for item in container.get("env", [])
            if "value" in item
        }
    except (json.JSONDecodeError, KeyError, StopIteration, TypeError):
        fail("Deployment rollback state was malformed", 6, deployment=name)
    if not isinstance(image, str) or not image:
        fail("Deployment rollback image was empty", 6, deployment=name)
    return image, environment


def rollout_status(name: str, namespace: str, timeout_seconds: int) -> bool:
    result = run(
        [
            "kubectl",
            "rollout",
            "status",
            f"deployment/{name}",
            "-n",
            namespace,
            f"--timeout={timeout_seconds}s",
        ],
        timeout_seconds + 60,
    )
    return result.returncode == 0


def set_image(name: str, container: str, image: str, namespace: str) -> bool:
    result = run(
        ["kubectl", "set", "image", f"deployment/{name}", f"{container}={image}", "-n", namespace],
        180,
    )
    return result.returncode == 0


def restore_site_environment(parameters: dict[str, Any], previous_environment: dict[str, str]) -> None:
    keys = ("KoreIdSettlement__CredentialBrokerUrl", "KoreIdSettlement__M365RedirectUri")
    updates = [f"{key}={previous_environment[key]}" if key in previous_environment else f"{key}-" for key in keys]
    run(
        [
            "kubectl",
            "set",
            "env",
            f"deployment/{parameters['deployment']}",
            "-n",
            parameters["namespace"],
            *updates,
        ],
        180,
    )


def rollback(
    parameters: dict[str, Any],
    previous_site_image: str,
    previous_api_image: str,
    previous_environment: dict[str, str],
    previous_redirects: list[str],
) -> None:
    set_image(parameters["deployment"], parameters["container"], previous_site_image, parameters["namespace"])
    restore_site_environment(parameters, previous_environment)
    rollout_status(parameters["deployment"], parameters["namespace"], 600)
    set_image(parameters["apiDeployment"], parameters["apiContainer"], previous_api_image, parameters["namespace"])
    rollout_status(parameters["apiDeployment"], parameters["namespace"], 900)
    update_redirects(parameters["entraAppId"], previous_redirects)


def apply_migration(parameters: dict[str, Any]) -> None:
    repo_root = os.getenv("REPO_ROOT", os.getcwd())
    migration_path = os.path.join(repo_root, MIGRATION_PATH)
    try:
        with open(migration_path, "r", encoding="utf-8") as migration_file:
            migration_sql = migration_file.read()
    except OSError as error:
        fail("Forced settlement attempt migration is missing", 5, error=str(error))
    if "koreid_control.forced_settlement_attempts" not in migration_sql:
        fail("Forced settlement attempt migration content is invalid", 5)

    job_name = f"koreid-settlement-attempts-{parameters['sourceCommit'][:12]}"
    config_map_name = f"{job_name}-sql"
    with tempfile.TemporaryDirectory() as temp_dir:
        sql_path = os.path.join(temp_dir, "migration.sql")
        with open(sql_path, "w", encoding="utf-8", newline="\n") as sql_file:
            sql_file.write(migration_sql)
        rendered = run(
            [
                "kubectl",
                "create",
                "configmap",
                config_map_name,
                "-n",
                parameters["namespace"],
                f"--from-file=migration.sql={sql_path}",
                "--dry-run=client",
                "-o",
                "yaml",
            ],
            120,
        )
        if rendered.returncode != 0:
            fail("Failed to render migration ConfigMap", 5)
        applied = subprocess.run(
            [shutil.which("kubectl") or "kubectl", "apply", "-f", "-"],
            input=rendered.stdout,
            text=True,
            capture_output=True,
            timeout=120,
            check=False,
        )
        if applied.returncode != 0:
            fail("Failed to apply migration ConfigMap", 5, stderrTail=applied.stderr[-1000:])

    job_manifest = {
        "apiVersion": "batch/v1",
        "kind": "Job",
        "metadata": {"name": job_name, "namespace": parameters["namespace"]},
        "spec": {
            "backoffLimit": 1,
            "ttlSecondsAfterFinished": 3600,
            "template": {
                "spec": {
                    "restartPolicy": "Never",
                    "containers": [
                        {
                            "name": "migration",
                            "image": parameters["migrationRunnerImage"],
                            "command": [
                                "python3",
                                "-c",
                                "import os,sys,migration_runner as m; "
                                "parts=m.parse_connection_string(os.environ['DATABASE_CONNECTION_STRING']); "
                                "result=m.execute_sql_script('/migration/migration.sql', parts, False); "
                                "print(result['Execution'] if result['Success'] else result['Errors']); "
                                "sys.exit(0 if result['Success'] else 1)",
                            ],
                            "env": [
                                {
                                    "name": "DATABASE_CONNECTION_STRING",
                                    "valueFrom": {
                                        "secretKeyRef": {
                                            "name": "korenet-secrets",
                                            "key": "DATABASE_CONNECTION_STRING",
                                        }
                                    },
                                }
                            ],
                            "volumeMounts": [
                                {"name": "migration", "mountPath": "/migration", "readOnly": True}
                            ],
                            "securityContext": {
                                "allowPrivilegeEscalation": False,
                                "capabilities": {"drop": ["ALL"]},
                                "runAsNonRoot": True,
                                "runAsUser": 65534,
                                "seccompProfile": {"type": "RuntimeDefault"},
                            },
                            "resources": {
                                "requests": {"cpu": "25m", "memory": "32Mi"},
                                "limits": {"cpu": "200m", "memory": "128Mi"},
                            },
                        }
                    ],
                    "volumes": [{"name": "migration", "configMap": {"name": config_map_name}}],
                }
            },
        },
    }
    run(["kubectl", "delete", "job", job_name, "-n", parameters["namespace"], "--ignore-not-found=true"], 120)
    applied_job = subprocess.run(
        [shutil.which("kubectl") or "kubectl", "apply", "-f", "-"],
        input=json.dumps(job_manifest),
        text=True,
        capture_output=True,
        timeout=120,
        check=False,
    )
    if applied_job.returncode != 0:
        fail("Failed to create migration Job", 5, stderrTail=applied_job.stderr[-1000:])
    if not rollout_job(job_name, parameters["namespace"]):
        run(["kubectl", "logs", f"job/{job_name}", "-n", parameters["namespace"], "--tail=100"], 120)
        fail("Forced settlement attempt migration failed; rollout was not started", 5)


def rollout_job(job_name: str, namespace: str) -> bool:
    result = run(
        ["kubectl", "wait", "--for=condition=complete", f"job/{job_name}", "-n", namespace, "--timeout=300s"],
        330,
    )
    return result.returncode == 0


def verify_public_site() -> bool:
    script = (
        "import json,urllib.request;"
        "i=json.load(urllib.request.urlopen('https://forcesettlement.korenet.cloud/api/info',timeout=20));"
        "assert i['authentication']=='M365 secure cookie + server-side fleet JWT + LICK';"
        "c=urllib.request.urlopen('https://forcesettlement.korenet.cloud/config.js',timeout=20).read().decode();"
        "assert 'allowedUser' in c and 'Bryan@korenet.cloud' in c"
    )
    return run([sys.executable, "-c", script], 60).returncode == 0


def main() -> int:
    if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        fail("Runbook ID mismatch", 2)
    if os.getenv("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION:
        fail("Confirmation phrase mismatch", 2)
    parameters = load_parameters()
    source_location = f"{SOURCE_REPOSITORY}#{parameters['sourceCommit']}"
    plan = {
        "sourceCommit": parameters["sourceCommit"],
        "sourceLocation": source_location,
        "siteImage": f"korenetsacr.azurecr.io/{parameters['repository']}:{parameters['imageTag']}",
        "apiImage": f"korenetsacr.azurecr.io/{parameters['apiRepository']}:{parameters['apiImageTag']}",
        "migration": MIGRATION_PATH,
        "migrationRunnerImage": parameters["migrationRunnerImage"],
        "apiHealthGate": f"deployment/{parameters['apiDeployment']}",
        "siteHealthGate": f"deployment/{parameters['deployment']}",
        "publicVerification": "https://forcesettlement.korenet.cloud/api/info",
    }
    if parameters["execute"] is not True:
        emit("LOW", "Deployment dry-run completed", mode="DRY_RUN", plan=plan)
        return 0

    app_id, installation_id, private_key = require_github_app_credentials()
    require_tools()
    try:
        github_token = mint_github_installation_token(
            app_id, installation_id, private_key
        )
    except (RuntimeError, TypeError, ValueError) as error:
        fail("Unable to mint GitHub App installation token", 3, error=str(error))
    require_current_main(parameters["sourceCommit"], github_token)
    initialize_azure_cli()
    previous_redirects = current_redirects(parameters["entraAppId"])
    previous_site_image, previous_environment = deployment_state(
        parameters["deployment"], parameters["namespace"], parameters["container"]
    )
    previous_api_image, _ = deployment_state(
        parameters["apiDeployment"], parameters["namespace"], parameters["apiContainer"]
    )

    try:
        with github_source_context(
            github_token, parameters["sourceCommit"]
        ) as build_context:
            for repository, tag, dockerfile, timeout in (
                (
                    parameters["repository"],
                    parameters["imageTag"],
                    "KoreIdBankSettlement.Module/Dockerfile",
                    2400,
                ),
                (
                    parameters["apiRepository"],
                    parameters["apiImageTag"],
                    "KoreNet.API/Dockerfile",
                    3600,
                ),
            ):
                build = run(
                    [
                        "az",
                        "acr",
                        "build",
                        "--registry",
                        parameters["registry"],
                        "--image",
                        f"{repository}:{tag}",
                        "--file",
                        dockerfile,
                        build_context,
                        "--only-show-errors",
                    ],
                    timeout,
                )
                if build.returncode != 0:
                    fail(
                        "ACR build failed",
                        5,
                        repository=repository,
                        sourceCommit=parameters["sourceCommit"],
                    )
    except RuntimeError as error:
        fail("Unable to stage authenticated source for ACR build", 5, error=str(error))

    immutable_site_image = resolve_digest(parameters["registry"], parameters["repository"], parameters["imageTag"])
    immutable_api_image = resolve_digest(parameters["registry"], parameters["apiRepository"], parameters["apiImageTag"])
    apply_migration(parameters)

    if not set_image(
        parameters["apiDeployment"], parameters["apiContainer"], immutable_api_image, parameters["namespace"]
    ) or not rollout_status(parameters["apiDeployment"], parameters["namespace"], 900):
        set_image(parameters["apiDeployment"], parameters["apiContainer"], previous_api_image, parameters["namespace"])
        rollout_status(parameters["apiDeployment"], parameters["namespace"], 900)
        fail("KoreNet API health gate failed; previous image restored", 7, previousApiImage=previous_api_image)

    callback_missing = parameters["callbackUri"] not in previous_redirects
    if callback_missing and update_redirects(
        parameters["entraAppId"], [*previous_redirects, parameters["callbackUri"]]
    ).returncode != 0:
        set_image(parameters["apiDeployment"], parameters["apiContainer"], previous_api_image, parameters["namespace"])
        rollout_status(parameters["apiDeployment"], parameters["namespace"], 900)
        fail("Failed to append Force Settlement callback; API image restored", 6)

    env_result = run(
        [
            "kubectl",
            "set",
            "env",
            f"deployment/{parameters['deployment']}",
            "-n",
            parameters["namespace"],
            "KoreIdSettlement__CredentialBrokerUrl=https://auth.korenet.cloud/api/v1/identity/session",
            f"KoreIdSettlement__M365RedirectUri={parameters['callbackUri']}",
        ],
        180,
    )
    site_set = env_result.returncode == 0 and set_image(
        parameters["deployment"], parameters["container"], immutable_site_image, parameters["namespace"]
    )
    if not site_set or not rollout_status(parameters["deployment"], parameters["namespace"], 600):
        rollback(parameters, previous_site_image, previous_api_image, previous_environment, previous_redirects)
        fail(
            "Site health gate failed; previous site and API images restored",
            7,
            previousImage=previous_site_image,
            previousApiImage=previous_api_image,
        )
    if not verify_public_site():
        rollback(parameters, previous_site_image, previous_api_image, previous_environment, previous_redirects)
        fail(
            "Public verification failed; previous site and API images restored",
            8,
            previousImage=previous_site_image,
            previousApiImage=previous_api_image,
        )

    emit(
        "HIGH",
        "Force Settlement M365 deployment completed",
        mode="EXECUTE",
        sourceCommit=parameters["sourceCommit"],
        image=immutable_site_image,
        apiImage=immutable_api_image,
        callbackUri=parameters["callbackUri"],
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
>>>>>>> origin/main
