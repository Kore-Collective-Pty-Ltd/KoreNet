#!/usr/bin/env python3

import json
import os
import subprocess
import sys


def authenticate_azure():
    """Parse Azure Service Principal JSON and authenticate with Azure CLI"""

    print("🔐 Parsing Azure Service Principal JSON...")

    sp_json = os.environ.get("Azure_Service_Principal", "{}")

    try:
        sp_data = json.loads(sp_json)
        client_id = sp_data.get("clientId")
        client_secret = sp_data.get("clientSecret")
        tenant_id = sp_data.get("tenantId")
        subscription_id = sp_data.get("subscriptionId")

        print(f"CLIENT_ID: {client_id[:8]}..." if client_id else "CLIENT_ID: Not found")
        print(
            f"CLIENT_SECRET: {client_secret[:8]}..."
            if client_secret
            else "CLIENT_SECRET: Not found"
        )
        print(f"TENANT_ID: {tenant_id[:8]}..." if tenant_id else "TENANT_ID: Not found")
        print(
            f"SUBSCRIPTION_ID: {subscription_id[:8]}..."
            if subscription_id
            else "SUBSCRIPTION_ID: Not found"
        )

        if not all([client_id, client_secret, tenant_id]):
            print("❌ Missing required Azure credentials")
            return False

        print("🔐 Authenticating with Azure using service principal...")
        result = subprocess.run(
            [
                "az",
                "login",
                "--service-principal",
                "-u",
                client_id,
                "-p",
                client_secret,
                "--tenant",
                tenant_id,
            ],
            capture_output=True,
            text=True,
        )

        if result.returncode == 0:
            print("✅ Azure authentication successful")

            if subscription_id:
                print(f"Setting subscription to: {subscription_id}")
                sub_result = subprocess.run(
                    ["az", "account", "set", "--subscription", subscription_id],
                    capture_output=True,
                    text=True,
                )

                if sub_result.returncode == 0:
                    print("✅ Subscription set successfully")
                else:
                    print(
                        f"⚠️  Warning: Failed to set subscription: {sub_result.stderr}"
                    )

            subprocess.run(
                [
                    "az",
                    "account",
                    "show",
                    "--query",
                    "{subscriptionId:id, tenantId:tenantId, user:user.name}",
                    "-o",
                    "table",
                ]
            )
            return True
        else:
            print(f"❌ Azure authentication failed: {result.stderr}")
            return False

    except json.JSONDecodeError as e:
        print(f"❌ Failed to parse Azure Service Principal JSON: {e}")
        return False
    except Exception as e:
        print(f"❌ Error during Azure authentication: {e}")
        return False


if __name__ == "__main__":
    success = authenticate_azure()
    sys.exit(0 if success else 1)
