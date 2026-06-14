import json

d = json.load(open('_extracted_crm_data.json'))
print(f"Beneficiaries: {len(d['beneficiaries'])}")
print(f"Bank accounts: {len(d['bank_accounts'])}")
print(f"Instruments: {len(d['instruments'])}")
print(f"Payments: {len(d['payments'])}")
print(f"BICs: {len(d['bics'])}")

# Top amounts
amts = sorted([p['amount'] for p in d['payments']], reverse=True)[:20]
print(f"Top amounts: {amts}")

# Unique currencies
ccys = set(p['currency'] for p in d['payments'] if p['currency'])
print(f"Currencies: {sorted(ccys)}")

# Crypto
wallets = [p for p in d['payments'] if p.get('wallet')]
print(f"Payments with wallets: {len(wallets)}")
assets = set(p['asset'] for p in d['payments'] if p.get('asset'))
print(f"Crypto assets: {sorted(assets)}")
networks = set(p['network'] for p in d['payments'] if p.get('network'))
print(f"Networks: {sorted(networks)}")

# Unique banks
banks = set(p['bank'] for p in d['payments'] if p.get('bank'))
print(f"Unique bank names in payments: {len(banks)}")
print(f"Banks: {sorted(banks)[:30]}")
