"""Classify the 322 defect sites to confirm a single mechanical shape."""

import collections
import json
import re

with open(".tmp_godmode_sites.json", encoding="utf-8") as fh:
    hits = json.load(fh)

marker = collections.Counter()
per_file = collections.Counter()
for path, sites in hits.items():
    per_file[len(sites)] += 1
    for s in sites:
        m = re.search(r'"([A-Z0-9_]+:[A-Z_]+)"', s["text"])
        marker[m.group(1).split(":")[1] if m else "OTHER:" + s["text"][:40]] += 1

print(json.dumps({
    "sitesByMarkerSuffix": marker.most_common(),
    "filesBySiteCount": sorted(per_file.items()),
}, indent=2))
