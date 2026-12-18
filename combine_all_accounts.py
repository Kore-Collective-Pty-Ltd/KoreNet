#!/usr/bin/env python3
import json

with open('investec_registration_results_20251117_085331.json', 'r') as f:
    original_7 = json.load(f)

with open('investec_all_new_accounts_results_20251117_095252.json', 'r') as f:
    new_26 = json.load(f)

all_accounts = original_7 + new_26

print(f"Original 7: {len(original_7)}, New 26: {len(new_26)}, Total: {len(all_accounts)}")

with open('all_38_investec_accounts_combined.json', 'w') as f:
    json.dump(all_accounts, f, indent=2)

print("Saved to: all_38_investec_accounts_combined.json")
