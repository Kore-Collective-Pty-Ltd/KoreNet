"""Compute the transitive ProjectReference closure for the escrow build context."""
import re
import subprocess
import posixpath

SEED = [
    "Escrow.Module/Escrow.Module.csproj",
    "Common.Fabric/Common.Fabric.csproj",
    "Fabric.Data/Fabric.Data.csproj",
    "KoreNet.Common/KoreNet.Common.csproj",
]


def show(path):
    r = subprocess.run(
        ["git", "show", f"origin/main:{path}"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    return r.stdout if r.returncode == 0 else None


seen, queue, missing = set(), list(SEED), []
while queue:
    proj = queue.pop(0)
    if proj in seen:
        continue
    seen.add(proj)
    body = show(proj)
    if body is None:
        missing.append(proj)
        continue
    for inc in re.findall(r'ProjectReference\s+Include="([^"]+)"', body):
        ref = posixpath.normpath(posixpath.join(posixpath.dirname(proj), inc.replace("\\", "/")))
        if ref not in seen:
            queue.append(ref)

dirs = sorted({posixpath.dirname(p) for p in seen})
print("=== transitive closure: %d projects ===" % len(seen))
for p in sorted(seen):
    print("   " + p)
print()
print("=== directories to stage ===")
for d in dirs:
    print("   " + d)
print()
print("=== missing (referenced but not in origin/main) ===")
print("   none" if not missing else "\n".join("   " + m for m in missing))
