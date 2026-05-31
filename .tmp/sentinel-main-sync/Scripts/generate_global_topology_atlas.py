#!/usr/bin/env python3
"""Generate KoreNet global topology atlas PNGs (world + per-continent)."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from korenet_infrastructure.sovereign.global_topology_atlas import (  # noqa: E402
    DEFAULT_ATLAS_DIR,
    render_full_atlas,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Render global sovereign topology atlas images.")
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=DEFAULT_ATLAS_DIR,
        help=f"Output directory (default: {DEFAULT_ATLAS_DIR})",
    )
    parser.add_argument(
        "--mesh",
        type=Path,
        default=None,
        help="Optional regional-edge-routes.json path",
    )
    parser.add_argument(
        "--coffee-table-quality",
        action="store_true",
        help="2x resolution, navy/gold institutional styling, crest header",
    )
    parser.add_argument(
        "--live-stack",
        action="store_true",
        help="Resolve live unified balances onto mesh nodes",
    )
    parser.add_argument("--correlation-id", default="SOV-MESH-ATLAS")
    args = parser.parse_args()
    results = render_full_atlas(
        args.out_dir,
        mesh_path=args.mesh,
        coffee_table_quality=args.coffee_table_quality,
        use_live=args.live_stack,
        correlation_id=args.correlation_id,
    )
    print("KoreNet topology atlas generated:")
    for key, path in sorted(results.items()):
        print(f"  {key}: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
