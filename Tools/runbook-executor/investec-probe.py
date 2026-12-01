import sys, json
sys.path.insert(0, "/app")
from config import load_config
from investec_client import InvestecClient, InvestecError
cfg = load_config()
print("creds_present", cfg.credentials_present, "api_base", cfg.api_base)
c = InvestecClient(cfg)
try:
    accts = c.get_accounts()
    print("ACCOUNTS", json.dumps(accts)[:1200])
except InvestecError as e:
    print("ACCTS_ERR", str(e)[:400])
    d = getattr(e, "diagnostics", None)
    if d: print("DIAG", json.dumps(d)[:600])
