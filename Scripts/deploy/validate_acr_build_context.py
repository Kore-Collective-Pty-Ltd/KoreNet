#!/usr/bin/env python3
"""Validate that a staged ACR context contains every Dockerfile COPY source."""

from __future__ import annotations

import argparse
import glob
from pathlib import Path


def copy_sources(dockerfile: Path) -> list[str]:
    sources: list[str] = []
    for raw_line in dockerfile.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line.startswith("COPY ") or "--from=" in line:
            continue
        body = line.removeprefix("COPY ").strip()
        if body.startswith("["):
            continue
        sources.append(body.split()[0])
    return sources


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("context", type=Path)
    parser.add_argument("dockerfile", type=Path)
    args = parser.parse_args()

    context = args.context.resolve()
    dockerfile = context / args.dockerfile
    if not dockerfile.is_file():
        print(f"missing Dockerfile: {args.dockerfile}")
        return 1

    missing = [
        source
        for source in copy_sources(dockerfile)
        if not glob.glob(str(context / source))
    ]
    print(f"context={context}")
    print(f"dockerfile={args.dockerfile}")
    print(f"missing_copy_sources={len(missing)}")
    for source in missing:
        print(f"missing: {source}")
    return 1 if missing else 0


if __name__ == "__main__":
    raise SystemExit(main())
