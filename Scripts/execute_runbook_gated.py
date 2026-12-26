#!/usr/bin/env python3
"""Mint an approval envelope via Key Vault and immediately call
runbooks_execute on the executor over a local port-forward.

Usage:
  python Scripts/execute_runbook_gated.py --runbook-id RB-TEAMS-ESTATE-CONVERGE-001 \
      --parameters '{"stage":"3-repoint-canonical-host",...}' \
      --confirmation-phrase "CONFIRM RUNBOOK EXECUTION: RB-TEAMS-ESTATE-CONVERGE-001" \
      --reason "Owner-approved stage 3 repoint" \
      --severity HIGH

Each invocation uses a fresh correlationId unless --correlation-id is given;
the executor rejects a reused correlationId as DUPLICATE (idempotency guard).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import urllib.request
import uuid

DEFAULT_EXECUTOR_URL = "http://localhost:18080/mcp"


def mint(runbook_id: str, parameters: dict, reason: str, correlation_id: str) -> dict:
    out = subprocess.run(
        [
            sys.executable,
            "Scripts/mint_approval_envelope.py",
            "--runbook-id",
            runbook_id,
            "--parameters",
            json.dumps(parameters),
            "--reason",
            reason,
            "--correlation-id",
            correlation_id,
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(out.stdout)


def call_execute(
    minted: dict, runbook_id: str, phrase: str, severity: str, executor_url: str
) -> dict:
    args = {
        "runbookId": runbook_id,
        "parameters": minted["parameters"],
        "confirmationPhrase": phrase,
        "correlationId": minted["correlationId"],
        "severity": severity,
        "approvalEnvelope": minted["approvalEnvelope"],
    }
    req_body = json.dumps(
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "runbooks_execute", "arguments": args},
        }
    ).encode()
    req = urllib.request.Request(
        executor_url,
        data=req_body,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        },
    )
    with urllib.request.urlopen(req, timeout=900) as resp:
        body = resp.read().decode()
    # MCP returns SSE frames: "data: {json}"
    for line in body.splitlines():
        if line.startswith("data:"):
            return json.loads(line[5:].strip())
    return {"raw": body}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runbook-id", required=True)
    ap.add_argument("--parameters", required=True)
    ap.add_argument("--confirmation-phrase", required=True)
    ap.add_argument(
        "--reason",
        required=True,
        help="human-readable approval reason recorded in the envelope",
    )
    ap.add_argument(
        "--correlation-id", default=None, help="defaults to a fresh UUID per invocation"
    )
    ap.add_argument("--severity", default="HIGH")
    ap.add_argument(
        "--executor-url",
        default=os.environ.get("RUNBOOK_EXECUTOR_URL", DEFAULT_EXECUTOR_URL),
        help="executor MCP endpoint (env RUNBOOK_EXECUTOR_URL)",
    )
    args = ap.parse_args()

    correlation_id = args.correlation_id or str(uuid.uuid4())
    minted = mint(
        args.runbook_id, json.loads(args.parameters), args.reason, correlation_id
    )
    print(
        json.dumps(
            {
                "correlationId": minted["correlationId"],
                "parametersSha256": minted["approvalEnvelope"]["parametersSha256"],
                "nonce": minted["approvalEnvelope"]["nonce"][:8] + "...",
                "expiresAt": minted["approvalEnvelope"]["expiresAt"],
            },
            indent=2,
        ),
        flush=True,
    )

    result = call_execute(
        minted,
        args.runbook_id,
        args.confirmation_phrase,
        args.severity,
        args.executor_url,
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
