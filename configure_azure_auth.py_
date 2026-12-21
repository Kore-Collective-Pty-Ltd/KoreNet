#!/usr/bin/env python3
"""
Configure Azure Service Principal authentication for Key Vault access
"""

import json
import os
import subprocess
import sys


def configure_azure_auth():
    """Configure Azure authentication using service principal"""
    azure_sp = os.getenv("Azure_Service_Principal")
    if not azure_sp:
        print("Azure_Service_Principal environment variable not found")
        return False

    try:
        creds = json.loads(azure_sp)

        client_id = creds.get("clientId")
        client_secret = creds.get("clientSecret")
        tenant_id = creds.get("tenantId")

        if not all([client_id, client_secret, tenant_id]):
            print("Missing required Azure credentials")
            return False

        os.environ["AZURE_CLIENT_ID"] = client_id
        os.environ["AZURE_CLIENT_SECRET"] = client_secret
        os.environ["AZURE_TENANT_ID"] = tenant_id

        print(f"Azure Client ID: {client_id}")
        print(f"Azure Tenant ID: {tenant_id}")
        print("Azure Client Secret: [REDACTED]")

        result = subprocess.run(
            [
                "az",
                "login",
                "--service-principal",
                "--username",
                client_id,
                "--password",
                client_secret,
                "--tenant",
                tenant_id,
            ],
            capture_output=True,
            text=True,
        )

        if result.returncode == 0:
            print("Azure authentication configured successfully")
            return True
        else:
            print(f"Azure login failed: {result.stderr}")
            return False

    except json.JSONDecodeError as e:
        print(f"Failed to parse Azure Service Principal JSON: {e}")
        return False
    except Exception as e:
        print(f"Error configuring Azure authentication: {e}")
        return False


if __name__ == "__main__":
    success = configure_azure_auth()
    sys.exit(0 if success else 1)
