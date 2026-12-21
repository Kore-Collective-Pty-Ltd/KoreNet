import json, hashlib
from datetime import datetime, timezone

with open(r'C:\Code\KoreNetFinal\KoreNet\corporate_ncds_pdf_20260524_180911\corporate_ncds_por_annex_20260524_180911.json') as f:
    d = json.load(f)

# Show existing NCD IDs and Clearstream values to understand format
print("=== Existing NCD IDs ===")
for i in d['instruments']:
    if i.get('ncd_id'):
        print(f"  {i['ncd_id']}  type={i.get('ncd_type','')}  isin={i['isin']}")
print("\n=== Existing Clearstream values ===")
for i in d['instruments']:
    if i.get('clearstream'):
        print(f"  {i['clearstream']}  isin={i['isin']}  type={i['instrument_type']}")
print("\n=== Existing maturity dates (NCDs) ===")
for i in d['instruments']:
    if i['instrument_type'] == 'NCD' and i.get('maturity_date'):
        print(f"  {i['isin']}  {i['maturity_date']}  rate={i.get('interest_rate')}")
