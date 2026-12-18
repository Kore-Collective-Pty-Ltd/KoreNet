#!/usr/bin/env python3
"""Report capability families that no component directory owns.

Read-only. Consumes the artifacts produced by ``Scripts/omega_gap_matrix``:

* ``discovery.json``        -- per-family ``componentCount`` (owner evidence)
* ``capability_probe.json`` -- per-family source/doc mention counts and the
                               keyword set each count was derived from

A family is *un-owned* when ``componentCount == 0``: source code references the
capability but no directory is responsible for versioning, testing, deploying or
holding an SLA on it. This is distinct from *absent* -- every family reported
here has source-file mentions.

The un-owned set is a ratchet. ``BASELINE_UNOWNED`` may only decrease; a family
leaves the set either by acquiring an owning component or by never having been
un-owned. It may NOT leave by being deleted from the decision register, which is
why ``--check`` also fails when a decision is missing or stale.

Usage::

    python Scripts/analyse_family_ownership.py
    python Scripts/analyse_family_ownership.py --json
    python Scripts/analyse_family_ownership.py --check
    python Scripts/analyse_family_ownership.py --concentration F57 --top 20

``--concentration`` re-reads tracked source files (it does not regenerate any
JSON) and attributes each mentioning file to its owning top-level path, plus a
per-keyword file count. That is what distinguishes a coherent capability from a
lexically broad keyword: if one keyword carries the count and it spreads evenly
over unrelated trees, the "capability" is a substring match, not a component.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
MATRIX = REPO / "Scripts" / "omega_gap_matrix"
DISCOVERY = MATRIX / "discovery.json"
PROBE = MATRIX / "capability_probe.json"

# Measured 2026-09-13 from the artifacts above. Ratchet: may only decrease.
BASELINE_UNOWNED = 17

# Same globs the capability probe scanned, so --concentration is comparable to
# the counts it reports rather than a differently-scoped second opinion.
SOURCE_GLOBS = ["*.cs", "*.py", "*.ts", "*.tsx", "*.js", "*.go", "*.sql", "*.razor"]
MAX_BYTES = 2_000_000

OWN = "OWN"
EMBED = "EMBED"
OUT_OF_SCOPE = "OUT-OF-SCOPE"
VERDICTS = (OWN, EMBED, OUT_OF_SCOPE)

# Recorded ownership decision per un-owned family. This register is the
# "recorded decision that it stays embedded" half of the acceptance criterion:
# a family may be un-owned, but it may not be un-decided.
#
# EMBED is a deliberate, defensible outcome. Extracting a genuinely cross-cutting
# concern into a component creates the duplicate the extraction was meant to
# remove, and this repository already carries 8 duplicate-name groups from that
# reflex.
DECISIONS: dict[str, tuple[str, str]] = {
    "F57": (
        OWN,
        "UETR is a single, unambiguous ISO 20022 identifier with a defined format "
        "and lifecycle, not a lexical coincidence: the probe keyword set is the "
        "one token 'uetr'. Mentions concentrate in payment/settlement trees, and "
        "the identifier is already persisted in multiple divergent stores. That "
        "is the classic symptom of a missing owner, and the contract (mint, "
        "validate, resolve, index) is small enough to extract without pulling "
        "payment business logic with it.",
    ),
    "F97": (
        EMBED,
        "The count is dominated by the lexically broad keyword 'licens', which "
        "matches SPDX headers, package license fields and LICENSE files across "
        "unrelated trees. The genuine authority-registry capability is far "
        "smaller and already owned in substance by the trusted-authority "
        "registry used by the runbook executor's approval path. Extracting on "
        "the headline number would build a component around a substring.",
    ),
    "F53": (
        EMBED,
        "'hydrate'/'hydration' spans two unrelated meanings -- front-end render "
        "hydration and ledger/account hydration -- and the ledger sense is a "
        "per-store bootstrap step, not a standalone service. Hydration belongs "
        "beside the store it hydrates; a central hydrator would need write access "
        "to every ledger it serves, which widens the financial write surface.",
    ),
    "F68": (
        EMBED,
        "Driven by the one-word keyword 'asset', which matches static web assets, "
        "asset pipelines and build output as readily as registered financial "
        "instruments. The instrument-registry sense overlaps the existing "
        "tokenization and NCD instrument surfaces; extend those rather than "
        "create a third instrument home.",
    ),
    "F75": (
        EMBED,
        "Zero trust is a posture, not a service: mTLS, workload identity and "
        "authorization are enforced at every ingress, sidecar and controller. A "
        "'zero trust component' would own none of the enforcement points and "
        "would become a policy document with a Dockerfile.",
    ),
    "F54": (
        EMBED,
        "Ledger merge is an operation of the ledger, measured alongside ledger "
        "synchronization (F55), which is owned. Splitting merge from sync would "
        "separate two halves of one reconciliation contract.",
    ),
    "F43": (
        EMBED,
        "Burn/retirement is a state transition on the monetary and tokenization "
        "surfaces that already own mint and supply. Moving only the burn half out "
        "would split the supply invariant across two components.",
    ),
    "F73": (
        OWN,
        "HSM is a discrete boundary with a discrete contract (key custody, "
        "sign, attest) and an existing partially-built signing gateway that no "
        "component directory currently owns. Key custody is exactly the kind of "
        "capability that must be independently versioned, audited and held to an "
        "SLA; leaving it un-owned is how signing paths drift.",
    ),
    "F17": (
        EMBED,
        "Depository/CSD handling appears inside the custody and settlement "
        "surfaces that already own the instruments concerned. Nothing in the "
        "estate operates a depository as a separable runtime.",
    ),
    "F40": (
        EMBED,
        "Legacy-monetary transition is a migration concern with a finite life, "
        "expressed as scripts and one-off orchestration. Creating a permanent "
        "component for a transitional activity outlives its own purpose.",
    ),
    "F16": (
        EMBED,
        "Repository/registry handling is spread over the existing registries that "
        "own their own records. A generic 'repository' component would be an "
        "abstraction over unrelated stores.",
    ),
    "F49": (
        OUT_OF_SCOPE,
        "58 mentions, largely analytical and descriptive. The estate does not "
        "operate an arbitrage strategy; there is no capability here to own.",
    ),
    "F28": (
        OUT_OF_SCOPE,
        "36 mentions. KoreUp is a programme-level concept with no implemented "
        "runtime surface in this repository.",
    ),
    "F29": (
        OUT_OF_SCOPE,
        "22 mentions. GetBack has no implemented runtime surface here.",
    ),
    "F30": (
        OUT_OF_SCOPE,
        "14 mentions. Kore Taxi is a separate consumer product line, not part of "
        "this estate's settlement or platform scope.",
    ),
    "F22": (
        OUT_OF_SCOPE,
        "11 mentions, and 'dqs' is a three-letter token prone to incidental "
        "matches. No implemented surface in this repository.",
    ),
    "F45": (
        OUT_OF_SCOPE,
        "10 mentions. Private markets are described, not implemented; there is no "
        "capability to assign an owner to.",
    ),
}


def _load(path: Path) -> dict:
    if not path.exists():
        raise SystemExit(f"missing required artifact: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def unowned_families() -> list[dict]:
    """Families with no owning component directory, richest mention first."""
    discovery = _load(DISCOVERY)
    probe = _load(PROBE)
    source = probe.get("sourceFileMentions", {})
    docs = probe.get("docFileMentions", {})
    keywords = probe.get("keywordsByFamily", {})

    rows = []
    for fid, fam in discovery.get("families", {}).items():
        if fam.get("componentCount", 0) != 0:
            continue
        verdict, rationale = DECISIONS.get(fid, ("", ""))
        rows.append(
            {
                "familyId": fid,
                "familyName": fam.get("familyName", ""),
                "componentCount": fam.get("componentCount", 0),
                "sourceFileMentions": source.get(fid, 0),
                "docFileMentions": docs.get(fid, 0),
                "probeKeywords": keywords.get(fid, []),
                "decision": verdict,
                "rationale": rationale,
            }
        )
    rows.sort(key=lambda r: (-r["sourceFileMentions"], r["familyId"]))
    return rows


def _tracked_sources() -> list[Path]:
    args = ["git", "-C", str(REPO), "ls-files", "-z", "--", *SOURCE_GLOBS]
    raw = subprocess.run(args, capture_output=True, check=True).stdout
    return [REPO / p.decode("utf-8", "replace") for p in raw.split(b"\0") if p]


def _owning_path(path: Path, depth: int = 2) -> str:
    rel = path.relative_to(REPO).as_posix().split("/")
    return "/".join(rel[:depth]) if len(rel) > depth else "/".join(rel[:-1]) or "."


def concentration(family_id: str, top: int = 20) -> dict:
    """Attribute a family's mentioning files to owning paths and keywords.

    Re-reads tracked source files; regenerates nothing.
    """
    probe = _load(PROBE)
    keys = probe.get("keywordsByFamily", {}).get(family_id)
    if keys is None:
        raise SystemExit(f"unknown family: {family_id}")

    by_path: Counter[str] = Counter()
    by_keyword: Counter[str] = Counter()
    matched = 0
    scanned = 0
    for path in _tracked_sources():
        try:
            if path.stat().st_size > MAX_BYTES:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore").lower()
        except OSError:
            continue
        scanned += 1
        hit = [k for k in keys if k in text]
        if not hit:
            continue
        matched += 1
        by_path[_owning_path(path)] += 1
        for k in hit:
            by_keyword[k] += 1

    return {
        "familyId": family_id,
        "keywords": keys,
        "scannedSourceFiles": scanned,
        "mentioningFiles": matched,
        "topPaths": by_path.most_common(top),
        "byKeyword": by_keyword.most_common(),
        "distinctPaths": len(by_path),
        "topPathShare": (
            round(by_path.most_common(1)[0][1] / matched, 4) if matched else 0.0
        ),
    }


def _print_report(rows: list[dict]) -> None:
    print(f"un-owned capability families: {len(rows)} (baseline {BASELINE_UNOWNED})")
    print(f"{'ID':<5} {'FAMILY':<34} {'SRC':>6} {'DOC':>6}  DECISION")
    for r in rows:
        print(
            f"{r['familyId']:<5} {r['familyName'][:34]:<34} "
            f"{r['sourceFileMentions']:>6} {r['docFileMentions']:>6}  "
            f"{r['decision'] or 'UNDECIDED'}"
        )
    counts = Counter(r["decision"] or "UNDECIDED" for r in rows)
    print("\ndecisions: " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))


def check(rows: list[dict]) -> list[str]:
    """Ratchet + register integrity. Returns human-readable problems."""
    problems: list[str] = []
    if len(rows) > BASELINE_UNOWNED:
        problems.append(
            f"un-owned families increased to {len(rows)}; baseline is "
            f"{BASELINE_UNOWNED}. A new family lost its owning component."
        )
    live = {r["familyId"] for r in rows}
    for r in rows:
        if not r["decision"]:
            problems.append(
                f"{r['familyId']} {r['familyName']}: un-owned with no recorded "
                "decision. Record OWN, EMBED or OUT-OF-SCOPE in DECISIONS."
            )
        elif r["decision"] not in VERDICTS:
            problems.append(f"{r['familyId']}: invalid verdict {r['decision']!r}")
    for fid in sorted(set(DECISIONS) - live):
        problems.append(
            f"{fid}: stale decision -- the family now has an owning component. "
            "Remove it from DECISIONS and lower BASELINE_UNOWNED."
        )
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument("--check", action="store_true", help="enforce the ratchet")
    ap.add_argument("--concentration", metavar="FID", help="deep-dive one family")
    ap.add_argument("--top", type=int, default=20, help="paths to show (default 20)")
    args = ap.parse_args(argv)

    if args.concentration:
        result = concentration(args.concentration.upper(), args.top)
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print(
                f"{result['familyId']}: {result['mentioningFiles']} of "
                f"{result['scannedSourceFiles']} source files, across "
                f"{result['distinctPaths']} paths "
                f"(top path holds {result['topPathShare']:.1%})"
            )
            print("\nby keyword (files):")
            for k, n in result["byKeyword"]:
                print(f"  {n:>6}  {k}")
            print("\ntop paths (files):")
            for p, n in result["topPaths"]:
                print(f"  {n:>6}  {p}")
        return 0

    rows = unowned_families()
    problems = check(rows) if args.check else []

    if args.json:
        print(
            json.dumps(
                {
                    "baselineUnowned": BASELINE_UNOWNED,
                    "unownedCount": len(rows),
                    "families": rows,
                    "problems": problems,
                },
                indent=2,
            )
        )
    else:
        _print_report(rows)
        for p in problems:
            print(f"PROBLEM: {p}")

    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
