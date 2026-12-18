"""Reject newly tracked generated artifacts and evidence files.

Legacy tracked files are tolerated until the verified SharePoint migration is
complete. New additions under artifacts/ or evidence/ are never allowed.
"""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path


FORBIDDEN_PREFIXES = ("artifacts/", "evidence/")


def added_generated_files(diff_output: str) -> list[str]:
    violations: list[str] = []
    for line in diff_output.splitlines():
        fields = line.split("\t")
        if len(fields) < 2:
            continue
        status, path = fields[0], fields[-1].replace("\\", "/")
        if status[:1] in {"A", "C", "R"} and path.startswith(FORBIDDEN_PREFIXES):
            violations.append(path)
    return sorted(set(violations))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-ref", required=True)
    args = parser.parse_args()
    result = subprocess.run(
        [
            "git",
            "diff",
            "--name-status",
            "--diff-filter=ACMR",
            f"{args.base_ref}...HEAD",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    violations = added_generated_files(result.stdout)
    if not violations:
        print("No newly tracked generated artifacts.")
        return 0
    print("Generated documents belong in SharePoint (https://docs.korenet.cloud):")
    for path in violations:
        print(f"  {path}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())