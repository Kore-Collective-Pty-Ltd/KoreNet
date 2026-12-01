#!/usr/bin/env python3
"""Workstream D bank federation readiness and acceptance report.

Joins the canonical SuperNode registry (identity, evidence, blockers) with
config/banking/bank-activation-gates.v1.yaml (connector mapping, dated DNS
observations, acceptance caveats) and a static read of the connector code, and
evaluates the ordered activation gates for every INSTITUTIONAL node.

Read-only and offline: it never imports a connector, opens a socket or reads a
credential. A bank is READ_ACTIVATION_ELIGIBLE only when every gate passes on
BANK / OPERATOR evidence; payment and settlement activation are always
OUT_OF_SCOPE.

Usage:
  python Scripts/build_bank_federation_readiness.py          # write outputs
  python Scripts/build_bank_federation_readiness.py --check  # fail on drift
"""

from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
GATES_FILE = ROOT / "config" / "banking" / "bank-activation-gates.v1.yaml"
JSON_OUT = ROOT / "config" / "banking" / "bank-federation-readiness.v1.json"
MD_OUT = ROOT / "docs" / "omegafinal" / "BANK-FEDERATION-READINESS.md"

PASS, PARTIAL, FAIL, BLOCKED = "PASS", "PARTIAL", "FAIL", "BLOCKED"
NOT_EVIDENCED = "NOT_EVIDENCED"
GATE_IDS = (
    "CONNECTOR_CODE",
    "INSTITUTIONAL_APPROVAL",
    "CREDENTIALS_ISSUED",
    "NETWORK_PATH",
    "TECHNICAL_ACCEPTANCE",
    "BANK_PRODUCTION_ACCEPTANCE",
    "OWNER_ACTIVATION_APPROVAL",
)
INTERFACES = {
    "statements": ("fetch_statement",),
    "transactionStatus": ("get_payment_status", "get_transaction_status"),
    "beneficiaryValidation": ("validate_beneficiary",),
}
ABSTRACT_MODULES = {"base"}
STATEMENT_MIXINS = {"H2HStatementMixin"}


def _load(path: Path):
    with path.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def scan_connector_package(package: Path) -> dict:
    """Map class name -> {module, bases, methods} from source, without importing."""
    classes: dict = {}
    for path in sorted(package.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                classes.setdefault(
                    node.name,
                    {
                        "module": path.stem,
                        "bases": [b.id for b in node.bases if isinstance(b, ast.Name)],
                        "methods": {
                            n.name
                            for n in node.body
                            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                        },
                    },
                )
    return classes


def implemented_methods(classes: dict, name: str, seen=None) -> dict:
    """method -> defining class, following in-package bases, skipping abstract bases."""
    seen = seen or set()
    info = classes.get(name)
    if info is None or name in seen:
        return {}
    seen.add(name)
    found: dict = {}
    for base in reversed(info["bases"]):
        found.update(implemented_methods(classes, base, seen))
    if info["module"] not in ABSTRACT_MODULES:
        found.update({m: name for m in info["methods"]})
    return found


def statement_registered_classes(dispatcher: Path) -> set:
    """Connector classes constructed by RailDispatcher.ensure_statement_connectors."""
    tree = ast.parse(dispatcher.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.FunctionDef)
            and node.name == "ensure_statement_connectors"
        ):
            return {
                elt.elts[0].id
                for sub in ast.walk(node)
                if isinstance(sub, ast.For) and isinstance(sub.iter, ast.Tuple)
                for elt in sub.iter.elts
                if isinstance(elt, ast.Tuple) and isinstance(elt.elts[0], ast.Name)
            }
    return set()


def _has(evidence, kind, authorities, result=None):
    return any(
        e.get("kind") == kind
        and e.get("authority") in authorities
        and (result is None or e.get("result", "OK") == result)
        for e in evidence
    )


def _probe_ref(evidence):
    return next(
        (
            e.get("ref", "")
            for e in evidence
            if e.get("kind") == "CONNECTOR_PROBE" and e.get("result") == "FAILED"
        ),
        "",
    )


