import json, sys

d = json.load(sys.stdin)
targets = {
    "e12dae10-5a57-4817-b79d-dfbec5348930": "AppCatalog.Read.All",
    "475ebe88-f071-4bd7-af2b-642952bd4986": "TeamworkAppSettings.Read.All"
}
for v in d.get("value", []):
    rid = v.get("appRoleId", "")
    if rid in targets:
        print(f"CONFIRMED: {targets[rid]} | created={v['createdDateTime']}")
print(f"Total app role assignments: {len(d.get('value', []))}")
