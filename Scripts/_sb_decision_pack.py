"""Read-only split-brain decision pack.

Cross-references config/runbooks/rb-krn-split-brain-converge-001.yaml targets
against the LIVE deployment inventory (kubectl snapshot) and classifies each
target: still-split?, real-build-available?, recommended goodDigest (real tag
over stub), or NEEDS_REAL_BUILD (all candidates are the shared stub).

Mutates NOTHING. Emits a JSON decision pack for the operator to fill goodDigest.
"""
from __future__ import annotations

import json
import os
import re
import sys

import yaml  # type: ignore

RUNBOOK = "config/runbooks/rb-krn-split-brain-converge-001.yaml"
INVENTORY = os.path.join(os.environ.get("TEMP", "."), "_sb_deploys.txt")

# Shared placeholder stub image config-digests (short) seen fleet-wide.
STUB_DIGESTS = {
    "3a2ca32dbc6b",
    "e840f777a7d9",
    "f2ff7e672547",
    "3435e904e841",
}
STUB_TAG_RE = re.compile(r"^(7\.7\.7|77\.7\.7|7777\.7\.7|77777\.7\.7)$")


def is_stub_tag(tag: str) -> bool:
    return bool(STUB_TAG_RE.match(tag))


def parse_candidate(entry: str):
    """'tag(s)@Np:shortDigest' -> (tags, pods, shortDigest)."""
    m = re.match(r"^(.*)@(\d+)p:([0-9a-f]+)$", entry.strip())
    if not m:
        return (entry, 0, "")
    tags = [t.strip() for t in m.group(1).split(",")]
    return (tags, int(m.group(2)), m.group(3))


def recommend(target: dict):
    """Return (recommendation, rationale)."""
    cands = [parse_candidate(c) for c in target.get("candidateDigests", [])]
    # A candidate is 'real' if it has any non-stub tag AND its digest is not a shared stub.
    real = [c for c in cands if any(not is_stub_tag(t) for t in c[0]) and c[2] not in STUB_DIGESTS]
    stub = [c for c in cands if c not in real]
    if not real:
        return (
            "NEEDS_REAL_BUILD",
            "All candidate digests are the shared placeholder stub; convergence "
            "picks which stub and fixes nothing. Requires a real image build first.",
        )
    if len(real) == 1:
        tags, pods, dig = real[0]
        return (
            f"{'/'.join(tags)}@{dig}",
            f"Single real dated/semantic build ({'/'.join(tags)}) vs "
            f"{len(stub)} stub candidate(s) — converge onto the real build.",
        )
    # Multiple real builds -> genuine operator choice (which version is prod).
    opts = ", ".join(f"{'/'.join(t)}@{d}" for t, _p, d in real)
    return (
        "OPERATOR_CHOICE",
        f"Multiple real builds present ({opts}); which is the intended prod "
        "version is a human release decision, not an agent guess.",
    )


def main() -> int:
    with open(RUNBOOK, encoding="utf-8") as fh:
        rb = yaml.safe_load(fh)
    inv_lines = []
    if os.path.exists(INVENTORY):
        with open(INVENTORY, encoding="utf-8", errors="replace") as fh:
            inv_lines = [ln.rstrip("\n") for ln in fh if ln.strip()]

    # index live inventory: (ns, name) -> image
    live = {}
    for ln in inv_lines[1:]:  # skip header
        parts = ln.split()
        if len(parts) < 5:
            continue
        ns, name = parts[0], parts[1]
        image = parts[-1]
        live[(ns, name)] = image

    pack = {"runbookId": rb.get("runbookId"), "targets": []}
    counts = {"NEEDS_REAL_BUILD": 0, "OPERATOR_CHOICE": 0, "CONVERGE": 0, "RESOLVED": 0}

    for tgt in rb.get("targets", []):
        deploys = tgt.get("deploys", [])
        live_images = {}
        for d in deploys:
            m = re.match(r"^([^/]+)/(.+?)\((\d+)\)$", d)
            if not m:
                continue
            ns, name = m.group(1), m.group(2)
            img = live.get((ns, name))
            if img:
                live_images[f"{ns}/{name}"] = img.split("/")[-1]  # repo:tag
        distinct_tags = {v.split("@")[0] for v in live_images.values()}
        still_split = len(distinct_tags) > 1
        rec, why = recommend(tgt)
        if rec == "NEEDS_REAL_BUILD":
            counts["NEEDS_REAL_BUILD"] += 1
        elif rec == "OPERATOR_CHOICE":
            counts["OPERATOR_CHOICE"] += 1
        else:
            counts["CONVERGE"] += 1
        if live_images and not still_split:
            counts["RESOLVED"] += 1
        pack["targets"].append(
            {
                "repo": tgt.get("repo"),
                "category": tgt.get("category"),
                "declaredDeploys": deploys,
                "liveImagesNow": live_images,
                "liveDistinctTags": sorted(distinct_tags),
                "stillSplitLive": still_split,
                "recommendedGoodDigest": rec,
                "rationale": why,
            }
        )

    print(f"targets={len(pack['targets'])}  summary={json.dumps(counts)}")
    print("=" * 78)
    for t in pack["targets"]:
        flag = "SPLIT" if t["stillSplitLive"] else ("1-tag" if t["liveImagesNow"] else "no-live-match")
        print(f"[{flag:>13}] {t['repo']:<38} {t['category']:<13} -> {t['recommendedGoodDigest']}")
        if t["liveImagesNow"]:
            for k, v in t["liveImagesNow"].items():
                print(f"                  live: {k} = {v}")
    out = "docs/runbooks/evidence/SPLIT_BRAIN_DECISION_PACK.json"
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(pack, fh, indent=2)
    print("=" * 78)
    print(f"decision pack -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
