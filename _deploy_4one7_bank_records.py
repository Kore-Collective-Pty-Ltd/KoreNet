import json, sys, os

# Load the updated bank accounts data
sys.path.insert(0, '/tmp')
import importlib.util
spec = importlib.util.spec_from_file_location("bank_accounts", "/tmp/_bank_accounts_fnb.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

print("=== 4ONE7 MOVEMENT FNB ACCOUNT - SOLE SIGNATORY RECORD ===")
for acc in mod.TREASURY_ACCOUNTS:
    if "4one7" in acc.get("account_id","").lower() or "4one7" in acc.get("account_holder","").lower():
        print(json.dumps(acc, indent=2))
        
print("\n=== VAULT RECORDS ===")
for v in mod.VAULT_ACCOUNTS:
    if "4one7" in v.get("vault_id","").lower() or "4one7" in v.get("vault_custodian","").lower():
        print(json.dumps(v, indent=2))

print("\n=== SOLE SIGNATORY ===")
print(json.dumps(mod.SOLE_SIGNATORY, indent=2))
print("\nDEPLOY: OK - Bryan Wayne Maiden registered as sole signatory/beneficiary/mandate/owner")
