import sys
sys.path.insert(0, '.')
from nostro_settlement_routing import (
    SA_NOSTRO_ACCOUNTS, SA_VOSTRO_ACCOUNTS,
    INTERNATIONAL_NOSTRO_ACCOUNTS, SETTLEMENT_ROUTING,
    get_settlement_source
)

print(f"SA Nostro accounts:       {len(SA_NOSTRO_ACCOUNTS)}")
print(f"SA Vostro accounts:       {len(SA_VOSTRO_ACCOUNTS)}")
print(f"International Nostro:     {len(INTERNATIONAL_NOSTRO_ACCOUNTS)}")
total = len(SA_NOSTRO_ACCOUNTS) + len(SA_VOSTRO_ACCOUNTS) + len(INTERNATIONAL_NOSTRO_ACCOUNTS)
print(f"Total unique accounts:    {total}")
print(f"Routing table entries:    {len(SETTLEMENT_ROUTING)}")
print()

critical = [
    ("ZAR","DOMESTIC"), ("ZAR","RTGS"), ("ZAR","EFT"), ("ZAR","CROSSBORDER"), ("ZAR","SWIFT"),
    ("USD","INTERNATIONAL"), ("USD","SWIFT"), ("USD","FEDWIRE"), ("USD","ACH"),
    ("EUR","INTERNATIONAL"), ("EUR","SWIFT"), ("EUR","TARGET2"), ("EUR","SEPA"),
    ("GBP","INTERNATIONAL"), ("GBP","CHAPS"), ("GBP","FASTER_PAYMENTS"),
    ("CHF","INTERNATIONAL"), ("CHF","SIC"),
    ("AUD","INTERNATIONAL"),
    ("HKD","INTERNATIONAL"),
    ("CNY","OFFSHORE"),
    ("PHP","INTERNATIONAL"),
]

print("Critical route verification:")
ok = 0; fail = 0
for ccy, corridor in critical:
    try:
        acc = get_settlement_source(ccy, corridor)
        vid = acc["vault_id"]
        bank = acc["bank_name"]
        print(f"  OK  ({ccy:3}, {corridor:16}) -> {vid:45} | {bank}")
        ok += 1
    except Exception as e:
        print(f"  FAIL ({ccy}, {corridor}): {e}")
        fail += 1

print()
print(f"Routing validation: {ok} OK, {fail} FAIL")
print()

# Citibank ZAR golden rule
zar_keys = [v for (c, _), v in SETTLEMENT_ROUTING.items() if c == "ZAR"]
citi_zar = [k for k in zar_keys if "CITIBANK" in k]
if citi_zar:
    print(f"VIOLATION: Citibank used for ZAR: {citi_zar}")
else:
    print("Citibank ZAR rule: COMPLIANT (no ZAR routes via Citibank)")

# Failgate passed (module imported successfully)
print("Failgate _validate_routing_table(): PASSED (module loaded without error)")
print()

# Print all routing entries grouped by currency
from collections import defaultdict
by_ccy = defaultdict(list)
for (ccy, corridor), key in sorted(SETTLEMENT_ROUTING.items()):
    acc = SA_NOSTRO_ACCOUNTS.get(key) or SA_VOSTRO_ACCOUNTS.get(key) or INTERNATIONAL_NOSTRO_ACCOUNTS.get(key)
    bank = acc["bank_name"] if acc else "UNKNOWN"
    by_ccy[ccy].append((corridor, key, bank))

print("Full routing table:")
for ccy in sorted(by_ccy):
    print(f"\n  {ccy}:")
    for corridor, key, bank in sorted(by_ccy[ccy]):
        print(f"    {corridor:20} -> {key:35} ({bank})")
