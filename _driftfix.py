#!/usr/bin/env python3
"""Fix the PEP 668 failure in cluster-drift-check.yml via git-plumbing (contamination-safe)."""
import os
import subprocess

PATH = ".github/workflows/cluster-drift-check.yml"
OLD = "        run: python3 -m pip install --quiet --user pyyaml"
# --user keeps this out of the OS-managed site-packages; the marker override is only needed for PEP 668.
NEW = (
    '        run: python3 -c "import yaml" 2>/dev/null || '
    "python3 -m pip install --quiet --user --break-system-packages pyyaml"
)


def sh(args, **kw):
    r = subprocess.run(args, capture_output=True, **kw)
    if r.returncode != 0:
        raise SystemExit(f"{' '.join(args)} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


raw = sh(["git", "show", f"origin/main:{PATH}"])
nl = "\r\n" if b"\r\n" in raw else "\n"
text = raw.decode("utf-8")
if OLD not in text:
    raise SystemExit("anchor line not found - main may have changed")
text = text.replace(OLD, NEW, 1)
assert text.count("--break-system-packages") == 1

sha = sh(["git", "-c", "core.autocrlf=false", "hash-object", "-w", "--stdin"], input=text.encode("utf-8")).decode().strip()
print(f"  blob {sha[:12]}")

idx = os.path.join(os.environ.get("TEMP", "/tmp"), "kn-driftfix.index")
if os.path.exists(idx):
    os.remove(idx)
env = dict(os.environ, GIT_INDEX_FILE=idx)
sh(["git", "read-tree", "origin/main"], env=env)
sh(["git", "update-index", "--add", "--cacheinfo", f"100644,{sha},{PATH}"], env=env)
tree = sh(["git", "write-tree"], env=env).decode().strip()

msg = (
    "fix(ci): drift check failed on PEP 668 externally-managed-environment\n\n"
    "The first scheduled run of cluster-drift-check (#6060) failed at the Install\n"
    "PyYAML step, not on drift. The self-hosted runner is Debian/python3.12, where\n"
    "`pip install --user` is refused by PEP 668 with externally-managed-environment.\n"
    "Azure OIDC login, aks-set-context and kubelogin all succeeded, so the detector\n"
    "never got to run and the three known findings were never reported.\n\n"
    "Skip the install when PyYAML is already importable, and otherwise keep it in the\n"
    "runner user's site-packages (--user) while overriding only the PEP 668 marker.\n"
    "The OS-managed site-packages is left untouched, which matters on a shared runner."
)
aenv = dict(
    os.environ,
    GIT_AUTHOR_NAME="Copilot Prime", GIT_AUTHOR_EMAIL="copilot-prime@korenet.cloud",
    GIT_COMMITTER_NAME="Copilot Prime", GIT_COMMITTER_EMAIL="copilot-prime@korenet.cloud",
)
commit = sh(["git", "commit-tree", tree, "-p", "origin/main", "-m", msg], env=aenv).decode().strip()
print(f"COMMIT={commit}")
