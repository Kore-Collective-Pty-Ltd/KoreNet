import json, re, subprocess, sys

allowed = ("korenet.cloud", "korecollective.co.za", "korenet.vip", "korechain.cloud")
skip = ("microsoft", "azure", "github", "localhost", "cluster.local", "office.com", "windows.net")
pat = re.compile(r"https?://[a-zA-Z0-9._-]+\.[a-zA-Z]{2,}")

raw = subprocess.check_output(["kubectl", "get", "deploy,sts", "-A", "-o", "json"], text=True)
data = json.loads(raw)
found = {}
for item in data.get("items", []):
    ns = item["metadata"]["namespace"]
    name = item["metadata"]["name"]
    for c in item.get("spec", {}).get("template", {}).get("spec", {}).get("containers", []):
        for e in c.get("env", []):
            v = str(e.get("value", ""))
            for m in pat.findall(v):
                host = m.split("://", 1)[1].split("/")[0].lower()
                if any(host == a or host.endswith("." + a) for a in allowed):
                    continue
                if any(s in host for s in skip):
                    continue
                if "kore" in host or host.endswith(".io"):
                    found.setdefault(host, set()).add(f"{ns}/{name} {e.get('name')}={v[:100]}")

print("=== LIVE CLUSTER NON-CANONICAL KORE/IO URLS ===")
for h in sorted(found):
    print(f"\n{h}")
    for line in sorted(found[h])[:5]:
        print(f"  {line}")
    if len(found[h]) > 5:
        print(f"  ... +{len(found[h])-5} more")
