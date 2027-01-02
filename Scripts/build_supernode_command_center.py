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

import yaml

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

# Additional evidence inputs for the unified Omega topology view. These are
# read-only declarations/source artifacts. The build-time snapshot deliberately
# does not query a cluster, a bank, a ledger, or a payment rail.
SETTLEMENT_AUTHORITY_PATH = (
    ROOT / "config" / "settlement" / "settlement-authority.v1.yaml"
)
UNIVERSAL_SETTLEMENT_PATH = (
    ROOT / "config" / "settlement" / "universal-settlement-config.yaml"
)
BANK_INSTALL_EXAMPLES_PATH = (
    ROOT / "config" / "settlement" / "bank-install-package" / "examples"
)
QUANT_CONNECTOR_PATH = (
    ROOT / "config" / "settlement" / "connectors" / "quant-adapter.v1.yaml"
)
NODE_DESK_RUNBOOK_PATH = ROOT / "config" / "runbooks" / "RB-RTN-GLOBAL-DESKS-001.yaml"
USETTL_MEMBERS_PATH = ROOT / "config" / "usettl" / "member-bank-roots.json"
USETTL_PAIRING_MANIFESTS_PATH = ROOT / "config" / "usettl" / "pairing-manifests"
SETTLEMENT_MODEL_PATH = (
    ROOT / "src" / "Settlement.StateMachine" / "Models" / "Settlement.cs"
)
SETTLEMENT_SERVICE_PATH = (
    ROOT
    / "src"
    / "Settlement.StateMachine"
    / "Services"
    / "SettlementStateMachineService.cs"
)
FINALITY_MODEL_PATH = ROOT / "src" / "KoreNet.Ksscp" / "Domain" / "Finality.cs"
CANONICAL_IDENTITY_PATH = (
    ROOT / "src" / "KoreNet.Ksscp" / "Domain" / "CanonicalIdentity.cs"
)
NODE_DESK_VERIFICATION_PATH = (
    ROOT / "Common.Fabric" / "SettlementTruth" / "NodeDeskVerificationService.cs"
)
ISO20022_PATHS = (
    ROOT / "KoreISO20022.Module",
    ROOT / "src" / "Kore.ISO20022",
)
BLOCK07_PATH = ROOT / "Block07.Module"
QUANT_ADAPTER_SOURCE_PATH = (
    ROOT / "KoreNet.TransactionGate" / "Connectors" / "QuantConnectorAdapter.cs"
)

SUPER_PLANES = {
    "SUPER01": {
        "displayName": "Governance, identity and core control plane",
        "categories": ["GLOBAL_SOVEREIGN", "SECURITY_COMPLIANCE", "OBSERVER"],
    },
    "SUPER02": {
        "displayName": "Institutional settlement, treasury and rails plane",
        "categories": [
            "INSTITUTIONAL",
            "SETTLEMENT",
            "TREASURY",
            "BLOCKCHAIN",
            "REGIONAL",
            "COUNTRY",
        ],
    },
    "SUPER03": {
        "displayName": "AI federation and ecosystem plane",
        "categories": ["AI_FEDERATION", "ECOSYSTEM"],
    },
}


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


def _rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def _load_yaml(path: Path) -> dict:
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def _source_present(path: Path) -> bool:
    return path.exists()


def _extract_enum(path: Path, enum_name: str) -> list[str]:
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8", errors="replace")
    match = re.search(
        rf"enum\s+{re.escape(enum_name)}\s*\{{(?P<body>.*?)\n\s*\}}",
        text,
        flags=re.DOTALL,
    )
    if not match:
        return []
    body = re.sub(r"/\*.*?\*/", "", match.group("body"), flags=re.DOTALL)
    body = re.sub(r"//.*", "", body)
    values = []
    for part in body.split(","):
        name = part.strip().split("=")[0].strip()
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
            values.append(name)
    return values


def _canonical_identity_aliases(path: Path) -> list[str]:
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8", errors="replace")
    return sorted(set(re.findall(r"\(\"([A-Za-z][A-Za-z0-9]*)\",\s*[A-Za-z]", text)))


