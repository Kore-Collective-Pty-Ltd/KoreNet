#!/usr/bin/env python3
"""Sentinel trigger checks T01-T04 (read-only observability; actions are gated).

Emits JSON findings to stdout. Exit 0 = no findings, 1 = findings emitted.
Read-only by design: node cordon/pod eviction, secret rotation, purge and
replay all remain owner-gated actions per the Sentinel Trigger Registry
(korevidence/2026-11-18-SENTINEL-TRIGGER-REGISTRY.md).
"""
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

NAMESPACE = "korenet"
SB_NS = "korenet-servicebus-premium"
SB_RG = "korenetprod"
BACKLOG_AGE_S = 24 * 3600


def _run(cmd):
    resolved = shutil.which(cmd[0])
    if not resolved:
        return ""
    cmd = [resolved] + cmd[1:]
    if os.name == "nt" and resolved.lower().endswith((".cmd", ".bat")):
        cmd = [os.environ.get("COMSPEC", "cmd.exe"), "/c"] + cmd
    try:
        return subprocess.check_output(
            cmd, text=True, stderr=subprocess.DEVNULL, timeout=60
        )
    except Exception:
        return ""


def t01_nodes():
    out = _run(["kubectl", "get", "nodes", "-o", "json"])
    findings = []
    for n in json.loads(out or "{}").get("items", []):
        name = n["metadata"]["name"]
        ready = next(
            (c for c in n["status"].get("conditions", []) if c["type"] == "Ready"), {}
        )
        if ready.get("status") != "True":
            findings.append(
                {
                    "trigger": "T01_NODE_NOTREADY",
                    "severity": "HIGH",
                    "node": name,
                    "ready": ready.get("status"),
                    "since": ready.get("lastTransitionTime"),
                }
            )
    return findings


def t02_secret_parity():
    secret_b64, keys = "", ""
    for _ in range(2):
        if not secret_b64:
            secret_b64 = _run(
                [
                    "kubectl",
                    "get",
                    "secret",
                    "servicebus-connection",
                    "-n",
                    NAMESPACE,
                    "-o",
                    "jsonpath={.data.AZURE_SERVICEBUS_CONNECTION_STRING}",
                ]
            )
        if not keys:
            keys = _run(
                [
                    "az",
                    "servicebus",
                    "namespace",
                    "authorization-rule",
                    "keys",
                    "list",
                    "--namespace-name",
                    SB_NS,
                    "--resource-group",
                    SB_RG,
                    "--name",
                    "RootManageSharedAccessKey",
                    "-o",
                    "json",
                ]
            )
        if secret_b64 and keys:
            break
    if not secret_b64 or not keys:
        missing = ", ".join(
            n
            for n, v in (("k8s secret", secret_b64), ("namespace keys", keys))
            if not v
        )
        return [
            {
                "trigger": "T02_STALE_SECRET",
                "severity": "WARN",
                "detail": f"check inconclusive: could not resolve {missing}",
            }
        ]
    import base64
    import re

    cs = base64.b64decode(secret_b64).decode()
    m = re.search(r"SharedAccessKey=([^;]+)", cs)
    current = json.loads(keys)
    if m and m.group(1) not in (current.get("primaryKey"), current.get("secondaryKey")):
        return [
            {
                "trigger": "T02_STALE_SECRET",
                "severity": "CRITICAL",
                "detail": "servicebus-connection SAS key matches neither live key",
            }
        ]
    return []


def t03_t04_backlog_and_dlq():
    topics = ["ull-events", "korenet-broadcast-events", "broadcast-events"] + [
        f"korenet.ull.broadcast.{s}"
        for s in (
            "ull",
            "korenetwork",
            "korepulse",
            "koreguard",
            "korerouter",
            "koresettlement",
            "koreledger",
            "koreoracle",
            "koreorchestrator",
            "balkc",
        )
    ]
    subs = ["mcp-eventbus", "mcp-korenet", "teams-dispatcher", "two-way-hub"]
    pairs = [(t, s) for t in topics for s in subs]

    def probe(t, s):
        out = _run(
            [
                "az",
                "servicebus",
                "topic",
                "subscription",
                "show",
                "--namespace-name",
                SB_NS,
                "--resource-group",
                SB_RG,
                "--topic-name",
                t,
                "--name",
                s,
                "--query",
                "countDetails",
                "-o",
                "json",
            ]
        )
        return t, s, out

    findings = []
    with ThreadPoolExecutor(max_workers=10) as pool:
        for t, s, out in pool.map(lambda p: probe(*p), pairs):
            if not out:
                continue
            c = json.loads(out)
            if c.get("deadLetterMessageCount", 0) > 0:
                findings.append(
                    {
                        "trigger": "T04_DLQ_GROWTH",
                        "severity": "HIGH",
                        "topic": t,
                        "subscription": s,
                        "dlq": c["deadLetterMessageCount"],
                    }
                )
            if c.get("activeMessageCount", 0) > 0:
                findings.append(
                    {
                        "trigger": "T03_SUBSCRIPTION_BACKLOG",
                        "severity": "HIGH",
                        "topic": t,
                        "subscription": s,
                        "active": c["activeMessageCount"],
                    }
                )
    return findings


def main():
    findings = t01_nodes() + t02_secret_parity() + t03_t04_backlog_and_dlq()
    report = {
        "checkedAt": datetime.now(timezone.utc).isoformat(),
        "findingCount": len(findings),
        "findings": findings,
    }
    print(json.dumps(report, indent=2))
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
