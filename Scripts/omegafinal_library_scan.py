"""OMEGAFINAL Library Factory — repository discovery scanner.

Single-pass walk of the repo, bucketing every file into library domains.
Emits artifacts/library_scan/inventory.json consumed by the catalog builders.

No metadata is fabricated: items are DISCOVERED only when a file/resource
actually exists; everything else lands in the gap analysis as MISSING.
"""

import datetime
import hashlib
import json
import os
import re

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "artifacts", "library_scan")
os.makedirs(OUT, exist_ok=True)

PRUNE = {
    ".git",
    "node_modules",
    "bin",
    "obj",
    ".vs",
    "dist",
    "__pycache__",
    ".terraform",
    ".next",
    "coverage",
    ".pytest_cache",
    "target",
    "out",
}

# Staging/mirror trees — copies of the repo, not canonical items. Scanned as
# ARCHIVE (counted, not catalogued) so deduplication is explicit, not silent.
EXCLUDED_TREES = {".acr", ".tmp-buildctx", "korenet-fresh", ".buildctx-executor"}
# Build output anywhere in the tree is not catalog content.
EXCLUDED_SEGMENTS = {"bin", "obj", "publish"}

PATTERNS = [
    ("RUNBOOK", [r"(^|[\\/])rb_[^\\/]+\.py$", r"runbook", r"Runbook"]),
    ("PLAYBOOK", [r"playbook"]),
    ("LOGIC_APP", [r"logicapp", r"logic-app", r"workflow\.json$", r"LogicApps?"]),
    (
        "AZURE_FUNCTION",
        [
            r"function\.json$",
            r"host\.json$",
            r"Functions",
            r"azure-function",
            r"funcapp",
        ],
    ),
    ("KRPT_TRIGGER", [r"krpt", r"trigger", r"eventbus", r"event-bus", r"topic"]),
    ("TRAINING", [r"training", r"curriculum", r"gt-?0", r"gt_o", r"certification"]),
    ("SKILL", [r"[\\/]skills?[\\/]", r"SKILL\.md$"]),
    ("MCP", [r"mcp[-_]", r"mcp\.json"]),
    ("SMART_CONTRACT", [r"\.sol$", r"\.vy$", r"\.move$", r"contracts?[\\/]"]),
    ("TOKEN_CONTRACT", [r"token"]),
    ("TRADING_BOT", [r"trading", r"trade[-_]?bot", r"strategy"]),
    ("ABI", [r"\.abi\.json$", r"[\\/]abi[\\/]", r"abis?[\\/]"]),
    ("INSTRUMENT", [r"instrument", r"registry"]),
    (
        "TEST",
        [r"[\\/]tests?[\\/]", r"\.Tests?[\\/]", r"test_[^\\/]+\.py$", r"\.test\."],
    ),
    ("EVALUATION", [r"eval", r"grader"]),
    ("SOP", [r"[\\/]sops?[\\/]", r"\bsop\b", r"procedure", r"checklist"]),
    ("GOVERNANCE", [r"governance", r"policy"]),
    ("EVIDENCE", [r"evidence", r"attestation", r"seal"]),
    ("AGENT", [r"\.agent\.md$", r"declarative-agent", r"copilot-manifest"]),
    ("BICEP", [r"\.bicep$"]),
    ("TERRAFORM", [r"\.tf$"]),
    ("HELM", [r"[\\/]templates?[\\/].*\.yaml$", r"Chart\.yaml$", r"values\.yaml$"]),
    ("K8S", [r"[\\/]k8s[\\/]", r"\.k8s\.yaml$", r"deployment\.yaml$"]),
    (
        "PIPELINE",
        [
            r"pipeline",
            r"\.azure-pipelines",
            r"azure-pipelines",
            r"[\\/]workflows?[\\/].*\.ya?ml$",
        ],
    ),
    ("DOC", [r"\.md$"]),
]

COMPILED = [(dom, [re.compile(p, re.I) for p in pats]) for dom, pats in PATTERNS]


def classify(relpath):
    hits = []
    for dom, pats in COMPILED:
        if any(p.search(relpath) for p in pats):
            hits.append(dom)
    return hits


def main():
    inventory = {}
    stats = {"files_scanned": 0, "dirs_pruned": 0, "archive_files": 0}
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in PRUNE]
        for fn in filenames:
            full = os.path.join(dirpath, fn)
            try:
                rel = os.path.relpath(full, ROOT).replace("\\", "/")
            except ValueError:
                # Reserved device names (e.g. a stray `nul` file) resolve off the
                # C: mount — they are not scannable artifacts.
                stats["dirs_pruned"] += 1
                continue
            stats["files_scanned"] += 1
            doms = classify(rel)
            if not doms:
                continue
            if rel.split("/", 1)[0] in EXCLUDED_TREES:
                stats["archive_files"] += 1
                continue
            if EXCLUDED_SEGMENTS & set(rel.split("/")):
                continue
            try:
                st = os.stat(full)
                size = st.st_size
                mtime = datetime.datetime.fromtimestamp(
                    st.st_mtime, datetime.timezone.utc
                ).isoformat()
            except OSError:
                size, mtime = -1, None
            item = {
                "path": rel,
                "size": size,
                "mtime": mtime,
                "sha12": hashlib.sha256(rel.encode()).hexdigest()[:12],
            }
            for d in doms:
                inventory.setdefault(d, []).append(item)
    result = {
        "generated": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "root": ROOT,
        "stats": stats,
        "counts": {d: len(v) for d, v in sorted(inventory.items())},
        "items": inventory,
    }
    out = os.path.join(OUT, "inventory.json")
    with open(out, "w") as f:
        json.dump(result, f, indent=1)
    print(json.dumps(result["counts"], indent=1))
    print("scanned:", stats["files_scanned"], "->", out)


if __name__ == "__main__":
    main()
