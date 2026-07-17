"""Comprehensive scan of ALL scripts/JSONs for payments and instruments terminating at ABSA."""
import os, re, json

BASE = r"C:\Code\KoreNetFinal\KoreNet"

ABSA_ACCOUNT_PATTERN = re.compile(r'4\d{9}|41[\-\s]\d{4}[\-\s]\d{4}|ABSAZAJJ|absa.*account|account.*absa', re.IGNORECASE)
AMOUNT_PATTERN = re.compile(r'"amount"[^:]*:\s*([\d\.]+)', re.IGNORECASE)
NAME_PATTERN = re.compile(r'(?:beneficiar[yY][\w_]*|accountName|account_name|creditor[Nn]ame)["\']?\s*[":=]\s*["\']([^"\']{3,60})', re.IGNORECASE)
NCD_PATTERN = re.compile(r'NCD|ncd_|issuance|clearstream|ISIN|bond|treasury.note|instrument', re.IGNORECASE)
ABSA_BEN_PATTERN = re.compile(r'(ABSA|absazajj|absa.*bank|4\d{9})', re.IGNORECASE)

payments = []
instruments = []

files = [f for f in os.listdir(BASE) if f.endswith('.py') and (f.startswith('execute_') or f.startswith('generate_') or 'absa' in f.lower() or 'strydom' in f.lower() or 'marjorie' in f.lower() or 'cornerstone' in f.lower())]

for fname in sorted(files):
    fpath = os.path.join(BASE, fname)
    try:
        c = open(fpath, encoding='utf-8', errors='ignore').read()
    except:
        continue

    if 'ABSA' not in c and 'absazajj' not in c.lower():
        continue

    # Check if ABSA is destination (not just source)
    is_dest = bool(re.search(r'(destination|beneficiar|ben_bank|to.*absa|absa.*account|accountName.*absa|ABSA.*4\d{9}|4\d{9}.*absa|bankName.*ABSA|absa.*bank.*lim)', c, re.IGNORECASE))
    if not is_dest:
        continue

    names = NAME_PATTERN.findall(c)
    amounts = AMOUNT_PATTERN.findall(c)
    is_instrument = bool(NCD_PATTERN.search(c)) and ('NCD' in c or 'ISIN' in c or 'clearstream' in c.lower())

    # Get first valid amount
    amt = "0"
    for a in amounts:
        if float(a) > 1000:
            amt = a
            break

    # Get ABSA account numbers
    accts = re.findall(r'(?:41\d{8}|4\d{9})', c)
    acct = list(set(accts))[0] if accts else "ABSA"

    # Filter out obviously wrong names
    bens = [n for n in names if len(n) > 3 and 'logging' not in n.lower() and 'format' not in n.lower() and 'timestamp' not in n.lower()]
    ben = bens[0] if bens else fname.replace('execute_','').replace('.py','').replace('_',' ')

    entry = {
        "file": fname,
        "beneficiary": ben[:60],
        "account": acct,
        "amount": amt,
        "is_instrument": is_instrument
    }

    if is_instrument:
        instruments.append(entry)
    else:
        payments.append(entry)

print(f"\n{'='*70}")
print(f"PAYMENTS TERMINATING AT ABSA: {len(payments)}")
print(f"{'='*70}")
for p in payments:
    try:
        a = float(p['amount'])
        if a >= 1e9: amt_str = f"ZAR {a/1e9:.2f}B"
        elif a >= 1e6: amt_str = f"ZAR {a/1e6:.1f}M"
        else: amt_str = f"ZAR {a:,.0f}"
    except:
        amt_str = p['amount']
    print(f"  {p['file'][:55]:<55} | {p['beneficiary'][:35]:<35} | {p['account']:<12} | {amt_str}")

print(f"\n{'='*70}")
print(f"INSTRUMENTS (NCDs/Bonds) TO ABSA: {len(instruments)}")
print(f"{'='*70}")
for p in instruments:
    print(f"  {p['file'][:55]:<55} | {p['beneficiary'][:40]}")