def evaluate_bank(node: dict, spec: dict, classes: dict, registered: set) -> dict:
    evidence = node.get("evidence") or []
    statement = _has(evidence, "BANK_STATEMENT", {"BANK"})
    gates: dict = {}

    connector = spec.get("connector")
    interfaces = {k: "ABSENT" for k in INTERFACES}
    if not connector:
        gates["CONNECTOR_CODE"] = (
            FAIL,
            "no connector class in the banking_rails package",
        )
    elif connector["class"] not in classes:
        gates["CONNECTOR_CODE"] = (
            FAIL,
            f"{connector['class']} not found in {connector['module']}.py",
        )
    else:
        methods = implemented_methods(classes, connector["class"])
        bases = set(classes[connector["class"]]["bases"])
        if bases & STATEMENT_MIXINS:
            methods.setdefault("fetch_statement", sorted(bases & STATEMENT_MIXINS)[0])
        for iface, names in INTERFACES.items():
            owner = next((methods[n] for n in names if n in methods), None)
            interfaces[iface] = f"CODE ({owner})" if owner else "ABSENT"
        if "fetch_statement" not in methods:
            gates["CONNECTOR_CODE"] = (PARTIAL, "connector has no statement reader")
        elif connector["class"] not in registered:
            gates["CONNECTOR_CODE"] = (
                PARTIAL,
                "statement reader not registered by RailDispatcher.ensure_statement_connectors",
            )
        else:
            gates["CONNECTOR_CODE"] = (
                PASS,
                f"{connector['module']}.{connector['class']}",
            )

    gates["INSTITUTIONAL_APPROVAL"] = (
        (PASS, "bank-authored INSTITUTION_AGREEMENT")
        if _has(evidence, "INSTITUTION_AGREEMENT", {"BANK"})
        else (BLOCKED, "no bank-authored INSTITUTION_AGREEMENT")
    )

    if (
        _has(
            evidence,
            "CREDENTIAL_VALIDATION",
            {"BANK", "OPERATOR", "INTERNAL"},
            "OK",
        )
        or statement
    ):
        gates["CREDENTIALS_ISSUED"] = (PASS, "credentials accepted by the bank")
    elif _has(evidence, "CONNECTOR_PROBE", {"INTERNAL"}, "FAILED"):
        gates["CREDENTIALS_ISSUED"] = (
            BLOCKED,
            f"connector probe failed: {_probe_ref(evidence)}",
        )
    else:
        gates["CREDENTIALS_ISSUED"] = (BLOCKED, "no validated bank-issued credentials")

    hosts = spec.get("hosts") or []
    if (
        statement
        or _has(
            evidence, "BIDIRECTIONAL_CONNECTIVITY", {"BANK", "OPERATOR", "INTERNAL"}
        )
        or _has(evidence, "CONNECTOR_PROBE", {"INTERNAL"}, "OK")
    ):
        gates["NETWORK_PATH"] = (PASS, "bank channel answered")
    elif any(h.get("dns") == "NXDOMAIN" for h in hosts):
        bad = ", ".join(h["host"] for h in hosts if h.get("dns") == "NXDOMAIN")
        gates["NETWORK_PATH"] = (
            FAIL,
            f"connector default host does not resolve: {bad}",
        )
    elif _has(evidence, "CONNECTOR_PROBE", {"INTERNAL"}, "FAILED"):
        gates["NETWORK_PATH"] = (
            PARTIAL,
            f"connector probe failed: {_probe_ref(evidence)}",
        )
    else:
        gates["NETWORK_PATH"] = (
            NOT_EVIDENCED,
            "no connectivity evidence (DNS alone does not count)",
        )

    if statement and spec.get("acceptanceCaveat"):
        gates["TECHNICAL_ACCEPTANCE"] = (PARTIAL, "bank statement held, see caveat")
    elif statement:
        gates["TECHNICAL_ACCEPTANCE"] = (PASS, "bank-authored statement")
    else:
        gates["TECHNICAL_ACCEPTANCE"] = (BLOCKED, "no bank-authored statement")

    gates["BANK_PRODUCTION_ACCEPTANCE"] = (
        (PASS, "bank-authored PRODUCTION_ACCEPTANCE")
        if _has(evidence, "PRODUCTION_ACCEPTANCE", {"BANK"})
        else (BLOCKED, "no bank-authored PRODUCTION_ACCEPTANCE")
    )
    gates["OWNER_ACTIVATION_APPROVAL"] = (
        (PASS, "owner GOVERNANCE_APPROVAL")
        if _has(evidence, "GOVERNANCE_APPROVAL", {"OPERATOR"})
        else (BLOCKED, "no owner GOVERNANCE_APPROVAL for read activation")
    )

    failing = [g for g in GATE_IDS if gates[g][0] != PASS]
    blockers = [
        {"owner": b["owner"], "requirement": b["requirement"], "source": "registry"}
        for b in node.get("blockers") or []
    ] + [
        {
            "owner": b["owner"],
            "requirement": b["requirement"],
            "source": "activation-gates",
        }
        for b in spec.get("blockers") or []
    ]
    return {
        "id": node["id"],
        "displayName": node.get("displayName", node["id"]),
        "bic": node["institution"]["bic"],
        "hosting": node["hosting"],
        "registryStatus": node["status"],
        "gates": {g: {"state": gates[g][0], "detail": gates[g][1]} for g in GATE_IDS},
        "interfaces": interfaces,
        "hosts": hosts,
        "acceptanceCaveat": spec.get("acceptanceCaveat"),
        "readActivation": "READ_ACTIVATION_ELIGIBLE" if not failing else "NOT_ELIGIBLE",
        "firstFailingGate": failing[0] if failing else None,
        "paymentActivation": "OUT_OF_SCOPE",
        "settlementActivation": "OUT_OF_SCOPE",
        "blockers": blockers,
    }


