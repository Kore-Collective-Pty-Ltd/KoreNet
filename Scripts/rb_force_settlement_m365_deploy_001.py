#!/usr/bin/env python3
"""Build and deploy the Force Settlement approval surface through one governed action."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from typing import Any

RUNBOOK_ID = "RB-FORCE-SETTLEMENT-M365-DEPLOY-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
SOURCE_REPOSITORY = "https://github.com/Kore-Collective-Pty-Ltd/KoreNet.git"
MIGRATION_PATH = "Fabric.Data/Migrations/20260723021000_AddKoreIdForcedSettlementAttempts.sql"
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


def run(command: list[str], timeout: int = 600) -> subprocess.CompletedProcess[str]:
    executable = shutil.which(command[0]) or command[0]
    result = subprocess.run(
        [executable, *command[1:]],
        text=True,
        capture_output=True,
        timeout=timeout,
        check=False,
    )
    emit(
        "LOW" if result.returncode == 0 else "HIGH",
        "Command completed",
        command=command[0:3],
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
    missing = [tool for tool in ("az", "git", "kubectl") if shutil.which(tool) is None]
    if missing:
        fail("Required deployment tools are unavailable", 3, missing=missing)


def require_current_main(source_commit: str) -> None:
    result = run(["git", "ls-remote", SOURCE_REPOSITORY, "refs/heads/main"], 120)
    fields = result.stdout.split()
    if result.returncode != 0 or len(fields) != 2 or not COMMIT_RE.fullmatch(fields[0]):
        fail("Unable to resolve the current main commit", 3)
    if fields[0] != source_commit:
        fail(
            "sourceCommit is not the current main commit",
            3,
            requestedSourceCommit=source_commit,
            currentMainCommit=fields[0],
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

    require_tools()
    require_current_main(parameters["sourceCommit"])
    previous_redirects = current_redirects(parameters["entraAppId"])
    previous_site_image, previous_environment = deployment_state(
        parameters["deployment"], parameters["namespace"], parameters["container"]
    )
    previous_api_image, _ = deployment_state(
        parameters["apiDeployment"], parameters["namespace"], parameters["apiContainer"]
    )

    for repository, tag, dockerfile, timeout in (
        (parameters["repository"], parameters["imageTag"], "KoreIdBankSettlement.Module/Dockerfile", 2400),
        (parameters["apiRepository"], parameters["apiImageTag"], "KoreNet.API/Dockerfile", 3600),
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
                source_location,
                "--only-show-errors",
            ],
            timeout,
        )
        if build.returncode != 0:
            fail("ACR build failed", 5, repository=repository, sourceCommit=parameters["sourceCommit"])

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