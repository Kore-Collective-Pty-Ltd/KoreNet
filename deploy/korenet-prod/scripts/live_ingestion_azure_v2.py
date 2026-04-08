#!/usr/bin/env python3
import json, subprocess

acr = subprocess.check_output("az acr repository list --name $ACR_NAME -o json", shell=True)
json.dump({"repositories": json.loads(acr)}, open("inventories/acr_inventory.json","w"), indent=2)

kv = subprocess.check_output("az keyvault secret list --vault-name $KEYVAULT_NAME -o json", shell=True)
json.dump({"secrets": json.loads(kv)}, open("inventories/secret_inventory.json","w"), indent=2)

print("Azure ingestion complete")
