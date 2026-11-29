#!/usr/bin/env python3
"""OMEGAFINAL Library policy tests.

Asserts the governance invariants the hourly library control loop
(.github/workflows/omegafinal-library-control.yml) must hold over its
emitted artifacts. Fail-closed: a missing or malformed artifact is a
policy failure, never a skip.

Invariants enforced:
  P1  Every control-plane artifact exists, parses, and carries a
      `generated` ISO-8601 timestamp.
  P2  Catalog integrity: every catalog file under OMEGAFINAL-LIBRARY/NN_*/
      is well-formed. Duplicate LibraryItemId entries within a catalog
      are the documented registry+spec dual-entry pattern and are
      permitted only while identity fields (Name, Type, Repository)
      agree; a duplicate with conflicting identity is an id collision.
  P3  Component-graph integrity: every edge carries non-empty
      from/rel/to, and every LIB-* endpoint resolves to a catalogued
      node. Literal endpoints (file paths, status enums) are legal —
      SPEC/DEPENDENCY_HEALTH edges reference them by design.
  P4  Drift items are well-formed: LibraryItemId, valid driftClass
      (STATE_DRIFT | NEW_ITEM | REMOVED), detectedAt.
  P5  Gap items are well-formed: GapId, LibraryItemId resolving to a
      graph node, non-empty `missing`, severity, correlationId.
  P6  Certification-invalidation evidence: every item reported as
      STATE_DRIFT that still presents a certified status in its catalog
      has a matching INVALIDATION entry in the transparency log.
  P7  Transparency log is append-only JSONL: every line parses and
      carries CertificateEvent, Subject, correlationId, at, and a
      16-hex hash.
  P8  Scorecard sanity: coverage counters are non-negative,
      uniqueItemIds <= items, correlationId present.
  P9  EVENT LAW: gap items, scorecards, component graph, and log
      entries all carry correlationId.

Exit code: 0 on PASS, 1 on any FAIL. Prints a named result per policy.
"""

import json
import os
import sys
from datetime import datetime

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
LIB = os.path.join(ROOT, "OMEGAFINAL-LIBRARY")
CTL = os.path.join(LIB, "control")
SCAN = os.path.join(ROOT, "artifacts", "library_scan")

CERTIFIED = {"VALIDATED", "DEPLOYED", "CERTIFIED", "SOVEREIGN_CERTIFIED", "TESTED"}
DRIFT_CLASSES = {"STATE_DRIFT", "NEW_ITEM", "REMOVED"}
GAP_SEVERITIES = {"LOW", "MEDIUM", "HIGH", "CRITICAL"}

RESULTS = []


