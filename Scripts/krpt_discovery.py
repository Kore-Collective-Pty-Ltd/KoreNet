#!/usr/bin/env python3
"""KRPT trigger discovery and gap analysis.

Scans the repository, reconciles what actually exists against the canonical
registry in ``config/krpt/canonical-trigger-catalog.json`` and emits the
inventory artifacts required before any KRPT implementation work begins.

The tool asserts nothing it cannot derive from the repository. A trigger is
reported as existing only because a canonical identifier was found in a scanned
file, and the implementation-quality signals are literal textual evidence, not
judgements. Absence of evidence is reported as MISSING rather than inferred.

Outputs (under ``artifacts/krpt/`` by default):
    krpt-existing.json
    krpt-missing.json
    krpt-duplicate.json
    krpt-broken.json
    krpt-external-dependencies.json
    krpt-approval-required.json
    krpt-trigger-map.json
    KRPT_IMPLEMENTATION_MATRIX.md

Exit codes:
    0  scan completed
    2  catalog invalid (duplicate ids, unreadable, schema violation)
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
CATALOG_PATH = REPO_ROOT / "config" / "krpt" / "canonical-trigger-catalog.json"
DEFAULT_OUT_DIR = REPO_ROOT / "artifacts" / "krpt"

# Directories that never contain authored KRPT definitions. Pruned wholesale so a
# ~100k-file repository stays scannable.
PRUNE_DIRS = {
    ".git",
    ".vs",
    ".vscode",
    ".idea",
    "node_modules",
    "bin",
    "obj",
    "dist",
    "build",
    "out",
    "packages",
    "vendor",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".venv",
    "venv",
    "env",
    "TestResults",
    "coverage",
    "artifacts",
    ".terraform",
    ".gradle",
    "Pods",
    "site-packages",
    # Verbatim recovery copy of the tree; double-counts every real occurrence.
    ".tmp-graph-secret-recovery",
}

SCAN_SUFFIXES = {
    ".cs",
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".py",
    ".go",
    ".java",
    ".kt",
    ".kts",
    ".sql",
    ".yaml",
    ".yml",
    ".json",
    ".proto",
    ".razor",
    ".xaml",
    ".md",
    ".ps1",
    ".psm1",
    ".sh",
    ".bicep",
    ".tf",
    ".config",
    ".props",
    ".csproj",
}

# Files that are data dumps or lockfiles rather than authored source.
SKIP_NAME_PATTERNS = (
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    ".lscache",
)

MAX_FILE_BYTES = 2 * 1024 * 1024

# Canonical dotted identifier, e.g. KRPT.TREASURY.MINT.EXECUTE
TRIGGER_RE = re.compile(r"\bKRPT(?:\.[A-Z0-9]+(?:_[A-Z0-9]+)*)+\b")

PRODUCER_RE = re.compile(
    r"\b(publish|emit|raise|dispatch|send|fire|produce|enqueue)\w*", re.IGNORECASE
)
CONSUMER_RE = re.compile(
    r"\b(handle|handler|subscribe|subscriber|consume|consumer|on[A-Z]\w+|listener)\w*",
    re.IGNORECASE,
)
SCHEMA_HINT_RE = re.compile(
    r"\b(schema|contract|envelope|dto|model|entity)\b", re.IGNORECASE
)

TEST_PATH_HINTS = ("test", "tests", "spec", "__tests__")

# Signals that a located definition is not production-safe. Each is a literal
# defect class, not a stylistic preference.
BROKEN_SIGNALS = (
    (re.compile(r"\bNotImplementedException\b"), "NotImplementedException"),
    (re.compile(r"//\s*TODO|#\s*TODO|<!--\s*TODO"), "TODO stub"),
    (re.compile(r"\bthrow new NotSupportedException\b"), "NotSupportedException"),
    (re.compile(r"\bpass\s*#\s*stub", re.IGNORECASE), "python stub"),
)

CLASS_EXISTING_COMPLETE = "EXISTING_COMPLETE"
CLASS_EXISTING_PARTIAL = "EXISTING_PARTIAL"
CLASS_EXISTING_BROKEN = "EXISTING_BROKEN"
CLASS_DUPLICATE = "DUPLICATE"
CLASS_MISSING = "MISSING"
CLASS_EXTERNAL = "EXTERNAL_DEPENDENCY"
CLASS_HUMAN = "REQUIRES_HUMAN_APPROVAL"
CLASS_REGULATORY = "REQUIRES_EXTERNAL_REGULATORY_CONFIRMATION"

SOURCE_SUFFIXES = {
    ".cs",
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".py",
    ".go",
    ".java",
    ".kt",
    ".kts",
    ".sql",
    ".ps1",
    ".psm1",
    ".sh",
}
IMPLEMENTATION_FIELDS = (
    "purpose",
    "eventSource",
    "eventSchema",
    "inputContract",
    "outputContract",
    "handler",
    "severity",
    "policyClass",
    "requiredPermissions",
    "requiredEvidence",
    "idempotencyRequirements",
    "correlationRequirements",
    "causationRequirements",
    "auditRequirements",
    "metrics",
    "telemetry",
    "retryBehavior",
    "deadLetterBehavior",
    "failureBehavior",
    "securityRequirements",
    "humanApprovalRequirements",
    "productionStatus",
    "testStatus",
    "integrationStatus",
    "owner",
    "dependencies",
    "relatedTriggers",
    "enabled",
    "featureFlag",
    "externalDependency",
    "externalVerificationRequirement",
)

HUMAN_AUTHZ = {"HUMAN_APPROVAL", "QUORUM", "MAKER_CHECKER"}
REGULATORY_AUTHZ = {"LEGAL_AUTHORITY", "REGULATORY_AUTHORITY"}


@dataclass
class Occurrence:
    path: str
    line: int
    text: str
    is_test: bool
    is_producer: bool
    is_consumer: bool
    is_schema: bool
    broken: list[str] = field(default_factory=list)
    is_source: bool = False


@dataclass
class TriggerSpec:
    id: str
    domain: str
    spec_section: int
    kind: str
    risk: str
    authorization: str
    mode: str
    audit_classification: str
    data_classification: str
    boundary: str | None
    notes: str | None
    requires_external_authority: bool


def load_catalog(path: Path) -> tuple[list[TriggerSpec], dict[str, Any], list[str]]:
    """Load and validate the canonical catalog.

    Returns (specs, raw, duplicate_ids). Duplicate ids are a hard registry
    defect (spec section 60: "No duplicate IDs") and are surfaced, not silently
    de-duplicated.
    """
    raw = json.loads(path.read_text(encoding="utf-8"))
    specs: list[TriggerSpec] = []
    seen: dict[str, int] = defaultdict(int)

    for domain in raw.get("domains", []):
        defaults = domain.get("defaults", {})
        for trig in domain.get("triggers", []):
            tid = trig["id"]
            seen[tid] += 1
            specs.append(
                TriggerSpec(
                    id=tid,
                    domain=domain["id"],
                    spec_section=domain.get("specSection", 0),
                    kind=trig.get("kind", defaults.get("kind", "EVENT")),
                    risk=trig.get("risk", defaults.get("risk", "MEDIUM")),
                    authorization=trig.get(
                        "authorization", defaults.get("authorization", "SERVICE")
                    ),
                    mode=trig.get("mode", defaults.get("mode", "OBSERVE")),
                    audit_classification=trig.get(
                        "auditClassification",
                        defaults.get("auditClassification", "OPERATIONAL"),
                    ),
                    data_classification=trig.get(
                        "dataClassification",
                        defaults.get("dataClassification", "INTERNAL"),
                    ),
                    boundary=trig.get("boundary", domain.get("boundary")),
                    notes=trig.get("notes"),
                    requires_external_authority=bool(
                        domain.get("requiresExternalAuthority", False)
                    ),
                )
            )

    duplicates = sorted(tid for tid, n in seen.items() if n > 1)
    return specs, raw, duplicates


def iter_scan_files(root: Path) -> list[Path]:
    files: list[Path] = []
    stack = [root]
    while stack:
        current = stack.pop()
        try:
            entries = list(current.iterdir())
        except (PermissionError, OSError):
            continue
        for entry in entries:
            try:
                if entry.is_dir():
                    if entry.name not in PRUNE_DIRS and not entry.is_symlink():
                        stack.append(entry)
                    continue
            except OSError:
                continue
            if entry.suffix.lower() not in SCAN_SUFFIXES:
                continue
            if any(pat in entry.name for pat in SKIP_NAME_PATTERNS):
                continue
            try:
                if entry.stat().st_size > MAX_FILE_BYTES:
                    continue
            except OSError:
                continue
            files.append(entry)
    return files


def scan(
    root: Path, exclude: frozenset[Path] = frozenset()
) -> tuple[dict[str, list[Occurrence]], int]:
    """Single pass over the repository collecting every canonical KRPT id.

    ``exclude`` holds declaration-only files (the canonical catalog). A trigger
    must never be evidenced by its own declaration: counting the catalog would
    classify every catalogued id as existing regardless of implementation.
    """
    index: dict[str, list[Occurrence]] = defaultdict(list)
    files = iter_scan_files(root)

    for path in files:
        try:
            if path.resolve() in exclude:
                continue
        except OSError:
            continue
        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if "KRPT." not in content:
            continue

        rel = path.relative_to(root).as_posix()
        is_test = (
            any(
                part.lower() in TEST_PATH_HINTS or part.lower().endswith(".tests")
                for part in path.relative_to(root).parts[:-1]
            )
            or path.name.lower().startswith("test_")
            or bool(re.search(r"[.](test|spec)[.]", path.name.lower()))
        )
        is_source = path.suffix.lower() in SOURCE_SUFFIXES
        lines = content.splitlines()

        for lineno, line in enumerate(lines, start=1):
            for match in TRIGGER_RE.finditer(line):
                tid = match.group(0)
                # Context window gives the producer/consumer signal a fair look
                # at the enclosing statement rather than the bare identifier.
                lo = max(0, lineno - 4)
                hi = min(len(lines), lineno + 3)
                context = "\n".join(lines[lo:hi])
                broken = [label for rx, label in BROKEN_SIGNALS if rx.search(context)]
                index[tid].append(
                    Occurrence(
                        path=rel,
                        line=lineno,
                        text=line.strip()[:240],
                        is_test=is_test,
                        is_producer=bool(PRODUCER_RE.search(context)),
                        is_consumer=bool(CONSUMER_RE.search(context)),
                        is_schema=bool(SCHEMA_HINT_RE.search(context)),
                        broken=broken,
                        is_source=is_source,
                    )
                )

    return index, len(files)


def classify(spec: TriggerSpec, occs: list[Occurrence]) -> tuple[str, list[str]]:
    """Classify a canonical trigger from literal repository evidence."""
    gates: list[str] = []
    if spec.authorization in REGULATORY_AUTHZ or spec.requires_external_authority:
        gates.append(CLASS_REGULATORY)
    if spec.authorization in HUMAN_AUTHZ:
        gates.append(CLASS_HUMAN)
    if spec.boundary == "EXTERNAL_VERIFIED_FACT":
        gates.append(CLASS_EXTERNAL)

    if not occs:
        return CLASS_MISSING, gates

    non_test = [o for o in occs if o.is_source and not o.is_test]
    if any(o.broken for o in non_test):
        return CLASS_EXISTING_BROKEN, gates
    if not non_test:
        return CLASS_MISSING, gates
    return CLASS_EXISTING_PARTIAL, gates


def quality(occs: list[Occurrence]) -> dict[str, Any]:
    non_test = [o for o in occs if o.is_source and not o.is_test]
    return {
        "occurrences": len(occs),
        "productionOccurrences": len(non_test),
        "hasProducer": any(o.is_producer for o in non_test),
        "hasConsumer": any(o.is_consumer for o in non_test),
        "hasSchemaReference": any(o.is_schema for o in occs),
        "hasTest": any(o.is_test for o in occs),
        "brokenSignals": sorted({b for o in non_test for b in o.broken}),
        "implementationVerified": False,
        "runtimeWiringVerified": False,
        "productionVerified": False,
    }


def locations(occs: list[Occurrence], limit: int = 12) -> list[dict[str, Any]]:
    return [{"path": o.path, "line": o.line, "snippet": o.text} for o in occs[:limit]]


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def build_matrix(rows: list[dict[str, Any]], meta: dict[str, Any]) -> str:
    out = [
        "# KRPT Implementation Matrix",
        "",
        f"Generated: {meta['generatedUtc']}",
        f"Catalog: `{meta['catalog']}` (schemaVersion {meta['schemaVersion']})",
        f"Files scanned: {meta['filesScanned']}  |  Canonical triggers: {meta['totalTriggers']}",
        "",
        "This matrix is derived exclusively from repository evidence. `Existing?`",
        "reflects whether a canonical identifier was located in executable source;",
        "documentation and configuration alone are not implementation evidence.",
        "Text matches NEVER establish complete implementation, dispatchability, or production readiness.",
        "",
        "## Summary",
        "",
        "| Classification | Count |",
        "| --- | ---: |",
    ]
    for key, val in meta["classificationCounts"].items():
        out.append(f"| {key} | {val} |")

    out += [
        "",
        "## Per-domain summary",
        "",
        "| Domain | Section | Total | Existing | Missing | Broken |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for dom, agg in sorted(meta["domainCounts"].items()):
        out.append(
            f"| {dom} | {agg['specSection']} | {agg['total']} | "
            f"{agg['existing']} | {agg['missing']} | {agg['broken']} |"
        )

    out += [
        "",
        "## Triggers",
        "",
        "| Trigger | Existing? | Location | Implementation quality | Dependencies | Security | Tests | Status | Action |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]

    for row in rows:
        q = row["quality"]
        existing = "no" if row["classification"] == CLASS_MISSING else "yes"
        loc = row["locations"][0]["path"] if row["locations"] else "—"
        if len(row["locations"]) > 1:
            loc = f"{loc} (+{len(row['locations']) - 1})"
        qual_bits = []
        if q["hasProducer"]:
            qual_bits.append("producer")
        if q["hasConsumer"]:
            qual_bits.append("consumer")
        if q["hasSchemaReference"]:
            qual_bits.append("schema")
        if q["brokenSignals"]:
            qual_bits.append("BROKEN:" + "/".join(q["brokenSignals"]))
        qual = ", ".join(qual_bits) or "none"
        deps = ", ".join(row["gates"]) or "—"
        sec = f"{row['risk']}/{row['authorization']}"
        tests = "yes" if q["hasTest"] else "no"
        out.append(
            f"| `{row['id']}` | {existing} | {loc} | {qual} | {deps} | {sec} | "
            f"{tests} | {row['classification']} | {row['action']} |"
        )

    return "\n".join(out) + "\n"


def action_for(classification: str, gates: list[str]) -> str:
    if classification == CLASS_MISSING:
        if CLASS_REGULATORY in gates:
            return "IMPLEMENT_GATED (regulatory confirmation required before LIVE)"
        if CLASS_HUMAN in gates:
            return "IMPLEMENT_GATED (human approval required before LIVE)"
        return "IMPLEMENT"
    if classification == CLASS_EXISTING_BROKEN:
        return "REPAIR"
    if classification == CLASS_EXISTING_PARTIAL:
        return "COMPLETE"
    return "VERIFY_AND_REGISTER"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="KRPT trigger discovery and gap analysis"
    )
    parser.add_argument("--root", type=Path, default=REPO_ROOT)
    parser.add_argument("--catalog", type=Path, default=CATALOG_PATH)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_DIR)
    args = parser.parse_args(argv)

    if not args.catalog.is_file():
        print(f"FATAL: catalog not found: {args.catalog}", file=sys.stderr)
        return 2

    try:
        specs, raw, catalog_duplicates = load_catalog(args.catalog)
    except (json.JSONDecodeError, KeyError) as exc:
        print(f"FATAL: catalog invalid: {exc}", file=sys.stderr)
        return 2

    try:
        # The catalog declares ids and this tool documents one by example;
        # neither is evidence of an implementation.
        excluded = frozenset({args.catalog.resolve(), Path(__file__).resolve()})
    except OSError:
        excluded = frozenset()
    index, files_scanned = scan(args.root, excluded)

    by_id = {s.id: s for s in specs}
    declarations = {
        trigger["id"]: trigger
        for domain in raw["domains"]
        for trigger in domain["triggers"]
    }
    existing: list[dict[str, Any]] = []
    missing: list[dict[str, Any]] = []
    broken: list[dict[str, Any]] = []
    external: list[dict[str, Any]] = []
    approval: list[dict[str, Any]] = []
    rows: list[dict[str, Any]] = []

    class_counts: dict[str, int] = defaultdict(int)
    domain_counts: dict[str, dict[str, Any]] = {}

    for spec in specs:
        occs = index.get(spec.id, [])
        classification, gates = classify(spec, occs)
        q = quality(occs)
        row = {
            "id": spec.id,
            "domain": spec.domain,
            "specSection": spec.spec_section,
            "kind": spec.kind,
            "risk": spec.risk,
            "authorization": spec.authorization,
            "executionMode": spec.mode,
            "auditClassification": spec.audit_classification,
            "dataClassification": spec.data_classification,
            "boundary": spec.boundary,
            "notes": spec.notes,
            "classification": classification,
            "gates": gates,
            "quality": q,
            "locations": locations(occs),
            "action": action_for(classification, gates),
            "implementationContract": {
                field: declarations[spec.id].get(field)
                for field in IMPLEMENTATION_FIELDS
            },
            "unspecifiedContractFields": [
                field
                for field in IMPLEMENTATION_FIELDS
                if field not in declarations[spec.id]
            ],
        }
        rows.append(row)
        class_counts[classification] += 1

        agg = domain_counts.setdefault(
            spec.domain,
            {
                "specSection": spec.spec_section,
                "total": 0,
                "existing": 0,
                "missing": 0,
                "broken": 0,
            },
        )
        agg["total"] += 1
        if classification == CLASS_MISSING:
            agg["missing"] += 1
            missing.append(row)
        else:
            agg["existing"] += 1
            existing.append(row)
        if classification == CLASS_EXISTING_BROKEN:
            agg["broken"] += 1
            broken.append(row)

        if CLASS_EXTERNAL in gates or CLASS_REGULATORY in gates:
            external.append(row)
        if CLASS_HUMAN in gates or CLASS_REGULATORY in gates:
            approval.append(row)

    # Undeclared identifiers: present in source but absent from the registry.
    # Spec section 60 forbids orphan handlers, so these are reported explicitly.
    undeclared = sorted(tid for tid in index if tid not in by_id)

    duplicate_report = {
        "catalogDuplicateIds": catalog_duplicates,
        "undeclaredIdentifiers": [
            {
                "id": tid,
                "occurrences": len(index[tid]),
                "locations": locations(index[tid], limit=6),
                "verdict": "ORPHAN_NOT_IN_REGISTRY",
            }
            for tid in undeclared
        ],
        "competingDefinitions": raw.get("legacyAliases", []),
    }

    meta = {
        "generatedUtc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "catalog": args.catalog.relative_to(args.root).as_posix(),
        "schemaVersion": raw.get("schemaVersion"),
        "filesScanned": files_scanned,
        "totalTriggers": len(specs),
        "evidenceLevel": "SOURCE_REFERENCE_DISCOVERY_ONLY",
        "productionReadiness": "NOT_ASSESSED",
        "classificationCounts": dict(sorted(class_counts.items())),
        "domainCounts": domain_counts,
    }

    out = args.out
    write_json(out / "krpt-existing.json", {"meta": meta, "triggers": existing})
    write_json(out / "krpt-missing.json", {"meta": meta, "triggers": missing})
    write_json(out / "krpt-duplicate.json", {"meta": meta, **duplicate_report})
    write_json(out / "krpt-broken.json", {"meta": meta, "triggers": broken})
    write_json(
        out / "krpt-external-dependencies.json", {"meta": meta, "triggers": external}
    )
    write_json(
        out / "krpt-approval-required.json", {"meta": meta, "triggers": approval}
    )
    write_json(out / "krpt-trigger-map.json", {"meta": meta, "triggers": rows})
    (out / "KRPT_IMPLEMENTATION_MATRIX.md").write_text(
        build_matrix(rows, meta), encoding="utf-8"
    )

    print(f"scanned {files_scanned} files")
    print(f"canonical triggers: {len(specs)}")
    for key, val in sorted(class_counts.items()):
        print(f"  {key:<48} {val}")
    print(f"undeclared identifiers found in source: {len(undeclared)}")
    if catalog_duplicates:
        print(f"CATALOG DEFECT duplicate ids: {catalog_duplicates}", file=sys.stderr)
        return 2
    print(f"artifacts written to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
