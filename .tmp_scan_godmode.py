"""Scan for bypass/error paths that still increment a completion counter."""

import json
import re
import subprocess

RUN = dict(capture_output=True, text=True, check=True, encoding="utf-8", errors="replace")

files = subprocess.run(
    ["git", "grep", "-l", "BYPASSED_GODMODE", "origin/main", "--", "*.cs"], **RUN
).stdout.split()

INC = re.compile(r"\b(\w*[Cc]ompleted\w*|\w*[Ss]uccess\w*)\s*\+\+")
MARK = re.compile(r"BYPASSED_GODMODE|:ERROR|:BYPASSED")

hits = {}
for ref in files:
    path = ref.split(":", 1)[1]
    src = subprocess.run(["git", "show", ref], **RUN).stdout
    lines = src.splitlines()
    found = []
    for i, line in enumerate(lines):
        if not MARK.search(line):
            continue
        # look at the marker line plus the next 3 lines for a completion increment
        window = "\n".join(lines[i : i + 4])
        m = INC.search(window)
        if m:
            found.append({"line": i + 1, "counter": m.group(1), "text": line.strip()[:90]})
    if found:
        hits[path] = found

print(json.dumps({
    "filesScanned": len(files),
    "filesWithDefect": len(hits),
    "totalSites": sum(len(v) for v in hits.values()),
    "counters": sorted({s["counter"] for v in hits.values() for s in v}),
}, indent=2))

with open(".tmp_godmode_sites.json", "w", encoding="utf-8") as fh:
    json.dump(hits, fh, indent=2)
