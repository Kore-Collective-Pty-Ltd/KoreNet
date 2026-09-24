"""Extract ALL beneficiaries, accounts, instruments, and payments from execute_*.py scripts."""
import os
import re
import json

BASE = os.path.dirname(os.path.abspath(__file__))
files = sorted([f for f in os.listdir(BASE) if f.startswith('execute_') and f.endswith('.py')])
print(f"Total execute scripts: {len(files)}")

beneficiaries = {}  # name -> {bic, country, currency, bank}
bank_accounts = {}  # key -> {account_number, iban, bank_name, bic, currency, beneficiary}
bics_seen = set()
instruments = {}  # isin/name -> details
payments = []  # list of payment dicts

# Regex patterns
patterns = {
    'beneficiaryName': re.compile(r'["\']?beneficiary[_\s]?[Nn]ame["\']?\s*[:=]\s*["\']([^"\']+)["\']'),
    'accountNumber': re.compile(r'["\']?account[_\s]?[Nn]umber["\']?\s*[:=]\s*["\']([^"\']+)["\']'),
    'iban': re.compile(r'["\']?iban["\']?\s*[:=]\s*["\']([A-Z]{2}\d{2}[A-Z0-9]{10,30})["\']', re.IGNORECASE),
    'bic': re.compile(r'["\']?(?:swift_?bic|bic|swift|swiftCode|receiverBic|senderBic)["\']?\s*[:=]\s*["\']([A-Z]{6}[A-Z0-9]{2,5})["\']', re.IGNORECASE),
    'bankName': re.compile(r'["\']?bank[_\s]?[Nn]ame["\']?\s*[:=]\s*["\']([^"\']{3,60})["\']'),
    'amount': re.compile(r'["\']?amount["\']?\s*[:=]\s*["\']?([\d,._]+)["\']?'),
    'currency': re.compile(r'["\']?currency["\']?\s*[:=]\s*["\']([A-Z]{3})["\']'),
    'isin': re.compile(r'["\']?isin["\']?\s*[:=]\s*["\']([A-Z]{2}[A-Z0-9]{10})["\']', re.IGNORECASE),
    'instrument': re.compile(r'["\']?instrument[_\s]?(?:[Nn]ame|[Tt]ype)["\']?\s*[:=]\s*["\']([^"\']+)["\']'),
    'paymentType': re.compile(r'["\']?payment[_\s]?[Tt]ype["\']?\s*[:=]\s*["\']([^"\']+)["\']'),
    'corridor': re.compile(r'["\']?corridor["\']?\s*[:=]\s*["\']([^"\']+)["\']'),
    'walletAddress': re.compile(r'["\']?(?:wallet[_\s]?[Aa]ddress|to_address|from_address|destination_address|source_address)["\']?\s*[:=]\s*["\']([A-Za-z0-9]{20,66})["\']'),
    'asset': re.compile(r'["\']?(?:asset|token|coin|crypto_asset)["\']?\s*[:=]\s*["\']([A-Z]{2,10})["\']'),
    'network': re.compile(r'["\']?(?:network|chain|blockchain)["\']?\s*[:=]\s*["\']([^"\']+)["\']'),
}

for i, f in enumerate(files):
    try:
        content = open(os.path.join(BASE, f), 'r', encoding='utf-8', errors='ignore').read()
    except:
        continue

    # Extract beneficiary
    ben_match = patterns['beneficiaryName'].search(content)
    ben_name = ben_match.group(1).strip() if ben_match else None

    bic_matches = patterns['bic'].findall(content)
    bank_match = patterns['bankName'].search(content)
    acct_match = patterns['accountNumber'].search(content)
    iban_match = patterns['iban'].search(content)
    ccy_match = patterns['currency'].search(content)
    amount_match = patterns['amount'].search(content)
    ptype_match = patterns['paymentType'].search(content)
    isin_match = patterns['isin'].search(content)
    inst_match = patterns['instrument'].search(content)
    wallet_match = patterns['walletAddress'].search(content)
    asset_match = patterns['asset'].search(content)
    network_match = patterns['network'].search(content)

    ccy = ccy_match.group(1) if ccy_match else None
    bank_name = bank_match.group(1).strip() if bank_match else None
    bic = bic_matches[0].upper() if bic_matches else None

    if ben_name and ben_name not in beneficiaries:
        beneficiaries[ben_name] = {
            'name': ben_name,
            'bic': bic,
            'bank': bank_name,
            'currency': ccy,
            'country': bic[:2] if bic and len(bic) >= 2 else None,
        }

    if bic:
        bics_seen.add(bic)

    # Accounts
    acct_num = acct_match.group(1).strip() if acct_match else None
    iban_val = iban_match.group(1).strip() if iban_match else None
    if acct_num or iban_val:
        key = acct_num or iban_val
        if key not in bank_accounts:
            bank_accounts[key] = {
                'account_number': acct_num,
                'iban': iban_val,
                'bank_name': bank_name,
                'bic': bic,
                'currency': ccy,
                'beneficiary': ben_name,
            }

    # Instruments
    isin_val = isin_match.group(1) if isin_match else None
    inst_name = inst_match.group(1).strip() if inst_match else None
    if isin_val or inst_name:
        key = isin_val or inst_name
        if key not in instruments:
            instruments[key] = {
                'isin': isin_val,
                'name': inst_name or f"Instrument {isin_val}",
                'currency': ccy,
                'type': 'BOND' if 'bond' in f.lower() or 'ncd' in f.lower() else 'EQUITY' if 'equity' in f.lower() else 'CRYPTO' if any(x in f.lower() for x in ['btc','eth','usdt','crypto']) else 'FX',
            }

    # Payment record
    if amount_match:
        try:
            amt_str = amount_match.group(1).replace(',', '').replace('_', '')
            amt = float(amt_str)
            if amt > 0:
                payments.append({
                    'file': f,
                    'beneficiary': ben_name,
                    'amount': amt,
                    'currency': ccy or 'USD',
                    'payment_type': ptype_match.group(1) if ptype_match else None,
                    'bic': bic,
                    'bank': bank_name,
                    'account': acct_num,
                    'iban': iban_val,
                    'wallet': wallet_match.group(1) if wallet_match else None,
                    'asset': asset_match.group(1) if asset_match else None,
                    'network': network_match.group(1) if network_match else None,
                })
        except:
            pass

print(f"\n=== EXTRACTION RESULTS ===")
print(f"Beneficiaries: {len(beneficiaries)}")
print(f"Bank accounts: {len(bank_accounts)}")
print(f"BICs seen: {len(bics_seen)}")
print(f"Instruments: {len(instruments)}")
print(f"Payments: {len(payments)}")

# Write JSON for import
output = {
    'beneficiaries': list(beneficiaries.values()),
    'bank_accounts': list(bank_accounts.values()),
    'instruments': list(instruments.values()),
    'payments': payments,
    'bics': sorted(bics_seen),
}

with open('_extracted_crm_data.json', 'w') as fp:
    json.dump(output, fp, indent=2, default=str)

print(f"\nWritten to _extracted_crm_data.json")
print(f"\nSample beneficiaries: {list(beneficiaries.keys())[:15]}")
print(f"Sample BICs: {sorted(bics_seen)[:20]}")
print(f"Sample instruments: {list(instruments.keys())[:10]}")