def validate_gates(gates_cfg: dict, registry: dict) -> list:
    errors = []
    if gates_cfg.get("mode") != "FAIL_CLOSED":
        errors.append("gates file mode must be FAIL_CLOSED")
    declared = [g.get("id") for g in gates_cfg.get("gates") or []]
    if tuple(declared) != GATE_IDS:
        errors.append(f"gates must be declared in order {list(GATE_IDS)}")
    institutional = {
        n["id"] for n in registry["nodes"] if n.get("category") == "INSTITUTIONAL"
    }
    banks = gates_cfg.get("banks") or {}
    for missing in sorted(institutional - set(banks)):
        errors.append(
            f"{missing}: INSTITUTIONAL registry node has no activation-gates entry"
        )
    for extra in sorted(set(banks) - institutional):
        errors.append(
            f"{extra}: activation-gates entry is not an INSTITUTIONAL registry node"
        )
    for node_id, spec in banks.items():
        spec = spec or {}
        for b in spec.get("blockers") or []:
            if not b.get("owner") or not b.get("requirement"):
                errors.append(f"{node_id}: blocker needs owner and requirement")
        for h in spec.get("hosts") or []:
            if h.get("dns") not in {"RESOLVES", "NXDOMAIN"} or not h.get("observed"):
                errors.append(
                    f"{node_id}: host {h.get('host')} needs dns RESOLVES|NXDOMAIN and observed date"
                )
    return errors


