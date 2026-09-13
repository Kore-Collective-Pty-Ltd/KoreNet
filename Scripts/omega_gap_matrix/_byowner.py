import json

m = json.load(open("docs/omega-gap-matrix/06_OMEGA_GAP_MATRIX.json"))
rows = [g for g in m["gaps"] if g["state"] != "CLOSED"]

for owner in ("ENGINEERING", "OPERATOR", "HUMAN", "EXTERNAL"):
    sel = [g for g in rows if g["owner"] == owner]
    print(f"\n=== {owner}  ({len(sel)}) ===")
    for g in sorted(sel, key=lambda x: (x["severity"], x["wave"])):
        print(f"  {g['id']:<10} {g['severity']} w{g['wave']} {g['complexity']:<9} {g['title'][:74]}")
