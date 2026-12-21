import json
import subprocess
import os
import shutil

FILES = [
    "MSTeamsNotification.Module/TeamsAgentManifests/korenet-tools-openapi.json",
    "MSTeamsNotification.Module/TeamsAgentManifests/korenet-tools-plugin.json",
]
BACKUP = os.path.join(os.environ["TEMP"], "m365_template_backup")
os.makedirs(BACKUP, exist_ok=True)


def at(ref, path):
    r = subprocess.run(["git", "show", f"{ref}:{path}"], capture_output=True)
    return json.loads(r.stdout.decode("utf-8-sig")) if r.returncode == 0 else None


print("=== template drift: worktree vs origin/main ===")
for p in FILES:
    w = json.load(open(p, encoding="utf-8-sig"))
    m = at("origin/main", p)
    if "openapi" in p:
        wo = sum(1 for x in w.get("paths", {}).values() for k in x if k.lower() in ("get", "post", "put", "patch", "delete"))
        mo = sum(1 for x in m.get("paths", {}).values() for k in x if k.lower() in ("get", "post", "put", "patch", "delete"))
        uniq = sorted(set(w.get("paths", {})) - set(m.get("paths", {})))
        print(f"  {os.path.basename(p):<28} worktree ops={wo:<4} main ops={mo:<4} unique-to-worktree={len(uniq)}")
    else:
        wf = len(w.get("functions", []))
        mf = len(m.get("functions", []))
        uniq = sorted({f["name"] for f in w.get("functions", [])} - {f["name"] for f in m.get("functions", [])})
        print(f"  {os.path.basename(p):<28} worktree fns={wf:<4} main fns={mf:<4} unique-to-worktree={len(uniq)}")
    if uniq:
        print("      UNIQUE (would be lost):", uniq[:10])

print("\n=== staging origin/main + the auth fix into the worktree templates ===")
for p in FILES:
    shutil.copy2(p, os.path.join(BACKUP, os.path.basename(p)))
subprocess.run(["git", "checkout", "fix/m365-tools-vault-auth", "--"] + FILES, check=True)
print(f"  backed up originals -> {BACKUP}")

for p in FILES:
    j = json.load(open(p, encoding="utf-8-sig"))
    if "openapi" in p:
        ops = sum(1 for x in j.get("paths", {}).values() for k in x if k.lower() in ("get", "post", "put", "patch", "delete"))
        print(f"  {os.path.basename(p):<28} ops={ops} security={j.get('security')} schemes={list(j['components']['securitySchemes'])}")
    else:
        print(f"  {os.path.basename(p):<28} functions={len(j.get('functions', []))} runtime_auth={[r.get('auth', {}).get('type') for r in j.get('runtimes', [])]}")
