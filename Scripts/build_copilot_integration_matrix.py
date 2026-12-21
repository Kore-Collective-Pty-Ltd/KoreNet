#!/usr/bin/env python3
"""Build the OMEGA777 Part VIII (Workstream G) Microsoft Copilot integration matrix.

Inputs (source of record):
  config/copilot/microsoft-copilot-integration.v1.yaml   platform/workflow contract
  MSTeamsNotification.Module/TeamsAgentManifests/*        shipped Teams/Copilot packages
  infra/agent-registry/agents.yaml                        canonical 56-agent fleet
  .github/agents/*.agent.md                               GitHub Copilot agents

Every repo claim in the contract is re-verified ({path, contains}); the
manifest/plugin audit is computed from the packages on disk. Nothing is
self-certified: a platform is CERTIFIED only when it has no open blocker, and
the contract may not assert certification. Output is deterministic (no
timestamps) so CI can detect drift.

  python Scripts/build_copilot_integration_matrix.py          # write
  python Scripts/build_copilot_integration_matrix.py --check  # fail on drift
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "config" / "copilot" / "microsoft-copilot-integration.v1.yaml"
MANIFESTS = ROOT / "MSTeamsNotification.Module" / "TeamsAgentManifests"
AGENT_REGISTRY = ROOT / "infra" / "agent-registry" / "agents.yaml"
GITHUB_AGENTS = ROOT / ".github" / "agents"
SUPERNODE_REGISTRY = ROOT / "config" / "supernodes" / "supernode-registry.v1.yaml"
JSON_OUT = ROOT / "config" / "copilot" / "copilot-integration-matrix.v1.json"
MD_OUT = ROOT / "docs" / "omegafinal" / "COPILOT-INTEGRATION-MATRIX.md"

PLATFORM_STATUSES = {"NOT_FOUND", "REPO_ONLY", "LIVE_HTTP", "DEGRADED", "NOT_VERIFIED"}
PARTICIPANT_STATUSES = PLATFORM_STATUSES
WORKFLOW_STATES = {"IMPLEMENTED", "PARTIAL", "GAP"}
REQUIRED_PLATFORMS = {
    "M365_COPILOT",
    "COPILOT_STUDIO",
    "GITHUB_COPILOT",
    "VSCODE",
    "FOUNDRY",
    "AZURE_AI_SERVICES",
    "AZURE_BOT_SERVICE",
    "TEAMS",
    "MICROSOFT_GRAPH",
    "POWER_AUTOMATE",
    "ENTRA_ID",
    "DLP",
}
REQUIRED_WORKFLOWS = {
    "TEAMS_BOT",
    "ADAPTIVE_CARDS",
    "APPROVAL_CARD",
    "SEQUENTIAL_APPROVAL",
    "PARALLEL_APPROVAL",
    "FOUR_EYES",
    "INCIDENT_CARD",
    "SETTLEMENT_EXCEPTION_CARD",
    "BANK_ONBOARDING_CARD",
    "SUPERNODE_ACTIVATION_CARD",
    "DEPLOYMENT_APPROVAL_CARD",
    "RISK_ESCALATION_CARD",
    "OPERATIONAL_DASHBOARD",
    "EXECUTIVE_DASHBOARD",
    "TREASURY_DASHBOARD",
    "CARD_DELIVERY_VIA_WORKFLOW",
    "RETURN_TO_ORIGIN",
}
REQUIRED_CAPTURE = {
    "responderIdentity",
    "outcome",
    "timestamp",
    "approvalReference",
    "comments",
    "workflowCorrelationId",
    "auditRecord",
}
DELEGATED_AUTH_TYPES = {"OAuthPluginVault"}
# Plugin function risk flags (Directive Part XX / AGENTS.md / Azure-SQL-only rule).
RISK_RULES = (
    ("POSTGRESQL", re.compile(r"postgres", re.I)),
    ("MCP_PASSTHROUGH", re.compile(r"^invokeMcp$")),
    ("MEMORY_WRITE", re.compile(r"^writeMemory$")),
    ("ORCHESTRATION", re.compile(r"orchestrate|^routeToAgent$", re.I)),
)
FINANCIAL_EXECUTION = re.compile(
    r"(execute|initiate|release|send|submit)(Payment|Transfer|Settlement|Wire|Payout)"
    r"|^(pay|transfer|settle|disburse)[A-Z]",
)
GOVERNANCE_MARKERS = ("kill switch", "kill-switch", "no agent may amend")


class ContractError(ValueError):
    pass


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _check_claim(claim: dict, where: str, errors: list[str]) -> dict:
    path, token = claim.get("path"), claim.get("contains")
    if not path or not token:
        errors.append(f"{where}: repo claim needs path and contains")
        return {"path": path, "contains": token, "verified": False}
    target = ROOT / path
    ok = target.is_file() and token in target.read_text(
        encoding="utf-8-sig", errors="replace"
    )
    if not ok:
        errors.append(f"{where}: {path} does not contain {token!r}")
    return {"path": path, "contains": token, "verified": ok}


def _check_blockers(blockers: list, where: str, errors: list[str]) -> None:
    for b in blockers or []:
        for field in ("owner", "requirement", "evidenceNeeded"):
            if not (b or {}).get(field):
                errors.append(f"{where}: blocker missing {field}")


def validate(contract: dict) -> list[str]:
    errors: list[str] = []
    text = json.dumps(contract)
    if re.search(r'"(certified|certification)"\s*:', text) or '"CERTIFIED"' in text:
        errors.append("certification is computed; the contract may not assert it")
    platforms = contract.get("platforms") or []
    ids = [p.get("id") for p in platforms]
    if missing := REQUIRED_PLATFORMS - set(ids):
        errors.append(f"missing Part VIII.1 platforms: {sorted(missing)}")
    if len(ids) != len(set(ids)):
        errors.append("duplicate platform ids")
    for p in platforms:
        where = f"platform {p.get('id')}"
        status = p.get("status")
        if status not in PLATFORM_STATUSES:
            errors.append(f"{where}: invalid status {status!r}")
        codes = [pr.get("observed") for pr in p.get("probes") or []]
        ok = [c for c in codes if isinstance(c, int) and 200 <= c < 300]
        if status == "LIVE_HTTP" and not ok:
            errors.append(f"{where}: LIVE_HTTP requires a 2xx probe")
        if status == "DEGRADED" and not (ok and len(ok) < len(codes)):
            errors.append(f"{where}: DEGRADED requires mixed 2xx and non-2xx probes")
        if status in {"REPO_ONLY", "NOT_FOUND"} and ok:
            errors.append(
                f"{where}: has a 2xx probe; status must be LIVE_HTTP or DEGRADED"
            )
        if not p.get("blockers"):
            errors.append(
                f"{where}: no blocker recorded; nothing here is tenant-evidenced"
            )
        _check_blockers(p.get("blockers"), where, errors)
        for claim in p.get("repo") or []:
            _check_claim(claim, where, errors)
        if status != "NOT_FOUND" and not p.get("repo"):
            errors.append(f"{where}: status {status} needs at least one repo claim")
    workflows = contract.get("workflows") or []
    if missing := REQUIRED_WORKFLOWS - {w.get("id") for w in workflows}:
        errors.append(f"missing Part VIII.2 workflows: {sorted(missing)}")
    for w in workflows:
        where = f"workflow {w.get('id')}"
        if w.get("state") not in WORKFLOW_STATES:
            errors.append(f"{where}: invalid state {w.get('state')!r}")
        if w.get("state") != "GAP" and not w.get("repo"):
            errors.append(f"{where}: {w.get('state')} needs a repo claim")
        if w.get("state") != "IMPLEMENTED" and not w.get("note"):
            errors.append(f"{where}: {w.get('state')} needs a note")
        for claim in w.get("repo") or []:
            _check_claim(claim, where, errors)
    capture = contract.get("responseCapture") or {}
    fields = capture.get("fields") or {}
    if missing := REQUIRED_CAPTURE - set(fields):
        errors.append(f"missing response-capture fields: {sorted(missing)}")
    for name, prop in fields.items():
        _check_claim(
            {"path": capture.get("dtoPath"), "contains": f'JsonPropertyName("{prop}")'},
            f"responseCapture {name}",
            errors,
        )
    fed = contract.get("federation") or {}
    for key in ("canonicalWorkflowId", "durableEventRecord"):
        _check_claim(fed.get(key) or {}, f"federation {key}", errors)
    for part in fed.get("participants") or []:
        if part.get("status") not in PARTICIPANT_STATUSES:
            errors.append(f"participant {part.get('id')}: invalid status")
    ext = next(
        (
            p
            for p in fed.get("participants") or []
            if p.get("id") == "GENERAL_BENJII_EXTERNAL"
        ),
        None,
    )
    if not ext or ext.get("status") != "NOT_VERIFIED":
        errors.append(
            "GENERAL_BENJII_EXTERNAL must be recorded and stay NOT_VERIFIED without evidence"
        )
    _check_blockers(fed.get("blockers"), "federation", errors)
    node_id = contract.get("registryNode")
    registry = yaml.safe_load(SUPERNODE_REGISTRY.read_text(encoding="utf-8"))
    node = next((n for n in registry.get("nodes", []) if n.get("id") == node_id), None)
    if node is None:
        errors.append(f"registryNode {node_id} not in supernode registry")
    elif any(
        (node.get("capabilities") or {}).get(k) != "NONE"
        for k in (
            "paymentInitiation",
            "settlementExecution",
            "ledgerWrite",
            "vaultWrite",
        )
    ):
        errors.append(f"{node_id} must keep financial capabilities NONE")
    return errors


def _classify(name: str, method: str | None) -> list[str]:
    flags = [flag for flag, rx in RISK_RULES if rx.search(name)]
    if FINANCIAL_EXECUTION.search(name):
        flags.append("FINANCIAL_EXECUTION")
    if method is None:
        flags.append("UNRESOLVED_OPERATION")
    return flags


def _operations(folder: Path) -> dict[str, str]:
    ops: dict[str, str] = {}
    for spec in sorted(folder.glob("*openapi*.json")):
        try:
            doc = _load_json(spec)
        except ValueError as exc:
            raise ContractError(
                f"{spec.parent.name}/{spec.name}: invalid OpenAPI JSON ({exc})"
            )
        for item in (doc.get("paths") or {}).values():
            for method, op in (item or {}).items():
                if isinstance(op, dict) and op.get("operationId"):
                    ops[op["operationId"]] = method.upper()
    return ops


def audit_manifests() -> dict:
    registry = yaml.safe_load(AGENT_REGISTRY.read_text(encoding="utf-8"))
    canonical = sorted(a["slug"] for a in registry.get("agents", []))
    packages = sorted(
        d.name for d in MANIFESTS.iterdir() if (d / "manifest.json").is_file()
    )
    gh = sorted(p.name[: -len(".agent.md")] for p in GITHUB_AGENTS.glob("*.agent.md"))
    auth: dict[str, int] = {}
    functions: dict[str, dict] = {}
    per_agent = []
    for slug in packages:
        folder = MANIFESTS / slug
        manifest = _load_json(folder / "manifest.json")
        da_path = folder / "declarative-agent-manifest.json"
        instructions = (
            _load_json(da_path).get("instructions", "") if da_path.is_file() else ""
        )
        plugin_path = folder / "korenet-tools-plugin.json"
        plugin = _load_json(plugin_path) if plugin_path.is_file() else {}
        ops = _operations(folder)
        agent_auth = sorted(
            {
                (r.get("auth") or {}).get("type", "None")
                for r in plugin.get("runtimes") or []
            }
        )
        for a in agent_auth:
            auth[a] = auth.get(a, 0) + 1
        for fn in plugin.get("functions") or []:
            name = fn.get("name")
            entry = functions.setdefault(
                name,
                {
                    "method": ops.get(name),
                    "flags": _classify(name, ops.get(name)),
                    "agents": 0,
                },
            )
            entry["agents"] += 1
        per_agent.append(
            {
                "slug": slug,
                "canonical": slug in canonical,
                "manifestVersion": manifest.get("manifestVersion"),
                "version": manifest.get("version"),
                "bot": bool(manifest.get("bots")),
                "webApplicationInfo": bool(manifest.get("webApplicationInfo")),
                "declarativeAgent": bool(
                    (manifest.get("copilotAgents") or {}).get("declarativeAgents")
                ),
                "plugin": plugin_path.is_file(),
                "pluginAuth": agent_auth,
                "pluginFunctions": len(plugin.get("functions") or []),
                "governanceEmbedded": any(
                    m in instructions.lower() for m in GOVERNANCE_MARKERS
                ),
            }
        )
    delegated = sum(1 for a in per_agent if set(a["pluginAuth"]) & DELEGATED_AUTH_TYPES)
    plugin_packages = sum(a["plugin"] for a in per_agent)
    flagged = {
        flag: sorted(n for n, f in functions.items() if flag in f["flags"])
        for flag in (
            "POSTGRESQL",
            "MCP_PASSTHROUGH",
            "MEMORY_WRITE",
            "ORCHESTRATION",
            "FINANCIAL_EXECUTION",
            "UNRESOLVED_OPERATION",
        )
    }
    return {
        "canonicalAgents": len(canonical),
        "packages": len(packages),
        "canonicalWithoutPackage": sorted(set(canonical) - set(packages)),
        "packagesOutsideRegistry": sorted(set(packages) - set(canonical)),
        "githubAgents": len(gh),
        "githubAgentsWithoutPackage": sorted(set(gh) - set(packages)),
        "pluginAuthTypes": dict(sorted(auth.items())),
        "pluginPackages": plugin_packages,
        "delegatedAuthAgents": delegated,
        "governanceEmbeddedAgents": sum(a["governanceEmbedded"] for a in per_agent),
        "declarativeAgents": sum(a["declarativeAgent"] for a in per_agent),
        "pluginFunctions": len(functions),
        "flaggedFunctions": flagged,
        "agents": per_agent,
    }


def build(contract: dict) -> dict:
    errors = validate(contract)
    if errors:
        raise ContractError("\n".join(errors))
    audit = audit_manifests()
    if audit["flaggedFunctions"]["FINANCIAL_EXECUTION"]:
        raise ContractError(
            "financial-execution plugin functions exposed to Copilot: "
            + ", ".join(audit["flaggedFunctions"]["FINANCIAL_EXECUTION"])
        )
    findings = []
    if audit["delegatedAuthAgents"] < audit["pluginPackages"]:
        findings.append(
            f"{audit['pluginPackages'] - audit['delegatedAuthAgents']}/{audit['pluginPackages']} Copilot API plugins use a shared "
            f"key ({', '.join(audit['pluginAuthTypes'])}) instead of delegated OAuth (Part VIII.1)"
        )
    if audit["governanceEmbeddedAgents"] < audit["declarativeAgents"]:
        findings.append(
            f"{audit['declarativeAgents'] - audit['governanceEmbeddedAgents']}/{audit['declarativeAgents']} declarative "
            "agents do not embed the owner-control/kill-switch section (AGENTS.md 'Governance must travel with the agent')"
        )
    for flag, why in (
        (
            "POSTGRESQL",
            "PostgreSQL operations exposed although Azure SQL is the only persistence target",
        ),
        ("MCP_PASSTHROUGH", "generic MCP pass-through lets Copilot reach any MCP tool"),
        (
            "MEMORY_WRITE",
            "memory write exposed (Part XX: no unrestricted memory sharing)",
        ),
    ):
        if audit["flaggedFunctions"][flag]:
            findings.append(f"{why}: {', '.join(audit['flaggedFunctions'][flag])}")
    if audit["githubAgentsWithoutPackage"]:
        findings.append(
            f"{len(audit['githubAgentsWithoutPackage'])} GitHub Copilot agents have no Teams/Copilot package: "
            + ", ".join(audit["githubAgentsWithoutPackage"])
        )
    platforms = []
    for p in contract["platforms"]:
        platforms.append(
            {
                "id": p["id"],
                "name": p["name"],
                "interfaces": p.get("interfaces") or [],
                "auth": p.get("auth", ""),
                "status": p["status"],
                "probes": [
                    f"{pr['url']} -> {pr['observed']}" for pr in p.get("probes") or []
                ],
                "repoClaims": len(p.get("repo") or []),
                "blockers": p.get("blockers") or [],
                "certification": (
                    "CERTIFIED" if not p.get("blockers") else "NOT_CERTIFIED"
                ),
            }
        )
    workflows = [
        {
            "id": w["id"],
            "name": w["name"],
            "state": w["state"],
            "note": w.get("note", ""),
            "evidence": [c["path"] for c in w.get("repo") or []],
        }
        for w in contract["workflows"]
    ]
    blockers = [{"scope": p["id"], **b} for p in platforms for b in p["blockers"]]
    blockers += [
        {"scope": "FEDERATION", **b}
        for b in contract["federation"].get("blockers") or []
    ]
    return {
        "schemaVersion": contract["schemaVersion"],
        "workstream": contract["workstream"],
        "registryNode": contract["registryNode"],
        "probeDate": contract.get("probeDate"),
        "summary": {
            "platforms": len(platforms),
            "platformsCertified": sum(
                p["certification"] == "CERTIFIED" for p in platforms
            ),
            "workflows": {
                s: sum(w["state"] == s for w in workflows)
                for s in sorted(WORKFLOW_STATES)
            },
            "openBlockers": len(blockers),
        },
        "platforms": platforms,
        "workflows": workflows,
        "responseCapture": contract["responseCapture"],
        "federation": {k: contract["federation"][k] for k in ("participants",)},
        "manifestAudit": audit,
        "findings": findings,
        "blockers": blockers,
    }


def _md_table(header: list[str], rows: list[list]) -> list[str]:
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += [
        "| " + " | ".join(str(c).replace("|", "\\|") for c in r) + " |" for r in rows
    ]
    return out


def render_markdown(m: dict) -> str:
    a = m["manifestAudit"]
    s = m["summary"]
    lines = [
        "# OMEGA777 Part VIII - Microsoft Copilot integration matrix (Workstream G)",
        "",
        "Generated by `Scripts/build_copilot_integration_matrix.py` from",
        "`config/copilot/microsoft-copilot-integration.v1.yaml` and the shipped packages under",
        "`MSTeamsNotification.Module/TeamsAgentManifests/`. Do not edit by hand.",
        "",
        f"Registry node: `{m['registryNode']}`. Probe date: {m['probeDate']}. "
        "Public probes show HTTP reachability only - not tenant publication, identity, authorization or workflow completion.",
        "",
        f"**{s['platformsCertified']}/{s['platforms']} platforms certified. {s['openBlockers']} open blockers.** "
        f"Workflows: {s['workflows']['IMPLEMENTED']} implemented in repo, {s['workflows']['PARTIAL']} partial, {s['workflows']['GAP']} gap.",
        "",
        "## Platforms (Part VIII.1)",
        "",
    ]
    lines += _md_table(
        ["Platform", "Interfaces", "Auth", "Status", "Probes", "Certification"],
        [
            [
                p["name"],
                ", ".join(p["interfaces"]),
                p["auth"],
                p["status"],
                "<br>".join(p["probes"]) or "-",
                p["certification"],
            ]
            for p in m["platforms"]
        ],
    )
    lines += ["", "## Teams workflows and cards (Part VIII.2)", ""]
    lines += _md_table(
        ["Capability", "State", "Evidence", "Note"],
        [
            [
                w["name"],
                w["state"],
                "<br>".join(f"`{e}`" for e in w["evidence"]) or "-",
                w["note"] or "-",
            ]
            for w in m["workflows"]
        ],
    )
    lines += ["", "Response capture (`" + m["responseCapture"]["dtoPath"] + "`):", ""]
    lines += _md_table(
        ["Required field", "JSON property"],
        [[k, f"`{v}`"] for k, v in m["responseCapture"]["fields"].items()],
    )
    lines += ["", "## Cross-platform federation (Part VIII.3)", ""]
    lines += _md_table(
        ["Participant", "Status", "Note"],
        [[p["id"], p["status"], p["note"]] for p in m["federation"]["participants"]],
    )
    lines += [
        "",
        "## Package and plugin audit",
        "",
        f"- Canonical agents: {a['canonicalAgents']}; packages: {a['packages']} "
        f"(outside registry: {', '.join(a['packagesOutsideRegistry']) or 'none'}; canonical without package: {', '.join(a['canonicalWithoutPackage']) or 'none'}).",
        f"- Declarative agents: {a['declarativeAgents']}; governance embedded: {a['governanceEmbeddedAgents']}.",
        f"- Plugin auth types: {', '.join(f'{k}={v}' for k, v in a['pluginAuthTypes'].items())}; delegated OAuth: {a['delegatedAuthAgents']}.",
        f"- Distinct plugin functions: {a['pluginFunctions']}; financial-execution functions: {len(a['flaggedFunctions']['FINANCIAL_EXECUTION'])}.",
        "",
        "## Findings",
        "",
    ]
    lines += [f"- {f}" for f in m["findings"]] or ["- none"]
    lines += ["", "## Remaining blockers", ""]
    lines += _md_table(
        ["Scope", "Owner", "Requirement", "Evidence needed"],
        [
            [b["scope"], b["owner"], b["requirement"], b["evidenceNeeded"]]
            for b in m["blockers"]
        ],
    )
    return "\n".join(lines) + "\n"


def render(contract: dict) -> tuple[str, str]:
    matrix = build(contract)
    return json.dumps(matrix, indent=2, sort_keys=False) + "\n", render_markdown(matrix)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="fail if outputs are stale"
    )
    args = parser.parse_args(argv)
    contract = yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))
    try:
        json_text, md_text = render(contract)
    except ContractError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    if args.check:
        stale = [
            p
            for p, t in ((JSON_OUT, json_text), (MD_OUT, md_text))
            if not p.is_file() or p.read_text(encoding="utf-8") != t
        ]
        if stale:
            print(
                "FAIL: stale outputs: "
                + ", ".join(str(p.relative_to(ROOT)) for p in stale),
                file=sys.stderr,
            )
            return 1
        print("OK: copilot integration matrix is current")
        return 0
    JSON_OUT.write_text(json_text, encoding="utf-8", newline="\n")
    MD_OUT.write_text(md_text, encoding="utf-8", newline="\n")
    print(f"wrote {JSON_OUT.relative_to(ROOT)} and {MD_OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
