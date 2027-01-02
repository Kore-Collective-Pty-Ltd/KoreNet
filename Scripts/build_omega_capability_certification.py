#!/usr/bin/env python3
"""Certify canonical Omega capabilities from recorded evidence (OMEGA777 Workstream J).

Inputs (never self-asserted):
  * KoreNet.OmegaEngine/EndState/OmegaCapabilityCatalogue.cs   canonical catalogue
  * config/supernodes/omega-capability-bindings.v1.yaml         host + SuperNode scope
  * config/supernodes/omega-endstate-evidence.v1.json           read-only snapshot of
    the live OmegaOmega end-state evaluator (GET /omega/endstate, /meta, /evidence)

A capability is CERTIFIED in the derived report only when the recorded evaluator
reports it Certified with independently Verified operator evidence, a recorded
MQSGA audit reference, no blockers/findings, and a matching catalogue entry.
Measured probes are operational evidence, not independent certification.
The offline report does not itself verify an audit seal or authorize release.
Everything else is NOT_CERTIFIED with the reason recorded.

  python Scripts/build_omega_capability_certification.py           # write outputs
  python Scripts/build_omega_capability_certification.py --check   # fail on drift
  python Scripts/build_omega_capability_certification.py --capture # refresh snapshot (HTTP GET only)
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "validate_supernode_registry", ROOT / "Scripts" / "validate_supernode_registry.py"
)
registry_validator = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(registry_validator)

DEFAULT_BINDINGS = ROOT / "config" / "supernodes" / "omega-capability-bindings.v1.yaml"
JSON_OUT = ROOT / "config" / "supernodes" / "omega-capability-certification.v1.json"
MD_OUT = ROOT / "docs" / "omegafinal" / "OMEGA-CAPABILITY-CERTIFICATION.md"

TIERS = {"Omega20": 20, "Omega30": 30, "Omega40": 40, "Omega50": 50, "Advanced": 60}
END_STATES = (
    "Discovered",
    "Incomplete",
    "RemediationRequired",
    "Implemented",
    "Integrated",
    "Deployed",
    "Operational",
    "Verified",
    "Certified",
    "ExternalDependencyBlocked",
    "Noncompliant",
    "Failed",
)
VERIFICATION = ("Asserted", "Verified", "Rejected")
CERTIFIED, NOT_CERTIFIED = "CERTIFIED", "NOT_CERTIFIED"
SNAPSHOT_ENDPOINTS = (
    "/omega/catalogue",
    "/omega/endstate",
    "/omega/endstate/meta",
    "/omega/evidence",
)
_ENTRY = re.compile(r'\bE\(\s*"([^"]+)",\s*"([^"]+)",\s*OmegaTier\.(\w+)')


def parse_catalogue(path: Path) -> list[dict]:
    entries = [
        {"catalogueId": cid, "name": name, "tier": TIERS[tier]}
        for cid, name, tier in _ENTRY.findall(path.read_text(encoding="utf-8"))
    ]
    source = path.read_text(encoding="utf-8")
    for entry in entries:
        pattern = (
            r'\bE\(\s*"'
            + re.escape(entry["catalogueId"])
            + r'",(?:(?!\bE\()[\s\S])*?implementedBy:\s*null'
        )
        if re.search(pattern, source):
            entry["registeredService"] = None
    if not entries:
        raise ValueError(f"no catalogue entries parsed from {path}")
    return entries


def _load_yaml(path: Path) -> dict:
    with path.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def _enum(values: tuple[str, ...], raw) -> str:
    if isinstance(raw, int) and 0 <= raw < len(values):
        return values[raw]
    if isinstance(raw, str) and raw in values:
        return raw
    raise ValueError(f"unknown enum value {raw!r}")


def validate_bindings(
    bindings: dict, catalogue: list[dict], registry: dict
) -> list[str]:
    errors: list[str] = []
    if bindings.get("schema") != "korenet.omega-capability-bindings/v1":
        errors.append("bindings schema must be korenet.omega-capability-bindings/v1")
    if bindings.get("mode") != "FAIL_CLOSED":
        errors.append("bindings mode must be FAIL_CLOSED")
    nodes = {n["id"]: n for n in registry.get("nodes") or []}
    ids = {e["catalogueId"] for e in catalogue}
    names: dict[str, set[str]] = {}
    for e in catalogue:
        names.setdefault(e["name"], set()).add(e["catalogueId"])
    host = (bindings.get("host") or {}).get("node")
    if host not in nodes:
        errors.append(f"host node {host!r} is not in the SuperNode registry")
    for cid, scoped in (bindings.get("applicability") or {}).items():
        if cid not in ids:
            errors.append(f"applicability: {cid} is not a catalogue entry")
        for nid in scoped or []:
            if nid not in nodes:
                errors.append(f"applicability: {cid} -> unknown node {nid}")
    categories = registry_validator.CATEGORIES
    for cat, cids in (bindings.get("categoryApplicability") or {}).items():
        if cat not in categories:
            errors.append(f"categoryApplicability: unknown category {cat}")
        for cid in cids or []:
            if cid not in ids:
                errors.append(f"categoryApplicability: {cid} is not a catalogue entry")
    for name in bindings.get("directiveNames") or []:
        if name not in names:
            errors.append(f"directive capability {name} has no catalogue entry")
    return errors


def _nonblank(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def independent_verifier_recorded(evidence: dict) -> bool:
    """Record distinct submitter/verifier provenance without publishing identities."""
    submitter = evidence.get("submittedBy")
    verifier = evidence.get("verifiedBy")
    source = evidence.get("source")
    return (
        _nonblank(submitter)
        and _nonblank(verifier)
        and source == f"operator:{submitter}"
        and submitter.strip().casefold() != verifier.strip().casefold()
        and submitter.strip().casefold() != "unknown"
        and verifier.strip().casefold() != "unknown"
    )


def certify(entry: dict, live: dict | None) -> dict:
    """Derive one capability's certification; fail-closed on any gap."""
    row = {
        "catalogueId": entry["catalogueId"],
        "name": entry["name"],
        "tier": entry["tier"],
        "liveState": None,
        "verification": None,
        "certification": NOT_CERTIFIED,
        "reasons": [],
    }
    if live is None:
        row["reasons"] = ["not deployed: absent from the live end-state evaluator"]
        return row
    state = _enum(END_STATES, live.get("state"))
    verification = _enum(VERIFICATION, live.get("verification"))
    row["liveState"], row["verification"] = state, verification
    reasons = []
    if "registeredService" in entry and entry["registeredService"] is None:
        reasons.append("no registered certifiable implementation")
    if live.get("name") != entry["name"] or live.get("tier") != entry["tier"]:
        reasons.append("catalogue drift: deployed entry differs from repository entry")
    if state != "Certified":
        reasons.append(f"live state is {state}, not Certified")
    if verification != "Verified":
        reasons.append(f"evidence is {verification}, not independently Verified")
    source = live.get("evidenceSource")
    if isinstance(source, str) and source.startswith(("probe:", "health-probe:")):
        reasons.append(
            "evidence is internal probe output, not independent certification evidence"
        )
    elif (
        not isinstance(source, str)
        or not source.startswith("operator:")
        or not _nonblank(source.removeprefix("operator:"))
        or source.removeprefix("operator:").strip().casefold() == "unknown"
    ):
        reasons.append("evidence provenance is missing or is not operator-submitted")
    elif live.get("independentVerifierRecorded") is not True:
        reasons.append("distinct independent verifier not recorded")
    if not _nonblank(live.get("mqsgaAuditId")):
        reasons.append("MQSGA audit reference is missing")
    for field, label in (
        ("unmetCriteria", "unmet"),
        ("externalBlockers", "blocker"),
        ("complianceFindings", "compliance"),
        ("failureFindings", "failure"),
    ):
        values = live.get(field)
        if not isinstance(values, list):
            reasons.append(f"evidence incomplete: {field} not reported")
            continue
        reasons += [f"{label}: {v}" for v in values]
    row["reasons"] = reasons
    if not reasons:
        row["certification"] = CERTIFIED
    return row


