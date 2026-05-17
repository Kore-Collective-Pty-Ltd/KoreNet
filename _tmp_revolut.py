import importlib.util, glob, json

def load(f):
    spec = importlib.util.spec_from_file_location("m", f)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

# Look at revolut for wallets/crypto, and look for card data
revolut = load("_bank_accounts_revolut.py")
print("=== REVOLUT OPS ===")
for a in revolut.OPERATIONAL_ACCOUNTS:
    print(json.dumps(a, indent=2))
print("=== REVOLUT VAULTS ===")
for a in revolut.VAULT_ACCOUNTS:
    print(json.dumps(a, indent=2))
    
# Look at a crypto-oriented one
wise = load("_bank_accounts_wise.py")
print("=== WISE OPS ===")
for a in wise.OPERATIONAL_ACCOUNTS:
    print(json.dumps(a, indent=2))
