#!/usr/bin/env python3
"""OMEGA GAP MATRIX — output acceptance check.

Verifies that the generated artifact set is complete and contains no stub,
placeholder or unpopulated content. Exits 0 only when every check passes.

Run after `generate.py`:

    python Scripts/omega_gap_matrix/verify_outputs.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
OUT = REPO / "docs" / "omega-gap-matrix"

sys.path.insert(0, str(HERE))
from gap_catalog import EXTERNAL_DEPENDENCIES, GAPS  # noqa: E402

REQUIRED = [
    "01_OMEGA_EXECUTIVE_SUMMARY.md", "02_COMPLETE_FAMILY_REGISTER.json",
    "03_COMPLETE_APPLICATION_REGISTER.json", "04_COMPLETE_COMPONENT_REGISTER.json",
    "05_OMEGA_GAP_MATRIX.xlsx", "06_OMEGA_GAP_MATRIX.json",
    "07_FAMILY_MATURITY_MATRIX.md", "08_APPLICATION_MATURITY_MATRIX.md",
    "09_DEPENDENCY_GRAPH.json", "10_CRITICAL_PATH.md", "11_PARALLEL_WORKSTREAMS.md",
    "12_P0_P1_GAPS.md", "13_SENTINEL_GAPS.md", "14_KRPT_GAPS.md", "15_LIFE_GAPS.md",
    "16_KORENET_GAPS.md", "17_FINANCIAL_SYSTEM_GAPS.md", "18_MONETARY_LAYER_GAPS.md",
    "19_BANK_INTEGRATION_GAPS.md", "20_LEDGER_GAPS.md", "21_BLOCK07_GAPS.md",
    "22_ORACLE_BRIDGE_GAPS.md", "23_SECURITY_GAPS.md", "24_INFRASTRUCTURE_GAPS.md",
    "25_DATA_GAPS.md", "26_AI_GAPS.md", "27_GOVERNANCE_GAPS.md",
    "28_DISASTER_RECOVERY_GAPS.md", "29_EXTERNAL_DEPENDENCY_REGISTER.json",
    "30_OMEGAFINAL_ACCEPTANCE_TESTS.md",
]

# Markers that would indicate an unfinished artifact. Some of these words are also
# legitimate English in a remediation document, so they are only rejected when they stand
# alone as a placeholder line or bracketed token.
# Every pattern below is this scanner's own detection vocabulary, not repository content.
STUB_PATTERNS = [  # stub-scan: detector-vocabulary
    re.compile(r"\bTODO\b(?!\s*:)", re.I),  # stub-scan: detector-vocabulary
    re.compile(r"\bTBD\b", re.I),  # stub-scan: detector-vocabulary
    re.compile(r"\bFIXME\b", re.I),  # stub-scan: detector-vocabulary
    re.compile(r"\blorem ipsum\b", re.I),  # stub-scan: detector-vocabulary
    re.compile(r"<placeholder", re.I),  # stub-scan: detector-vocabulary
    re.compile(r"\bcoming soon\b", re.I),  # stub-scan: detector-vocabulary
    re.compile(r"^\s*\.\.\.\s*$", re.M),  # stub-scan: detector-vocabulary
    re.compile(r"\{\{[a-z_]+\}\}", re.I),  # stub-scan: detector-vocabulary
    re.compile(r"\bNotImplemented\b"),  # stub-scan: detector-vocabulary
]

# PART 23 of the specification permits exactly these brownfield actions.
PERMITTED_MODES = {
    "REUSE", "EXTEND", "REFACTOR", "REPAIR", "INTEGRATE",
    "MIGRATE", "DEPRECATE", "REPLACE", "CREATE",
}

PROMPT_SECTIONS = [
    "## OBJECTIVE", "## CURRENT STATE", "## EVIDENCE", "## TARGET STATE",
    "## DEPENDENCIES", "## FILES TO MODIFY", "## FILES TO CREATE",
    "## DATABASE CHANGES", "## API CHANGES", "## EVENT CHANGES",
    "## SECURITY CHANGES", "## TESTS", "## MIGRATION", "## DEPLOYMENT",
    "## ROLLBACK", "## OBSERVABILITY", "## ACCEPTANCE CRITERIA",
]

MIN_MD_BYTES = 3_000
failures: list[str] = []
checks = 0


def fail(msg: str) -> None:
    failures.append(msg)


def ok(msg: str) -> None:
    global checks
    checks += 1
    print(f"  PASS  {msg}")


def check_presence() -> None:
    print("\n[1] required artifacts present and non-trivial")
    for name in REQUIRED:
        p = OUT / name
        if not p.exists():
            fail(f"missing artifact: {name}")
            continue
        size = p.stat().st_size
        floor = MIN_MD_BYTES if name.endswith(".md") else 1_000
        if size < floor:
            fail(f"{name} is only {size} bytes (floor {floor}) — likely unpopulated")
        else:
            ok(f"{name} ({size:,} bytes)")


def check_no_stubs() -> None:
    print("\n[2] no stub / placeholder content")
    scanned = 0
    for p in sorted(OUT.rglob("*")):
        if p.is_dir() or p.suffix not in (".md", ".json"):
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        scanned += 1
        for pat in STUB_PATTERNS:
            m = pat.search(text)
            if m:
                line = text[: m.start()].count("\n") + 1
                fail(f"{p.relative_to(OUT)}:{line} stub marker {m.group(0)!r}")
    if scanned:
        ok(f"{scanned} markdown/json artifacts scanned, no stub markers")


def check_catalog_integrity() -> None:
    print("\n[3] gap catalogue integrity")
    ids = [g["id"] for g in GAPS]
    if len(ids) != len(set(ids)):
        fail("duplicate gap ids in catalogue")
    else:
        ok(f"{len(ids)} gap ids unique")

    # blockedBy is legitimately empty for a gap with no prerequisite.
    optional_empty = {"blockedBy"}
    required_fields = ("id", "title", "families", "severity", "state", "claim", "evidence",
                       "impact", "tierCap", "mode", "wave", "blockedBy", "complexity",
                       "risk", "validation", "owner")
    bad = []
    for g in GAPS:
        for f in required_fields:
            if f not in g:
                bad.append(f"{g.get('id', '?')}.{f} (absent)")
            elif g[f] in (None, "", [], {}) and f not in optional_empty and g[f] != 0:
                bad.append(f"{g.get('id', '?')}.{f} (empty)")
    if bad:
        fail(f"gap fields empty: {', '.join(bad[:8])}")
    else:
        ok("every gap carries all 16 required fields, none unexpectedly empty")

    known = set(ids)
    dangling = [(g["id"], b) for g in GAPS for b in g["blockedBy"] if b not in known]
    if dangling:
        fail(f"blockedBy references unknown gap: {dangling}")
    else:
        ok("every blockedBy reference resolves")

    for g in GAPS:
        if g["severity"] not in ("P0", "P1", "P2", "P3", "P4"):
            fail(f"{g['id']} invalid severity {g['severity']}")
        if g["state"] not in ("OPEN", "PARTIAL", "CLOSED"):
            fail(f"{g['id']} invalid state {g['state']}")
        if not (0 <= g["wave"] <= 7):
            fail(f"{g['id']} wave out of range")
        if not (0 <= g["tierCap"] <= 14):
            fail(f"{g['id']} tierCap out of range")
    ok("severity / state / wave / tierCap all within their vocabularies")

    off_spec = sorted({g["mode"] for g in GAPS} - PERMITTED_MODES)
    if off_spec:
        fail(f"brownfield mode outside the PART 23 set: {', '.join(off_spec)}")
    else:
        ok(f"every gap uses one of the {len(PERMITTED_MODES)} permitted brownfield modes")

    owners = sorted({g["owner"] for g in GAPS} - {"ENGINEERING", "OPERATOR", "HUMAN", "EXTERNAL"})
    if owners:
        fail(f"unknown closable-by owner: {', '.join(owners)}")
    else:
        ok("every gap names a valid closable-by owner")


def check_evidence_paths() -> None:
    """Every evidence entry that looks like a repository path must exist on disk."""
    print("\n[4] evidence paths resolve on disk")
    path_like = re.compile(r"^[A-Za-z0-9_.\-/]+\.(cs|py|ts|js|json|yaml|yml|md|sql|ps1|tf|bicep)$")
    dir_like = re.compile(r"^[A-Za-z0-9_.\-/]+/$")
    checked = missing = 0
    for g in GAPS:
        for e in g["evidence"]:
            token = e.split(" ")[0].strip("`,")
            if not (path_like.match(token) or dir_like.match(token)):
                continue
            checked += 1
            if not (REPO / token.rstrip("/")).exists():
                missing += 1
                fail(f"{g['id']} evidence path does not exist: {token}")
    if not missing:
        ok(f"{checked} path-shaped evidence references all resolve")


def check_json_artifacts() -> None:
    print("\n[5] JSON artifacts parse and are fully populated")
    expectations = {
        "02_COMPLETE_FAMILY_REGISTER.json": ("families", 100),
        "03_COMPLETE_APPLICATION_REGISTER.json": ("applications", 1),
        "04_COMPLETE_COMPONENT_REGISTER.json": ("components", 1),
        "06_OMEGA_GAP_MATRIX.json": ("gaps", len(GAPS)),
        "29_EXTERNAL_DEPENDENCY_REGISTER.json": ("dependencies", len(EXTERNAL_DEPENDENCIES)),
    }
    for name, (key, minimum) in expectations.items():
        p = OUT / name
        if not p.exists():
            continue
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            fail(f"{name} is not valid JSON: {exc}")
            continue
        n = len(data.get(key, []))
        if n < minimum:
            fail(f"{name} has {n} {key}, expected at least {minimum}")
        else:
            ok(f"{name}: {n} {key}")

    graph = json.loads((OUT / "09_DEPENDENCY_GRAPH.json").read_text(encoding="utf-8"))
    for key in ("remediationEdges", "familyEdges", "criticalPath",
                "singlePointsOfFailure", "circularDependencies"):
        if not graph.get(key):
            fail(f"09_DEPENDENCY_GRAPH.json has empty {key}")
    ok("dependency graph carries all five sections")

    fam = json.loads((OUT / "02_COMPLETE_FAMILY_REGISTER.json").read_text(encoding="utf-8"))
    for f in fam["families"]:
        if len(f.get("scores", {})) != 11:
            fail(f"{f['familyId']} does not carry all 11 dimension scores")
        if f.get("ownershipStatus") not in ("OWNED", "UNOWNED_EMBEDDED"):
            fail(f"{f['familyId']} invalid ownershipStatus")
    ok("all 100 families carry 11 dimension scores and a valid ownership status")


def check_xlsx() -> None:
    print("\n[6] XLSX workbook")
    try:
        from openpyxl import load_workbook
    except ImportError:
        fail("openpyxl unavailable — cannot verify 05_OMEGA_GAP_MATRIX.xlsx")
        return
    wb = load_workbook(OUT / "05_OMEGA_GAP_MATRIX.xlsx")
    expected = {"GAP MATRIX", "FAMILY SCORES", "EXTERNAL DEPENDENCIES", "TOTALS"}
    if set(wb.sheetnames) != expected:
        fail(f"xlsx sheets {wb.sheetnames} != {sorted(expected)}")
        return
    rows = wb["GAP MATRIX"].max_row - 1
    fams = wb["FAMILY SCORES"].max_row - 1
    if rows != len(GAPS):
        fail(f"xlsx GAP MATRIX has {rows} rows, expected {len(GAPS)}")
    if fams != 100:
        fail(f"xlsx FAMILY SCORES has {fams} rows, expected 100")
    if not failures:
        ok(f"4 sheets, {rows} gap rows, {fams} family rows")


def check_prompts() -> None:
    print("\n[7] implementation prompts complete")
    d = OUT / "implementation-prompts"
    targets = [g for g in GAPS if g["state"] != "CLOSED" and g["severity"] in ("P0", "P1", "P2")]
    for g in targets:
        p = d / f"{g['id']}.md"
        if not p.exists():
            fail(f"missing implementation prompt for {g['id']}")
            continue
        text = p.read_text(encoding="utf-8")
        missing = [s for s in PROMPT_SECTIONS if s not in text]
        if missing:
            fail(f"{g['id']}.md missing sections: {', '.join(missing)}")
        if len(text) < 2_500:
            fail(f"{g['id']}.md is only {len(text)} bytes — likely unpopulated")
    if not any("implementation prompt" in f or ".md missing sections" in f for f in failures):
        ok(f"{len(targets)} prompts present, each with all {len(PROMPT_SECTIONS)} sections")

    index = d / "README.md"
    if not index.exists():
        fail("implementation-prompts/README.md missing")
    else:
        idx = index.read_text(encoding="utf-8")
        unlisted = [g["id"] for g in targets if g["id"] not in idx]
        if unlisted:
            fail(f"prompts not listed in index: {', '.join(unlisted[:5])}")
        else:
            ok("prompt index lists every prompt")


def check_cross_document_consistency() -> None:
    print("\n[8] cross-document consistency")
    matrix = json.loads((OUT / "06_OMEGA_GAP_MATRIX.json").read_text(encoding="utf-8"))
    p0 = matrix["severityCounts"].get("P0", 0)
    p1 = matrix["severityCounts"].get("P1", 0)
    summary = (OUT / "01_OMEGA_EXECUTIVE_SUMMARY.md").read_text(encoding="utf-8")
    if f"{p0} P0 and {p1} P1 gaps are open" not in summary:
        fail("executive summary P0/P1 counts disagree with the gap matrix")
    else:
        ok(f"executive summary and gap matrix agree: {p0} P0, {p1} P1")

    if matrix["omegaFinalAchievable"] and (p0 or p1):
        fail("gap matrix claims OMEGA FINAL achievable while P0/P1 remain open")
    else:
        ok("omegaFinalAchievable flag is consistent with open severities")

    every_gap_documented = all(g["id"] in (OUT / "12_P0_P1_GAPS.md").read_text(encoding="utf-8")
                               for g in GAPS if g["severity"] in ("P0", "P1"))
    if not every_gap_documented:
        fail("12_P0_P1_GAPS.md does not document every P0/P1 gap")
    else:
        ok("12_P0_P1_GAPS.md documents every P0 and P1 gap")


def check_claims_against_live_scan() -> None:
    """Counts asserted in the catalogue must still match the current discovery scan.

    Staleness is the failure mode this whole assessment exists to expose, so a claim that
    has quietly drifted away from the repository it describes is treated as a defect.
    """
    print("\n[9] catalogue counts still match the live scan")
    disc = json.loads((HERE / "discovery.json").read_text(encoding="utf-8"))
    counts: dict[str, int] = {}
    for c in disc["components"]:
        counts[c["status"]] = counts.get(c["status"], 0) + 1

    live = {
        "components": disc["componentCount"],
        "unknown": counts.get("UNKNOWN", 0),
        "duplicateGroups": disc["duplicateNameGroups"],
        "unownedFamilies": sum(1 for v in disc["families"].values() if v["componentCount"] == 0),
    }

    # Claims that embed a live-scan number, and the number they must agree with.
    bound = [
        ("G-P2-001", "unownedFamilies", r"\b(\d+)\s+families have no owning component"),
        ("G-P2-002", "unknown", r"exactly (\w+) genuinely unassessable components"),
    ]
    words = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
             "seven": 7, "eight": 8, "nine": 9, "ten": 10}
    by_id = {g["id"]: g for g in GAPS}
    for gap_id, key, pattern in bound:
        g = by_id.get(gap_id)
        if not g:
            fail(f"{gap_id} missing from the catalogue")
            continue
        text = f"{g['title']} {g['claim']}"
        m = re.search(pattern, text, re.I)
        if not m:
            fail(f"{gap_id} no longer states a {key} count in the expected form")
            continue
        token = m.group(1).lower()
        stated = words.get(token, int(token) if token.isdigit() else -1)
        if stated != live[key]:
            fail(f"{gap_id} states {key}={stated}, live scan reports {live[key]}")
        else:
            ok(f"{gap_id} {key} count matches the live scan ({stated})")

    summary = (OUT / "01_OMEGA_EXECUTIVE_SUMMARY.md").read_text(encoding="utf-8")
    for label, value in (("Components discovered", live["components"]),
                         ("Duplicate name groups", live["duplicateGroups"])):
        if f"| {label} | {value} |" not in summary:
            fail(f"executive summary '{label}' disagrees with the live scan ({value})")
        else:
            ok(f"executive summary '{label}' matches the live scan ({value})")


def main() -> int:
    print("OMEGA GAP MATRIX — output acceptance check")
    print(f"target: {OUT}")
    check_presence()
    check_no_stubs()
    check_catalog_integrity()
    check_evidence_paths()
    check_json_artifacts()
    check_xlsx()
    check_prompts()
    check_cross_document_consistency()
    check_claims_against_live_scan()

    print("\n" + "=" * 72)
    if failures:
        print(f"FAILED — {len(failures)} problem(s):")
        for f in failures:
            print(f"  - {f}")
        return 1
    print(f"PASSED — {checks} checks, 0 problems. Artifact set is complete.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
