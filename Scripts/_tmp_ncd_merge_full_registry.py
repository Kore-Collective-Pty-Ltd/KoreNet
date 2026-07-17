#!/usr/bin/env python3
"""Merge missing instruments from canonical full registry into live PVC registry."""
import json
import os
import sys
import tempfile

REGISTRY_PATH = os.environ.get("REGISTRY_PATH", "/data/ncd_registry.json")
FULL_PATH = os.environ.get("FULL_REGISTRY_PATH", "/tmp/full_registry.json")


def instrument_key(inst: dict) -> str:
    return (
        (inst.get("isin") or "").strip()
        or (inst.get("instrument_kore_id") or "").strip()
        or (inst.get("ncd_id") or "").strip()
    )


def main() -> int:
    if not os.path.isfile(FULL_PATH):
        print(f"ERROR: full registry not found: {FULL_PATH}", file=sys.stderr)
        return 1
    if not os.path.isfile(REGISTRY_PATH):
        print(f"ERROR: live registry not found: {REGISTRY_PATH}", file=sys.stderr)
        return 1

    with open(REGISTRY_PATH, "r", encoding="utf-8") as fh:
        live = json.load(fh)
    with open(FULL_PATH, "r", encoding="utf-8") as fh:
        full = json.load(fh)

    if not isinstance(live, list) or not isinstance(full, list):
        print("ERROR: expected list registries", file=sys.stderr)
        return 1

    live_keys = {instrument_key(x) for x in live}
    added = []
    for inst in full:
        k = instrument_key(inst)
        if not k or k in live_keys:
            continue
        live.append(inst)
        live_keys.add(k)
        added.append(k)

    if not added:
        print(json.dumps({"ok": True, "action": "noop", "live_count": len(live), "added": 0}))
        return 0

    tmp = REGISTRY_PATH + ".merge.tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(live, fh, indent=2, default=str)
    os.replace(tmp, REGISTRY_PATH)
    print(
        json.dumps(
            {
                "ok": True,
                "action": "merged",
                "live_count": len(live),
                "added": len(added),
                "sample_added": added[:5],
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