def applicable_capabilities(
    bindings: dict, catalogue: list[dict], node: dict
) -> list[str]:
    """Catalogue ids whose certification a node's Part XXI Omega dimension depends on."""
    if node["id"] == (bindings.get("host") or {}).get("node"):
        return [e["catalogueId"] for e in catalogue]
    scoped = {
        cid
        for cid, nids in (bindings.get("applicability") or {}).items()
        if node["id"] in (nids or [])
    }
    scoped |= set(
        (bindings.get("categoryApplicability") or {}).get(node["category"]) or []
    )
    order = [e["catalogueId"] for e in catalogue]
    return [cid for cid in order if cid in scoped]


def uncertified_by_node(
    registry: dict, bindings_path: Path = DEFAULT_BINDINGS
) -> dict[str, int]:
    """Per SuperNode, the number of applicable Omega capabilities not CERTIFIED."""
    bindings = _load_yaml(bindings_path)
    catalogue = parse_catalogue(ROOT / bindings["catalogue"])
    snapshot = json.loads(
        (ROOT / bindings["evidenceSnapshot"]).read_text(encoding="utf-8")
    )
    live = {e["catalogueId"]: e for e in snapshot.get("entries") or []}
    cert = {
        e["catalogueId"]: certify(e, live.get(e["catalogueId"]))["certification"]
        for e in catalogue
    }
    gaps = {}
    for node in registry.get("nodes") or []:
        scoped = applicable_capabilities(bindings, catalogue, node)
        gaps[node["id"]] = sum(cert[c] != CERTIFIED for c in scoped)
    return gaps


