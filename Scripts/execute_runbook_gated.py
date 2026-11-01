#!/usr/bin/env python3
"""Mint an approval envelope via Key Vault and immediately call
runbooks_execute on the executor over the local port-forward.

Usage:
  python Scripts/execute_runbook_gated.py --runbook-id RB-TEAMS-ESTATE-CONVERGE-001 \
      --parameters '{"stage":"3-repoint-canonical-host",...}' \
      --confirmation-phrase "CONFIRM RUNBOOK EXECUTION: RB-TEAMS-ESTATE-CONVERGE-001" \
      --severity HIGH
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import urllib.request

EXECUTOR_URL = "http://localhost:18080/mcp"


def mint(runbook_id: str, parameters: dict) -> dict:
    out = subprocess.run(
        [
            sys.executable,
            "Scripts/mint_approval_envelope.py",
            "--runbook-id", runbook_id,
            "--parameters", json.dumps(parameters),
        ],
        check=True, capture_output=True, text=True,
    )
    return json.loads(out.stdout)


def call_execute(minted: dict, runbook_id: str, phrase: str, severity: str) -> dict:
    args = {
        "runbookId": runbook_id,
        "parameters": minted["parameters"],
        "confirmationPhrase": phrase,
        "correlationId": minted["correlationId"],
        "severity": severity,
        "approvalEnvelope": minted["approvalEnvelope"],
    }
    req_body = json.dumps({
        "jsonrpc": "2.0", "id": 2, "method": "tools/call",
        "params": {"name": "runbooks_execute", "arguments": args},
    }).encode()
    req = urllib.request.Request(
        EXECUTOR_URL, data=req_body,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        },
    )
    with urllib.request.urlopen(req, timeout=300) as resp:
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
    ap.add_argument("--severity", default="HIGH")
    args = ap.parse_args()

    minted = mint(args.runbook_id, json.loads(args.parameters))
    print(json.dumps({
        "correlationId": minted["correlationId"],
        "parametersSha256": minted["approvalEnvelope"]["parametersSha256"],
        "nonce": minted["approvalEnvelope"]["nonce"][:8] + "...",
        "expiresAt": minted["approvalEnvelope"]["expiresAt"],
    }, indent=2), flush=True)

    result = call_execute(minted, args.runbook_id,
                          args.confirmation_phrase, args.severity)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
