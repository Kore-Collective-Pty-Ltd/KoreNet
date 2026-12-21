#!/usr/bin/env python3
"""
Parse Azure Service Principal credentials from environment variable.
The Azure_Service_Principal env var contains JSON with credentials.
"""
import json
import os
import sys


def parse_azure_credentials():
    """Parse Azure service principal credentials from environment."""
    creds_json = os.environ.get("Azure_Service_Principal", "{}")

    if not creds_json or creds_json == "{}":
        print(
            "ERROR: Azure_Service_Principal environment variable not set",
            file=sys.stderr,
        )
        sys.exit(1)

    try:
        creds = json.loads(creds_json)
    except json.JSONDecodeError as e:
        print(f"ERROR: Failed to parse Azure credentials JSON: {e}", file=sys.stderr)
        sys.exit(1)

    required_fields = ["clientId", "clientSecret", "subscriptionId", "tenantId"]
    for field in required_fields:
        if field not in creds:
            print(
                f"ERROR: Missing required field '{field}' in Azure credentials",
                file=sys.stderr,
            )
            sys.exit(1)

    return creds


def export_credentials():
    """Export credentials as shell environment variables."""
    creds = parse_azure_credentials()

    print(f"export CLIENT_ID='{creds['clientId']}'")
    print(f"export CLIENT_SECRET='{creds['clientSecret']}'")
    print(f"export SUBSCRIPTION_ID='{creds['subscriptionId']}'")
    print(f"export TENANT_ID='{creds['tenantId']}'")


if __name__ == "__main__":
    export_credentials()