def build(bindings: dict, registry: dict, snapshot: dict) -> dict:
    catalogue = parse_catalogue(ROOT / bindings["catalogue"])
    errors = registry_validator.validate(registry) + validate_bindings(
        bindings, catalogue, registry
    )
    if snapshot.get("schema") != "korenet.omega-endstate-snapshot/v1":
        errors.append("snapshot schema must be korenet.omega-endstate-snapshot/v1")
    if errors:
        raise ValueError("; ".join(errors))
    live = {e["catalogueId"]: e for e in snapshot.get("entries") or []}
    repo_ids = {e["catalogueId"] for e in catalogue}
    rows = [certify(e, live.get(e["catalogueId"])) for e in catalogue]
    undeclared = sorted(set(live) - repo_ids)
    by_name: dict[str, list[str]] = {}
    for e in catalogue:
        by_name.setdefault(e["name"], []).append(e["catalogueId"])
    cert = {r["catalogueId"]: r["certification"] for r in rows}
    nodes = []
    for node in registry["nodes"]:
        scoped = applicable_capabilities(bindings, catalogue, node)
        if scoped:
            nodes.append(
                {
                    "node": node["id"],
                    "applicable": len(scoped),
                    "certified": sum(cert[c] == CERTIFIED for c in scoped),
                    "capabilities": scoped,
                }
            )
    counts: dict[str, int] = {}
    states: dict[str, int] = {}
    for r in rows:
        counts[r["certification"]] = counts.get(r["certification"], 0) + 1
        key = r["liveState"] or "NotDeployed"
        states[key] = states.get(key, 0) + 1
    return {
        "schema": "korenet.omega-capability-certification/v1",
        "generator": "Scripts/build_omega_capability_certification.py",
        "sources": {
            "catalogue": bindings["catalogue"],
            "bindings": DEFAULT_BINDINGS.relative_to(ROOT).as_posix(),
            "snapshot": bindings["evidenceSnapshot"],
            "snapshotCapturedAt": snapshot.get("capturedAt"),
            "snapshotEndpoint": snapshot.get("endpoint"),
        },
        "host": bindings["host"],
        "summary": {
            "repositoryCatalogue": len(catalogue),
            "deployedCatalogue": len(live),
            "sourceReportedConverged": bool(snapshot.get("converged")),
            "liveConverged": bool(snapshot.get("converged"))
            and set(live) == repo_ids
            and all(row["certification"] == CERTIFIED for row in rows),
            "byCertification": dict(sorted(counts.items())),
            "byLiveState": dict(sorted(states.items())),
            "undeclaredDeployedEntries": undeclared,
        },
        "integration": snapshot.get("integration") or {},
        "directiveNames": {n: by_name[n] for n in bindings.get("directiveNames") or []},
        "capabilities": rows,
        "supernodes": nodes,
        "blockers": bindings.get("blockers") or [],
    }


def _table(rows: list[list[str]], header: list[str]) -> list[str]:
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += [
        "| " + " | ".join(str(c).replace("|", "\\|") for c in r) + " |" for r in rows
    ]
    return out


def render_markdown(result: dict) -> str:
    s, src = result["summary"], result["sources"]
    lines = [
        "# Omega capability certification (OMEGA777 Workstream J)",
        "",
        "> Generated by `Scripts/build_omega_capability_certification.py` — do not edit.",
        "> Certification is derived from the live OmegaOmega end-state evaluator snapshot,",
        "> never self-asserted. A capability is CERTIFIED only when the evaluator reports",
        "> `Certified` with independently `Verified` evidence and no blockers or findings.",
        "",
        f"- Evidence snapshot: `{src['snapshot']}` (read-only GET of `{src['snapshotEndpoint']}`"
        f" at {src['snapshotCapturedAt']})",
        f"- Host SuperNode: `{result['host']['node']}`",
        f"- Repository catalogue: {s['repositoryCatalogue']} entries; deployed: {s['deployedCatalogue']}",
        f"- Source-reported snapshot convergence: **{s['sourceReportedConverged']}**",
        f"- Full repository convergence: **{s['liveConverged']}**",
        "- Certification: "
        + ", ".join(f"{k} {v}" for k, v in s["byCertification"].items()),
        "- Live state: " + ", ".join(f"{k} {v}" for k, v in s["byLiveState"].items()),
        "",
        "## Live integration probes",
        "",
    ]
    lines += _table(sorted(result["integration"].items()), ["Probe", "Result"])
    lines += ["", "## Blockers", ""]
    lines += _table(
        [[b["capability"], b["owner"], b["requirement"]] for b in result["blockers"]],
        ["Capability", "Owner", "Evidence needed"],
    )
    lines += ["", "## SuperNode Omega-dimension dependencies", ""]
    lines += _table(
        [
            [
                n["node"],
                f"{n['certified']}/{n['applicable']}",
                (
                    ", ".join(n["capabilities"])
                    if n["applicable"] < 20
                    else "all catalogue entries"
                ),
            ]
            for n in result["supernodes"]
        ],
        ["Node", "Certified", "Capabilities"],
    )
    lines += ["", "## Capabilities", ""]
    lines += _table(
        [
            [
                r["catalogueId"],
                r["name"],
                r["tier"],
                r["liveState"] or "not deployed",
                r["certification"],
                "; ".join(r["reasons"]),
            ]
            for r in result["capabilities"]
        ],
        ["ID", "Name", "Tier", "Live state", "Certification", "Reasons"],
    )
    return "\n".join(lines) + "\n"