def _super_planes(nodes: list[dict]) -> list[dict]:
    planes = []
    assigned: set[str] = set()
    for plane_id, spec in SUPER_PLANES.items():
        members = [n for n in nodes if n["category"] in spec["categories"]]
        assigned.update(n["id"] for n in members)
        planes.append(
            {
                "id": plane_id,
                "displayName": spec["displayName"],
                "evidenceState": "DERIVED_PRESENTATION_FROM_REGISTRY_NOT_A_REGISTERED_CONTROL_PLANE",
                "mappingRule": "category in " + ",".join(spec["categories"]),
                "nodeCount": len(members),
                "nodes": [n["id"] for n in members],
                "byStatus": _count(n["status"] for n in members),
                "byCertification": _count(n["certification"] for n in members),
                "blockedNodes": sum(1 for n in members if n["statusBlocked"]),
                "openBlockers": sum(len(n["blockers"]) for n in members),
            }
        )
    unmapped = [n["id"] for n in nodes if n["id"] not in assigned]
    if unmapped:
        planes.append(
            {
                "id": "UNMAPPED",
                "displayName": "Registry nodes outside the derived SUPER01-SUPER03 presentation",
                "evidenceState": "REQUIRES_REGISTRY_ALIGNMENT",
                "mappingRule": "no derived plane category matched",
                "nodeCount": len(unmapped),
                "nodes": unmapped,
                "byStatus": _count(n["status"] for n in nodes if n["id"] in unmapped),
                "byCertification": _count(
                    n["certification"] for n in nodes if n["id"] in unmapped
                ),
                "blockedNodes": sum(
                    1 for n in nodes if n["id"] in unmapped and n["statusBlocked"]
                ),
                "openBlockers": sum(
                    len(n["blockers"]) for n in nodes if n["id"] in unmapped
                ),
            }
        )
    return planes


def _node_desk_topology() -> dict:
    runbook = _load_yaml(NODE_DESK_RUNBOOK_PATH)
    scope = runbook.get("scope") or {}
    desks = scope.get("desks") or []
    rows = []
    for desk in desks:
        rows.append(
            {
                "bic": desk.get("bic"),
                "bankSlug": desk.get("bankSlug"),
                "deployment": desk.get("deployment"),
                "namespace": desk.get("namespace"),
                "cluster": desk.get("cluster"),
                "region": desk.get("region"),
                "evidenceState": "RUNBOOK_DECLARED_NOT_RUNTIME_PROBED",
            }
        )
    rows.sort(key=lambda d: (str(d["region"]), str(d["bic"]), str(d["deployment"])))

    members = []
    if USETTL_MEMBERS_PATH.exists():
        try:
            data = json.loads(USETTL_MEMBERS_PATH.read_text(encoding="utf-8"))
            members = data.get("members") or []
        except json.JSONDecodeError:
            members = []

    contract = runbook.get("contract") or {}
    return {
        "runbook": _rel(NODE_DESK_RUNBOOK_PATH),
        "runbookId": runbook.get("runbookId"),
        "declaredStatus": runbook.get("status", "NOT_AVAILABLE"),
        "evidenceState": "RUNBOOK_DECLARED_IMPLEMENTED_RUNTIME_NOT_PROBED_BY_SNAPSHOT",
        "deskCount": len(rows),
        "clusterCount": len({d["cluster"] for d in rows if d["cluster"]}),
        "regionCount": len({d["region"] for d in rows if d["region"]}),
        "byRegion": _count(d["region"] or "UNSPECIFIED" for d in rows),
        "desks": rows,
        "usettl": {
            "memberCount": len(members),
            "memberSource": (
                _rel(USETTL_MEMBERS_PATH) if USETTL_MEMBERS_PATH.exists() else None
            ),
            "pairingManifestCount": (
                len(list(USETTL_PAIRING_MANIFESTS_PATH.glob("*.json")))
                if USETTL_PAIRING_MANIFESTS_PATH.exists()
                else 0
            ),
        },
        "contract": {
            "movesMoney": contract.get("movesMoney"),
            "submitsBankInstructions": contract.get("submitsBankInstructions"),
            "mutatesBalances": contract.get("mutatesBalances"),
            "shadowModeOnly": contract.get("shadowModeOnly"),
            "failClosed": contract.get("failClosed"),
        },
    }


