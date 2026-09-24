import glob, importlib.util, json, time, ssl
import urllib.request, urllib.error

BASE    = "https://crm.korenet.cloud"
HEADERS = {"Content-Type": "application/json"}

def _req(method, endpoint, payload=None, retries=3):
    data = json.dumps(payload).encode() if payload is not None else None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(f"{BASE}{endpoint}", data=data, headers=HEADERS, method=method)
            with urllib.request.urlopen(req, timeout=20) as r:
                body = r.read()
                return (json.loads(body) if body else {}), r.status
        except urllib.error.HTTPError as e:
            body = e.read().decode()
            return (json.loads(body) if body else {"error": str(e)}), e.code
        except Exception as e:
            if attempt < retries - 1: time.sleep(2 ** attempt)
            else: return {"error": str(e)}, 0

def post(ep, payload): return _req("POST", ep, payload)
def load_module(path):
    spec = importlib.util.spec_from_file_location("bmod", path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

ok = err = 0
def log_ok(w):  global ok;  ok  += 1; print(f"  OK   {w}")
def log_err(w, r): global err; err += 1; print(f"  ERR  {w} -> {(r.get('message') or r.get('error') or str(r))[:90]}")
def is_dup(r): s = str(r).lower(); return any(x in s for x in ("duplicate","unique","already","exists"))

def _pos_type(t):
    t = t.lower()
    if "nostro" in t or "correspondent" in t: return "NOSTRO"
    if "vostro" in t: return "VOSTRO"
    return None

all_files = sorted(glob.glob("_bank_accounts_*.py"))

print("=== 16. NOSTRO ACCOUNTS ===")
nos_seen = set()
for fpath in all_files:
    bank_key = fpath.replace("_bank_accounts_","").replace(".py","")
    m = load_module(fpath); cfg = m.BANK_CONFIG
    swift = cfg.get("swift_code","")
    for acct in m.TREASURY_ACCOUNTS:
        pt = _pos_type(acct.get("account_type",""))
        if pt != "NOSTRO": continue
        an = acct.get("account_number","")
        ccy = acct.get("currency","USD")[:3].upper()
        safe_bank = bank_key.replace("_","")[:7].upper()
        safe_acct = an.replace("-","").replace("_","")[-5:].upper()
        ref = f"NOS-{safe_bank}-{ccy}-{safe_acct}"
        if ref in nos_seen: continue
        nos_seen.add(ref)
        holder = acct.get("account_holder","")
        bal = float(acct.get("balance","0") or 0)
        cl  = float(acct.get("credit_line","0") or 0)
        r, code = post("/api/nostros", {
            "nostro_ref": ref, "account_number": an,
            "bank_name": cfg["bank_name"], "swift_bic": swift,
            "currency": ccy, "balance": bal, "credit_line": cl,
            "account_type": acct.get("account_type","NOSTRO"),
            "correspondent_bank": cfg["bank_name"],
            "relationship_manager": acct.get("relationship_manager",""),
            "status": acct.get("status","ACTIVE"),
            "notes": f"{holder} - {acct.get('credit_line_type','')}",
        })
        if code in (200,201): log_ok(f"nostro: {ref}  {ccy} {bal:,.0f} @ {cfg['bank_name']}")
        elif not is_dup(r): log_err(f"nostro: {ref}", r)
        else: print(f"  DUP  nostro: {ref}")

print()
print("=== 17. VOSTRO ACCOUNTS ===")
vos_seen = set()
for fpath in all_files:
    bank_key = fpath.replace("_bank_accounts_","").replace(".py","")
    m = load_module(fpath); cfg = m.BANK_CONFIG
    swift = cfg.get("swift_code","")
    for acct in m.TREASURY_ACCOUNTS:
        pt = _pos_type(acct.get("account_type",""))
        if pt != "VOSTRO": continue
        an = acct.get("account_number","")
        ccy = acct.get("currency","USD")[:3].upper()
        safe_bank = bank_key.replace("_","")[:7].upper()
        safe_acct = an.replace("-","").replace("_","")[-5:].upper()
        ref = f"VOS-{safe_bank}-{ccy}-{safe_acct}"
        if ref in vos_seen: continue
        vos_seen.add(ref)
        holder = acct.get("account_holder","")
        bal = float(acct.get("balance","0") or 0)
        cl  = float(acct.get("credit_line","0") or 0)
        r, code = post("/api/vostros", {
            "vostro_ref": ref, "account_number": an,
            "bank_name": cfg["bank_name"], "swift_bic": swift,
            "currency": ccy, "balance": bal, "credit_line": cl,
            "account_type": acct.get("account_type","VOSTRO"),
            "correspondent_bank": cfg["bank_name"],
            "relationship_manager": acct.get("relationship_manager",""),
            "status": acct.get("status","ACTIVE"),
            "notes": f"{holder} - {acct.get('credit_line_type','')}",
        })
        if code in (200,201): log_ok(f"vostro: {ref}  {ccy} {bal:,.0f} @ {cfg['bank_name']}")
        elif not is_dup(r): log_err(f"vostro: {ref}", r)

print()
print(f"DONE   ok={ok}   err={err}")
