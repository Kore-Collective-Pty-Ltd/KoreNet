#!/usr/bin/env python3
"""Build the Sentinel OmniView SuperNode Command Center snapshot (OMEGA777 Workstream K).

Derives a read-only operational view model from the canonical SuperNode
registry and the Part XXI certification matrix generator. Nothing here is
self-asserted: certification cells come from
Scripts/build_supernode_certification_matrix.py and every count is computed
from them. The snapshot is generated at image build time (it is not committed)
so registry edits never leave a stale copy in the tree.

  python Scripts/build_supernode_command_center.py                 # write
  python Scripts/build_supernode_command_center.py --check         # fail if stale
  python Scripts/build_supernode_command_center.py --out FILE --source-revision SHA

The console that renders it moves no money, records no approvals and arms
nothing: approvals are recorded only as GOVERNANCE_APPROVAL / PRODUCTION_ACCEPTANCE
evidence through a reviewed change to the registry.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "build_supernode_certification_matrix",
    ROOT / "Scripts" / "build_supernode_certification_matrix.py",
)
matrix_gen = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(matrix_gen)
registry_validator = matrix_gen.registry_validator

SCHEMA = "korenet.supernode-command-center/v1"
DEFAULT_OUT = (
    ROOT
    / "services"
    / "sentinel-omniview"
    / "src"
    / "Sentinel.OmniView.Console"
    / "Data"
    / "supernode-command-center.v1.json"
)
CELL_VALUES = (
    matrix_gen.PASS,
    matrix_gen.PARTIAL,
    matrix_gen.INTERNAL_ASSERTION,
    matrix_gen.FAIL,
    matrix_gen.NOT_EVIDENCED,
    matrix_gen.NA,
)
APPROVAL_DIMENSIONS = {
    "Governance": "GOVERNANCE_APPROVAL",
    "Production": "PRODUCTION_ACCEPTANCE",
}
# Omega is the roll-up of every other cell, so it never gates approval readiness.
APPROVAL_EXCLUDED = set(APPROVAL_DIMENSIONS) | {"Omega"}
APPROVAL_PATH = (
    "Add GOVERNANCE_APPROVAL (OPERATOR) or PRODUCTION_ACCEPTANCE (OPERATOR/BANK) "
    "evidence to config/supernodes/supernode-registry.v1.yaml in a reviewed PR; "
    "the certification matrix recomputes from it."
)


_ACCOUNT_LIKE = re.compile(r"\d{6,}")


def _redact(text: str | None) -> str | None:
    """Mask account-like digit runs so the console never serves full account numbers."""
    if text is None:
        return None
    return _ACCOUNT_LIKE.sub(
        lambda m: "\u2022\u2022\u2022\u2022" + m.group()[-4:], text
    )


def _count(values) -> dict[str, int]:
    out: dict[str, int] = {}
    for v in values:
        out[v] = out.get(v, 0) + 1
    return dict(sorted(out.items()))


def _node_view(node: dict, row: dict) -> dict:
    inst = node.get("institution") or {}
    ext = node.get("externalIdentity")
    return {
        "id": row["id"],
        "displayName": row["displayName"],
        "category": row["category"],
        "hosting": row["hosting"],
        "status": row["status"],
        "statusBlocked": row["status"] in registry_validator.BLOCKED_STATUSES,
        "operator": node.get("operator"),
        "host": node.get("host"),
        "source": node.get("source"),
        "agent": node.get("agent"),
        "federationGroup": row["federationGroup"],
        "bic": row["bic"],
        "country": inst.get("country"),
        "externalIdentity": (
            None
            if ext is None
            else {"verified": ext.get("verified") is True, "level": ext.get("level", 0)}
        ),
        "capabilities": dict(sorted((node.get("capabilities") or {}).items())),
        "evidence": [
            {
                "kind": ev.get("kind"),
                "authority": ev.get("authority"),
                "result": ev.get("result"),
                "ref": _redact(ev.get("ref")),
            }
            for ev in node.get("evidence") or []
        ],
        "blockers": [
            {"owner": b["owner"], "requirement": _redact(b["requirement"])}
            for b in node.get("blockers") or []
        ],
        "certification": row["certification"],
        "outstandingDimensions": row["outstandingDimensions"],
        "dimensions": row["dimensions"],
    }


def _approval(view: dict) -> dict:
    cells = view["dimensions"]
    upstream = [
        d
        for d, v in cells.items()
        if d not in APPROVAL_EXCLUDED and v not in (matrix_gen.PASS, matrix_gen.NA)
    ]
    outstanding = [d for d in APPROVAL_DIMENSIONS if cells[d] != matrix_gen.PASS]
    if not outstanding:
        state = "APPROVED"
    elif upstream or view["blockers"] or view["statusBlocked"]:
        state = "BLOCKED_UPSTREAM"
    else:
        state = "READY_FOR_HUMAN_REVIEW"
    return {
        "node": view["id"],
        "displayName": view["displayName"],
        "state": state,
        "outstandingApprovals": [
            {
                "dimension": d,
                "evidenceKind": APPROVAL_DIMENSIONS[d],
                "acceptedAuthorities": sorted(
                    registry_validator.EVIDENCE_AUTHORITIES[APPROVAL_DIMENSIONS[d]]
                ),
            }
            for d in outstanding
        ],
        "upstreamDimensions": upstream,
        "openBlockers": len(view["blockers"]),
    }


def build(registry: dict, registry_sha256: str, source_revision: str | None) -> dict:
    matrix = matrix_gen.build(registry)
    by_id = {n["id"]: n for n in registry["nodes"]}
    nodes = [_node_view(by_id[r["id"]], r) for r in matrix["nodes"]]

    coverage = []
    for dim in matrix["dimensions"]:
        cells = [n["dimensions"][dim] for n in nodes]
        coverage.append({"dimension": dim, **{v: cells.count(v) for v in CELL_VALUES}})

    owners: dict[str, list[dict]] = {}
    for b in matrix["blockers"]:
        owners.setdefault(b["owner"], []).append(
            {"node": b["node"], "requirement": _redact(b["requirement"])}
        )
    blockers_by_owner = [
        {"owner": owner, "count": len(items), "items": items}
        for owner, items in sorted(owners.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    ]

    approvals = [_approval(n) for n in nodes]
    federation = {
        group: [n["id"] for n in nodes if n["federationGroup"] == group]
        for group in sorted(registry_validator.FEDERATION_GROUPS)
    }

    return {
        "schema": SCHEMA,
        "mode": "READ_ONLY",
        "generator": "Scripts/build_supernode_command_center.py",
        "source": {
            "registry": "config/supernodes/supernode-registry.v1.yaml",
            "registrySchema": registry.get("schema"),
            "registryVersion": registry.get("version"),
            "registrySha256": registry_sha256,
            "certificationGenerator": matrix["generator"],
            "certificationSchema": matrix["schema"],
            "sourceRevision": source_revision,
        },
        "controls": {
            "mutatingControls": [],
            "approvalsRecordedInConsole": False,
            "approvalPath": APPROVAL_PATH,
            "writeGate": registry.get("writeGate"),
            "killSwitch": "Owner-held; not exposed by this console.",
        },
        "dimensions": matrix["dimensions"],
        "summary": {
            "nodes": len(nodes),
            "byCertification": matrix["summary"]["byCertification"],
            "byCategory": _count(n["category"] for n in nodes),
            "byHosting": _count(n["hosting"] for n in nodes),
            "byStatus": _count(n["status"] for n in nodes),
            "byApprovalState": _count(a["state"] for a in approvals),
            "statusBlockedNodes": sum(1 for n in nodes if n["statusBlocked"]),
            "nodesWithBlockers": sum(1 for n in nodes if n["blockers"]),
            "openBlockers": len(matrix["blockers"]),
            "blockerOwners": len(blockers_by_owner),
            "externalIdentitiesVerified": sum(
                1 for n in nodes if (n["externalIdentity"] or {}).get("verified")
            ),
            "externalIdentitiesDeclared": sum(
                1 for n in nodes if n["externalIdentity"] is not None
            ),
        },
        "dimensionCoverage": coverage,
        "nodes": nodes,
        "blockersByOwner": blockers_by_owner,
        "approvals": approvals,
        "federation": federation,
    }


def render(registry_path: Path, source_revision: str | None = None) -> str:
    raw = registry_path.read_bytes()
    registry = registry_validator._load(registry_path)
    snapshot = build(registry, hashlib.sha256(raw).hexdigest(), source_revision)
    return json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--registry", type=Path, default=registry_validator.DEFAULT_REGISTRY
    )
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--source-revision", default=None)
    parser.add_argument(
        "--check", action="store_true", help="fail if --out is missing or stale"
    )
    args = parser.parse_args(argv)
    try:
        text = render(args.registry, args.source_revision)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    if args.check:
        if not args.out.exists() or args.out.read_text(encoding="utf-8") != text:
            print(f"Stale command-center snapshot: {args.out}", file=sys.stderr)
            print(
                "Run: python Scripts/build_supernode_command_center.py", file=sys.stderr
            )
            return 1
        print("Command-center snapshot is up to date.")
        return 0
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text, encoding="utf-8", newline="\n")
    print(f"Wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
