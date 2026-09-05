#!/usr/bin/env python3
"""OMEGA GAP MATRIX — capability probe.

For each of the 100 families, count how many tracked first-party SOURCE files
mention that family's capability keywords.

This separates two very different findings that a directory scan alone conflates:

* ``MISSING``        - no component directory AND no source file mentions it.
* ``EMBEDDED_ONLY``  - no component directory owns it, but source code implements
                       or references it inside other components.

A keyword hit is evidence of a *mention*, never of a working capability. The
counts are used only to decide whether a family is absent or merely un-owned.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "capability_probe.json"

sys.path.insert(0, str(Path(__file__).resolve().parent))
from discover import FAMILIES  # noqa: E402

# Capability keywords are broader than the directory-name keywords used for
# component classification: here we are asking "does any code touch this?"
EXTRA_KEYWORDS: dict[str, list[str]] = {
    "F16": ["korerepository", "document repository", "artifact repository"],
    "F17": ["koredepository", "depository receipt", "custodial receipt", "csd"],
    "F22": ["dqs"],
    "F28": ["koreup"],
    "F29": ["getback"],
    "F30": ["kore taxi", "koretaxi", "zola taxi"],
    "F31": ["universal basic income", "ubi_"],
    "F36": ["treaty"],
    "F40": ["legacy monetary", "monetary transition", "m0", "legacy layer"],
    "F42": ["mint(", "minting", "flashmint"],
    "F43": ["burn", "retire", "retirement"],
    "F45": ["private market", "private placement", "private pool"],
    "F46": ["public market", "listed market", "exchange listing"],
    "F47": ["trading pair", "tradingpair", "currency pair"],
    "F49": ["arbitrage"],
    "F53": ["hydration", "hydrate"],
    "F54": ["ledger merge", "ledgermerge", "ledger_merge"],
    "F55": ["ledger sync", "ledgersync", "ledger_sync"],
    "F57": ["uetr"],
    "F58": ["uv verification", "uv_lick", "omnivision"],
    "F66": ["nostro", "reserve account"],
    "F67": ["collateral"],
    "F68": ["asset registry", "assetregistry", "isin registry"],
    "F69": ["verifiable credential", "did:", "self-sovereign"],
    "F73": ["hsm", "pkcs11", "managed hsm"],
    "F74": ["post-quantum", "dilithium", "kyber", "pqc"],
    "F75": ["zero trust", "zero-trust", "mtls", "mutual tls"],
    "F78": ["disaster recovery", "restore", "failover", "rpo", "rto"],
    "F97": ["licence", "license", "authority registry", "trusted-authorities"],
}

SOURCE_GLOBS = ["*.cs", "*.py", "*.ts", "*.tsx", "*.js", "*.go", "*.sql", "*.razor"]
# Documentation lives centrally in this repository, not beside each component, so a
# per-component README count alone badly under-measures it.
DOC_GLOBS = ["docs/**/*.md", "Documentation/**/*.md", "docs/**/*.yaml", "*.md"]
MAX_BYTES = 2_000_000


def tracked(globs: list[str]) -> list[Path]:
    args = ["git", "-C", str(REPO), "ls-files", "-z", "--"] + globs
    raw = subprocess.run(args, capture_output=True, check=True).stdout
    return [REPO / p.decode("utf-8", "replace") for p in raw.split(b"\0") if p]


def tracked_sources() -> list[Path]:
    return tracked(SOURCE_GLOBS)


def main() -> int:
    files = tracked_sources()
    print(f"scanning {len(files)} tracked source files", flush=True)

    probes: dict[str, list[str]] = {}
    for fid, _name, keys in FAMILIES:
        merged = {k.lower() for k in keys} | {k.lower() for k in EXTRA_KEYWORDS.get(fid, [])}
        probes[fid] = sorted(merged)

    hits: dict[str, int] = {fid: 0 for fid in probes}
    scanned = 0
    for path in files:
        try:
            if path.stat().st_size > MAX_BYTES:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore").lower()
        except OSError:
            continue
        scanned += 1
        for fid, keys in probes.items():
            if any(k in text for k in keys):
                hits[fid] += 1

    doc_files = tracked(DOC_GLOBS)
    print(f"scanning {len(doc_files)} tracked documentation files", flush=True)
    doc_hits: dict[str, int] = {fid: 0 for fid in probes}
    doc_scanned = 0
    for path in doc_files:
        try:
            if path.stat().st_size > MAX_BYTES:
                continue
            text = (path.name + "\n" + path.read_text(encoding="utf-8", errors="ignore")).lower()
        except OSError:
            continue
        doc_scanned += 1
        for fid, keys in probes.items():
            if any(k in text for k in keys):
                doc_hits[fid] += 1

    payload = {
        "scannedSourceFiles": scanned,
        "totalTrackedSourceFiles": len(files),
        "scannedDocFiles": doc_scanned,
        "keywordsByFamily": probes,
        "sourceFileMentions": hits,
        "docFileMentions": doc_hits,
    }
    OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"source={scanned} docs={doc_scanned} -> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
