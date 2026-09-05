#!/usr/bin/env python3
import json
from pathlib import Path


def main():
    root = Path(__file__).resolve().parent.parent
    status_path = root / "output" / "global_mesh_init_status.json"
    if not status_path.exists():
        print("Status file not found. Run Scripts/initialize_global_mesh.py first.")
        return
    with open(status_path, "r") as f:
        status = json.load(f)
    print("Global Mesh Status")
    print(f"Timestamp: {status.get('timestamp')}")
    f = status.get("flags", {})
    print(
        f"Global Flags: enabled={f.get('enabled')} initialized={f.get('initialized')} synced={f.get('synced')} goLive={f.get('goLive')}"
    )
    print("Regions:")
    for name, rflags in status.get("regions", {}).items():
        print(
            f"- {name}: enabled={rflags.get('enabled')} initialized={rflags.get('initialized')} synced={rflags.get('synced')} goLive={rflags.get('goLive')}"
        )
    print("Partners Enabled:")
    for p in status.get("partnersEnabled", []):
        print(f"- {p}")
    print(f"Vale Bridge Enabled: {status.get('valeBridge')}")
    m = status.get("mirrors", {})
    print(
        f"Mirrors: alphaOmega={m.get('alphaOmegaEnabled')} timeline={m.get('timelineEnabled')}"
    )


if __name__ == "__main__":
    main()
