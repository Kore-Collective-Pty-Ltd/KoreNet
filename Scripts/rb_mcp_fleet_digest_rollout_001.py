#!/usr/bin/env python3
"""RB-MCP-FLEET-DIGEST-ROLLOUT-001: roll the MCP fleet to immutable ACR digests."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone

RUNBOOK_ID = "RB-MCP-FLEET-DIGEST-ROLLOUT-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
NAMESPACE = "korenet-copilot"
SERVERS = (
    "atomic-settlement", "control-plane", "devin", "escrow-smart-contracts",
    "eventbus", "fabric-proxy", "foundry-toolkit", "github", "graph", "korenet",
    "koreoracle", "payments", "postgres", "redis", "runbook-executor", "settlement", "ull",
)
DIGEST_RE = re.compile(r"^korenetsacr\.azurecr\.io/mcp/[a-z0-9-]+@sha256:[a-f0-9]{64}$")


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(json.dumps({"eventType": "mcp.fleet.digest.rollout", "timestampUtc": datetime.now(timezone.utc).isoformat(), "runbookId": RUNBOOK_ID, "correlationId": correlation_id, "status": status, "reason": reason, "movesMoney": False, **extra}, indent=2))


def run(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, capture_output=True, text=True, timeout=600)


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        emit("REJECTED", correlation_id, "Runbook ID mismatch")
        return 2
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        emit("REJECTED", correlation_id, "Confirmation phrase mismatch")
        return 3
    try:
        params = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as exc:
        emit("FAILED", correlation_id, f"Invalid parameters JSON: {exc}")
        return 4
    images = params.get("images")
    execute = params.get("execute") is True
    if not isinstance(images, dict) or set(images) != set(SERVERS):
        emit("REJECTED", correlation_id, "images must contain exactly all 17 MCP server keys", expected=list(SERVERS))
        return 5
    for server, image in images.items():
        if not isinstance(image, str) or not DIGEST_RE.fullmatch(image):
            emit("REJECTED", correlation_id, f"Invalid immutable image for {server}")
            return 6

    plan = [{"server": server, "deployment": f"mcp-{server}", "image": images[server]} for server in SERVERS]
    if not execute:
        emit("COMPLETED", correlation_id, "Digest rollout dry-run completed", mode="DRY_RUN", plan=plan)
        return 0

    # Validate every deployment/container before the first mutation.
    previous: dict[str, str] = {}
    containers: dict[str, str] = {}
    for item in plan:
        result = run(["kubectl", "get", "deployment", item["deployment"], "-n", NAMESPACE, "-o", "json"])
        if result.returncode != 0:
            emit("REJECTED", correlation_id, f"Preflight failed for {item['deployment']}", stderr=result.stderr[-2000:])
            return 7
        deployment = json.loads(result.stdout)
        container = deployment["spec"]["template"]["spec"]["containers"][0]
        containers[item["server"]] = container["name"]
        previous[item["server"]] = container["image"]

    rolled: list[str] = []
    for item in plan:
        server = item["server"]
        set_result = run(["kubectl", "set", "image", f"deployment/{item['deployment']}", f"{containers[server]}={item['image']}", "-n", NAMESPACE])
        if set_result.returncode == 0:
            status = run(["kubectl", "rollout", "status", f"deployment/{item['deployment']}", "-n", NAMESPACE, "--timeout=300s"])
        else:
            status = set_result
        if status.returncode != 0:
            for rolled_server in reversed(rolled):
                run(["kubectl", "set", "image", f"deployment/mcp-{rolled_server}", f"{containers[rolled_server]}={previous[rolled_server]}", "-n", NAMESPACE])
                run(["kubectl", "rollout", "status", f"deployment/mcp-{rolled_server}", "-n", NAMESPACE, "--timeout=300s"])
            emit("FAILED", correlation_id, f"Rollout failed for {server}; prior deployments restored", rolledBack=rolled, stderr=status.stderr[-3000:])
            return 8
        rolled.append(server)

    emit("COMPLETED", correlation_id, "All MCP deployments rolled to immutable digests", mode="EXECUTE", rolled=rolled)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())