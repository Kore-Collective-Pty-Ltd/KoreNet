import json
import os
import subprocess

FG = r"C:\Code\_fleetgen\MSTeamsNotification.Module\TeamsAgentManifests"
REL = "MSTeamsNotification.Module/TeamsAgentManifests"


def stats(path):
    j = json.load(open(path, encoding="utf-8-sig"))
    if "openapi" in os.path.basename(path):
        ops = sum(1 for x in j.get("paths", {}).values() for k in x if k.lower() in ("get", "post", "put", "patch", "delete"))
        return f"ops={ops} security={j.get('security')} schemes={list(j['components']['securitySchemes'])}"
    return f"functions={len(j.get('functions', []))} auth={[r.get('auth', {}).get('type') for r in j.get('runtimes', [])]}"


print("=== _fleetgen SOURCE templates (produced the published 64-fn package) ===")
for n in ["korenet-tools-openapi.json", "korenet-tools-plugin.json"]:
    p = os.path.join(FG, n)
    print(f"  {n:<28} {stats(p) if os.path.exists(p) else 'MISSING'}")

print("\n=== korenetnew worktree templates (now staged from main+fix) ===")
for n in ["korenet-tools-openapi.json", "korenet-tools-plugin.json"]:
    print(f"  {n:<28} {stats(os.path.join(REL, n))}")

print("\n=== is _fleetgen a git repo, and where is it relative to main? ===")
r = subprocess.run(["git", "-C", r"C:\Code\_fleetgen", "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True)
print("  branch:", r.stdout.decode().strip() or r.stderr.decode().strip()[:80])
r = subprocess.run(["git", "-C", r"C:\Code\_fleetgen", "log", "-1", "--format=%H %cs %s"], capture_output=True)
print("  head  :", r.stdout.decode().strip()[:120])
r = subprocess.run(["git", "-C", r"C:\Code\_fleetgen", "status", "--porcelain", "--", REL], capture_output=True)
mods = [l for l in r.stdout.decode().splitlines() if l.strip()]
print(f"  uncommitted changes under {REL}: {len(mods)}")
for m in mods[:6]:
    print("    ", m)
