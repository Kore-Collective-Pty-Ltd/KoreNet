import difflib
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

A = r"C:\Code\korenetnew\MSTeamsNotification.Module\Build-AgentManifests.ps1"
B = r"C:\Code\_fleetgen\MSTeamsNotification.Module\Build-AgentManifests.ps1"

al = open(A, encoding="utf-8", errors="replace").read().splitlines()
bl = open(B, encoding="utf-8", errors="replace").read().splitlines()

diff = list(difflib.unified_diff(al, bl, "korenetnew", "_fleetgen", n=3, lineterm=""))
hunks, cur = [], []
for d in diff[2:]:
    if d.startswith("@@"):
        if cur:
            hunks.append(cur)
        cur = [d]
    elif cur:
        cur.append(d)
if cur:
    hunks.append(cur)

print(f"  total hunks: {len(hunks)}\n")
for i, h in enumerate(hunks):
    # skip the big RequiredPluginFunctions deletion already seen
    if any("RequiredPluginFunctions = @(" in l for l in h):
        print(f"  --- hunk {i + 1}: (the 37-line $RequiredPluginFunctions deletion, already shown) ---\n")
        continue
    print(f"  --- hunk {i + 1} ---")
    for l in h[:34]:
        print("   ", l[:160])
    print()
