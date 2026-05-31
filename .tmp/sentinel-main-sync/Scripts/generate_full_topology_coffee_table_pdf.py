#!/usr/bin/env python3
"""Coffee-table mesh atlas (global + per-continent) with live balances, no certificates."""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DEFAULT_OUT = REPO / "deployments" / "sovereign_evidence" / "topology_coffee_table_live_mesh"
DEFAULT_MESH = DEFAULT_OUT / "mesh_atlas"


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Coffee-table mesh atlas PDF: 1 global + 1 per continent, live balances, no certs."
    )
    parser.add_argument("--output-dir", default=str(DEFAULT_OUT))
    parser.add_argument("--correlation-id", default="SOV-MESH-COFFEE-ATLAS")
    parser.add_argument("--skip-mesh-render", action="store_true")
    args = parser.parse_args()

    out = Path(args.output_dir)
    mesh = out / "mesh_atlas"

    coffee = [
        sys.executable,
        str(REPO / "Scripts" / "generate_sealed_banks_topology_coffee_table_pdf.py"),
        "--output-dir",
        str(out),
        "--mesh-atlas-dir",
        str(mesh),
        "--mesh-only",
        "--coffee-table-mesh",
        "--live-stack",
        "--no-include-certificates",
        "--correlation-id",
        args.correlation_id,
    ]
    if args.skip_mesh_render:
        coffee.append("--skip-mesh-render")

    return subprocess.call(coffee, cwd=str(REPO))


if __name__ == "__main__":
    raise SystemExit(main())
