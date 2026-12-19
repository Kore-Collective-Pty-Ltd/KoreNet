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
    try:
        dockerfile = (
            context / safe_relative_path(args.dockerfile.as_posix())
        ).resolve()
        dockerfile.relative_to(context)
        if not dockerfile.is_file():
            print(f"missing Dockerfile: {args.dockerfile}")
            return 1

        missing: list[str] = []
        for source in copy_sources(dockerfile):
            pattern = context / safe_relative_path(source)
            matches = [Path(value) for value in glob.glob(str(pattern))]
            if not matches:
                missing.append(source)
            for match in matches:
                match.resolve().relative_to(context)
                if not match.is_file() and not match.is_dir():
                    missing.append(source)
    except (OSError, ValueError, StagingError) as error:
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
