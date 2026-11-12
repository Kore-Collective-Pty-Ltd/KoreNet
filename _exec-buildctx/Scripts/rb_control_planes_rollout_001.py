#!/usr/bin/env python3
"""Governed Platform + Watchdog control-plane rollout with rollback."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(os.environ.get("REPO_ROOT", "/app"))
PLATFORM_NAMESPACE = "korenet-copilot"
PLATFORM_DEPLOYMENT = "korenet-platform"
WATCHDOG_NAMESPACE = "korenet"
WATCHDOG_DEPLOYMENT = "korenet-akskoreneet-watchdog"


def run(
    args: list[str], *, stdin: str | None = None, check: bool = True
) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        args,
        cwd=ROOT,
        input=stdin,
        text=True,
        capture_output=True,
        timeout=600,
        check=False,
    )
    if check and result.returncode != 0:
        raise RuntimeError(f"{' '.join(args)} failed: {result.stderr[-2000:]}")
    return result


def get_json(namespace: str, kind: str, name: str) -> dict | None:
    result = run(
        ["kubectl", "-n", namespace, "get", kind, name, "-o", "json"], check=False
    )
    if result.returncode != 0:
        return None
    return json.loads(result.stdout)


def wait_rollout(namespace: str, deployment: str) -> None:
    run(
        [
            "kubectl",
            "-n",
            namespace,
            "rollout",
            "status",
            f"deployment/{deployment}",
            "--timeout=300s",
        ]
    )


def probe_json(url: str, validator) -> dict:
    last_error = "not attempted"
    for _ in range(30):
        try:
            with urllib.request.urlopen(url, timeout=15) as response:
                body = json.loads(response.read().decode("utf-8"))
                if response.status == 200 and validator(body):
                    return body
                last_error = f"HTTP {response.status}: {body}"
        except (
            Exception
        ) as exc:  # noqa: BLE001 - final error is surfaced and rollback follows
            last_error = str(exc)
        time.sleep(5)
    raise RuntimeError(f"probe failed for {url}: {last_error}")


def render_platform(image: str) -> str:
    path = ROOT / "deploy" / "k8s" / "korenet-platform.yaml"
    documents = [
        document
        for document in yaml.safe_load_all(path.read_text(encoding="utf-8"))
        if document
    ]
    deployment = next(
        document for document in documents if document["kind"] == "Deployment"
    )
    deployment["spec"]["template"]["spec"]["containers"][0]["image"] = image
    return "---\n" + "---\n".join(
        yaml.safe_dump(document, sort_keys=False) for document in documents
    )


def render_watchdog(digest: str) -> str:
    result = run(
        [
            "helm",
            "template",
            "watchdog",
            "Infrastructure/helm/korenet-umbrella/charts/watchdog",
            "-n",
            WATCHDOG_NAMESPACE,
            "-f",
            "Infrastructure/helm/releases/watchdog.yaml",
            "--set-string",
            f"image.digest={digest}",
        ]
    )
    return result.stdout


def restore_spec(namespace: str, kind: str, name: str, baseline: dict | None) -> None:
    if baseline is None:
        return
    patch = {
        "metadata": {"annotations": baseline["metadata"].get("annotations", {})},
        "spec": baseline["spec"],
    }
    run(
        [
            "kubectl",
            "-n",
            namespace,
            "patch",
            kind,
            name,
            "--type=merge",
            "-p",
            json.dumps(patch),
        ],
        check=False,
    )


def main() -> int:
    params = json.loads(os.environ["KORENET_RUNBOOK_PARAMETERS"])
    platform_image = params["platformImage"]
    watchdog_image = params["watchdogImage"]
    watchdog_digest = watchdog_image.split("@", 1)[1]
    correlation_id = os.environ["KORENET_CORRELATION_ID"]

    platform_before = get_json(PLATFORM_NAMESPACE, "deployment", PLATFORM_DEPLOYMENT)
    watchdog_before = get_json(WATCHDOG_NAMESPACE, "deployment", WATCHDOG_DEPLOYMENT)
    watchdog_service_before = get_json(
        WATCHDOG_NAMESPACE, "service", WATCHDOG_DEPLOYMENT
    )
    watchdog_ingress_before = get_json(
        WATCHDOG_NAMESPACE, "ingress", WATCHDOG_DEPLOYMENT
    )
    watchdog_revision = (
        (watchdog_before or {})
        .get("metadata", {})
        .get("annotations", {})
        .get("deployment.kubernetes.io/revision")
    )

    platform_manifest = render_platform(platform_image)
    watchdog_manifest = render_watchdog(watchdog_digest)
    run(["kubectl", "apply", "--dry-run=server", "-f", "-"], stdin=platform_manifest)
    run(
        ["kubectl", "-n", WATCHDOG_NAMESPACE, "apply", "--dry-run=server", "-f", "-"],
        stdin=watchdog_manifest,
    )

    try:
        run(["kubectl", "apply", "-f", "-"], stdin=platform_manifest)
        run(
            ["kubectl", "-n", WATCHDOG_NAMESPACE, "apply", "-f", "-"],
            stdin=watchdog_manifest,
        )
        wait_rollout(PLATFORM_NAMESPACE, PLATFORM_DEPLOYMENT)
        wait_rollout(WATCHDOG_NAMESPACE, WATCHDOG_DEPLOYMENT)

        platform_health = probe_json(
            "https://platform.korenet.cloud/health",
            lambda body: body.get("status") == "healthy"
            and body.get("service") == "korenet-platform",
        )
        platform_mcp = probe_json(
            "https://platform.korenet.cloud/mcp",
            lambda body: any(
                tool.get("name") == "verification" for tool in body.get("tools", [])
            ),
        )
        watchdog_health = probe_json(
            "https://watchdog.korenet.cloud/health",
            lambda body: str(body.get("status", "")).lower() == "healthy",
        )
        watchdog_status = probe_json(
            "https://watchdog.korenet.cloud/api/v1/watchdog/status",
            lambda body: isinstance(body.get("totalServices"), int),
        )
    except Exception:
        if platform_before is None:
            run(
                [
                    "kubectl",
                    "-n",
                    PLATFORM_NAMESPACE,
                    "delete",
                    "deployment,service,ingress,serviceaccount",
                    "-l",
                    "app=korenet-platform",
                    "--ignore-not-found",
                ],
                check=False,
            )
        else:
            run(
                [
                    "kubectl",
                    "-n",
                    PLATFORM_NAMESPACE,
                    "rollout",
                    "undo",
                    f"deployment/{PLATFORM_DEPLOYMENT}",
                ],
                check=False,
            )
            wait_rollout(PLATFORM_NAMESPACE, PLATFORM_DEPLOYMENT)
        if watchdog_revision:
            run(
                [
                    "kubectl",
                    "-n",
                    WATCHDOG_NAMESPACE,
                    "rollout",
                    "undo",
                    f"deployment/{WATCHDOG_DEPLOYMENT}",
                    f"--to-revision={watchdog_revision}",
                ],
                check=False,
            )
            wait_rollout(WATCHDOG_NAMESPACE, WATCHDOG_DEPLOYMENT)
        restore_spec(
            WATCHDOG_NAMESPACE, "service", WATCHDOG_DEPLOYMENT, watchdog_service_before
        )
        restore_spec(
            WATCHDOG_NAMESPACE, "ingress", WATCHDOG_DEPLOYMENT, watchdog_ingress_before
        )
        raise

    print(
        json.dumps(
            {
                "eventType": "control.planes.rollout.completed",
                "timestampUtc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "correlationId": correlation_id,
                "causationId": "RB-PLATFORM-ROLLOUT-001",
                "platformImage": platform_image,
                "watchdogImage": watchdog_image,
                "platformHealth": platform_health,
                "platformToolCount": len(platform_mcp.get("tools", [])),
                "watchdogHealth": watchdog_health,
                "watchdogStatus": watchdog_status,
            },
            separators=(",", ":"),
        )
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:  # noqa: BLE001
        print(f"[rb_platform_rollout_001] {error}", file=sys.stderr)
        raise SystemExit(1)