def render(bindings: dict, registry: dict, snapshot: dict) -> tuple[str, str]:
    result = build(bindings, registry, snapshot)
    return json.dumps(result, indent=2, ensure_ascii=False) + "\n", render_markdown(
        result
    )


def capture(endpoint: str) -> dict:
    """Read-only snapshot of the live end-state evaluator (HTTP GET only)."""
    bodies, digests = {}, {}
    for path in SNAPSHOT_ENDPOINTS:
        req = urllib.request.Request(endpoint.rstrip("/") + path, method="GET")
        with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310
            raw = resp.read()
        digests[path] = hashlib.sha256(raw).hexdigest()
        bodies[path] = json.loads(raw)
    endstate, meta = bodies["/omega/endstate"], bodies["/omega/endstate/meta"]
    evidence = {e["catalogueId"]: e for e in bodies["/omega/evidence"]}
    integration = {
        k: v
        for k, v in (meta.get("integration") or {}).items()
        if not k.startswith(("api:", "digest:"))
    }
    entries = []
    for e in endstate["entries"]:
        ev = evidence.get(e["catalogueId"]) or {}
        entries.append(
            {
                **{k: e.get(k) for k in ("catalogueId", "name", "tier")},
                "state": _enum(END_STATES, e["state"]),
                "verification": _enum(VERIFICATION, e["verification"]),
                "unmetCriteria": e.get("unmetCriteria"),
                "externalBlockers": e.get("externalBlockers"),
                "complianceFindings": e.get("complianceFindings"),
                "failureFindings": e.get("failureFindings"),
                "evidenceSource": ev.get("source"),
                "mqsgaAuditId": ev.get("mqsgaAuditId"),
                "independentVerifierRecorded": independent_verifier_recorded(ev),
            }
        )
    return {
        "schema": "korenet.omega-endstate-snapshot/v1",
        "endpoint": endpoint,
        "method": "HTTP GET (read-only)",
        "capturedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "responseSha256": digests,
        "persistenceMode": meta.get("persistenceMode"),
        "converged": endstate.get("converged"),
        "certifiedCount": endstate.get("certifiedCount"),
        "totalCount": endstate.get("totalCount"),
        "integration": integration,
        "entries": entries,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bindings", type=Path, default=DEFAULT_BINDINGS)
    parser.add_argument(
        "--registry", type=Path, default=registry_validator.DEFAULT_REGISTRY
    )
    parser.add_argument(
        "--check", action="store_true", help="fail if outputs are stale"
    )
    parser.add_argument(
        "--capture", action="store_true", help="refresh the evidence snapshot"
    )
    args = parser.parse_args(argv)
    bindings = _load_yaml(args.bindings)
    snapshot_path = ROOT / bindings["evidenceSnapshot"]
    if args.capture:
        snap = capture(bindings["host"]["endpoint"])
        snapshot_path.write_text(json.dumps(snap, indent=2) + "\n", encoding="utf-8")
        print(
            f"Captured {len(snap['entries'])} entries to {snapshot_path.relative_to(ROOT)}"
        )
    snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
    try:
        json_text, md_text = render(
            bindings, registry_validator._load(args.registry), snapshot
        )
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    stale = [
        str(p.relative_to(ROOT))
        for p, text in ((JSON_OUT, json_text), (MD_OUT, md_text))
        if not p.exists() or p.read_text(encoding="utf-8") != text
    ]
    if args.check:
        if stale:
            print(
                "Stale Omega certification outputs: " + ", ".join(stale),
                file=sys.stderr,
            )
            print(
                "Run: python Scripts/build_omega_capability_certification.py",
                file=sys.stderr,
            )
            return 1
        print("Omega capability certification is up to date.")
        return 0
    for p, text in ((JSON_OUT, json_text), (MD_OUT, md_text)):
        p.write_text(text, encoding="utf-8")
    print(f"Wrote {JSON_OUT.relative_to(ROOT)} and {MD_OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
