import json

d = json.load(open(r"C:\Code\KoreNetFinal\KoreNet\_diag_grants.json"))
for g in d.get("value", []):
    gid = g["id"]
    scope = g["scope"]
    ct = g["consentType"]
    print(f"id={gid}")
    print(f"  scope={scope}")
    print(f"  consentType={ct}")
