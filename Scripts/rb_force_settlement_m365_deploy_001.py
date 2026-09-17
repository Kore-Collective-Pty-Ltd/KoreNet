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
    for field in ("stdoutTail", "stderrTail"):
        if data.get(field):
            data[field] = "[REDACTED]"
    print(
        json.dumps(
            {
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "source": "force-settlement-m365-deploy-runbook",
                "correlationId": os.getenv("KORENET_CORRELATION_ID", "unknown"),
                "runbookId": RUNBOOK_ID,
                "severity": severity,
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
    executable = command[0]
    if executable == "az":
        executable = shutil.which("az") or shutil.which("az.cmd") or "az"
    resolved_command = [executable, *command[1:]]
    try:
        result = subprocess.run(
            resolved_command,
            text=True,
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        emit(
            "HIGH",
            "Command timed out",
            command=[os.path.basename(command[0]), "[REDACTED]"],
            timeoutSeconds=timeout,
        )
        raise subprocess.TimeoutExpired(
            [os.path.basename(command[0]), "[REDACTED]"], timeout
        ) from None
    emit(
        "LOW" if result.returncode == 0 else "HIGH",
        "Command completed",
        command=(
            [os.path.basename(command[0]), "[REDACTED]"]
            if len(command) > 1
            else [os.path.basename(command[0])]
        ),
        returnCode=result.returncode,
        stdoutTail="[REDACTED]" if result.stdout else "",
        stderrTail="[REDACTED]" if result.stderr else "",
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
    if not isinstance(redirects, list) or not all(
        isinstance(item, str) for item in redirects
    ):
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
        result = run(
            [
                "az",
                "ad",
                "app",
                "update",
                "--id",
                EXPECTED["entraAppId"],
                "--web-redirect-uris",
                *updated,
                "--only-show-errors",
            ],
            180,
        )
        if result.returncode != 0:
            fail("Failed to append Force Settlement callback", 4)

    build = run(
        [
            "az",
            "acr",
            "build",
            "--registry",
            EXPECTED["registry"],
            "--image",
            f"{EXPECTED['repository']}:{EXPECTED['imageTag']}",
            "--file",
            "KoreIdBankSettlement.Module/Dockerfile",
            ".",
            "--only-show-errors",
        ],
        2400,
    )
    if build.returncode != 0:
        fail("ACR build failed", 5)

    api_build = run(
        [
            "az",
            "acr",
            "build",
            "--registry",
            EXPECTED["registry"],
            "--image",
            f"{EXPECTED['apiRepository']}:{EXPECTED['apiImageTag']}",
            "--file",
            "KoreNet.API/Dockerfile",
            ".",
            "--only-show-errors",
        ],
        3600,
    )
    if api_build.returncode != 0:
        fail("KoreNet API ACR build failed", 5)

    migration_path = (
        "Fabric.Data/Migrations/20260723021000_AddKoreIdForcedSettlementAttempts.sql"
    )
    if not os.path.isfile(migration_path):
        fail(
            "Forced settlement attempt migration is missing",
            5,
            migrationPath=migration_path,
        )

    with open(migration_path, "r", encoding="utf-8") as migration_file:
        migration_sql = migration_file.read()
    if "koreid_control.forced_settlement_attempts" not in migration_sql:
        fail("Forced settlement attempt migration content is invalid", 5)

    migration_job = "koreid-settlement-attempts-migration-162"
    run(
        [
            "kubectl",
            "delete",
            "job",
            migration_job,
            "-n",
            EXPECTED["namespace"],
            "--ignore-not-found=true",
        ],
        120,
    )
    with tempfile.TemporaryDirectory() as temp_dir:
        sql_path = os.path.join(temp_dir, "migration.sql")
        with open(sql_path, "w", encoding="utf-8", newline="\n") as sql_file:
            sql_file.write(migration_sql)

        config_map = run(
            [
                "kubectl",
                "create",
                "configmap",
                f"{migration_job}-sql",
                "-n",
                EXPECTED["namespace"],
                f"--from-file=migration.sql={sql_path}",
                "--dry-run=client",
                "-o",
                "yaml",
            ],
            120,
        )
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
            fail(
                "Failed to apply migration ConfigMap",
                5,
                stderrTail=apply_config_map.stderr[-1000:],
            )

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
                    "containers": [
                        {
                            "name": "migration",
                            "image": "korenetsacr.azurecr.io/migration-runner:koreid-settlement-162",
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
                                        },
                                    },
                                }
                            ],
                            "volumeMounts": [
                                {
                                    "name": "migration",
                                    "mountPath": "/migration",
                                    "readOnly": True,
                                }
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
                    "volumes": [
                        {
                            "name": "migration",
                            "configMap": {"name": f"{migration_job}-sql"},
                        }
                    ],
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
    migration_wait = run(
        [
            "kubectl",
            "wait",
            "--for=condition=complete",
            f"job/{migration_job}",
            "-n",
            EXPECTED["namespace"],
            "--timeout=300s",
        ],
        330,
    )
    if migration_wait.returncode != 0:
        run(
            [
                "kubectl",
                "logs",
                f"job/{migration_job}",
                "-n",
                EXPECTED["namespace"],
                "--tail=100",
            ],
            120,
        )
        fail("Forced settlement attempt migration failed; rollout was not started", 5)

    digest_result = run(
        [
            "az",
            "acr",
            "repository",
            "show",
            "--name",
            EXPECTED["registry"],
            "--image",
            f"{EXPECTED['repository']}:{EXPECTED['imageTag']}",
            "--query",
            "digest",
            "-o",
            "tsv",
            "--only-show-errors",
        ],
        120,
    )
    digest = digest_result.stdout.strip()
    if digest_result.returncode != 0 or not digest.startswith("sha256:"):
        fail("Unable to resolve immutable ACR digest", 5)
    immutable_image = f"korenetsacr.azurecr.io/{EXPECTED['repository']}@{digest}"

    api_digest_result = run(
        [
            "az",
            "acr",
            "repository",
            "show",
            "--name",
            EXPECTED["registry"],
            "--image",
            f"{EXPECTED['apiRepository']}:{EXPECTED['apiImageTag']}",
            "--query",
            "digest",
            "-o",
            "tsv",
            "--only-show-errors",
        ],
        120,
    )
    api_digest = api_digest_result.stdout.strip()
    if api_digest_result.returncode != 0 or not api_digest.startswith("sha256:"):
        fail("Unable to resolve immutable KoreNet API digest", 5)
    immutable_api_image = (
        f"korenetsacr.azurecr.io/{EXPECTED['apiRepository']}@{api_digest}"
    )

    previous_result = run(
        [
            "kubectl",
            "get",
            "deployment",
            EXPECTED["deployment"],
            "-n",
            EXPECTED["namespace"],
            "-o",
            'jsonpath={.spec.template.spec.containers[?(@.name=="koreid-bank-settlement")].image}',
        ],
        120,
    )
    previous_image = previous_result.stdout.strip()
    if previous_result.returncode != 0 or not previous_image:
        fail("Unable to resolve rollback image", 6)

    previous_api_result = run(
        [
            "kubectl",
            "get",
            "deployment",
            EXPECTED["apiDeployment"],
            "-n",
            EXPECTED["namespace"],
            "-o",
            f"jsonpath={{.spec.template.spec.containers[?(@.name==\"{EXPECTED['apiContainer']}\")].image}}",
        ],
        120,
    )
    previous_api_image = previous_api_result.stdout.strip()
    if previous_api_result.returncode != 0 or not previous_api_image:
        fail("Unable to resolve KoreNet API rollback image", 6)

    api_image_result = run(
        [
            "kubectl",
            "set",
            "image",
            f"deployment/{EXPECTED['apiDeployment']}",
            f"{EXPECTED['apiContainer']}={immutable_api_image}",
            "-n",
            EXPECTED["namespace"],
        ],
        180,
    )
    if api_image_result.returncode != 0:
        fail("Failed to set immutable KoreNet API image", 6)

    api_rollout = run(
        [
            "kubectl",
            "rollout",
            "status",
            f"deployment/{EXPECTED['apiDeployment']}",
            "-n",
            EXPECTED["namespace"],
            "--timeout=900s",
        ],
        960,
    )
    if api_rollout.returncode != 0:
        run(
            [
                "kubectl",
                "set",
                "image",
                f"deployment/{EXPECTED['apiDeployment']}",
                f"{EXPECTED['apiContainer']}={previous_api_image}",
                "-n",
                EXPECTED["namespace"],
            ],
            180,
        )
        run(
            [
                "kubectl",
                "rollout",
                "status",
                f"deployment/{EXPECTED['apiDeployment']}",
                "-n",
                EXPECTED["namespace"],
                "--timeout=900s",
            ],
            960,
        )
        fail(
            "KoreNet API health gate failed; previous image restored",
            7,
            previousApiImage=previous_api_image,
        )

    env_result = run(
        [
            "kubectl",
            "set",
            "env",
            f"deployment/{EXPECTED['deployment']}",
            "-n",
            EXPECTED["namespace"],
            f"KoreIdSettlement__CredentialBrokerUrl=https://auth.korenet.cloud/api/v1/identity/session",
            f"KoreIdSettlement__M365RedirectUri={EXPECTED['callbackUri']}",
        ],
        180,
    )
    if env_result.returncode != 0:
        run(
            [
                "kubectl",
                "set",
                "image",
                f"deployment/{EXPECTED['apiDeployment']}",
                f"{EXPECTED['apiContainer']}={previous_api_image}",
                "-n",
                EXPECTED["namespace"],
            ],
            180,
        )
        fail("Failed to apply M365 runtime configuration", 6)

    image_result = run(
        [
            "kubectl",
            "set",
            "image",
            f"deployment/{EXPECTED['deployment']}",
            f"{EXPECTED['container']}={immutable_image}",
            "-n",
            EXPECTED["namespace"],
        ],
        180,
    )
    if image_result.returncode != 0:
        run(
            [
                "kubectl",
                "set",
                "image",
                f"deployment/{EXPECTED['apiDeployment']}",
                f"{EXPECTED['apiContainer']}={previous_api_image}",
                "-n",
                EXPECTED["namespace"],
            ],
            180,
        )
        fail("Failed to set immutable deployment image", 6)

    rollout = run(
        [
            "kubectl",
            "rollout",
            "status",
            f"deployment/{EXPECTED['deployment']}",
            "-n",
            EXPECTED["namespace"],
            "--timeout=600s",
        ],
        660,
    )
    if rollout.returncode != 0:
        run(
            [
                "kubectl",
                "set",
                "image",
                f"deployment/{EXPECTED['deployment']}",
                f"{EXPECTED['container']}={previous_image}",
                "-n",
                EXPECTED["namespace"],
            ],
            180,
        )
        run(
            [
                "kubectl",
                "rollout",
                "status",
                f"deployment/{EXPECTED['deployment']}",
                "-n",
                EXPECTED["namespace"],
                "--timeout=600s",
            ],
            660,
        )
        run(
            [
                "kubectl",
                "set",
                "image",
                f"deployment/{EXPECTED['apiDeployment']}",
                f"{EXPECTED['apiContainer']}={previous_api_image}",
                "-n",
                EXPECTED["namespace"],
            ],
            180,
        )
        run(
            [
                "kubectl",
                "rollout",
                "status",
                f"deployment/{EXPECTED['apiDeployment']}",
                "-n",
                EXPECTED["namespace"],
                "--timeout=900s",
            ],
            960,
        )
        fail(
            "Deployment health gate failed; previous site and API images restored",
            7,
            previousImage=previous_image,
            previousApiImage=previous_api_image,
        )

    verify_public_site()
    emit(
        "HIGH",
        "Force Settlement M365 deployment completed",
        image=immutable_image,
        apiImage=immutable_api_image,
        callbackUri=EXPECTED["callbackUri"],
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