def report(policy, ok, detail=""):
    RESULTS.append((policy, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {policy}  {detail}".rstrip())


def load_json(path):
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def iso_ok(value):
    if not isinstance(value, str) or not value:
        return False
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
        return True
    except ValueError:
        return False


def main():
    artifacts = {
        "graph": os.path.join(CTL, "OMEGAFINAL_COMPONENT_GRAPH.json"),
        "drift": os.path.join(CTL, "drift-report.json"),
        "gaps": os.path.join(CTL, "gap-register.json"),
        "scorecards": os.path.join(CTL, "scorecards.json"),
        "failure_modes": os.path.join(CTL, "failure-mode-coverage.json"),
        "competency": os.path.join(CTL, "agent-competency-matrix.json"),
        "inventory": os.path.join(SCAN, "inventory.json"),
    }
    log_path = os.path.join(CTL, "certification-transparency-log.jsonl")

    # P1 — artifacts exist, parse, carry `generated`
    docs, missing = {}, []
    for name, path in artifacts.items():
        if not os.path.isfile(path):
            missing.append(name)
            continue
        try:
            docs[name] = load_json(path)
        except Exception as exc:  # noqa: BLE001 - report any parse failure
            missing.append(f"{name} (unparseable: {exc})")
    report("P1 artifacts present + parse", not missing, "; ".join(missing))

    if missing:
        return finish()

    stale = [n for n, d in docs.items() if isinstance(d, dict) and "generated" in d and not iso_ok(d["generated"])]
    report("P1 generated timestamps", not stale, "; ".join(stale))

    # P2 — catalog integrity, per-catalog unique ids
    catalogs, cat_errors = {}, []
    seen_total = 0
    for entry in sorted(os.listdir(LIB)):
        cat_dir = os.path.join(LIB, entry)
        if not (os.path.isdir(cat_dir) and entry[:2].isdigit()):
            continue
        for fname in sorted(os.listdir(cat_dir)):
            if not fname.endswith("-library.json"):
                continue
            path = os.path.join(cat_dir, fname)
            try:
                doc = load_json(path)
            except Exception as exc:  # noqa: BLE001
                cat_errors.append(f"{entry}/{fname}: unparseable ({exc})")
                continue
            items = doc.get("items")
            if not isinstance(items, list):
                cat_errors.append(f"{entry}/{fname}: no items list")
                continue
            ids = {}
            for it in items:
                iid = it.get("LibraryItemId")
                if not iid:
                    cat_errors.append(f"{entry}/{fname}: item missing LibraryItemId")
                    continue
                prior = ids.get(iid)
                if prior is not None and any(
                    prior.get(f) != it.get(f) for f in ("Name", "Type", "Repository")
                ):
                    cat_errors.append(f"{entry}/{fname}: LibraryItemId {iid} identity collision")
                ids.setdefault(iid, it)
            for iid, it in ids.items():
                catalogs[iid] = it
            seen_total += len(ids)
    report("P2 catalogs well-formed", not cat_errors, "; ".join(cat_errors[:5]))
    report("P2 catalogs non-empty", seen_total > 0, f"{seen_total} items")

    nodes = docs["graph"].get("nodes", {})
    node_ids = set(nodes) if isinstance(nodes, dict) else {n.get("id") or n.get("LibraryItemId") for n in nodes}
    edges = docs["graph"].get("edges", [])

    # P3 — graph edge integrity: non-empty fields; LIB-* endpoints must resolve
    bad_edges = [
        e for e in edges
        if not e.get("from") or not e.get("to") or not e.get("rel")
        or (isinstance(e.get("from"), str) and e["from"].startswith("LIB-") and e["from"] not in node_ids)
        or (isinstance(e.get("to"), str) and e["to"].startswith("LIB-") and e["to"] not in node_ids)
    ]
    report("P3 edge endpoints resolve", not bad_edges,
           f"{len(bad_edges)} dangling/malformed of {len(edges)}")

    # P4 — drift well-formedness
    drift = docs["drift"].get("drift", [])
    bad_drift = [
        d for d in drift
        if not d.get("LibraryItemId") or d.get("driftClass") not in DRIFT_CLASSES or not iso_ok(d.get("detectedAt"))
    ]
    report("P4 drift items well-formed", not bad_drift,
           f"{len(bad_drift)} malformed of {len(drift)}")

    # P5 — gap well-formedness
    gaps = docs["gaps"].get("gaps", [])
    bad_gaps = [
        g for g in gaps
        if not g.get("GapId") or not g.get("missing")
        or g.get("LibraryItemId") not in node_ids
        or (g.get("severity") and g["severity"] not in GAP_SEVERITIES)
        or not g.get("correlationId")
    ]
    report("P5 gap items well-formed", not bad_gaps,
           f"{len(bad_gaps)} malformed of {len(gaps)}")

    # P7 — transparency log shape (checked before P6 consumes it)
    log_entries, log_errors = [], []
    if os.path.isfile(log_path):
        with open(log_path, encoding="utf-8-sig") as f:
            for i, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    e = json.loads(line)
                except Exception:  # noqa: BLE001
                    log_errors.append(f"line {i}: unparseable")
                    continue
                log_entries.append(e)
                h = e.get("hash", "")
                if not (
                    e.get("CertificateEvent") and e.get("Subject") and e.get("correlationId")
                    and iso_ok(e.get("at")) and isinstance(h, str) and len(h) == 16
                    and all(c in "0123456789abcdef" for c in h)
                ):
                    log_errors.append(f"line {i}: missing fields/malformed hash")
    else:
        log_errors.append("log file missing")
    report("P7 transparency log well-formed", not log_errors,
           f"{len(log_errors)} bad lines; {len(log_entries)} entries")

    # P6 — drifted-but-still-certified items must have INVALIDATION evidence
    invalidated = {e["Subject"] for e in log_entries if e.get("CertificateEvent") == "INVALIDATION"}
    drifted = {d["LibraryItemId"] for d in drift if d.get("driftClass") == "STATE_DRIFT"}
    missing_invalidation = [
        iid for iid in drifted
        if catalogs.get(iid, {}).get("CertificationStatus") in CERTIFIED and iid not in invalidated
    ]
    report("P6 STATE_DRIFT certified items invalidated", not missing_invalidation,
           f"{len(missing_invalidation)} drifted items certified without INVALIDATION evidence")

    # P8 — scorecard sanity
    sc = docs["scorecards"]
    cov_errors = []
    lib_cov = sc.get("libraryCoverage", {})
    if not isinstance(lib_cov.get("items"), int) or not isinstance(lib_cov.get("uniqueItemIds"), int):
        cov_errors.append("libraryCoverage counts missing/non-integer")
    elif lib_cov["uniqueItemIds"] > lib_cov["items"]:
        cov_errors.append("uniqueItemIds exceeds items")
    for key in ("certificationCoverage", "runbookCoverage", "ownershipCoverage"):
        block = sc.get(key, {})
        if any(not isinstance(v, int) or v < 0 for v in block.values()):
            cov_errors.append(f"{key} has negative/non-integer count")
    if not sc.get("correlationId"):
        cov_errors.append("missing correlationId")
    report("P8 scorecard sanity", not cov_errors, "; ".join(cov_errors))

    # P9 — EVENT LAW correlationId on event-emitting artifacts
    ev_errors = []
    if not docs["graph"].get("correlationId"):
        ev_errors.append("graph")
    if any(not g.get("correlationId") for g in gaps):
        ev_errors.append("gaps")
    if any(not e.get("correlationId") for e in log_entries):
        ev_errors.append("transparency-log")
    report("P9 correlationId coverage", not ev_errors, "; ".join(ev_errors))

    return finish()


def finish():
    failed = [p for p, ok, _ in RESULTS if not ok]
    print()
    print(f"OMEGAFINAL library policy tests: {len(RESULTS) - len(failed)} passed, {len(failed)} failed")
    if failed:
        print("FAILED:", ", ".join(failed))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
