import json
import os
import subprocess
from collections import defaultdict

os.environ["PATH"] = (os.path.expanduser(r"~\.azure-kubectl") + ";" +
                      os.path.expanduser(r"~\.azure-kubelogin") + ";" + os.environ["PATH"])

r = subprocess.run(["kubectl", "get", "ingress", "-A", "-o", "json", "--request-timeout=120s"],
                   capture_output=True, text=True)
if r.returncode != 0:
    raise SystemExit("kubectl failed: " + r.stderr[:300])
items = json.loads(r.stdout)["items"]

host_owners = defaultdict(list)   # host -> [ns/name]
host_tls = defaultdict(set)       # host -> {secretName}
for i in items:
    ns, name = i["metadata"]["namespace"], i["metadata"]["name"]
    tls_hosts = {}
    for t in (i.get("spec", {}).get("tls") or []):
        for h in (t.get("hosts") or []):
            tls_hosts[h] = t.get("secretName")
    for rule in (i.get("spec", {}).get("rules") or []):
        h = rule.get("host")
        if not h:
            continue
        host_owners[h].append(f"{ns}/{name}")
        if h in tls_hosts:
            host_tls[h].add(tls_hosts[h])

print(f"  ingress objects : {len(items)}")
print(f"  distinct hosts  : {len(host_owners)}")

# 1. duplicate / colliding hosts
dupes = {h: o for h, o in host_owners.items() if len(o) > 1}
print(f"\n=== 1. DUPLICATE HOSTS (same host on >1 ingress) : {len(dupes)} ===")
for h, o in sorted(dupes.items(), key=lambda x: -len(x[1]))[:25]:
    print(f"    {h:<44} x{len(o)}  {', '.join(sorted(set(o)))}")

# 2. TLS coverage
no_tls = [h for h in host_owners if h not in host_tls]
multi_tls = {h: s for h, s in host_tls.items() if len(s) > 1}
print(f"\n=== 2. TLS ===")
print(f"    hosts WITHOUT any tls block : {len(no_tls)}")
for h in sorted(no_tls)[:20]:
    print(f"      {h:<44} {', '.join(sorted(set(host_owners[h])))}")
print(f"    hosts with CONFLICTING tls secrets : {len(multi_tls)}")
for h, s in list(multi_tls.items())[:10]:
    print(f"      {h:<44} {sorted(s)}")

# 3. M365 / redirect URI gap (from the earlier scan)
p = os.path.join(os.environ["TEMP"], "missing_redirect_hosts.json")
missing = json.load(open(p)) if os.path.exists(p) else []
print(f"\n=== 3. M365 SIGN-IN (AADSTS500113) ===")
print(f"    portal-auth hosts with NO redirect URI : {len(missing)}")

summary = {
    "ingressObjects": len(items),
    "distinctHosts": len(host_owners),
    "duplicateHosts": len(dupes),
    "hostsWithoutTls": len(no_tls),
    "conflictingTlsSecrets": len(multi_tls),
    "missingRedirectUris": len(missing),
}
out = os.path.join(os.environ["TEMP"], "estate_audit.json")
json.dump({"summary": summary, "duplicateHosts": dupes, "hostsWithoutTls": sorted(no_tls),
           "conflictingTls": {k: sorted(v) for k, v in multi_tls.items()},
           "missingRedirectUris": missing}, open(out, "w"), indent=2)
print(f"\n  full detail -> {out}")
print("\n  SUMMARY:", json.dumps(summary))
