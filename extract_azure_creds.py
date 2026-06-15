import json
import os

azure_sp_json = os.environ.get("Azure_Service_Principal")

if azure_sp_json:
    data = json.loads(azure_sp_json)

    client_id = data["clientId"]
    client_secret = data["clientSecret"]
    tenant_id = data["tenantId"]
    subscription_id = data["subscriptionId"]

    with open("/tmp/azure_creds.env", "w") as f:
        f.write(f'export CLIENT_ID="{client_id}"\n')
        f.write(f'export CLIENT_SECRET="{client_secret}"\n')
        f.write(f'export TENANT_ID="{tenant_id}"\n')
        f.write(f'export SUBSCRIPTION_ID="{subscription_id}"\n')

    print("Azure credentials extracted successfully")
    print(f"Client ID: {client_id}")
    print(f"Tenant ID: {tenant_id}")
    print(f"Subscription ID: {subscription_id}")
else:
    print("Azure_Service_Principal environment variable not found")
