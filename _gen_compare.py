import hashlib
import os

A = r"C:\Code\korenetnew\MSTeamsNotification.Module\Build-AgentManifests.ps1"
B = r"C:\Code\_fleetgen\MSTeamsNotification.Module\Build-AgentManifests.ps1"

for p in (A, B):
    if not os.path.exists(p):
        print(f"  MISSING {p}")
        continue
    raw = open(p, "rb").read()
    print(f"  {p}")
    print(f"     sha256={hashlib.sha256(raw).hexdigest()[:16]}  bytes={len(raw)}  mtime={os.path.getmtime(p):.0f}")

if os.path.exists(A) and os.path.exists(B):
    a = open(A, "rb").read()
    b = open(B, "rb").read()
    print(f"\n  identical: {a == b}")
    if a != b:
        import difflib
        al = a.decode("utf-8", "replace").splitlines()
        bl = b.decode("utf-8", "replace").splitlines()
        print(f"  korenetnew lines={len(al)}  _fleetgen lines={len(bl)}")
        diff = list(difflib.unified_diff(al, bl, "korenetnew", "_fleetgen", n=0, lineterm=""))
        print(f"  diff hunks: {sum(1 for d in diff if d.startswith('@@'))}")
        for d in diff[:40]:
            print("   ", d[:150])
