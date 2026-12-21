#!/usr/bin/env python3
"""Compute the stable hash of the governance corpus (G-P0-021).

READ-ONLY. Makes no claim; it produces the value an independent verifier
recomputes, so "I follow AGENTS.md" becomes a checkable statement rather than an
asserted one.

    python Scripts/governance_corpus_hash.py
    python Scripts/governance_corpus_hash.py --json corpus.json --emit-claim

Exit 0 on success, 2 on any failure (fail-closed).
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from assertion_provenance.corpus import (  # noqa: E402
    DEFAULT_ROOTS,
    build_corpus_manifest,
)
from assertion_provenance.protocol import CLAIM_SCHEMA  # noqa: E402

EXIT_OK = 0
EXIT_FAIL = 2


def build_corpus_claim(manifest: dict, *, claim_id: str) -> dict:
    """A ready-to-submit corpus-hash claim envelope for this manifest."""

    if manifest["missingReferences"] or manifest["fileCount"] == 0:
        raise ValueError("Cannot claim verification of an incomplete or empty corpus")

    return {
        "schema": CLAIM_SCHEMA,
        "claimId": claim_id,
        "category": "governance",
        "provenance": "verified",
        "statement": (
            f"Governance corpus digest {manifest['corpusSha256']} "
            f"({manifest['fileCount']} files, depth {manifest['depth']}). "
            "Unsigned content hash; not a signature or proof of agent loading or compliance."
        ),
        "evidence": {
            "verifierId": "governance_corpus_hash",
            "method": "corpus-hash",
            "sha256": manifest["corpusSha256"],
            "capturedAt": datetime.now(timezone.utc).isoformat(),
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Governance corpus hash (read-only)")
    parser.add_argument("--repo-root", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument(
        "--root",
        dest="roots",
        action="append",
        default=None,
        help="corpus root, repeatable (default AGENTS.md)",
    )
    parser.add_argument("--depth", type=int, default=1)
    parser.add_argument("--json", dest="json_out", default=None)
    parser.add_argument(
        "--emit-claim",
        action="store_true",
        help="print a corpus-hash claim envelope instead of the manifest summary",
    )
    parser.add_argument(
        "--claim-id", default="governance-corpus-loaded", help="claimId for --emit-claim"
    )
    args = parser.parse_args(argv)

    try:
        manifest = build_corpus_manifest(
            Path(args.repo_root), tuple(args.roots or DEFAULT_ROOTS), depth=args.depth
        )
        claim = build_corpus_claim(manifest, claim_id=args.claim_id) if args.emit_claim else None
    except Exception as exc:  # noqa: BLE001 - fail closed
        print(json.dumps({"error": str(exc), "ok": False}), file=sys.stderr)
        return EXIT_FAIL

    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as handle:
            json.dump(manifest, handle, indent=2, sort_keys=True)

    if args.emit_claim:
        print(json.dumps(claim, indent=2))
        return EXIT_OK

    print(f"corpusSha256 : {manifest['corpusSha256']}")
    print(f"algorithm    : {manifest['algorithm']} ({manifest['normalization']})")
    print(f"roots        : {', '.join(manifest['roots'])}")
    print(f"depth        : {manifest['depth']}")
    print(f"fileCount    : {manifest['fileCount']}")
    if manifest["missingReferences"]:
        print(f"missingRefs  : {len(manifest['missingReferences'])}")
        for reference in manifest["missingReferences"]:
            print(f"  - {reference}")
    return EXIT_FAIL if manifest["missingReferences"] or manifest["fileCount"] == 0 else EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
