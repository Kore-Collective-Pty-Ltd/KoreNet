#!/usr/bin/env python3
"""Validate the canonical SuperNode registry (config/supernodes/supernode-registry.v1.yaml).

Fail-closed: any violation exits non-zero. Read-only; never mutates state.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REGISTRY = ROOT / "config" / "supernodes" / "supernode-registry.v1.yaml"

CATEGORIES = {
    "GLOBAL_SOVEREIGN",
    "REGIONAL",
    "COUNTRY",
    "INSTITUTIONAL",
    "SETTLEMENT",
    "TREASURY",
    "BLOCKCHAIN",
    "AI_FEDERATION",
    "SECURITY_COMPLIANCE",
    "OBSERVER",
    "ECOSYSTEM",
}
HOSTING = {
    "KORENET_HOSTED",
    "KORENET_HOSTED_BANK_FACING",
    "BANK_RESIDENT",
    "EXTERNAL_OPERATOR",
}
STATUSES = {
    "PLANNED",
    "NOT_FOUND",
    "REPO_ONLY",
    "LIVE_HTTP",
    "DEGRADED",
    "UNCLAIMED",
    "CONNECTOR_MISSING",
    "CONNECTOR_PARTIAL",
    "BANK_CHANNEL_PENDING",
    "BANK_EVIDENCE_PARTIAL",
    "EXTERNALLY_BLOCKED",
    "NOT_VERIFIED",
}
BLOCKED_STATUSES = {
    "PLANNED",
    "NOT_FOUND",
    "UNCLAIMED",
    "DEGRADED",
    "CONNECTOR_MISSING",
    "CONNECTOR_PARTIAL",
    "BANK_CHANNEL_PENDING",
    "BANK_EVIDENCE_PARTIAL",
    "EXTERNALLY_BLOCKED",
    "NOT_VERIFIED",
}
ACCESS = {"NONE", "READ", "WRITE_GATED"}
FEDERATION_GROUPS = {"GENERAL_BENJII", "CHATGPT_COPILOT"}
FINANCIAL_CAPS = {
    "paymentInitiation",
    "settlementExecution",
    "ledgerWrite",
    "vaultWrite",
    "fundMovement",
}
REQUIRED_FINANCIAL_CAPS = {"paymentInitiation", "ledgerWrite", "vaultWrite"}
AUTHORITIES = {"BANK", "INTERNAL", "OPERATOR", "PUBLIC_PROBE"}
BANK_ONLY_KINDS = {"SETTLEMENT_FINALITY", "INSTITUTION_AGREEMENT", "BANK_STATEMENT"}
_ATTESTED = frozenset({"INTERNAL", "OPERATOR", "BANK"})
EVIDENCE_AUTHORITIES = {
    "HTTP_PROBE": frozenset({"PUBLIC_PROBE"}),
    "CONNECTOR_PROBE": frozenset({"INTERNAL"}),
    "BANK_STATEMENT": frozenset({"BANK"}),
    "INSTITUTION_AGREEMENT": frozenset({"BANK"}),
    "SETTLEMENT_FINALITY": frozenset({"BANK"}),
    "BALANCE_ASSERTION": frozenset({"INTERNAL"}),
    "ENROLLMENT": _ATTESTED,
    "CREDENTIAL_VALIDATION": _ATTESTED,
    "BIDIRECTIONAL_CONNECTIVITY": _ATTESTED,
    "TRUST_RELATIONSHIP": _ATTESTED,
    "FEDERATION_HANDSHAKE": _ATTESTED,
    "SERVICE_INTEGRATION": _ATTESTED,
    "DATA_CONTRACT": _ATTESTED,
    "EVENT_DELIVERY": _ATTESTED,
    "AI_CAPABILITY": frozenset({"INTERNAL", "OPERATOR"}),
    "MEMORY_AUTHORIZATION": frozenset({"OPERATOR"}),
    "AUDIT_TRAIL": _ATTESTED,
    "OBSERVABILITY": _ATTESTED,
    "FAILOVER_TEST": _ATTESTED,
    "GOVERNANCE_APPROVAL": frozenset({"OPERATOR"}),
    "PRODUCTION_ACCEPTANCE": frozenset({"OPERATOR", "BANK"}),
}
PROBE_KINDS = {"HTTP_PROBE", "CONNECTOR_PROBE"}
PROBE_RESULTS = {"OK", "FAILED"}
# Must match KoreNet.OmegaEngine/Mqsga/MqsgaAuditEngine.cs MqsgaGates.All.
MQSGA_GATES = (
    "BUILD",
    "UNIT",
    "INTEGRATION",
    "SECURITY",
    "CRYPTO",
    "POLICY",
    "AUTHORIZATION",
    "RECONCILIATION",
    "FAILURE",
    "CHAOS",
    "RECOVERY",
    "SBOM",
    "CONTAINER_SCAN",
    "DEPLOYMENT",
    "POST_DEPLOYMENT",
    "AUDIT",
)
REQUIRED = (
    "id",
    "displayName",
    "category",
    "hosting",
    "operator",
    "status",
    "capabilities",
)


def _load(path: Path) -> dict:
    with path.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def _bic8(value: str | None) -> str:
    return (value or "").strip().upper()[:8]


def validate(registry: dict, root: Path = ROOT) -> list[str]:
    errors: list[str] = []
    if registry.get("schema") != "korenet.supernode-registry/v1":
        errors.append("schema must be korenet.supernode-registry/v1")
    if registry.get("mode") != "FAIL_CLOSED":
        errors.append("mode must be FAIL_CLOSED")
    write_gate = registry.get("writeGate")
    if not write_gate:
        errors.append("writeGate must be declared")

    # The remediation policy describes *which receipts to collect*. It never
    # authorizes an agent to grant itself trust, execute settlement or declare
    # production certification. Every known Part XXI dimension has one owner lane.
    policy = registry.get("remediationPolicy")
    if policy is not None:
        dims = {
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
        }
        if not isinstance(policy, dict):
            errors.append("remediationPolicy must be an object")
        else:
            if policy.get("mode") != "EVIDENCE_ONLY":
                errors.append("remediationPolicy.mode must be EVIDENCE_ONLY")
            if policy.get("acceptance") != "INDEPENDENT_REVIEW_REQUIRED":
                errors.append("remediationPolicy must require independent review")
            for key in (
                "externalAiRequiresOperatorIdentity",
                "noAutomaticFinancialExecution",
                "noAutomaticProductionAcceptance",
            ):
                if policy.get(key) is not True:
                    errors.append(f"remediationPolicy.{key} must be true")
            engineering = policy.get("engineeringEvidenceDimensions")
            gated = policy.get("authorityGatedDimensions")
            if (
                not isinstance(engineering, list)
                or not isinstance(gated, list)
                or not all(isinstance(d, str) for d in engineering + gated)
            ):
                errors.append("remediationPolicy dimensions must be string lists")
            else:
                lanes = engineering + gated
                if len(lanes) != len(set(lanes)) or set(lanes) != dims:
                    errors.append(
                        "remediationPolicy dimensions must uniquely partition Part XXI"
                    )
                if {"Banking", "Settlement", "Federation"} & set(engineering):
                    errors.append(
                        "remediationPolicy cannot internally authorize bank/federation evidence"
                    )
            bank_kinds = policy.get("bankAuthoritativeEvidence")
            if (
                not isinstance(bank_kinds, list)
                or set(bank_kinds) != BANK_ONLY_KINDS
                or len(bank_kinds) != len(BANK_ONLY_KINDS)
            ):
                errors.append(
                    "remediationPolicy must preserve bank-only evidence kinds"
                )

            mqsga = policy.get("mqsga")
            if not isinstance(mqsga, dict):
                errors.append(
                    "remediationPolicy.mqsga must define an independent audit"
                )
            else:
                required_values = {
                    "required": True,
                    "mode": "INDEPENDENT_AUDIT_REQUIRED",
                    "auditKind": "PreDeployment",
                    "afterDeploymentAuditKind": "PostDeployment",
                    "successfulOutcome": "ControlsVerified",
                    "requireAllGatesPass": True,
                    "requireAuditComplete": True,
                    "requireSealVerification": True,
                    "requireIndependentAuditor": True,
                    "requireDurableAuditStore": True,
                    "requiredPersistenceMode": "mssql:omega_mqsga",
                    "requireDeployedDigestBinding": True,
                    "preventSelfCertification": True,
                }
                for key, expected in required_values.items():
                    if mqsga.get(key) != expected or type(mqsga.get(key)) is not type(
                        expected
                    ):
                        errors.append(
                            f"remediationPolicy.mqsga.{key} must be {expected!r}"
                        )
                if mqsga.get("gates") != list(MQSGA_GATES):
                    errors.append(
                        "remediationPolicy.mqsga.gates must match the canonical 16 MQSGA gates"
                    )

    nodes = registry.get("nodes") or []
    if not isinstance(nodes, list) or not nodes:
        return errors + ["nodes must be a non-empty list"]

    seen_ids: set[str] = set()
    seen_hosts: dict[str, str] = {}
    seen_wiring: dict[str, str] = {}

    for idx, node in enumerate(nodes):
        nid = node.get("id") or f"<index {idx}>"
        err = lambda msg, nid=nid: errors.append(f"{nid}: {msg}")  # noqa: E731

        for field in REQUIRED:
            if field not in node or node[field] in (None, ""):
                err(f"missing required field '{field}'")
        if nid in seen_ids:
            err("duplicate id")
        seen_ids.add(nid)

        category, hosting, status = (
            node.get("category"),
            node.get("hosting"),
            node.get("status"),
        )
        if category not in CATEGORIES:
            err(f"unknown category {category!r}")
        if hosting not in HOSTING:
            err(f"unknown hosting {hosting!r}")
        if status not in STATUSES:
            err(f"unknown status {status!r}")
        if "certification" in node and (node["certification"] or {}).get(
            "status"
        ) not in (None, "NOT_CERTIFIED"):
            err(
                "certification is computed from evidence; it may not be self-asserted in the registry"
            )
        # A registry entry is not the independently authenticated MQSGA audit
        # store. It cannot promote its own audit state even with an audit ID.
        if "mqsga" in node:
            err("MQSGA outcomes cannot be self-asserted in the node registry")

        for host in [node.get("host"), *(node.get("aliases") or [])]:
            if not host:
                continue
            if host in seen_hosts:
                err(f"host {host} already claimed by {seen_hosts[host]}")
            seen_hosts[host] = nid

        group = node.get("federationGroup")
        if group is not None and group not in FEDERATION_GROUPS:
            err(f"unknown federationGroup {group!r}")

        caps = node.get("capabilities") or {}
        for cap, access in caps.items():
            if access not in ACCESS:
                err(f"capability {cap} has invalid access {access!r}")
            if access == "WRITE_GATED" and not write_gate:
                err(f"capability {cap} is WRITE_GATED but no writeGate is declared")
        missing_fin = REQUIRED_FINANCIAL_CAPS - caps.keys()
        if missing_fin:
            err(f"capabilities must explicitly declare {sorted(missing_fin)}")
        if category == "AI_FEDERATION":
            for cap in FINANCIAL_CAPS & caps.keys():
                if caps[cap] != "NONE":
                    err(
                        f"AI federation node may not hold {cap}={caps[cap]} (rule XX.12)"
                    )
        if (
            caps.get("paymentInitiation", "NONE") != "NONE"
            or caps.get("fundMovement", "NONE") != "NONE"
        ):
            err(
                "no registry node may hold paymentInitiation/fundMovement; payments run only through gated runbooks"
            )

        evidence = node.get("evidence") or []
        for ev in evidence:
            kind, authority = ev.get("kind"), ev.get("authority")
            if authority not in AUTHORITIES:
                err(f"evidence {kind} has invalid authority {authority!r}")
            if kind in BANK_ONLY_KINDS and authority != "BANK":
                err(f"evidence kind {kind} must be bank-authored (rule XX.4)")
            allowed = EVIDENCE_AUTHORITIES.get(kind)
            if allowed is None:
                err(f"unknown evidence kind {kind!r}")
            elif authority in AUTHORITIES and authority not in allowed:
                err(f"evidence {kind} cannot be established by {authority} authority")
            if kind in PROBE_KINDS and ev.get("result") not in PROBE_RESULTS:
                err(f"evidence {kind} needs result OK or FAILED")
            if not ev.get("ref"):
                err(f"evidence {kind} needs a ref")
        bank_kinds = {
            ev.get("kind") for ev in evidence if ev.get("authority") == "BANK"
        }
        if hosting == "BANK_RESIDENT" and "INSTITUTION_AGREEMENT" not in bank_kinds:
            err(
                "BANK_RESIDENT hosting requires bank-authored INSTITUTION_AGREEMENT evidence"
            )
        if status == "BANK_EVIDENCE_PARTIAL" and not bank_kinds:
            err(
                "BANK_EVIDENCE_PARTIAL requires at least one bank-authored evidence item"
            )
        if status == "LIVE_HTTP" and not any(
            ev.get("kind") == "HTTP_PROBE" and ev.get("result") == "OK"
            for ev in evidence
        ):
            err("LIVE_HTTP requires a successful HTTP_PROBE")

        if status in BLOCKED_STATUSES:
            blockers = node.get("blockers") or []
            if not blockers:
                err(f"status {status} requires at least one blocker")
            for b in blockers:
                if not b.get("owner") or not b.get("requirement"):
                    err("each blocker needs an owner and a requirement")

        if hosting == "EXTERNAL_OPERATOR":
            ext = node.get("externalIdentity")
            if not isinstance(ext, dict):
                err("EXTERNAL_OPERATOR nodes must declare externalIdentity")
            elif ext.get("verified") is True:
                for field in ("operator", "agentId", "endpoint", "evidenceRef"):
                    if not ext.get(field):
                        err(f"externalIdentity.verified requires {field}")
                if status == "NOT_VERIFIED":
                    err("externalIdentity.verified contradicts status NOT_VERIFIED")
            elif status not in {"NOT_VERIFIED", "NOT_FOUND", "PLANNED", "REPO_ONLY"}:
                err(f"unverified external identity cannot have status {status}")

        for ref_field in ("source", "agent"):
            ref = node.get(ref_field)
            if ref and not (root / ref).exists():
                err(f"{ref_field} path does not exist: {ref}")
        inst = node.get("institution") or {}
        if category == "INSTITUTIONAL":
            if not inst.get("bic"):
                err("INSTITUTIONAL nodes need institution.bic")
            profile = inst.get("profile")
            if profile:
                ppath = root / profile
                if not ppath.exists():
                    err(f"bank profile does not exist: {profile}")
                elif _bic8(_load(ppath).get("swiftCode")) != _bic8(inst.get("bic")):
                    err(f"BIC {inst.get('bic')} disagrees with {profile}")

        wkey = node.get("wiringKey")
        if wkey:
            if wkey in seen_wiring:
                err(f"wiringKey {wkey} already used by {seen_wiring[wkey]}")
            seen_wiring[wkey] = nid

    wiring_path = (registry.get("sources") or {}).get("bankWiring")
    if wiring_path:
        wiring = _load(root / wiring_path).get("nodes") or {}
        for key in sorted(set(wiring) - set(seen_wiring)):
            errors.append(f"bank wiring node '{key}' is not in the registry")
        for key in sorted(set(seen_wiring) - set(wiring)):
            errors.append(
                f"{seen_wiring[key]}: wiringKey '{key}' not found in {wiring_path}"
            )
        by_id = {n.get("id"): n for n in nodes}
        for key, nid in seen_wiring.items():
            if key not in wiring:
                continue
            node = by_id[nid]
            wbic = _bic8(wiring[key].get("bic"))
            rbic = _bic8((node.get("institution") or {}).get("bic"))
            declared = _bic8((node.get("knownDrift") or {}).get("wiringBic"))
            if wbic != rbic and wbic != declared:
                errors.append(
                    f"{nid}: wiring BIC {wbic} != registry BIC {rbic} and drift is not declared"
                )
            if wbic == rbic and declared:
                errors.append(
                    f"{nid}: knownDrift.wiringBic declared but wiring map now agrees; remove it"
                )
    return errors


def summarize(registry: dict) -> dict:
    nodes = registry.get("nodes") or []
    counts: dict[str, int] = {}
    for n in nodes:
        counts[n.get("status", "?")] = counts.get(n.get("status", "?"), 0) + 1
    return {"nodes": len(nodes), "byStatus": dict(sorted(counts.items()))}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    args = parser.parse_args(argv)
    registry = _load(args.registry)
    errors = validate(registry)
    print(
        json.dumps(
            {"registry": str(args.registry), **summarize(registry), "errors": errors},
            indent=2,
        )
    )
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