def _kutg_topology() -> dict:
    settlement_states = _extract_enum(SETTLEMENT_MODEL_PATH, "SettlementState")
    finality_states = _extract_enum(FINALITY_MODEL_PATH, "OmegaFinalityState")
    evidence_classes = _extract_enum(FINALITY_MODEL_PATH, "EvidenceClass")
    aliases = _canonical_identity_aliases(CANONICAL_IDENTITY_PATH)
    service_text = (
        SETTLEMENT_SERVICE_PATH.read_text(encoding="utf-8", errors="replace")
        if SETTLEMENT_SERVICE_PATH.exists()
        else ""
    )
    finality_text = (
        FINALITY_MODEL_PATH.read_text(encoding="utf-8", errors="replace")
        if FINALITY_MODEL_PATH.exists()
        else ""
    )
    return {
        "evidenceState": "SOURCE_IMPLEMENTED_NOT_RUNTIME_PROOF",
        "canonicalIdentity": {
            "source": _rel(CANONICAL_IDENTITY_PATH),
            "sourcePresent": _source_present(CANONICAL_IDENTITY_PATH),
            "aliasFields": aliases,
            "aliasCount": len(aliases),
            "duplicateAliasPolicy": "reject alias owned by another transaction",
        },
        "finality": {
            "source": _rel(FINALITY_MODEL_PATH),
            "sourcePresent": _source_present(FINALITY_MODEL_PATH),
            "states": finality_states,
            "stateCount": len(finality_states),
            "terminalState": (
                "IrrevocablyFinal" if "IrrevocablyFinal" in finality_states else None
            ),
            "evidenceClasses": evidence_classes,
            "externalEvidenceClasses": [
                c for c in evidence_classes if c in list("ABCDEF")
            ],
            "internalEvidenceNeverFinal": "internal evidence — corroborating only"
            in finality_text,
        },
        "settlementStateMachine": {
            "modelSource": _rel(SETTLEMENT_MODEL_PATH),
            "serviceSource": _rel(SETTLEMENT_SERVICE_PATH),
            "sourcePresent": _source_present(SETTLEMENT_MODEL_PATH)
            and _source_present(SETTLEMENT_SERVICE_PATH),
            "states": settlement_states,
            "stateCount": len(settlement_states),
            "terminalStates": [
                s for s in settlement_states if s in ("Settled", "Failed")
            ],
            "emitsSettlementCreated": "settlement.created" in service_text,
            "emitsSettlementStateChanged": "settlement.state.changed" in service_text,
            "invalidTransitionRejected": "Invalid transition" in service_text,
        },
        "iso20022": {
            "modulePaths": [_rel(p) for p in ISO20022_PATHS if p.exists()],
            "modulePathCount": sum(1 for p in ISO20022_PATHS if p.exists()),
        },
        "nodeDeskVerification": {
            "source": _rel(NODE_DESK_VERIFICATION_PATH),
            "sourcePresent": _source_present(NODE_DESK_VERIFICATION_PATH),
        },
    }


