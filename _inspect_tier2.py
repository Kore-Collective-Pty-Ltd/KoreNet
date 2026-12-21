"""Read-only: for each Tier-2 (internal) spoof candidate, show what the container really runs."""
import base64
import json
import re
import subprocess

TARGETS = [
    "africa-dashboard", "crypto", "gssc", "koreledger",
    "koremesh", "korenet-cardtokenvault", "korenet-globalmesh", "korenet-koreid",
]

raw = subprocess.run(
    ["kubectl", "get", "deploy", "-n", "default", "-o", "json", "--request-timeout=60s"],
    capture_output=True, text=True, check=True,
)
items = {d["metadata"]["name"]: d for d in json.loads(raw.stdout)["items"]}

for name in TARGETS:
    d = items.get(name)
    print("=" * 78)
    if not d:
        print(f"{name}: NOT FOUND")
        continue
    c = d["spec"]["template"]["spec"]["containers"][0]
    print(f"{name}   image={c.get('image')}")
    print(f"  replicas desired={d['spec'].get('replicas')} ready={d.get('status',{}).get('readyReplicas')}")
    print(f"  livenessProbe : {json.dumps(c.get('livenessProbe'))}")
    print(f"  readinessProbe: {json.dumps(c.get('readinessProbe'))}")
    cmd = c.get("command")
    args = c.get("args")
    print(f"  command: {cmd}")
    if not args:
        print("  args   : None  -> runs the IMAGE entrypoint (may be a REAL app)")
        continue
    blob = " ".join(args)
    print(f"  args len: {len(blob)} chars")
    # decode any embedded base64 payloads so we can see the true behaviour
    for b64 in set(re.findall(r"[A-Za-z0-9+/]{60,}={0,2}", blob)):
        try:
            dec = base64.b64decode(b64).decode("utf-8", "replace")
        except Exception:
            continue
        if "socket" in dec.lower() or "HTTP/1.1" in dec:
            status = re.search(r"HTTP/1\.1 (\d{3} [A-Za-z ]+)", dec)
            body = re.search(r"\r\n\r\n(\{.*?\})", dec)
            print(f"    decoded payload -> status={status.group(1) if status else '?'} "
                  f"body={body.group(1) if body else '?'}")
