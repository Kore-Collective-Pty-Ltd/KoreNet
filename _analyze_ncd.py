import json

with open(r'C:\Code\KoreNetFinal\KoreNet\corporate_ncds_pdf_20260524_180911\corporate_ncds_por_annex_20260524_180911.json') as f:
    d = json.load(f)

print(f"Instruments: {d['total_instruments']}")
print(f"Total USD: {d['total_usd_equivalent']:,.2f}")
missing_ncd_id = sum(1 for i in d['instruments'] if not i.get('ncd_id'))
missing_clearstream = sum(1 for i in d['instruments'] if not i.get('clearstream'))
missing_maturity = sum(1 for i in d['instruments'] if not i.get('maturity_date'))
types = {}
for i in d['instruments']:
    t = i.get('instrument_type', 'UNKNOWN')
    types[t] = types.get(t, 0) + 1
print(f"Missing ncd_id: {missing_ncd_id}/{d['total_instruments']}")
print(f"Missing clearstream: {missing_clearstream}/{d['total_instruments']}")
print(f"Missing maturity: {missing_maturity}/{d['total_instruments']}")
print(f"Types: {types}")
print(f"Currencies: {list(d['total_by_currency'].keys())}")
# First 3 instruments
for i in d['instruments'][:3]:
    print(f"  {i['isin']} {i['instrument_type']} {i['holder']} {i['currency']} {i['principal']:,.0f}")