def _settlement_connector_topology() -> dict:
    authority = _load_yaml(SETTLEMENT_AUTHORITY_PATH)
    universal = _load_yaml(UNIVERSAL_SETTLEMENT_PATH)
    quant = _load_yaml(QUANT_CONNECTOR_PATH)

    examples = []
    if BANK_INSTALL_EXAMPLES_PATH.exists():
        for path in sorted(BANK_INSTALL_EXAMPLES_PATH.glob("*/*.yaml")):
            data = _load_yaml(path)
            capabilities = data.get("capabilities") or {}
            examples.append(
                {
                    "bankCode": data.get("bankCode"),
                    "bankName": data.get("bankName"),
                    "swiftCode": data.get("swiftCode"),
                    "country": path.parent.name.upper(),
                    "postingMode": data.get("postingMode", "UNSPECIFIED"),
                    "settlementType": data.get("settlementType", "UNSPECIFIED"),
                    "capabilities": sorted(
                        k for k, v in capabilities.items() if v is True
                    ),
                    "source": _rel(path),
                    "verificationState": "DECLARED_CONFIG_UNVERIFIED_NOT_LIVE_CONNECTIVITY",
                }
            )

    universal_rows = []
    for country, country_cfg in sorted((universal.get("countries") or {}).items()):
        for bank_code, bank_cfg in sorted((country_cfg.get("banks") or {}).items()):
            universal_rows.append(
                {
                    "country": country,
                    "bankCode": bank_code,
                    "swiftCode": bank_cfg.get("swiftCode"),
                    "postingMode": bank_cfg.get("postingMode", "UNSPECIFIED"),
                    "settlementType": bank_cfg.get("settlementType", "UNSPECIFIED"),
                }
            )

    banks_authority = authority.get("banks") or {}
    return {
        "evidenceState": "DECLARED_CONFIGURATION_ONLY_UNLESS_BANK_AUTHORED_EVIDENCE_EXISTS_IN_REGISTRY",
        "authority": {
            "source": _rel(SETTLEMENT_AUTHORITY_PATH),
            "authorityId": authority.get("authorityId"),
            "executionStage": authority.get("executionStage", "NOT_AVAILABLE"),
            "mode": authority.get("mode"),
            "defaultBankLegacyAuthority": (
                authority.get("bankLegacySystemAuthority") or {}
            ).get("defaultRule"),
            "evidencedBankCount": len(banks_authority.get("evidenced") or []),
            "declaredBankCount": len(banks_authority.get("declared") or []),
            "canFinalise": bool(
                (authority.get("sourceOfTruth") or {})
                .get("universalSettlement", {})
                .get("canFinalise")
            ),
        },
        "bankInstallExamples": {
            "count": len(examples),
            "byCountry": _count(e["country"] for e in examples),
            "byPostingMode": _count(e["postingMode"] for e in examples),
            "connectors": examples,
        },
        "universalSettlementConfig": {
            "source": _rel(UNIVERSAL_SETTLEMENT_PATH),
            "countryCount": len(universal.get("countries") or {}),
            "bankCount": len(universal_rows),
            "byPostingMode": _count(r["postingMode"] for r in universal_rows),
            "banks": universal_rows,
        },
        "rails": {
            "quant": {
                "source": (
                    _rel(QUANT_CONNECTOR_PATH)
                    if QUANT_CONNECTOR_PATH.exists()
                    else None
                ),
                "adapterSource": (
                    _rel(QUANT_ADAPTER_SOURCE_PATH)
                    if QUANT_ADAPTER_SOURCE_PATH.exists()
                    else None
                ),
                "status": quant.get("status", "NOT_AVAILABLE"),
                "enabled": quant.get("enabled") is True,
                "executionAuthority": quant.get("executionAuthority", "NONE"),
                "movesMoney": quant.get("movesMoney") is True,
                "featureFlag": (quant.get("featureFlag") or {}).get("enabledKey"),
                "evidenceState": "FEATURE_FLAGGED_DISABLED_FAIL_CLOSED",
            },
            "usettl": {
                "memberCountEvidence": "nodeDesk.usettl",
                "evidenceState": "SIGNED_MANIFEST_REGISTRY_ONLY_NOT_SETTLEMENT_PROOF",
            },
            "tokenizedDeposits": {
                "evidenceState": "NOT_AVAILABLE_NO_VERIFIED_CONNECTOR_REGISTRY"
            },
            "eligibleDigitalAssets": {
                "evidenceState": "NOT_AVAILABLE_NO_VERIFIED_CONNECTOR_REGISTRY"
            },
        },
    }


def _genesis_topology() -> dict:
    authority = _load_yaml(SETTLEMENT_AUTHORITY_PATH)
    genesis = (authority.get("sourceOfTruth") or {}).get("genesis") or {}
    universal = (authority.get("sourceOfTruth") or {}).get("universalSettlement") or {}
    return {
        "evidenceState": "DECLARED_AUTHORITY_NOT_RUNTIME_PROOF",
        "moduleSourcePresent": BLOCK07_PATH.exists(),
        "moduleSource": "Block07.Module",
        "authoritySource": _rel(SETTLEMENT_AUTHORITY_PATH),
        "authorityId": authority.get("authorityId"),
        "mode": authority.get("mode"),
        "executionStage": authority.get("executionStage", "NOT_AVAILABLE"),
        "genesis": {
            "role": genesis.get("role"),
            "authority": genesis.get("authority"),
            "canFinalise": genesis.get("canFinalise") is True,
            "chain": genesis.get("chain"),
        },
        "universalSettlement": {
            "role": universal.get("role"),
            "authority": universal.get("authority"),
            "canFinalise": universal.get("canFinalise") is True,
            "finalisationGateCount": len(universal.get("finalisationGates") or []),
        },
    }


def _omega_topology(nodes: list[dict]) -> dict:
    return {
        "schema": "korenet.omega-topology/v1",
        "evidenceMode": "BUILD_TIME_DECLARED_AND_SOURCE_EVIDENCE_ONLY",
        "runtimeAssertion": "NONE — this snapshot does not assert live health, balances, settlement, or certificate validity",
        "genesisBlock07": _genesis_topology(),
        "superPlanes": _super_planes(nodes),
        "nodeDesk": _node_desk_topology(),
        "kutg": _kutg_topology(),
        "settlementConnectors": _settlement_connector_topology(),
    }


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
        "omegaTopology": _omega_topology(nodes),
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
