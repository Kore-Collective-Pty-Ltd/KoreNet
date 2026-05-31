import importlib.util, json, glob

def load(f):
    spec = importlib.util.spec_from_file_location("m", f)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

files = sorted(glob.glob("_bank_accounts_*.py"))[:5]
for f in files:
    m = load(f)
    cfg = m.BANK_CONFIG
    print(json.dumps({k:v for k,v in cfg.items() if isinstance(v,(str,int,list))}, indent=2))
    print("---")
