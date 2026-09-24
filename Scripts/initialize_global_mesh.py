#!/usr/bin/env python3
import json
from pathlib import Path
from datetime import datetime, timezone


def load(path):
    with open(path, "r") as f:
        return json.load(f)


def save(path, data):
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


def main():
    root = Path(__file__).resolve().parent.parent
    example_path = root / "docs" / "global_mesh.example.json"
    data = load(example_path)

    data["flags"]["enabled"] = True
    data["flags"]["initialized"] = True
    data["flags"]["synced"] = True
    data["flags"]["goLive"] = True

    for region in data.get("regions", []):
        region["flags"]["enabled"] = True
        region["flags"]["initialized"] = True
        region["flags"]["synced"] = True
        region["flags"]["goLive"] = True
        for node in region.get("nodes", []):
            node["flags"]["enabled"] = True
            node["flags"]["initialized"] = True
            node["flags"]["synced"] = True
        for pairing in region.get("pairings", []):
            pairing["enabled"] = True

    for p in data.get("partners", []):
        p["enabled"] = True

    data["mirrors"]["alphaOmegaEnabled"] = True
    data["mirrors"]["timelineEnabled"] = True
    data["valeBridge"]["enabled"] = True

    out_dir = root / "output"
    out_dir.mkdir(exist_ok=True)
    status = {
        "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
        "flags": data["flags"],
        "regions": {r["name"]: r["flags"] for r in data["regions"]},
        "partnersEnabled": [p["name"] for p in data["partners"] if p["enabled"]],
        "valeBridge": data["valeBridge"]["enabled"],
        "mirrors": data["mirrors"],
    }
    save(out_dir / "global_mesh_init_status.json", status)


if __name__ == "__main__":
    main()
