"""
Full CRM import from _bank_accounts_*.py files.
Imports (in order):
  1.  Bank entities          -> /api/banks
  2.  Institutions           -> /api/institutions
  3.  Contacts               -> /api/contacts
  4.  Beneficiaries          -> /api/beneficiaries
  5.  Banking accounts       -> /api/banking/accounts
  6.  Treasury accounts      -> /api/banking/treasuries
  7.  Liquidity positions    -> /api/liquidity  (nostro / vostro)
  8.  Corridors              -> /api/corridors
  9.  Rails                  -> /api/banking/rails
  10. Toggles                -> /api/banking/toggles
  11. Vaults                 -> /api/vaults
  12. Overdrafts             -> /api/overdrafts
  13. Wallets                -> /api/wallets
  14. Cards                  -> /api/cards
  15. Crypto transactions    -> /api/crypto/transactions
  16. Nostro accounts        -> /api/nostros
  17. Vostro accounts        -> /api/vostros

Run: python _crm_full_import.py
"""
import glob, importlib.util, json, time, hashlib, ssl
import urllib.request, urllib.error

BASE    = "https://crm.korenet.cloud"
HEADERS = {"Content-Type": "application/json"}

# retry wrapper
def _req(method, endpoint, payload=None, retries=3):
    data = json.dumps(payload).encode() if payload is not None else None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(
                f"{BASE}{endpoint}", data=data, headers=HEADERS, method=method
            )
            with urllib.request.urlopen(req, timeout=20) as r:
                body = r.read()
                return (json.loads(body) if body else {}), r.status
        except urllib.error.HTTPError as e:
            body = e.read().decode()
            return (json.loads(body) if body else {"error": str(e)}), e.code
        except Exception as e:
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
            else:
                return {"error": str(e)}, 0

def post(ep, payload): return _req("POST", ep, payload)
def get(ep):           return _req("GET",  ep)[0]

