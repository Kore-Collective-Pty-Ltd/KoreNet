#!/usr/bin/env python3
"""Validate and project the financial-infrastructure integration contract.

OMEGA777 Workstream I. Reads
config/supernodes/financial-infrastructure-contract.v1.yaml, checks it against
the repository (source files, declared GET routes, PCF canonical states and
delivery legs, PCF internal sources, Sentinel LedgerState values, the
SuperNode registry) and emits a deterministic evidence projection:

  config/supernodes/financial-infrastructure-evidence.v1.json
  docs/omegafinal/FINANCIAL-INFRASTRUCTURE-INTEGRATION.md

``project_payment`` maps evidence observations onto the Part X 10.4 ladder
and never promotes a payment past the strongest state its evidence supports:
anything from an internal source (incl. SOVEREIGN_ASSERTED balances) counts as
INTERNAL and so cannot reach BANK_ACCEPTED or later.

Read-only. Calls no service, moves no money, writes no ledger or vault state.
Exit code 1 on any contract violation (fail-closed).
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONTRACT = (
    ROOT / "config" / "supernodes" / "financial-infrastructure-contract.v1.yaml"
)
JSON_OUT = ROOT / "config" / "supernodes" / "financial-infrastructure-evidence.v1.json"
MD_OUT = ROOT / "docs" / "omegafinal" / "FINANCIAL-INFRASTRUCTURE-INTEGRATION.md"

SCHEMA = "korenet.financial-infrastructure-contract/v1"
AUTHORITY_ORDER = ("INTERNAL", "RAIL", "BANK")
LADDER = (
    "INSTRUCTION_CREATED",
    "AUTHORIZED",
    "DISPATCHED",
    "TECHNICALLY_ACCEPTED",
    "BANK_ACCEPTED",
    "PROCESSING",
    "SETTLED",
    "BENEFICIARY_CREDIT_CONFIRMED",
    "RECONCILED",
    "FINALIZED",
)
FIRST_BANK_STATE = "BANK_ACCEPTED"
RUNTIME_STATUSES = {"RUNTIME_OBSERVED", "NOT_OBSERVED"}
COMPONENT_REQUIRED = (
    "id",
    "displayName",
    "sources",
    "readSurfaces",
    "gatedSurfaces",
    "produces",
    "evidenceAuthority",
    "provesExternalSettlement",
    "runtime",
    "blockers",
)
_FLASK_ROUTE = r"\.route\(\s*[\"']{route}[\"']([^)]*)\)"


def load(path: Path = DEFAULT_CONTRACT) -> dict:
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def _rank(authority: str) -> int:
    return AUTHORITY_ORDER.index(authority) if authority in AUTHORITY_ORDER else -1


def declares(text: str, method: str, route: str) -> bool:
    """True if ``text`` declares exactly ``method`` on ``route``.

    Covers ASP.NET attributes (``[HttpPost("x")]``), minimal APIs
    (``MapPost("x")``), FastAPI (``@app.post("x")``) and Flask
    ``.route("x", methods=[...])``, whose method list defaults to GET.
    """
    quoted = r"\(\s*[\"']" + re.escape(route) + r"[\"']"
    verb = method.capitalize()
    if re.search(rf"(?:Http{verb}|Map{verb}|\.{method.lower()}){quoted}", text):
        return True
    for match in re.finditer(_FLASK_ROUTE.format(route=re.escape(route)), text):
        listed = re.search(r"methods\s*=\s*[\[(]([^\])]*)", match.group(1))
        verbs = (
            {m.upper() for m in re.findall(r"[\"'](\w+)[\"']", listed.group(1))}
            if listed
            else {"GET"}
        )
        if method.upper() in verbs:
            return True
    return False


def _read(root: Path, rel: str) -> str | None:
    path = root / rel
    return (
        path.read_text(encoding="utf-8", errors="replace") if path.is_file() else None
    )


def pcf_internal_sources(root: Path, rel: str) -> set[str]:
    """INTERNAL_SOURCES from pcf/convergence.py, parsed without importing PCF."""
    tree = ast.parse((root / rel).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "INTERNAL_SOURCES" for t in node.targets
        ):
            return {
                c.value
                for c in ast.walk(node.value)
                if isinstance(c, ast.Constant) and isinstance(c.value, str)
            }
    raise ValueError(f"INTERNAL_SOURCES not found in {rel}")


def pcf_delivery_legs(root: Path, rel: str) -> set[str]:
    tree = ast.parse((root / rel).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == "DeliveryLeg":
            return {
                s.value.value
                for s in node.body
                if isinstance(s, ast.Assign) and isinstance(s.value, ast.Constant)
            }
    raise ValueError(f"DeliveryLeg not found in {rel}")


def pcf_canonical_states(model: dict) -> set[str]:
    return {s for group in model["canonicalStates"].values() for s in group}


def sentinel_ledger_states(text: str) -> set[str]:
    match = re.search(r"enum\s+LedgerState\s*\{(.*?)\}", text, re.S)
    if not match:
        raise ValueError("enum LedgerState not found")
    return set(re.findall(r"\b([A-Z][A-Z_]+)\s*=", match.group(1)))


def validate(contract: dict, root: Path = ROOT) -> list[str]:
    errors: list[str] = []
    err = errors.append

    if contract.get("schema") != SCHEMA:
        err(f"schema must be {SCHEMA}")
    if contract.get("mode") != "FAIL_CLOSED":
        err("mode must be FAIL_CLOSED")
    if tuple(contract.get("authorityOrder") or ()) != AUTHORITY_ORDER:
        err(f"authorityOrder must be {list(AUTHORITY_ORDER)}")

    sources = contract.get("sources") or {}
    for key, rel in sorted(sources.items()):
        if not (root / rel).exists():
            err(f"sources.{key}: {rel} does not exist")
    if errors:
        return errors

    registry = yaml.safe_load(_read(root, sources["supernodeRegistry"]))
    registry_nodes = {n["id"]: n for n in registry.get("nodes", [])}
    pcf_states = pcf_canonical_states(yaml.safe_load(_read(root, sources["pcfModel"])))
    pcf_legs = pcf_delivery_legs(root, sources["pcfConvergence"])
    pcf_internal = pcf_internal_sources(root, sources["pcfConvergence"])

    internal = {a.get("source") for a in contract.get("internalAssertions") or []}
    if "SOVEREIGN_ASSERTED" not in internal:
        err("internalAssertions must list SOVEREIGN_ASSERTED (never bank evidence)")
    for src in sorted(pcf_internal - internal):
        err(f"internalAssertions missing PCF INTERNAL_SOURCES entry {src!r}")

    components = contract.get("components") or []
    ids = [c.get("id") for c in components]
    if len(ids) != len(set(ids)):
        err("component ids must be unique")
    sentinel_states: set[str] = set()

    for comp in components:
        cid = comp.get("id", "<missing id>")
        for field in COMPONENT_REQUIRED:
            if field not in comp:
                err(f"{cid}: missing {field}")
        if comp.get("evidenceAuthority") != "INTERNAL":
            err(f"{cid}: KoreNet components are INTERNAL evidence authorities (XX.4)")
        if comp.get("provesExternalSettlement") is not False:
            err(f"{cid}: provesExternalSettlement must be false (XX.4)")
        for src in comp.get("produces") or []:
            if src not in internal:
                err(f"{cid}: produced source {src!r} not in internalAssertions")

        node_id = comp.get("registryNode")
        if node_id is None:
            if not comp.get("registryGap"):
                err(f"{cid}: registryNode null requires registryGap")
            covered = comp.get("registryCoveredBy")
            if covered is not None and covered not in registry_nodes:
                err(f"{cid}: registryCoveredBy {covered} not in SuperNode registry")
        elif node_id not in registry_nodes:
            err(f"{cid}: registryNode {node_id} not in SuperNode registry")
        else:
            caps = registry_nodes[node_id].get("capabilities") or {}
            for cap in ("paymentInitiation", "fundMovement"):
                if caps.get(cap, "NONE") != "NONE":
                    err(f"{cid}: registry node {node_id} holds {cap}")

        texts = {}
        for rel in comp.get("sources") or []:
            text = _read(root, rel)
            if text is None:
                err(f"{cid}: source {rel} does not exist")
            else:
                texts[rel] = text
                # Canonical home of the Sentinel.LedgerFinality.Enums set moved to
                # Fabric.Data (commit 4b02eb787c deduplicated the shadow copy).
                if rel.endswith(("LedgerFinalityEnums.cs", "SentinelEntities.cs")):
                    sentinel_states = sentinel_ledger_states(text)

        for surface in comp.get("readSurfaces") or []:
            route, rel = surface.get("route", ""), surface.get("file", "")
            if surface.get("method") != "GET":
                err(f"{cid}: read surface {route} must be GET")
            text = _read(root, rel)
            if text is None:
                err(f"{cid}: read surface file {rel} does not exist")
            elif not declares(text, "GET", route):
                err(f"{cid}: GET {route} is not declared in {rel}")
        for surface in comp.get("gatedSurfaces") or []:
            route, rel = surface.get("route", ""), surface.get("file", "")
            if surface.get("method") == "GET":
                err(f"{cid}: gated surface {route} cannot be GET")
            if not surface.get("reason"):
                err(f"{cid}: gated surface {route} needs a reason")
            text = _read(root, rel)
            if text is None:
                err(f"{cid}: gated surface file {rel} does not exist")
            elif not declares(text, surface.get("method", ""), route):
                err(f"{cid}: {surface.get('method')} {route} is not declared in {rel}")

        corpus = "\n".join(texts.values())
        for topic in comp.get("events") or []:
            if f'"{topic}"' not in corpus:
                err(f"{cid}: event topic {topic!r} not found in component sources")

        runtime = comp.get("runtime") or {}
        if runtime.get("status") not in RUNTIME_STATUSES:
            err(f"{cid}: runtime.status must be one of {sorted(RUNTIME_STATUSES)}")
        if not runtime.get("ref"):
            err(f"{cid}: runtime.ref is required")
        blockers = comp.get("blockers") or []
        if runtime.get("status") == "NOT_OBSERVED" and not blockers:
            err(f"{cid}: NOT_OBSERVED requires an owner-held blocker")
        for b in blockers:
            if not b.get("owner") or not b.get("requirement"):
                err(f"{cid}: every blocker needs owner and requirement")

    if not sentinel_states:
        err("no component sources Sentinel LedgerFinalityEnums.cs")

    ladder = contract.get("finalityLadder") or []
    if tuple(s.get("state") for s in ladder) != LADDER:
        err(f"finalityLadder must be exactly {list(LADDER)} in order")
    bank_from = LADDER.index(FIRST_BANK_STATE)
    prev = 0
    for i, step in enumerate(ladder):
        rank = _rank(step.get("minAuthority"))
        if rank < 0:
            err(f"{step.get('state')}: unknown minAuthority")
        if rank < prev:
            err(f"{step.get('state')}: minAuthority may not weaken along the ladder")
        prev = max(prev, rank)
        if i >= bank_from and step.get("minAuthority") != "BANK":
            err(f"{step.get('state')}: requires BANK authority (XX.4)")
    for step in ladder + (contract.get("exceptionStates") or []):
        name = step.get("state")
        if _rank(step.get("minAuthority")) < 0:
            err(f"{name}: unknown minAuthority")
        if not step.get("pcfState") and not step.get("pcfLeg"):
            err(f"{name}: needs a pcfState or pcfLeg mapping")
        if step.get("pcfState") and step["pcfState"] not in pcf_states:
            err(f"{name}: pcfState {step['pcfState']} not a PCF canonical state")
        if step.get("pcfLeg") and step["pcfLeg"] not in pcf_legs:
            err(f"{name}: pcfLeg {step['pcfLeg']} not a PCF DeliveryLeg")
        if sentinel_states and step.get("sentinel") not in sentinel_states:
            err(f"{name}: sentinel {step.get('sentinel')} not a Sentinel LedgerState")

    comp_ids = set(ids)
    for trig in contract.get("exceptionTriggers") or []:
        if trig.get("component") not in comp_ids:
            err(f"trigger {trig.get('trigger')!r}: unknown component")
        if trig.get("mechanism") == "GAP" and not (
            trig.get("owner") and trig.get("requirement")
        ):
            err(f"trigger {trig.get('trigger')!r}: GAP needs owner and requirement")
    return errors


def project_payment(contract: dict, observations: list[dict]) -> dict:
    """Strongest ladder state supported by evidence; never stronger.

    Each observation: {state, authority, source}. Observations from an
    internalAssertions source are capped at INTERNAL whatever they claim.
    """
    internal = {a["source"] for a in contract["internalAssertions"]}
    steps = {s["state"]: s for s in contract["finalityLadder"]}
    exceptions = {s["state"]: s for s in contract.get("exceptionStates") or []}
    accepted: dict[str, list[dict]] = {}
    insufficient: list[dict] = []
    unknown: list[dict] = []

    for obs in observations:
        state, source = obs.get("state"), obs.get("source")
        claimed = obs.get("authority")
        effective = "INTERNAL" if source in internal else claimed
        spec = steps.get(state) or exceptions.get(state)
        if spec is None or _rank(effective) < 0:
            unknown.append(obs)
            continue
        if _rank(effective) >= _rank(spec["minAuthority"]):
            accepted.setdefault(state, []).append(obs)
        else:
            insufficient.append(
                {
                    "state": state,
                    "source": source,
                    "claimedAuthority": claimed,
                    "effectiveAuthority": effective,
                    "requiredAuthority": spec["minAuthority"],
                }
            )

    reached = None
    for step in contract["finalityLadder"]:
        if step["state"] in accepted:
            reached = step["state"]
        elif not step.get("optional"):
            break
    open_exceptions = sorted(s for s in accepted if s in exceptions)
    return {
        "state": reached,
        "exceptions": open_exceptions,
        "escalate": bool(open_exceptions or insufficient or unknown),
        "insufficientAuthority": sorted(
            insufficient,
            key=lambda r: (
                LADDER.index(r["state"]) if r["state"] in LADDER else 99,
                str(r["source"]),
            ),
        ),
        "unrecognised": len(unknown),
    }


WORKED_EXAMPLES = (
    (
        "internal-only settlement claim",
        [
            {
                "state": "INSTRUCTION_CREATED",
                "authority": "INTERNAL",
                "source": "railsync.canonical_payment",
            },
            {
                "state": "AUTHORIZED",
                "authority": "INTERNAL",
                "source": "executor_persistence.runs",
            },
            {
                "state": "DISPATCHED",
                "authority": "INTERNAL",
                "source": "universal_settlement",
            },
            {"state": "SETTLED", "authority": "BANK", "source": "universal_settlement"},
            {"state": "FINALIZED", "authority": "BANK", "source": "SOVEREIGN_ASSERTED"},
        ],
    ),
    (
        "bank-evidenced credit, reconciliation outstanding",
        [
            {
                "state": "INSTRUCTION_CREATED",
                "authority": "INTERNAL",
                "source": "railsync.canonical_payment",
            },
            {
                "state": "AUTHORIZED",
                "authority": "INTERNAL",
                "source": "executor_persistence.runs",
            },
            {
                "state": "DISPATCHED",
                "authority": "INTERNAL",
                "source": "universal_settlement",
            },
            {
                "state": "TECHNICALLY_ACCEPTED",
                "authority": "RAIL",
                "source": "swift.pacs002.ACTC",
            },
            {
                "state": "BANK_ACCEPTED",
                "authority": "BANK",
                "source": "swift.pacs002.ACSP",
            },
            {"state": "SETTLED", "authority": "BANK", "source": "swift.gpi.ACCC"},
            {
                "state": "BENEFICIARY_CREDIT_CONFIRMED",
                "authority": "BANK",
                "source": "camt.054.beneficiary",
            },
        ],
    ),
    (
        "rail reject after dispatch",
        [
            {
                "state": "INSTRUCTION_CREATED",
                "authority": "INTERNAL",
                "source": "railsync.canonical_payment",
            },
            {
                "state": "AUTHORIZED",
                "authority": "INTERNAL",
                "source": "executor_persistence.runs",
            },
            {
                "state": "DISPATCHED",
                "authority": "INTERNAL",
                "source": "universal_settlement",
            },
            {"state": "REJECTED", "authority": "RAIL", "source": "swift.pacs002.RJCT"},
        ],
    ),
)


def build(contract: dict) -> dict:
    components = []
    blockers = []
    for comp in contract["components"]:
        components.append(
            {
                "id": comp["id"],
                "displayName": comp["displayName"],
                "registryNode": comp.get("registryNode")
                or comp.get("registryCoveredBy"),
                "readSurfaces": len(comp["readSurfaces"]),
                "gatedSurfacesExcluded": len(comp["gatedSurfaces"]),
                "evidenceAuthority": comp["evidenceAuthority"],
                "provesExternalSettlement": comp["provesExternalSettlement"],
                "runtime": comp["runtime"]["status"],
            }
        )
        for b in comp["blockers"]:
            blockers.append({"component": comp["id"], **b})
        if comp.get("registryNode") is None and not comp.get("registryCoveredBy"):
            blockers.append(
                {
                    "component": comp["id"],
                    "owner": "Workstream B (Canonical Registry)",
                    "requirement": comp["registryGap"],
                }
            )
    for trig in contract.get("exceptionTriggers") or []:
        if trig["mechanism"] == "GAP":
            blockers.append(
                {
                    "component": trig["component"],
                    "owner": trig["owner"],
                    "requirement": f"{trig['trigger']}: {trig['requirement']}",
                }
            )
    return {
        "schema": "korenet.financial-infrastructure-evidence/v1",
        "contractVersion": contract["version"],
        "summary": {
            "components": len(components),
            "runtimeObserved": sum(
                c["runtime"] == "RUNTIME_OBSERVED" for c in components
            ),
            "provingExternalSettlement": sum(
                c["provesExternalSettlement"] for c in components
            ),
            "readSurfaces": sum(c["readSurfaces"] for c in components),
            "gatedSurfacesExcluded": sum(
                c["gatedSurfacesExcluded"] for c in components
            ),
            "blockers": len(blockers),
        },
        "components": components,
        "finalityLadder": contract["finalityLadder"],
        "exceptionStates": contract.get("exceptionStates") or [],
        "workedExamples": [
            {"name": name, "projection": project_payment(contract, obs)}
            for name, obs in WORKED_EXAMPLES
        ],
        "blockers": blockers,
    }


def _md(evidence: dict, contract: dict) -> str:
    s = evidence["summary"]
    lines = [
        "# Financial Infrastructure Integration (OMEGA777 Workstream I)",
        "",
        "Generated by `Scripts/build_financial_infrastructure_evidence.py` from",
        "`config/supernodes/financial-infrastructure-contract.v1.yaml`. Do not edit by hand.",
        "",
        "Every component below is a KoreNet-internal evidence source. None can prove",
        "external settlement (rule XX.4); SOVEREIGN_ASSERTED balances and internal",
        "ledger observations are capped at INTERNAL authority and cannot move a",
        f"payment to {FIRST_BANK_STATE} or beyond.",
        "",
        f"- Components: {s['components']} ({s['runtimeObserved']} runtime-observed)",
        f"- Read surfaces verified in source: {s['readSurfaces']}",
        f"- Write/execute surfaces excluded from integration: {s['gatedSurfacesExcluded']}",
        f"- Components that prove external settlement: {s['provingExternalSettlement']}",
        "",
        "## Components",
        "",
        "| Component | Registry node | Read | Excluded | Runtime | Proves external settlement |",
        "|---|---|---|---|---|---|",
    ]
    for c in evidence["components"]:
        lines.append(
            f"| {c['displayName']} | {c['registryNode'] or 'none'} | {c['readSurfaces']} "
            f"| {c['gatedSurfacesExcluded']} | {c['runtime']} | no |"
        )
    lines += [
        "",
        "## Finality ladder (Part X 10.4)",
        "",
        "| State | Minimum authority | PCF state | PCF leg | Sentinel state |",
        "|---|---|---|---|---|",
    ]
    for step in evidence["finalityLadder"] + evidence["exceptionStates"]:
        lines.append(
            f"| {step['state']} | {step['minAuthority']} | {step.get('pcfState', '-')} "
            f"| {step.get('pcfLeg', '-')} | {step['sentinel']} |"
        )
    lines += ["", "## Worked projections", ""]
    for ex in evidence["workedExamples"]:
        p = ex["projection"]
        lines.append(
            f"- **{ex['name']}**: state `{p['state']}`, exceptions {p['exceptions'] or 'none'}, "
            f"escalate `{p['escalate']}`, {len(p['insufficientAuthority'])} observation(s) "
            "rejected for insufficient authority"
        )
    lines += [
        "",
        "## Exception triggers (Part XI)",
        "",
        "| Trigger | Mechanism | Component |",
        "|---|---|---|",
    ]
    for t in contract.get("exceptionTriggers") or []:
        lines.append(f"| {t['trigger']} | {t['mechanism']} | {t['component']} |")
    lines += [
        "",
        "## Blockers",
        "",
        "| Component | Owner | Evidence needed |",
        "|---|---|---|",
    ]
    for b in evidence["blockers"]:
        lines.append(f"| {b['component']} | {b['owner']} | {b['requirement']} |")
    return "\n".join(lines) + "\n"


def render(contract: dict) -> tuple[str, str]:
    evidence = build(contract)
    return json.dumps(evidence, indent=2, sort_keys=True) + "\n", _md(
        evidence, contract
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--contract", type=Path, default=DEFAULT_CONTRACT)
    parser.add_argument(
        "--check", action="store_true", help="fail if outputs are stale"
    )
    args = parser.parse_args(argv)

    contract = load(args.contract)
    errors = validate(contract)
    if errors:
        for e in errors:
            print(f"ERROR: {e}", file=sys.stderr)
        print(f"FAIL: {len(errors)} contract violation(s)", file=sys.stderr)
        return 1
    json_text, md_text = render(contract)
    if args.check:
        stale = [
            str(p.relative_to(ROOT))
            for p, text in ((JSON_OUT, json_text), (MD_OUT, md_text))
            if not p.is_file() or p.read_text(encoding="utf-8") != text
        ]
        if stale:
            print(
                f"FAIL: stale outputs, regenerate: {', '.join(stale)}", file=sys.stderr
            )
            return 1
        print("OK: financial-infrastructure contract valid and outputs current")
        return 0
    JSON_OUT.write_text(json_text, encoding="utf-8")
    MD_OUT.write_text(md_text, encoding="utf-8")
    print(f"OK: wrote {JSON_OUT.relative_to(ROOT)} and {MD_OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
