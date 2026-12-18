"""CLI: ``python -m factory [--repo-root R] [--data-dir D] [--dry-run] [--question-bank-only]``.

Run from ``services/koreacademy`` (or with it on ``sys.path``).  Exit code is
0 when the QA gate passes, 2 when it fails, 1 on error.

``--question-bank-only`` regenerates ``question_bank.json`` (and the QA report
when its checks change) from the frozen registry and curriculum without
rediscovering the estate.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

from .pipeline import rebuild_question_bank, run_pipeline

_HERE = os.path.dirname(os.path.abspath(__file__))
_SERVICE = os.path.dirname(_HERE)
_REPO = os.path.abspath(os.path.join(_SERVICE, "..", ".."))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="factory", description="Kore Academy Curriculum Factory"
    )
    ap.add_argument("--repo-root", default=_REPO)
    ap.add_argument("--data-dir", default=os.path.join(_SERVICE, "data"))
    ap.add_argument("--seed", type=int, default=20261005)
    ap.add_argument(
        "--dry-run", action="store_true", help="run every stage but write nothing"
    )
    ap.add_argument(
        "--question-bank-only",
        action="store_true",
        help="regenerate the question bank from the frozen registry + curriculum (no discovery)",
    )
    args = ap.parse_args(argv)
    try:
        if args.question_bank_only:
            summary = rebuild_question_bank(
                args.data_dir, seed=args.seed, write=not args.dry_run
            )
        else:
            summary = run_pipeline(
                args.repo_root, args.data_dir, seed=args.seed, write=not args.dry_run
            )
    except Exception as exc:  # surface, never swallow
        print(
            json.dumps({"status": "error", "error": f"{type(exc).__name__}: {exc}"}),
            file=sys.stderr,
        )
        return 1
    print(json.dumps(summary, indent=2))
    return 0 if summary["qa_passed"] else 2


if __name__ == "__main__":
    sys.exit(main())
