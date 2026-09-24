#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path

CANONICAL_RELATIVE_PATH = Path("services/shared/apex_elite_control_plane.py")
LEGACY_TOPIC = "apex-elite-events"
CANONICAL_TOPIC = "control-plane-events"


def generated_paths(repo_root: Path) -> list[Path]:
    canonical = (repo_root / CANONICAL_RELATIVE_PATH).resolve()
    return sorted(
        path
        for path in (repo_root / "services").glob("*/apex_elite_control_plane.py")
        if path.resolve() != canonical
    )


def canonical_payload(repo_root: Path) -> bytes:
    payload = (repo_root / CANONICAL_RELATIVE_PATH).read_bytes()
    if LEGACY_TOPIC.encode() in payload:
        raise ValueError(f"canonical module still references {LEGACY_TOPIC}")
    if CANONICAL_TOPIC.encode() not in payload:
        raise ValueError(f"canonical module does not reference {CANONICAL_TOPIC}")
    return payload


def synchronize(repo_root: Path, check: bool) -> dict[str, object]:
    payload = canonical_payload(repo_root)
    paths = generated_paths(repo_root)
    drift = [path for path in paths if path.read_bytes() != payload]
    if not check:
        for path in drift:
            path.write_bytes(payload)
    result = {
        "canonical": CANONICAL_RELATIVE_PATH.as_posix(),
        "generated": len(paths),
        "drift": [path.relative_to(repo_root).as_posix() for path in drift],
        "mode": "check" if check else "write",
    }
    if check and drift:
        raise ValueError(json.dumps(result, sort_keys=True))
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--repo-root", type=Path, default=Path(__file__).resolve().parents[1]
    )
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    print(json.dumps(synchronize(args.repo_root.resolve(), args.check), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
