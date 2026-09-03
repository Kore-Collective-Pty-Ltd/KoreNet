"""What do OUR OWN records say about who owns account 8618159373?

Wells Fargo is asking for the account owner. Before any document is drafted, the
question is what the registry actually states - and whether any link between
Bryan Maiden and Vector Zulu LLC is recorded anywhere.
"""

import json
import re

ACCOUNT = "8618159373"

with open("_full_ncd_registry.json", "r", encoding="utf-8") as fh:
    data = json.load(fh)

records = data if isinstance(data, list) else data.get("records", data)
if isinstance(records, dict):
    records = list(records.values())

hits = [r for r in records if ACCOUNT in json.dumps(r)]
print(f"records for account {ACCOUNT}: {len(hits)}\n")
print("=== OWNERSHIP AS RECORDED ===")
fields = [
    "beneficiary_account_name",
    "beneficiary_account_number",
    "beneficiary_account_type",
    "beneficiary_name",
    "beneficiary_bank",
    "holder_reg_number",
    "holder_contact_person",
    "holder_contact_email",
    "holder_contact_phone",
    "holder_address",
]
for i, rec in enumerate(hits, 1):
    print(f"\n-- record {i} --")
    for f in fields:
        if f in rec:
            print(f"  {f:<28} {rec[f]}")

# Is Bryan Maiden named anywhere in these records at all?
print("\n\n=== IS 'MAIDEN' NAMED IN THESE RECORDS? ===")
found_any = False
for i, rec in enumerate(hits, 1):
    blob = json.dumps(rec)
    for m in re.finditer(r'"([^"]*)"\s*:\s*"([^"]*maiden[^"]*)"', blob, re.I):
        print(f"  record {i}: {m.group(1)} = {m.group(2)}")
        found_any = True
if not found_any:
    print("  NOT NAMED ANYWHERE in the records for this account.")

# Any Vector Zulu <-> Maiden link elsewhere in the registry?
print("\n=== ANY record naming BOTH 'Vector Zulu' AND 'Maiden'? ===")
both = [
    r
    for r in records
    if re.search(r"vector\s*zulu", json.dumps(r), re.I)
    and re.search(r"maiden", json.dumps(r), re.I)
]
print(f"  {len(both)} record(s)")
for r in both[:3]:
    print(f"    ncd_id={r.get('ncd_id')} acct={r.get('beneficiary_account_number')}")
