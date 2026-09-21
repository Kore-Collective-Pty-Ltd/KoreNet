"""Per-domain remaining KRPT triggers, for sequencing the next waves."""
from __future__ import annotations

import collections
import json
import os
import re
import subprocess

SKIP = ("Tests", "obj", "bin", "TestResults")
CATALOG = "config/krpt/canonical-trigger-catalog.json"

files = subprocess.run(
    ["git", "ls-files", "--cached", "--others", "--exclude-standard", "*.cs"],
    capture_output=True, text=True,
).stdout.split()

implemented: set[str] = set()
pattern = re.compile(r'const string Id\s*=\s*"(KRPT\.[A-Z0-9_.]+)"')
for path in files:
    if any(s in path for s in SKIP) or not os.path.exists(path):
        continue
    with open(path, encoding="utf-8", errors="ignore") as fh:
        implemented.update(pattern.findall(fh.read()))

with open(CATALOG, encoding="utf-8") as fh:
    catalog = json.load(fh)

ids: list[tuple[str, str]] = []
for domain in catalog["domains"]:
    for trigger in domain["triggers"]:
        ids.append((domain["id"], trigger["id"]))

remaining: collections.Counter[str] = collections.Counter()
done: collections.Counter[str] = collections.Counter()
for domain, tid in ids:
    (done if tid in implemented else remaining)[domain] += 1

print(f"catalog {len(ids)} | implemented {sum(done.values())} | remaining {sum(remaining.values())}")
print(f"{'domain':<22}{'done':>6}{'left':>6}")
for domain, left in remaining.most_common():
    print(f"{domain:<22}{done[domain]:>6}{left:>6}")
