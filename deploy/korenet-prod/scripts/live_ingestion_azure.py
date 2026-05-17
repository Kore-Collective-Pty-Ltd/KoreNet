#!/usr/bin/env python3
import subprocess, json

# NOTE: requires az cli authenticated

def run(cmd):
    return subprocess.check_output(cmd, shell=True).decode()

acr = json.loads(run("az acr repository list --name $ACR_NAME -o json"))
acr_map = {repo: {"repository": repo} for repo in acr}

with open("inventories/acr_inventory.json", "w") as f:
    json.dump({"repositories": acr_map}, f, indent=2)

kv = json.loads(run("az keyvault secret list --vault-name $KEYVAULT_NAME -o json"))
secrets = {s["name"]: {"provider": "azure-key-vault"} for s in kv}

with open("inventories/secret_inventory.json", "w") as f:
    json.dump({"secrets": secrets}, f, indent=2)

print("Azure ingestion complete")