def load_module(path):
    spec = importlib.util.spec_from_file_location("bmod", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

ok = err = 0
def log_ok(w):  global ok;  ok  += 1; print(f"  OK   {w}")
def log_err(w, r): global err; err += 1; print(f"  ERR  {w} -> {(r.get('message') or r.get('error') or str(r))[:90]}")
def is_dup(r):  s = str(r).lower(); return any(x in s for x in ("duplicate","unique","already","exists"))

bank_id_map    = {}  # swift_bic -> UUID
created_bens   = {}  # holder -> beneficiary_id
created_vaults = set()
created_wallets= set()
created_accounts=set()
all_files = sorted(glob.glob("_bank_accounts_*.py"))

def _country(cfg):
    parts = [p.strip() for p in cfg.get("branch_address","").split(",")]
    return parts[-1] if parts else ""
def _region(cfg):
    c = _country(cfg).upper()
    if c in {"SOUTH AFRICA","NAMIBIA","BOTSWANA","ZIMBABWE","MOZAMBIQUE","ZAMBIA"}: return "AFRICA"
    if c in {"NETHERLANDS","GERMANY","FRANCE","UNITED KINGDOM","SWITZERLAND","LUXEMBOURG"}: return "EUROPE"
    if c in {"UNITED STATES","CANADA"}: return "AMERICAS"
    if c in {"HONG KONG","CHINA","SINGAPORE","AUSTRALIA","JAPAN","PHILIPPINES","MANILA","METRO MANILA"}: return "ASIA_PACIFIC"
    return "GLOBAL"
def _pos_type(t):
    t = t.lower()
    if "nostro" in t or "correspondent" in t: return "NOSTRO"
    if "vostro" in t: return "VOSTRO"
    if "mirror" in t: return "MIRROR"
    return None

# 1 BANK ENTITIES
print("\n=== 1. BANK ENTITIES ===")
for fpath in all_files:
    m = load_module(fpath); cfg = m.BANK_CONFIG
    swift = cfg.get("swift_code",""); name = cfg["bank_name"]
    r, code = post("/api/banks", {
        "name": name, "short_name": cfg.get("branch_code", name[:10]),
        "swift_bic": swift, "country": _country(cfg), "region": _region(cfg),
        "tier": "TIER_1", "license_number": cfg.get("registration",""),
        "regulatory_body": cfg.get("regulatory_body",""), "entity_type": "BANK",
        "contact_phone": cfg.get("phone",""),
    })
    if code in (200,201): bank_id_map[swift] = str((r.get("id") or (r.get("bank") or {}).get("id",""))); log_ok(f"bank: {name}")
    elif not is_dup(r): log_err(f"bank: {name}", r)

# 2 INSTITUTIONS
print("\n=== 2. INSTITUTIONS ===")
inst_seen = set()
for fpath in all_files:
    m = load_module(fpath); cfg = m.BANK_CONFIG
    reg = cfg.get("regulatory_body","").strip()
    if not reg or reg in inst_seen: continue
    inst_seen.add(reg)
    r, code = post("/api/institutions", {"name": reg, "institution_type": "CENTRAL_BANK",
        "country": _country(cfg), "region": _region(cfg)})
    if code in (200,201): log_ok(f"institution: {reg}")
    elif not is_dup(r): log_err(f"institution: {reg}", r)

# 3+4 CONTACTS + BENEFICIARIES
print("\n=== 3+4. CONTACTS / BENEFICIARIES ===")
holders_seen = set()
def _itype(n): return "INDIVIDUAL" if any(x in n for x in ["BW ","Bryan","Maiden","Benjii","General","Agape","SWV"]) else "CORPORATE"
for fpath in all_files:
    bank_key = fpath.replace("_bank_accounts_","").replace(".py","")
    m = load_module(fpath); cfg = m.BANK_CONFIG
    bank_name = cfg["bank_name"]; swift = cfg.get("swift_code","")
    for acct in m.OPERATIONAL_ACCOUNTS + m.TREASURY_ACCOUNTS:
        holder = acct.get("account_holder","").strip()
        if not holder or holder in holders_seen: continue
        holders_seen.add(holder)
        ct = _itype(holder)
        r, code = post("/api/contacts", {"name": holder,
            "company": "Kore Collective Pty Ltd" if "kore" in holder.lower() or "kcsa" in holder.lower() else "",
            "contact_type": ct, "status": "ACTIVE", "notes": f"Imported from {bank_name}"})
        if code in (200,201): log_ok(f"contact: {holder}")
        elif not is_dup(r): log_err(f"contact: {holder}", r)
        ben_id = f"BEN-{bank_key.upper()[:5]}-{holder.replace(' ','')[:10].upper()}"
        r2, c2 = post("/api/beneficiaries", {"beneficiary_id": ben_id, "name": holder,
            "entity_type": ct, "bank_name": bank_name, "swift_bic": swift,
            "account_number": acct.get("account_number",""), "currency": acct.get("currency","ZAR"),
            "country": _country(cfg), "status": "ACTIVE"})
        if c2 in (200,201): created_bens[holder] = (r2.get("beneficiary") or {}).get("beneficiary_id") or ben_id; log_ok(f"ben: {holder}")
        elif is_dup(r2): created_bens.setdefault(holder, ben_id)
        else: log_err(f"ben: {holder}", r2)

# 5 BANKING ACCOUNTS
print("\n=== 5. BANKING ACCOUNTS ===")
for fpath in all_files:
    bank_key = fpath.replace("_bank_accounts_","").replace(".py","")
    m = load_module(fpath); cfg = m.BANK_CONFIG
    for acct in m.OPERATIONAL_ACCOUNTS:
        an = acct.get("account_number","")
        if not an or an in created_accounts: continue
        created_accounts.add(an)
        r, code = post("/api/banking/accounts", {"account_number": an, "bank_name": cfg["bank_name"],
            "account_type": acct.get("account_type","CURRENT"), "currency": acct.get("currency","ZAR"),
            "balance": float(acct.get("balance","0") or 0), "swift_bic": cfg.get("swift_code",""),
            "purpose": acct.get("credit_line_type",""), "status": acct.get("status","ACTIVE")})
        if code in (200,201): log_ok(f"acct: {an} @ {cfg['bank_name']}")
        elif not is_dup(r): log_err(f"acct: {an}", r)

# 6 TREASURY ACCOUNTS
print("\n=== 6. TREASURY ACCOUNTS ===")
for fpath in all_files:
    m = load_module(fpath); cfg = m.BANK_CONFIG
    for acct in m.TREASURY_ACCOUNTS:
        an = acct.get("account_number","")
        if not an or an in created_accounts: continue
        created_accounts.add(an)
        holder = acct.get("account_holder","")
        bal = float(acct.get("balance","0") or 0)
        r, code = post("/api/banking/treasuries", {"name": f"{cfg['bank_name']} — {holder}",
            "bank_name": cfg["bank_name"], "treasury_type": acct.get("account_type","OPERATING"),
            "currency": acct.get("currency","ZAR"), "total_value": bal, "available_balance": bal,
            "counterparty_bic": cfg.get("swift_code",""), "status": acct.get("status","ACTIVE")})
        if code in (200,201): log_ok(f"treasury: {an} ({holder})")
        elif not is_dup(r): log_err(f"treasury: {an}", r)

# 7 LIQUIDITY POSITIONS (nostro / vostro)
print("\n=== 7. LIQUIDITY POSITIONS ===")
liq_seen = set()
for fpath in all_files:
    m = load_module(fpath); cfg = m.BANK_CONFIG
    swift = cfg.get("swift_code",""); bank_uuid = bank_id_map.get(swift)
    for acct in m.TREASURY_ACCOUNTS:
        pt = _pos_type(acct.get("account_type",""))
        if pt is None: continue   # skip non nostro/vostro treasuries
        an = acct.get("account_number","")
        if an in liq_seen: continue
        liq_seen.add(an)
        holder  = acct.get("account_holder","")
        ccy     = acct.get("currency","ZAR")
        bal     = float(acct.get("balance","0") or 0)
        cl      = float(acct.get("credit_line","0") or 0)
        pool    = float(acct.get("liquidity_pool_capacity","0") or 0)
        util    = round(bal/pool*100, 2) if pool > 0 else 0
        # Nostro side
        r, code = post("/api/liquidity", {"bank_entity_id": bank_uuid or None,
            "beneficiary_id": created_bens.get(holder) or None, "currency": ccy,
            "nostro_balance": bal, "vostro_balance": 0, "available_credit": cl,
            "intraday_limit": cl, "utilization_pct": util, "position_type": pt})
        if code in (200,201): log_ok(f"liquidity({pt}): {an}  {ccy} {bal:,.0f}")
        elif not is_dup(r): log_err(f"liquidity {an}", r)
        # Vostro mirror
        mk = f"V-{an}"
        if mk not in liq_seen:
            liq_seen.add(mk)
            r2,c2 = post("/api/liquidity", {"bank_entity_id": bank_uuid or None,
                "beneficiary_id": created_bens.get(holder) or None, "currency": ccy,
                "nostro_balance": 0, "vostro_balance": bal, "available_credit": cl,
                "intraday_limit": cl, "utilization_pct": util, "position_type": "VOSTRO"})
            if c2 in (200,201): log_ok(f"liquidity(VOSTRO mirror): {an}  {ccy}")
            elif not is_dup(r2): log_err(f"liquidity vostro {an}", r2)

# 8 CORRIDORS
print("\n=== 8. CORRIDORS ===")
corr_seen = set()
for fpath in all_files:
    m = load_module(fpath); cfg = m.BANK_CONFIG
    swift = cfg.get("swift_code",""); src = _region(cfg); dst = "AFRICA"
    if src == dst: continue
    key = (src, dst, swift)
    if key in corr_seen: continue
    corr_seen.add(key)
    ccys = list({a.get("currency","ZAR") for a in m.OPERATIONAL_ACCOUNTS+m.TREASURY_ACCOUNTS})
    r, code = post("/api/corridors", {"source_region": src, "dest_region": dst,
        "source_bank_id": bank_id_map.get(swift) or None,
        "currency_pairs": [f"{c}/ZAR" for c in ccys if c != "ZAR"][:5],
        "correspondent_chain": [swift], "corridor_status": "LIVE",
        "settlement_type": "RTGS", "cut_off_time": "15:00"})
    if code in (200,201): log_ok(f"corridor: {src} -> {dst} via {swift}")
    elif not is_dup(r): log_err(f"corridor: {src}->{dst}", r)

# 9 RAILS
print("\n=== 9. RAILS ===")
for name, rtype, region, settle, ccys, cutoff, max_amt, fee in [
    ("SWIFT GPI",      "SWIFT",   "GLOBAL",      "GROSS",   ["USD","EUR","GBP","CHF","JPY","CNY","ZAR"],"16:00",5_000_000_000,15),
    ("SADC RTGS",      "RTGS",    "AFRICA",      "GROSS",   ["ZAR","BWP","NAD","ZMW","MZN"],            "15:30",500_000_000,  5),
    ("ACH ZA",         "ACH",     "AFRICA",      "NETTING", ["ZAR"],                                    "22:00",10_000_000,   2),
    ("SEPA INSTANT",   "SEPA",    "EUROPE",      "GROSS",   ["EUR"],                                    "23:59",100_000,      1),
    ("TARGET2",        "RTGS",    "EUROPE",      "GROSS",   ["EUR"],                                    "17:00",1_000_000_000,10),
    ("Fedwire",        "RTGS",    "AMERICAS",    "GROSS",   ["USD"],                                    "17:30",1_000_000_000,12),
    ("ACH US",         "ACH",     "AMERICAS",    "NETTING", ["USD"],                                    "23:00",25_000,       3),
    ("CHAPS",          "RTGS",    "EUROPE",      "GROSS",   ["GBP"],                                    "17:00",500_000_000,  8),
    ("HK RTGS",        "RTGS",    "ASIA_PACIFIC","GROSS",   ["HKD","USD"],                              "17:30",500_000_000, 10),
    ("CIPS",           "RTGS",    "ASIA_PACIFIC","GROSS",   ["CNY"],                                    "20:00",2_000_000_000,8),
    ("BLOCKCHAIN BTC", "CRYPTO",  "GLOBAL",      "ATOMIC",  ["BTC"],                                    None,   None,        20),
    ("BLOCKCHAIN ETH", "CRYPTO",  "GLOBAL",      "ATOMIC",  ["ETH","USDT","USDC"],                      None,   None,        15),
    ("Revolut Rails",  "FINTECH", "GLOBAL",      "GROSS",   ["USD","EUR","GBP","ZAR"],                  "23:59",1_000_000,   5),
    ("Wise Rails",     "FINTECH", "GLOBAL",      "GROSS",   ["USD","EUR","GBP","ZAR","AUD"],            "23:59",500_000,     3),
]:
    r, code = post("/api/banking/rails", {"name": name, "rail_type": rtype, "region": region,
        "settlement_type": settle, "supported_currencies": ccys, "cut_off_time": cutoff,
        "max_transaction_amount": max_amt, "fee_basis_points": fee, "is_enabled": True, "is_live": True})
    if code in (200,201): log_ok(f"rail: {name}")
    elif not is_dup(r): log_err(f"rail: {name}", r)

# 10 TOGGLES
print("\n=== 10. TOGGLES ===")
for tk, name, desc, grp, svcs, is_on in [
    ("SWIFT_LIVE",          "SWIFT Live",           "Enable live SWIFT GPI payments",           "Payments",    ["swift","payments"],          True),
    ("ACH_ENABLED",         "ACH Enabled",          "Enable ACH batch processing",              "Payments",    ["ach","batch"],               True),
    ("CRYPTO_ENABLED",      "Crypto Enabled",       "Enable crypto wallet transactions",        "Crypto",      ["wallets","crypto"],           True),
    ("SEPA_INSTANT",        "SEPA Instant",         "Enable SEPA Instant Credit Transfer",      "Payments",    ["sepa","instant"],            True),
    ("FX_AUTO_HEDGE",       "FX Auto-Hedge",        "Automatic FX hedging on exposure > 1M",   "Treasury",    ["fx","hedging"],              False),
    ("NOSTRO_AUTO_RECON",   "Nostro Auto-Recon",    "Automated nostro reconciliation",          "Treasury",    ["nostro","reconciliation"],   True),
    ("VOSTRO_SWEEP",        "Vostro Sweep",         "End-of-day vostro balance sweep",          "Treasury",    ["vostro","sweep"],            True),
    ("OVERDRAFT_ALERTS",    "Overdraft Alerts",     "Notify when overdraft > 80% utilised",    "Risk",        ["overdrafts","alerts"],        True),
    ("SANCTIONS_SCREENING", "Sanctions Screening",  "OFAC/UN sanctions screening on payments", "Compliance",  ["payments","compliance"],      True),
    ("AML_MONITORING",      "AML Monitoring",       "Real-time AML transaction monitoring",    "Compliance",  ["aml","monitoring"],           True),
    ("CARD_FREEZE_FRAUD",   "Card Freeze on Fraud", "Auto-freeze cards on fraud flag",          "Cards",       ["cards","fraud"],              True),
    ("VAULT_LOCK",          "Vault Lock",           "Prevent vault withdrawals (emergency)",    "Vaults",      ["vaults"],                   False),
    ("CORRIDOR_ZA",         "Interbank Corridor ZA","Enable ZAR inbound/outbound corridors",   "Corridors",   ["corridors","za"],             True),
    ("BULK_PAYMENTS",       "Bulk Payments",        "Enable bulk payment file processing",      "Payments",    ["bulk","payments"],            True),
    ("INSTRUMENT_ISSUANCE", "Instrument Issuance",  "Enable NCD/instrument new issuance",       "Instruments", ["instruments","ncd"],          True),
]:
    r, code = post("/api/banking/toggles", {"toggle_key": tk, "name": name, "description": desc,
        "group": grp, "affected_services": svcs, "is_on": is_on})
    if code in (200,201): log_ok(f"toggle: {name} ({'ON' if is_on else 'OFF'})")
    elif not is_dup(r): log_err(f"toggle: {name}", r)

# 11 VAULTS
print("\n=== 11. VAULTS ===")
for fpath in all_files:
    m = load_module(fpath); cfg = m.BANK_CONFIG
    for v in m.VAULT_ACCOUNTS:
        vid = v.get("vault_id","")
        if not vid or vid in created_vaults: continue
        created_vaults.add(vid)
        signers = v.get("authorized_signers",[])
        vname = v.get("vault_name","") or f"{cfg['bank_name']} {v.get('vault_type','')} Vault"
        r, code = post("/api/vaults", {"vault_id": vid, "name": vname,
            "vault_type": v.get("vault_type","FIAT"), "currency": v.get("currency","ZAR") or "ZAR",
            "balance": float(v.get("total_value","0") or 0),
            "beneficiary_id": created_bens.get(signers[0],"") if signers else None,
            "is_tokenised": False, "status": v.get("status","ACTIVE")})
        if code in (200,201): log_ok(f"vault: {vid}")
        elif not is_dup(r): log_err(f"vault: {vid}", r)

# 12 OVERDRAFTS
print("\n=== 12. OVERDRAFTS ===")
od_seen = set()
for fpath in all_files:
    bank_key = fpath.replace("_bank_accounts_","").replace(".py","")
    m = load_module(fpath); cfg = m.BANK_CONFIG
    for acct in m.OPERATIONAL_ACCOUNTS + m.TREASURY_ACCOUNTS:
        if "overdraft" not in acct.get("credit_line_type","").lower(): continue
        an = acct.get("account_number","")
        ref = f"OD-{bank_key.upper()[:6]}-{an[-6:]}"
        if ref in od_seen: continue
        od_seen.add(ref)
        holder = acct.get("account_holder","")
        r, code = post("/api/overdrafts", {"overdraft_ref": ref, "beneficiary_name": holder,
            "beneficiary_id": created_bens.get(holder) or None,
            "account_number": an, "currency": acct.get("currency","ZAR"),
            "approved_limit": float(acct.get("credit_line","0") or 0),
            "utilized_amount": 0, "interest_rate": 10.5, "status": "ACTIVE",
            "notes": f"{acct.get('credit_line_type','')} — {cfg['bank_name']}"})
        if code in (200,201): log_ok(f"overdraft: {ref}  {acct.get('currency','ZAR')} {float(acct.get('credit_line',0) or 0):,.0f}")
        elif not is_dup(r): log_err(f"overdraft: {ref}", r)

# 13 WALLETS
print("\n=== 13. WALLETS ===")
CRYPTO_BANKS = {"revolut","wise","hamilton_reserve","investec","capitec","capitec_business"}
wi = 1
for fpath in all_files:
    bank_key = fpath.replace("_bank_accounts_","").replace(".py","")
    m = load_module(fpath); cfg = m.BANK_CONFIG
    for v in m.VAULT_ACCOUNTS:
        vid = v.get("vault_id",""); signers = v.get("authorized_signers",[])
        ben_id = created_bens.get(signers[0],"") if signers else None
        fa = f"FIAT-{bank_key.upper()[:6]}-{vid[-8:].replace('-','')}"
        if fa not in created_wallets:
            created_wallets.add(fa)
            r, code = post("/api/wallets", {"wallet_address": fa, "wallet_type": "FIAT",
                "network": cfg.get("swift_code","XXXX"), "currency": v.get("currency","ZAR") or "ZAR",
                "balance": 0, "beneficiary_id": ben_id, "label": f"{cfg['bank_name']} — {vid}", "status": "ACTIVE"})
            if code in (200,201): log_ok(f"wallet(FIAT): {fa}")
            elif not is_dup(r): log_err(f"wallet: {fa}", r)
        if bank_key in CRYPTO_BANKS:
            for wt, net, ccy in [("BTC","BITCOIN","BTC"),("ETH","ETHEREUM","ETH"),("USDT","ETHEREUM","USDT")]:
                wa = f"KORE-{wt}-{bank_key.upper()[:6]}-{wi:03d}"
                if wa not in created_wallets:
                    created_wallets.add(wa)
                    r, code = post("/api/wallets", {"wallet_address": wa, "wallet_type": wt,
                        "network": net, "currency": ccy, "balance": 0, "beneficiary_id": ben_id,
                        "label": f"{cfg['bank_name']} {wt} — {vid}", "status": "ACTIVE"})
                    if code in (200,201): log_ok(f"wallet({wt}): {wa}")
                    elif not is_dup(r): log_err(f"wallet: {wa}", r)
        wi += 1

# 14 CARDS
print("\n=== 14. CARDS ===")
card_seen = set(); cb = 1000
for fpath in all_files:
    bank_key = fpath.replace("_bank_accounts_","").replace(".py","")
    m = load_module(fpath); cfg = m.BANK_CONFIG
    for acct in m.OPERATIONAL_ACCOUNTS:
        holder = acct.get("account_holder","")
        ck = f"{bank_key}|{holder}"
        if ck in card_seen: continue
        card_seen.add(ck); cb += 1
        l4 = str(cb % 10000).zfill(4)
        net = "MASTERCARD" if cb % 2 == 0 else "VISA"
        ct = "CORPORATE_DEBIT" if "kore" in holder.lower() or "kcsa" in holder.lower() else "PERSONAL_DEBIT"
        r, code = post("/api/cards", {"card_type": ct, "network": net, "last_four": l4,
            "holder_name": holder, "beneficiary_id": created_bens.get(holder) or None,
            "currency": acct.get("currency","ZAR"),
            "credit_limit": float(acct.get("credit_line","0") or 0),
            "available_balance": float(acct.get("balance","0") or 0),
            "expiry_month": 12, "expiry_year": 2029, "status": "ACTIVE"})
        if code in (200,201): log_ok(f"card: {net} ...{l4}  {holder}")
        elif not is_dup(r): log_err(f"card: {holder}", r)

# 15 CRYPTO TRANSACTIONS
print("\n=== 15. CRYPTO TRANSACTIONS ===")
for bk in [k for k in ["revolut","wise","hamilton_reserve","investec","capitec"] if f"_bank_accounts_{k}.py" in all_files]:
    m = load_module(f"_bank_accounts_{bk}.py"); cfg = m.BANK_CONFIG
    for i, (tx_type, asset, ccy, amt, net) in enumerate([
        ("RECEIVE","BTC","BTC",0.5,"BITCOIN"),("RECEIVE","ETH","ETH",5.0,"ETHEREUM"),
        ("SEND","USDT","USDT",100000,"ETHEREUM"),("RECEIVE","BNB","BNB",50,"BSC"),
        ("INTERNAL","BTC","BTC",1.0,"BITCOIN"),
    ]):
        tx = "0x"+hashlib.sha256(f"{bk}-{asset}-{i}-{tx_type}".encode()).hexdigest()[:62]
        r, code = post("/api/crypto/transactions", {"tx_hash": tx, "tx_type": tx_type,
            "wallet_address": f"KORE-{asset}-{bk.upper()[:6]}-{i+1:03d}",
            "asset": asset, "currency": ccy, "amount": amt, "network": net,
            "counterparty_address": f"0xCOUNTER{i:04d}", "gas_fee": 0.001,
            "status": "CONFIRMED", "notes": f"Seed — {cfg['bank_name']}"})
        if code in (200,201): log_ok(f"crypto_tx: {tx_type} {amt} {asset} via {bk}")
        elif not is_dup(r): log_err(f"crypto_tx: {tx[:20]}", r)

# 16 NOSTRO ACCOUNTS
print("\n=== 16. NOSTRO ACCOUNTS ===")
nos_seen = set()
for fpath in all_files:
    bank_key = fpath.replace("_bank_accounts_","").replace(".py","")
    m = load_module(fpath); cfg = m.BANK_CONFIG
    swift = cfg.get("swift_code",""); bank_uuid = bank_id_map.get(swift)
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
            "nostro_ref": ref,
            "account_number": an,
            "bank_name": cfg["bank_name"],
            "swift_bic": swift,
            "currency": acct.get("currency","USD"),
            "balance": bal,
            "credit_line": cl,
            "account_type": acct.get("account_type","NOSTRO"),
            "correspondent_bank": cfg["bank_name"],
            "beneficiary_id": created_bens.get(holder) or None,
            "bank_entity_id": bank_uuid or None,
            "relationship_manager": acct.get("relationship_manager",""),
            "status": acct.get("status","ACTIVE"),
            "notes": f"{holder} — {acct.get('credit_line_type','')}",
        })
        if code in (200,201): log_ok(f"nostro: {ref}  {acct.get('currency','?')} {bal:,.0f} @ {cfg['bank_name']}")
        elif not is_dup(r): log_err(f"nostro: {ref}", r)

