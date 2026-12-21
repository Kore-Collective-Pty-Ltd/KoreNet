#!/usr/bin/env python3
"""Repair 4ONE7 corridor vaults stuck at PENDING_BANK_PROVISION: create them
via /api/Vault/create and flip the cluster yaml state."""
import sys, yaml, datetime
sys.path.insert(0, r"C:\Code\KoreNetFinal\KoreNet")
from bulk_global_sovereign_provisioning import mint_jwt, api_post  # noqa: E402

PATH = r"C:\Code\KoreNetFinal\KoreNet\config\vaults\4one7-multi-currency-sovereign-vault-cluster.yaml"
doc = yaml.safe_load(open(PATH, encoding="utf-8"))
token = mint_jwt()
now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

for v in doc["vaults"]:
    if v.get("state") != "PENDING_BANK_PROVISION":
        continue
    payload = {
        "VaultId": v["vault_id"],
        "VaultName": f"4ONE7 {v['currency']} {v['role'].replace('_',' ').title()} - {v.get('bank_name') or 'Kore FX'}",
        "TenantId": "KORE-PROFILE-KORE-COLLECTIVE",
        "BankBic": v.get("bic") or "KOREFX00XXX",
        "Currency": v["currency"],
        "VaultType": "SOVEREIGN_CORRIDOR",
        "Status": "ACTIVE",
        "Metadata": {
            "ssiRef": v.get("ssi_ref"), "role": v["role"],
            "cluster": "4one7-multi-currency-sovereign-vault-cluster",
            "repairedAt": now, "pairingId": doc.get("pairingId"),
        },
    }
    code, resp = api_post("/api/Vault/create", payload, token)
    ok = code in (200, 201, 409)
    print(v["vault_id"], code, "OK" if ok else str(resp)[:160])
    if ok:
        v["state"] = "ACTIVE"
        v["provisionedAt"] = now
        v["provisionedVia"] = "api/Vault/create"

yaml.safe_dump(doc, open(PATH, "w", encoding="utf-8"), sort_keys=False)
print("yaml updated")
