#!/usr/bin/env python3
"""Validate that a staged ACR context contains every Dockerfile COPY source."""

from __future__ import annotations

import argparse
import glob
from pathlib import Path

try:
    from .stage_runbook_executor_context import (
        StagingError,
        copy_sources,
        safe_relative_path,
    )
except ImportError:
    from stage_runbook_executor_context import (
        StagingError,
        copy_sources,
        safe_relative_path,
    )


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

    try:
        missing = [
            source
            for source in copy_sources(dockerfile)
            if not glob.glob(str(context / safe_relative_path(source)))
        ]
    except (StagingError, ValueError) as error:
        print(f"invalid build context: {error}")
        return 1
    print(f"context={context}")
    print(f"dockerfile={args.dockerfile}")
    print(f"missing_copy_sources={len(missing)}")
    for source in missing:
        print(f"missing: {source}")
    return 1 if missing else 0


if __name__ == "__main__":
    raise SystemExit(main())
