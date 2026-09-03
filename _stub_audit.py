#!/usr/bin/env python3
"""Audit tracked production code for genuine unimplemented surfaces (not docs/tests/comments)."""
import re
import subprocess
from collections import defaultdict

SKIP = re.compile(
    r"(^|/)(node_modules|dist|build|bin|obj|\.venv|venv|__pycache__)/|"
    r"(\.md|\.json|\.lock|\.txt|\.csv|\.svg|\.png|\.map)$|"
    r"(^|/)tests?/|test_|_test\.|\.test\.|\.spec\.",
    re.I,
)

# Signals that a callable/endpoint genuinely has no implementation.
HARD = [
    (re.compile(r"raise\s+NotImplementedError"), "NotImplementedError"),
    (re.compile(r"throw new Error\(\s*['\"`][^'\"`]*not implemented", re.I), "throw not-implemented"),
    (re.compile(r"NotImplementedException"), "NotImplementedException"),
    (re.compile(r"status_code\s*=\s*501|HttpStatusCode\.NotImplemented|\bres\.status\(501\)"), "HTTP 501"),
    (re.compile(r"TODO:\s*implement|FIXME:\s*implement", re.I), "TODO: implement"),
]

files = subprocess.run(["git", "ls-files"], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.splitlines()
hits = defaultdict(list)
for f in files:
    if SKIP.search(f) or not f.endswith((".py", ".ts", ".js", ".cs")):
        continue
    try:
        text = open(f, encoding="utf-8", errors="replace").read()
    except OSError:
        continue
    for i, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if s.startswith(("#", "//", "*", '"""', "'''")):
            continue
        for pat, label in HARD:
            if pat.search(line):
                hits[label].append((f, i, s[:100]))
                break

total = sum(len(v) for v in hits.values())
print(f"=== genuine unimplemented surfaces: {total} ===")
for label, rows in sorted(hits.items(), key=lambda kv: -len(kv[1])):
    print(f"\n  [{label}] {len(rows)}")
    by_file = defaultdict(int)
    for f, _, _ in rows:
        by_file[f] += 1
    for f, n in sorted(by_file.items(), key=lambda kv: -kv[1])[:14]:
        print(f"    {n:3}  {f}")
