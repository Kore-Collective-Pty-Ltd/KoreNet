import importlib.util, json, glob

def load(f):
    spec = importlib.util.spec_from_file_location("m", f)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

stats = {}
for f in sorted(glob.glob("_bank_accounts_*.py")):
    bank = f.replace("_bank_accounts_","").replace(".py","")
    m = load(f)
    ops = m.OPERATIONAL_ACCOUNTS
    treasury = m.TREASURY_ACCOUNTS
    vaults = m.VAULT_ACCOUNTS
    od = sum(1 for a in ops+treasury if "overdraft" in str(a.get("credit_line_type","")).lower())
    stats[bank] = (len(ops), len(treasury), len(vaults), od)

for bank, (o,t,v,d) in stats.items():
    print(bank, "ops=%d treasury=%d vaults=%d od=%d" % (o,t,v,d))

to = sum(s[0] for s in stats.values())
tt = sum(s[1] for s in stats.values())
tv = sum(s[2] for s in stats.values())
tod = sum(s[3] for s in stats.values())
print("TOTAL ops=%d treasury=%d vaults=%d od=%d" % (to, tt, tv, tod))
