"""Scan staged context csproj files for content linked from outside the project closure,
resolving each to a repo-relative path and reporting ones missing from the staged context."""
import os
import re
import sys

root = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
ctx = os.path.join(root, "_kapi-ctx")

missing = {}
for dirpath, dirnames, filenames in os.walk(ctx):
    dirnames[:] = [d for d in dirnames if d not in ("bin", "obj")]
    for f in filenames:
        if not f.endswith(".csproj"):
            continue
        p = os.path.join(dirpath, f)
        txt = open(p, encoding="utf-8", errors="replace").read()
        for m in re.finditer(r'(?:Include|Update)="((?:\.\.\\|\.\./)[^"]+)"', txt):
            rel = m.group(1).replace("\\", "/")
            if "*" in rel:
                # wildcard link — resolve the non-wildcard prefix directory
                prefix = rel.split("*")[0].rsplit("/", 1)[0]
                target = os.path.normpath(os.path.join(dirpath, prefix.replace("/", os.sep)))
                if not os.path.exists(target):
                    missing.setdefault(os.path.relpath(target, ctx), set()).add(
                        os.path.relpath(p, ctx) + " :: " + rel[:80])
                continue
            target = os.path.normpath(os.path.join(dirpath, rel.replace("/", os.sep)))
            if not os.path.exists(target):
                missing.setdefault(os.path.relpath(target, ctx), set()).add(
                    os.path.relpath(p, ctx) + " :: " + rel[:80])

for t in sorted(missing):
    print(t)
    for src in sorted(missing[t])[:3]:
        print("    ", src)
print(len(missing), "missing linked paths")