def build(gates_path: Path = GATES_FILE) -> dict:
    gates_cfg = _load(gates_path)
    registry = _load(ROOT / gates_cfg["registry"])
    errors = validate_gates(gates_cfg, registry)
    if errors:
        raise ValueError("\n".join(errors))
    classes = scan_connector_package(ROOT / gates_cfg["connectorPackage"])
    registered = statement_registered_classes(ROOT / gates_cfg["dispatcher"])
    banks = [
        evaluate_bank(node, gates_cfg["banks"][node["id"]] or {}, classes, registered)
        for node in registry["nodes"]
        if node.get("category") == "INSTITUTIONAL"
    ]
    summary = {
        "banks": len(banks),
        "readActivationEligible": sum(
            b["readActivation"] == "READ_ACTIVATION_ELIGIBLE" for b in banks
        ),
        "bankResident": sum(b["hosting"] == "BANK_RESIDENT" for b in banks),
        "gatePass": {
            g: sum(b["gates"][g]["state"] == PASS for b in banks) for g in GATE_IDS
        },
    }
    return {
        "schema": "korenet.bank-federation-readiness/v1",
        "generatedFrom": [
            gates_path.relative_to(ROOT).as_posix(),
            gates_cfg["registry"],
        ],
        "summary": summary,
        "banks": banks,
    }


def render_markdown(report: dict) -> str:
    s = report["summary"]
    short = {
        "CONNECTOR_CODE": "Code",
        "INSTITUTIONAL_APPROVAL": "Agreement",
        "CREDENTIALS_ISSUED": "Creds",
        "NETWORK_PATH": "Network",
        "TECHNICAL_ACCEPTANCE": "Tech acc.",
        "BANK_PRODUCTION_ACCEPTANCE": "Bank prod.",
        "OWNER_ACTIVATION_APPROVAL": "Owner",
    }
    lines = [
        "# Bank Federation Readiness (Workstream D)",
        "",
        "Generated by `Scripts/build_bank_federation_readiness.py` from",
        "`config/banking/bank-activation-gates.v1.yaml` and the canonical SuperNode registry.",
        "Do not edit by hand. DNS answers are not connectivity or acceptance evidence.",
        "",
        f"- Banks evaluated: {s['banks']}",
        f"- Read-activation eligible: {s['readActivationEligible']}",
        f"- Bank-resident SuperNodes: {s['bankResident']}",
        "- Payment initiation and settlement activation: out of scope for every bank",
        "",
        "| Bank | BIC | "
        + " | ".join(short[g] for g in GATE_IDS)
        + " | Read activation |",
        "|---" * (len(GATE_IDS) + 3) + "|",
    ]
    for b in report["banks"]:
        lines.append(
            f"| {b['displayName']} | {b['bic']} | "
            + " | ".join(b["gates"][g]["state"] for g in GATE_IDS)
            + f" | {b['readActivation']} |"
        )
    lines += ["", "## Blockers", "", "| Bank | Owner | Requirement |", "|---|---|---|"]
    for b in report["banks"]:
        for blk in b["blockers"]:
            lines.append(
                f"| {b['displayName']} | {blk['owner']} | {blk['requirement']} |"
            )
    caveats = [b for b in report["banks"] if b["acceptanceCaveat"]]
    if caveats:
        lines += ["", "## Acceptance caveats", ""]
        lines += [f"- **{b['displayName']}**: {b['acceptanceCaveat']}" for b in caveats]
    lines += [
        "",
        "## Interface coverage in code",
        "",
        "| Bank | " + " | ".join(INTERFACES) + " |",
        "|---" * (len(INTERFACES) + 1) + "|",
    ]
    for b in report["banks"]:
        lines.append(
            f"| {b['displayName']} | "
            + " | ".join(b["interfaces"][i] for i in INTERFACES)
            + " |"
        )
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--check", action="store_true", help="fail if committed outputs are stale"
    )
    args = parser.parse_args(argv)
    try:
        report = build()
    except ValueError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    outputs = {
        JSON_OUT: json.dumps(report, indent=2) + "\n",
        MD_OUT: render_markdown(report),
    }
    if args.check:
        stale = [
            p
            for p, text in outputs.items()
            if not p.exists() or p.read_text(encoding="utf-8") != text
        ]
        for p in stale:
            print(
                f"FAIL: {p.relative_to(ROOT)} is stale; rerun without --check",
                file=sys.stderr,
            )
        if stale:
            return 1
        print(
            f"OK: bank federation readiness current ({report['summary']['banks']} banks)"
        )
        return 0
    for p, text in outputs.items():
        p.write_text(text, encoding="utf-8")
        print(f"wrote {p.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
