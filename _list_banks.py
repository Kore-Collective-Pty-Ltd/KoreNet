import sys
sys.path.insert(0, 'C:/Code/korenetnew')
from korenet_infrastructure.sovereign.sa_bank_registry import SA_BANKS
from korenet_infrastructure.sovereign.emea_correspondent_bank_registry import EMEA_CORRESPONDENT_BANKS
from korenet_infrastructure.sovereign.us_correspondent_bank_registry import US_CORRESPONDENT_BANKS

all_banks = []
for b in SA_BANKS:
    all_banks.append({"code": b.swift, "name": b.bank_name, "display": b.display_name, "country": b.jurisdiction, "region": "ZA", "key": b.key})
for b in EMEA_CORRESPONDENT_BANKS:
    all_banks.append({"code": b.bic, "name": b.display_name, "display": b.display_name, "country": b.country, "region": "EMEA", "key": b.bic.lower()})
for b in US_CORRESPONDENT_BANKS:
    all_banks.append({"code": b.bic, "name": b.display_name, "display": b.display_name, "country": b.country, "region": "US", "key": b.bic.lower()})

print(f"Total: {len(all_banks)}")
for b in all_banks:
    print(f"{b['region']:6} {b['country']:4} {b['code']:22} {b['name']}")