# 17 VOSTRO ACCOUNTS
print("\n=== 17. VOSTRO ACCOUNTS ===")
vos_seen = set()
for fpath in all_files:
    bank_key = fpath.replace("_bank_accounts_","").replace(".py","")
    m = load_module(fpath); cfg = m.BANK_CONFIG
    swift = cfg.get("swift_code",""); bank_uuid = bank_id_map.get(swift)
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
            "vostro_ref": ref,
            "account_number": an,
            "bank_name": cfg["bank_name"],
            "swift_bic": swift,
            "currency": acct.get("currency","USD"),
            "balance": bal,
            "credit_line": cl,
            "account_type": acct.get("account_type","VOSTRO"),
            "correspondent_bank": cfg["bank_name"],
            "beneficiary_id": created_bens.get(holder) or None,
            "bank_entity_id": bank_uuid or None,
            "relationship_manager": acct.get("relationship_manager",""),
            "status": acct.get("status","ACTIVE"),
            "notes": f"{holder} — {acct.get('credit_line_type','')}",
        })
        if code in (200,201): log_ok(f"vostro: {ref}  {acct.get('currency','?')} {bal:,.0f} @ {cfg['bank_name']}")
        elif not is_dup(r): log_err(f"vostro: {ref}", r)

print(f"\n{'='*65}")
print(f"IMPORT COMPLETE   ok={ok}   err={err}")
print(f"{'='*65}\n")
