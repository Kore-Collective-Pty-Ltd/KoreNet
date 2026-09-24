"""Classify spoof workloads by what they actually claim: fake 200 vs honest 503."""
import base64
import json
import re
import subprocess

items = json.loads(subprocess.run(
    ["kubectl", "get", "deploy", "-A", "-o", "json", "--request-timeout=90s"],
    capture_output=True, text=True, check=True).stdout)["items"]

fake200, honest503, unknown = [], [], []
for d in items:
    sp = d["spec"]["template"]["spec"]
    for c in sp["containers"]:
        blob = json.dumps(c)
        if not any(s in blob for s in ("aW1wb3J0IHNvY2tldD", "dXNlIElPOjpTb2NrZXQ", "nc -l")):
            continue
        # decode embedded payloads to read the status line the responder actually returns
        status = None
        for b64 in re.findall(r"[A-Za-z0-9+/]{60,}={0,2}", blob):
            try:
                dec = base64.b64decode(b64).decode("utf-8", "replace")
            except Exception:
                continue
            m = re.search(r"HTTP/1\.1 (\d{3})", dec)
            if m:
                status = m.group(1)
                break
        if status is None and "200 OK" in blob:
            status = "200"
        rec = (d["metadata"]["namespace"], d["metadata"]["name"], c["name"],
               d.get("status", {}).get("readyReplicas") or 0)
        if status == "200":
            fake200.append(rec)
        elif status == "503":
            honest503.append(rec)
        else:
            unknown.append(rec + (status,))
        break

print(f"=== STILL CLAIMING FAKE 200 OK — {len(fake200)} ===")
for ns, n, cn, r in sorted(fake200):
    print(f"  {ns}/{n}  ready={r}")
print(f"\n=== converted to honest 503 — {len(honest503)} ===")
print("  " + ", ".join(sorted(n for _, n, _, _ in honest503)))
if unknown:
    print(f"\n=== undetermined — {len(unknown)} ===")
    for row in sorted(unknown):
        print(f"  {row[0]}/{row[1]} status={row[4]}")
print(f"\ntotal responder workloads = {len(fake200)+len(honest503)+len(unknown)}")
