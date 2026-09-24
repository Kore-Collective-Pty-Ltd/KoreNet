#!/usr/bin/env python3
"""
Parallel HTTP/HTTPS probe for all korenet.cloud endpoints via direct IP.
Uses threadpool for fast concurrent probing.
"""
import subprocess, json, ssl, socket, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed

KUBECTL = r"C:\Users\BryanMaiden\kubectl.exe"
IP = "172.191.98.135"

def get_ingress_hosts(namespace):
    r = subprocess.run([KUBECTL, "get", "ingress", "-n", namespace, "-o", "json"],
                       capture_output=True, text=True)
    try:
        data = json.loads(r.stdout)
    except:
        return []
    hosts = set()
    for ing in data.get("items", []):
        for rule in ing.get("spec", {}).get("rules", []):
            h = rule.get("host", "")
            if h and ("korenet.cloud" in h or "korenet.vip" in h):
                hosts.add(h)
    return sorted(hosts)

def probe(fqdn):
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    
    # Override DNS resolution by using IP directly with Host header
    url = f"https://{IP}/"
    req = urllib.request.Request(url, headers={"Host": fqdn})
    try:
        with urllib.request.urlopen(req, context=ctx, timeout=6) as resp:
            return fqdn, resp.status, ""
    except urllib.error.HTTPError as e:
        return fqdn, e.code, ""
    except Exception as e:
        return fqdn, 0, str(e)[:60]

print(f"[*] Collecting hosts from default and korenet namespaces...")
hosts = set()
for ns in ["default", "korenet"]:
    h = get_ingress_hosts(ns)
    hosts.update(h)
    print(f"  {ns}: {len(h)} hosts")

hosts = sorted(hosts)
print(f"[*] Total unique hosts: {len(hosts)}")
print(f"[*] Probing with 20 threads...\n")

results = {}
with ThreadPoolExecutor(max_workers=20) as ex:
    futs = {ex.submit(probe, h): h for h in hosts}
    done = 0
    for f in as_completed(futs):
        fqdn, code, err = f.result()
        results[fqdn] = (code, err)
        done += 1
        if done % 20 == 0:
            print(f"  ... {done}/{len(hosts)} done")

passed = [(h, c, e) for h, (c, e) in sorted(results.items()) if 200 <= c < 400]
failed = [(h, c, e) for h, (c, e) in sorted(results.items()) if not (200 <= c < 400)]

print(f"\n=== RESULTS: {len(passed)} PASS / {len(failed)} FAIL ===\n")

if failed:
    print("FAILURES:")
    for h, c, e in sorted(failed, key=lambda x: x[1]):
        print(f"  [{c:3d}] {h}  {e}")

print(f"\nPASSED ({len(passed)}):")
for h, c, e in passed:
    print(f"  [ {c}] {h}")

print("\nPROBE COMPLETE")
