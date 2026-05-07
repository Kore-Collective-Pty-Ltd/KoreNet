import importlib.util, json, glob

def load(f):
    spec = importlib.util.spec_from_file_location("m", f)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

# Find all treasury accounts that are nostro/vostro
for fpath in sorted(glob.glob("_bank_accounts_*.py")):
    m = load(fpath)
    bank_key = fpath.replace("_bank_accounts_","").replace(".py","")
    for a in m.TREASURY_ACCOUNTS:
        atype = a.get("account_type","")
        if "nostro" in atype.lower() or "vostro" in atype.lower() or "correspondent" in atype.lower():
            print(f"{bank_key}: {json.dumps(a)}")
