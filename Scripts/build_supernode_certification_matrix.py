#!/usr/bin/env python3
"""Build the OMEGA777 Part XXI certification matrix from the SuperNode registry.

Every cell is derived from evidence recorded in
config/supernodes/supernode-registry.v1.yaml. Nothing is self-asserted:
a dimension PASSes only when evidence of the required kind (and authority)
is present. Output is deterministic (no timestamps) so CI can detect drift.

  python Scripts/build_supernode_certification_matrix.py          # write
  python Scripts/build_supernode_certification_matrix.py --check  # fail on drift
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "validate_supernode_registry", ROOT / "Scripts" / "validate_supernode_registry.py"
)
registry_validator = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(registry_validator)
_omega_spec = importlib.util.spec_from_file_location(
    "build_omega_capability_certification",
    ROOT / "Scripts" / "build_omega_capability_certification.py",
)
omega_certification = importlib.util.module_from_spec(_omega_spec)
_omega_spec.loader.exec_module(omega_certification)

JSON_OUT = ROOT / "config" / "supernodes" / "certification-matrix.v1.json"
MD_OUT = ROOT / "docs" / "omegafinal" / "SUPERNODE-CERTIFICATION-MATRIX.md"

PASS, PARTIAL, FAIL, NOT_EVIDENCED, NA = (
    "PASS",
    "PARTIAL",
    "FAIL",
    "NOT_EVIDENCED",
    "N/A",
)
INTERNAL_ASSERTION = "INTERNAL_ASSERTION"
FAILED_STATUSES = {
    "NOT_FOUND",
    "UNCLAIMED",
    "DEGRADED",
    "CONNECTOR_MISSING",
    "EXTERNALLY_BLOCKED",
    "NOT_VERIFIED",
}
AI_CATEGORIES = {"AI_FEDERATION"}
SETTLEMENT_CATEGORIES = {"INSTITUTIONAL", "SETTLEMENT", "TREASURY"}

DIMENSIONS = (
    "Discovery",
    "Identity",
    "Ownership",
    "Registration",
    "Enrollment",
    "Security",
    "Networking",
    "Trust",
    "Federation",
    "Services",
    "Data",
    "Events",
    "AI",
    "Memory",
    "Banking",
    "Settlement",
    "Audit",
    "Observability",
    "Resilience",
    "Governance",
    "Production",
    "Omega",
)


def _kinds(node: dict, authority: str | None = None) -> set[str]:
    """Evidence kinds backed by an authority allowed for that kind.

    Failed probes are diagnostic only and never count as evidence.
    """
    allowed = registry_validator.EVIDENCE_AUTHORITIES
    return {
        ev.get("kind")
        for ev in node.get("evidence") or []
        if ev.get("authority") in allowed.get(ev.get("kind"), ())
        and (authority is None or ev.get("authority") == authority)
        and (
            ev.get("kind") not in registry_validator.PROBE_KINDS
            or ev.get("result") == "OK"
        )
    }


def _has(node: dict, kind: str, authority: str | None = None) -> bool:
    return kind in _kinds(node, authority)


def _evidenced(node: dict, kind: str, authority: str | None = None) -> str:
    return PASS if _has(node, kind, authority) else NOT_EVIDENCED


def _external(node: dict) -> bool:
    return node.get("hosting") == "EXTERNAL_OPERATOR"


def _uses_memory(node: dict) -> bool:
    caps = node.get("capabilities") or {}
    return any(caps.get(c, "NONE") != "NONE" for c in ("memoryRead", "memoryWrite"))


def evaluate(node: dict, omega_uncertified: int = 0) -> dict[str, str]:
    status = node.get("status")
    category = node.get("category")
    institutional = category == "INSTITUTIONAL"
    ai = category in AI_CATEGORIES or node.get("federationGroup") is not None
    ext_verified = (node.get("externalIdentity") or {}).get("verified") is True
    probe = _has(node, "HTTP_PROBE")
    bank_statement = _has(node, "BANK_STATEMENT", "BANK")

    cells: dict[str, str] = {}
    cells["Discovery"] = (
        FAIL
        if status in {"NOT_FOUND", "PLANNED", "UNCLAIMED"}
        else PASS if (probe or bank_statement) else PARTIAL
    )
    if _external(node):
        cells["Identity"] = PASS if ext_verified else FAIL
    elif institutional:
        cells["Identity"] = PARTIAL if node.get("knownDrift") else PASS
    else:
        cells["Identity"] = FAIL if status == "UNCLAIMED" else PASS
    cells["Ownership"] = FAIL if node.get("operator") in (None, "", "UNKNOWN") else PASS
    cells["Registration"] = PASS
    cells["Enrollment"] = _evidenced(node, "ENROLLMENT")

    if _has(node, "CREDENTIAL_VALIDATION") or bank_statement:
        cells["Security"] = PASS
    elif status in FAILED_STATUSES or status == "BANK_CHANNEL_PENDING":
        cells["Security"] = FAIL
    else:
        cells["Security"] = NOT_EVIDENCED

    if status in {"UNCLAIMED", "DEGRADED", "BANK_CHANNEL_PENDING"}:
        cells["Networking"] = FAIL
    elif _has(node, "BIDIRECTIONAL_CONNECTIVITY") or bank_statement:
        cells["Networking"] = PASS
    elif probe:
        cells["Networking"] = PARTIAL
    else:
        cells["Networking"] = NOT_EVIDENCED

    if _has(node, "TRUST_RELATIONSHIP"):
        cells["Trust"] = PASS
    else:
        cells["Trust"] = FAIL if _external(node) else NOT_EVIDENCED

    if ai or _external(node):
        cells["Federation"] = PASS if _has(node, "FEDERATION_HANDSHAKE") else FAIL
    else:
        cells["Federation"] = NA

    if status == "LIVE_HTTP" or _has(node, "SERVICE_INTEGRATION"):
        cells["Services"] = PASS if _has(node, "SERVICE_INTEGRATION") else PARTIAL
    elif status == "BANK_EVIDENCE_PARTIAL":
        cells["Services"] = PARTIAL
    elif status in FAILED_STATUSES or status in {
        "CONNECTOR_PARTIAL",
        "BANK_CHANNEL_PENDING",
    }:
        cells["Services"] = FAIL
    else:
        cells["Services"] = NOT_EVIDENCED

    if _has(node, "DATA_CONTRACT"):
        cells["Data"] = PASS
    else:
        cells["Data"] = PARTIAL if bank_statement else NOT_EVIDENCED
    cells["Events"] = _evidenced(node, "EVENT_DELIVERY")
    cells["AI"] = _evidenced(node, "AI_CAPABILITY") if ai else NA
    if ai or _uses_memory(node):
        if _has(node, "MEMORY_AUTHORIZATION"):
            cells["Memory"] = PASS
        else:
            cells["Memory"] = FAIL if _external(node) else NOT_EVIDENCED
    else:
        cells["Memory"] = NA

    if institutional:
        if _has(node, "INSTITUTION_AGREEMENT", "BANK"):
            cells["Banking"] = PASS
        else:
            cells["Banking"] = PARTIAL if bank_statement else FAIL
    else:
        cells["Banking"] = NA

    if category in SETTLEMENT_CATEGORIES:
        if _has(node, "SETTLEMENT_FINALITY", "BANK"):
            cells["Settlement"] = PASS
        elif _has(node, "BALANCE_ASSERTION", "INTERNAL"):
            cells["Settlement"] = INTERNAL_ASSERTION
        else:
            cells["Settlement"] = NOT_EVIDENCED
    else:
        cells["Settlement"] = NA

    cells["Audit"] = _evidenced(node, "AUDIT_TRAIL")
    if _has(node, "OBSERVABILITY"):
        cells["Observability"] = PASS
    else:
        cells["Observability"] = PARTIAL if probe else NOT_EVIDENCED
    cells["Resilience"] = _evidenced(node, "FAILOVER_TEST")
    cells["Governance"] = _evidenced(node, "GOVERNANCE_APPROVAL")
    cells["Production"] = (
        PASS
        if _has(node, "PRODUCTION_ACCEPTANCE", "OPERATOR")
        or _has(node, "PRODUCTION_ACCEPTANCE", "BANK")
        else NOT_EVIDENCED
    )
    applicable = [v for v in cells.values() if v != NA]
    blocked = status in registry_validator.BLOCKED_STATUSES or bool(
        node.get("blockers")
    )
    cells["Omega"] = (
        PASS
        if not blocked and not omega_uncertified and all(v == PASS for v in applicable)
        else FAIL
    )
    return {d: cells[d] for d in DIMENSIONS}


def mqsga_audit_requirement(node: dict, registry: dict) -> dict:
    """Prepare the 16 gate audit request without issuing an audit verdict.

    A static registry cannot verify a harmonic seal or an independent auditor's
    permissions. Only the authenticated MQSGA audit store can supply a durable
    and independently verified outcome. Any absence stays NOT_EVIDENCED.
    """
    policy = (registry.get("remediationPolicy") or {}).get("mqsga") or {}
    gates = policy.get("gates") or []
    return {
        "subjectId": node["id"],
        "status": "NOT_EVIDENCED",
        "auditId": None,
        "outcome": None,
        "auditComplete": False,
        "sealVerified": False,
        "independentAuditorVerified": False,
        "deployedDigestVerified": False,
        "persistenceVerified": False,
        "requiredKinds": [
            policy.get("auditKind"),
            policy.get("afterDeploymentAuditKind"),
        ],
        "requiredGateCount": len(gates),
        "gateVerdicts": {gate: "NOT_RUN" for gate in gates},
        "acceptance": (
            "Verify all 16 gates with independently authenticated source receipts, "
            "auditor != owner/implementer/signers, durable immutable MQSGA record, "
            "seal verification and exact deployed digest; require ControlsVerified "
            "and independently signed production acceptance."
        ),
    }


def remediation_queue(registry: dict, rows: list[dict]) -> dict:
    """Derive evidence collection lanes; never infer permissions or acceptance.

    External integrations are operator-controlled even when the record has
    source files or reachable endpoints. Internal nodes may gather engineering
    receipts, but bank finality, federation rights and approvals require their
    independent authorities.
    """
    policy = registry.get("remediationPolicy") or {}
    engineering = set(policy.get("engineeringEvidenceDimensions") or [])
    by_id = {n["id"]: n for n in registry["nodes"]}
    items = []
    for row in rows:
        if row["certification"] == "CERTIFIED":
            continue
        node = by_id[row["id"]]
        hosting = node["hosting"]
        external = hosting == "EXTERNAL_OPERATOR"
        track = (
            "EXTERNAL_OPERATOR"
            if external
            else (
                "BANK_FACING"
                if hosting == "KORENET_HOSTED_BANK_FACING"
                else "KORENET_INTERNAL"
            )
        )
        internal_dims = (
            sorted(d for d in row["outstandingDimensions"] if d in engineering)
            if not external
            else []
        )
        independent_dims = sorted(
            d for d in row["outstandingDimensions"] if d not in internal_dims
        )
        items.append(
            {
                "id": row["id"],
                "track": track,
                "engineeringEvidenceDimensions": internal_dims,
                "independentEvidenceDimensions": independent_dims,
                "blockerOwners": sorted(
                    {
                        str(b.get("owner") or "UNKNOWN")
                        for b in node.get("blockers") or []
                    }
                ),
                "evidenceState": "REQUIRES_INDEPENDENT_VERIFICATION",
            }
        )
    return {
        "mode": policy.get("mode", "EVIDENCE_ONLY"),
        "acceptance": policy.get("acceptance", "INDEPENDENT_REVIEW_REQUIRED"),
        "summary": {
            "pending": len(items),
            "internal": sum(x["track"] != "EXTERNAL_OPERATOR" for x in items),
            "externalOperator": sum(x["track"] == "EXTERNAL_OPERATOR" for x in items),
        },
        "nodes": items,
    }


def build(registry: dict) -> dict:
    errors = registry_validator.validate(registry)
    if errors:
        raise ValueError("registry is invalid: " + "; ".join(errors))
    rows, blockers = [], []
    omega_gaps = omega_certification.uncertified_by_node(registry)
    for node in registry["nodes"]:
        cells = evaluate(node, omega_gaps.get(node["id"], 0))
        missing = [d for d, v in cells.items() if v not in (PASS, NA)]
        rows.append(
            {
                "id": node["id"],
                "displayName": node["displayName"],
                "category": node["category"],
                "hosting": node["hosting"],
                "status": node["status"],
                "federationGroup": node.get("federationGroup"),
                "bic": (node.get("institution") or {}).get("bic"),
                # MQSGA is an additional independent release criterion.
                # The offline generator never converts a registry assertion
                # into a verified sealed audit, even if all Part XXI dimensions
                # were made PASS by submitted registry entries.
                "certification": "NOT_CERTIFIED",
                "outstandingDimensions": missing,
                "dimensions": cells,
                "mqsga": mqsga_audit_requirement(node, registry),
            }
        )
        for b in node.get("blockers") or []:
            blockers.append(
                {
                    "node": node["id"],
                    "owner": b["owner"],
                    "requirement": b["requirement"],
                }
            )
    counts: dict[str, int] = {}
    for r in rows:
        counts[r["certification"]] = counts.get(r["certification"], 0) + 1
    return {
        "schema": "korenet.supernode-certification-matrix/v1",
        "source": "config/supernodes/supernode-registry.v1.yaml",
        "generator": "Scripts/build_supernode_certification_matrix.py",
        "dimensions": list(DIMENSIONS),
        "summary": {
            "nodes": len(rows),
            "byCertification": dict(sorted(counts.items())),
        },
        "nodes": rows,
        "blockers": blockers,
        "remediation": remediation_queue(registry, rows),
        "mqsga": {
            "schema": "korenet.supernode-mqsga-requirements/v1",
            "gates": list((registry["remediationPolicy"]["mqsga"])["gates"]),
            "summary": {
                "required": len(rows),
                "notEvidenced": sum(
                    r["mqsga"]["status"] == "NOT_EVIDENCED" for r in rows
                ),
                "independentlyVerified": 0,
            },
            "authoritativeSource": (
                "KoreNet.OmegaEngine/Mqsga/IMqsgaAuditStore.cs; "
                "KoreNet.OmegaEngine/Mqsga/MqsgaAuditEngine.cs"
            ),
            "offlineVerification": "NOT_POSSIBLE: requires authenticated durable audit store",
        },
    }


def _table(rows: list[dict], columns: list[tuple[str, str]]) -> list[str]:
    out = [
        "| " + " | ".join(h for h, _ in columns) + " |",
        "|" + "---|" * len(columns),
    ]
    for r in rows:
        out.append("| " + " | ".join(str(r.get(k) or "") for _, k in columns) + " |")
    return out


def render_markdown(matrix: dict, registry: dict) -> str:
    by_id = {n["id"]: n for n in registry["nodes"]}
    lines = [
        "# OMEGA777 Part XXI certification matrix",
        "",
        "Generated by `Scripts/build_supernode_certification_matrix.py` from",
        "`config/supernodes/supernode-registry.v1.yaml`. Do not edit by hand.",
        "A cell is `PASS` only when the registry carries evidence of the required",
        "kind and authority; `INTERNAL_ASSERTION` marks internal ledger figures",
        "that are not bank-authoritative settlement evidence (rule XX.4).",
        "`Omega` also requires every applicable Omega capability to be CERTIFIED",
        "(see `docs/omegafinal/OMEGA-CAPABILITY-CERTIFICATION.md`).",
        "",
        f"**Nodes:** {matrix['summary']['nodes']}. "
        + ", ".join(
            f"**{k}:** {v}" for k, v in matrix["summary"]["byCertification"].items()
        ),
        "",
        "## Full matrix",
        "",
        "MQSGA certification requires an independently verified, seal-valid,",
        "durably stored audit with all 16 gates passing and the verified deployed",
        "image digest. Registry or HTTP evidence alone never satisfies MQSGA.",
        "",
    ]
    dims = matrix["dimensions"]
    flat = [{"id": r["id"], **r["dimensions"]} for r in matrix["nodes"]]
    lines += _table(flat, [("Node", "id")] + [(d, d) for d in dims])

    lines += ["", "## Institutional deployment matrix", ""]
    inst = []
    for r in matrix["nodes"]:
        if r["category"] != "INSTITUTIONAL":
            continue
        n = by_id[r["id"]]
        inst.append(
            {
                **r,
                "country": (n.get("institution") or {}).get("country"),
                "banking": r["dimensions"]["Banking"],
                "settlement": r["dimensions"]["Settlement"],
            }
        )
    lines += _table(
        inst,
        [
            ("Node", "id"),
            ("BIC", "bic"),
            ("Country", "country"),
            ("Hosting", "hosting"),
            ("Status", "status"),
            ("Banking", "banking"),
            ("Settlement", "settlement"),
            ("Certification", "certification"),
        ],
    )

    for title, group in (
        ("General Benjii federation matrix", "GENERAL_BENJII"),
        ("ChatGPT and Copilot integration matrix", "CHATGPT_COPILOT"),
    ):
        lines += ["", f"## {title}", ""]
        rows = []
        for r in matrix["nodes"]:
            if r["federationGroup"] != group:
                continue
            n = by_id[r["id"]]
            ext = n.get("externalIdentity") or {}
            caps = n.get("capabilities") or {}
            rows.append(
                {
                    **r,
                    "host": n.get("host") or "none",
                    "identity": (
                        "external verified"
                        if ext.get("verified")
                        else (
                            f"external level {ext.get('level', 0)}"
                            if ext
                            else "internal"
                        )
                    ),
                    "perms": ", ".join(
                        f"{k}={v}" for k, v in sorted(caps.items()) if v != "NONE"
                    )
                    or "none",
                    "federation": r["dimensions"]["Federation"],
                    "memory": r["dimensions"]["Memory"],
                }
            )
        lines += _table(
            rows,
            [
                ("Node", "id"),
                ("Host", "host"),
                ("Hosting", "hosting"),
                ("Identity", "identity"),
                ("Status", "status"),
                ("Permissions", "perms"),
                ("Federation", "federation"),
                ("Memory", "memory"),
                ("Certification", "certification"),
            ],
        )

    lines += ["", "## Remaining blockers", ""]
    lines += _table(
        matrix["blockers"],
        [("Node", "node"), ("Owner", "owner"), ("Requirement", "requirement")],
    )
    plan = matrix["remediation"]
    summary = plan["summary"]
    lines += [
        "",
        "## Evidence-only remediation queue",
        "",
        "Engineering items are proposals for collecting and validating evidence,",
        "not authority to change production, accept settlement or certify a node.",
        "External operator and bank claims need independent source receipts.",
        "",
        f"**Pending:** {summary['pending']}; **Internal:** {summary['internal']}; "
        f"**External operator:** {summary['externalOperator']}.",
        "",
    ]
    queue_rows = [
        {
            "id": item["id"],
            "track": item["track"],
            "engineering": ", ".join(item["engineeringEvidenceDimensions"]) or "none",
            "independent": ", ".join(item["independentEvidenceDimensions"]) or "none",
            "owners": ", ".join(item["blockerOwners"]) or "none",
        }
        for item in plan["nodes"]
    ]
    lines += _table(
        queue_rows,
        [
            ("Node", "id"),
            ("Track", "track"),
            ("Engineering evidence to collect", "engineering"),
            ("Independent evidence needed", "independent"),
            ("Existing blocker owner(s)", "owners"),
        ],
    )
    lines += [
        "",
        "## MQSGA — independent 16-gate audit and remediation",
        "",
        "All records below are audit **requirements**, not completed audits.",
        "The offline generator has no authority to seal, approve or certify.",
        "Auditor identity must differ from the subject's owner and signers.",
        "The accepted audit requires every gate PASS, ControlsVerified, seal",
        "verification against the durable store, an exact deployed digest,",
        "and independently evidenced production acceptance.",
        "",
        f"**Audit required:** {matrix['mqsga']['summary']['required']}; "
        f"**Not evidenced:** {matrix['mqsga']['summary']['notEvidenced']}; "
        f"**Independently verified:** {matrix['mqsga']['summary']['independentlyVerified']}.",
        "",
        "**Required gates:** " + ", ".join(matrix["mqsga"]["gates"]),
        "",
    ]
    lines += _table(
        [
            {
                "id": row["id"],
                "status": row["mqsga"]["status"],
                "auditId": row["mqsga"]["auditId"] or "none",
                "gates": f"{row['mqsga']['requiredGateCount']} NOT_RUN",
                "next": "Independent PreDeployment/PostDeployment MQSGA verification",
            }
            for row in matrix["nodes"]
        ],
        [
            ("Supernode", "id"),
            ("MQSGA status", "status"),
            ("Verified audit ID", "auditId"),
            ("Gate backlog", "gates"),
            ("Acceptance", "next"),
        ],
    )
    return "\n".join(lines) + "\n"


def render(registry: dict) -> tuple[str, str]:
    matrix = build(registry)
    return json.dumps(matrix, indent=2, ensure_ascii=False) + "\n", render_markdown(
        matrix, registry
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--registry", type=Path, default=registry_validator.DEFAULT_REGISTRY
    )
    parser.add_argument(
        "--check", action="store_true", help="fail if outputs are stale"
    )
    args = parser.parse_args(argv)
    registry = registry_validator._load(args.registry)
    try:
        json_text, md_text = render(registry)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    stale = [
        str(path.relative_to(ROOT))
        for path, text in ((JSON_OUT, json_text), (MD_OUT, md_text))
        if not path.exists() or path.read_text(encoding="utf-8") != text
    ]
    if args.check:
        if stale:
            print(
                "Stale certification matrix outputs: " + ", ".join(stale),
                file=sys.stderr,
            )
            print(
                "Run: python Scripts/build_supernode_certification_matrix.py",
                file=sys.stderr,
            )
            return 1
        print("Certification matrix is up to date.")
        return 0
    for path, text in ((JSON_OUT, json_text), (MD_OUT, md_text)):
        path.write_text(text, encoding="utf-8", newline="\n")
    print(f"Wrote {JSON_OUT.relative_to(ROOT)} and {MD_OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
