"""Dump one KRPT domain's triggers verbatim from the canonical catalog."""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent
CATALOG = ROOT / "config" / "krpt" / "canonical-trigger-catalog.json"

want = sys.argv[1].upper()
catalog = json.loads(CATALOG.read_text(encoding="utf-8"))

for dom in catalog["domains"]:
    name = (dom.get("name") or dom.get("domain") or dom.get("id") or "").upper()
    if name != want:
        continue
    print(f"domain keys: {sorted(dom.keys())}")
    for k, v in dom.items():
        if k != "triggers":
            print(f"  {k}: {v}")
    print(f"triggers: {len(dom['triggers'])}")
    for t in dom["triggers"]:
        print("")
        for k, v in t.items():
            print(f"  {k}: {v}")
    break
else:
    print(f"domain {want} not found")
