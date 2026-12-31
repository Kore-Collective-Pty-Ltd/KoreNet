#!/usr/bin/env python3
"""Produce a reviewed Entra definition for KoreNet gateway execution.

This script is intentionally plan-only by default. It does not grant consent,
assign an app role, or approve an entitlement. Any live Graph mutation requires
an explicitly separate, independently authorized provisioning workflow.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

TENANT_ID = "c44685be-fd01-4433-a3b6-c46d3e11b82c"
RESOURCE_APP_ID = "b145aae8-d696-45db-b2f3-edb06cf75c32"
DELEGATED_SCOPE = "KoreNet.Execute"
EXECUTION_ROLE = "KoreNet.Bob.Execute"


def build_definition(principal_id: str | None = None) -> dict:
    definition = {
        "schema": "korenet.entra-execution-definition/v1",
        "tenantId": TENANT_ID,
        "resourceAppId": RESOURCE_APP_ID,
        "resourceIdentifierUri": f"api://{RESOURCE_APP_ID}",
        "delegatedScope": DELEGATED_SCOPE,
        "applicationRole": EXECUTION_ROLE,
        "principalId": principal_id,
        "defaultDeny": True,
        "automaticConsent": False,
        "automaticApproval": False,
        "financialExecution": "PROHIBITED",
        "requiredIndependentActions": [
            "authorized Entra administrator approval",
            "explicit delegated-scope consent",
            "resource app role assignment",
            "Conditional Access approval",
            "operation-specific PNR",
            "signed approval for exact parameters and correlation",
        ],
    }
    encoded = json.dumps(definition, sort_keys=True, separators=(",", ":")).encode()
    definition["definitionSha256"] = hashlib.sha256(encoded).hexdigest()
    return definition


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--principal-id")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    principal_id = args.principal_id
    if principal_id:
        import uuid

        try:
            uuid.UUID(principal_id)
        except ValueError:
            parser.error("--principal-id must be a UUID")

    definition = build_definition(principal_id)
    rendered = json.dumps(definition, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
        print(str(args.output))
    else:
        print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
