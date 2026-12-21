#!/usr/bin/env python3
"""Build the signed UK modulus rule-set snapshot from Vocalink source files.

Reads the published Vocalink ``valacdos.txt`` (modulus weight table) and
``scsubtab.txt`` (sort-code substitution table) and emits the JSON snapshot
loaded by ``uk_modulus.load_ruleset``:

    {
      "ruleSetVersion": "...",
      "sourceHash": "sha256:<hash of concatenated upstream files>",
      "generatedAt": "<utc iso>",
      "signatureRef": "<key vault / signing reference>",
      "weights": [{"start", "end", "algorithm", "weights": [14], "exception"?}],
      "sortCodeSubstitutions": {"<old>": "<new>"}
    }

Deterministic provenance: ``sourceHash`` is sha256 over the byte-concatenated
upstream ``valacdos.txt`` then ``scsubtab.txt`` exactly as fetched, so any
regeneration from the same source produces the same hash. ``ruleSetVersion``
tracks the Vocalink publication version (e.g. ``v9.20-2026-12-05``).

Usage:
    python tools/build_uk_modulus_ruleset.py \
        --version v9.20-2026-12-05 \
        --valacdos tools/reference/valacdos.txt \
        --scsubtab tools/reference/scsubtab.txt \
        --out uk_modulus_ruleset.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone

_VALID_ALGOS = {"MOD10", "MOD11", "DBLAL"}
_SORT_CODE = re.compile(r"^\d{6}$")


def _parse_valacdos(path: str) -> list:
    rules = []
    with open(path, "r", encoding="utf-8-sig") as fh:
        for lineno, raw in enumerate(fh, 1):
            line = raw.strip()
            if not line:
                continue
            parts = line.split()
            if len(parts) not in (17, 18):
                raise ValueError(
                    f"{path}:{lineno}: expected 17 or 18 fields, got {len(parts)}"
                )
            start, end, algo = parts[0], parts[1], parts[2].upper()
            if not (_SORT_CODE.match(start) and _SORT_CODE.match(end)):
                raise ValueError(f"{path}:{lineno}: bad sort-code range {start}-{end}")
            if algo not in _VALID_ALGOS:
                raise ValueError(f"{path}:{lineno}: unknown algorithm {algo!r}")
            weights = [int(w) for w in parts[3:17]]
            rule = {
                "start": start,
                "end": end,
                "algorithm": algo,
                "weights": weights,
            }
            if len(parts) == 18:
                exc = int(parts[17])
                if not (1 <= exc <= 14):
                    raise ValueError(f"{path}:{lineno}: exception {exc} out of range")
                rule["exception"] = exc
            rules.append(rule)
    return rules


def _parse_scsubtab(path: str) -> dict:
    subs = {}
    with open(path, "r", encoding="utf-8-sig") as fh:
        for lineno, raw in enumerate(fh, 1):
            line = raw.strip()
            if not line:
                continue
            parts = line.split()
            if len(parts) != 2 or not all(_SORT_CODE.match(p) for p in parts):
                raise ValueError(f"{path}:{lineno}: expected two 6-digit sort codes")
            subs[parts[0]] = parts[1]
    return subs


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "--version",
        required=True,
        help="Vocalink rule-set version, e.g. v9.20-2026-12-05",
    )
    ap.add_argument("--valacdos", default="tools/reference/valacdos.txt")
    ap.add_argument("--scsubtab", default="tools/reference/scsubtab.txt")
    ap.add_argument(
        "--signature-ref", default="", help="Key Vault / LICK signature reference"
    )
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    with open(args.valacdos, "rb") as fh:
        valacdos_bytes = fh.read()
    with open(args.scsubtab, "rb") as fh:
        scsubtab_bytes = fh.read()
    source_hash = (
        "sha256:" + hashlib.sha256(valacdos_bytes + scsubtab_bytes).hexdigest()
    )

    doc = {
        "ruleSetVersion": args.version,
        "sourceHash": source_hash,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "signatureRef": args.signature_ref,
        "weights": _parse_valacdos(args.valacdos),
        "sortCodeSubstitutions": _parse_scsubtab(args.scsubtab),
    }
    with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, indent=2)
        fh.write("\n")
    print(
        f"wrote {args.out}: {len(doc['weights'])} weight rules, "
        f"{len(doc['sortCodeSubstitutions'])} substitutions, {source_hash}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
