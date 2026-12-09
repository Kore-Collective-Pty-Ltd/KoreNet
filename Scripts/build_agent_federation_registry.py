#!/usr/bin/env python3
"""Build the unified Agent Federation Registry (OMEGA777 Workstream H).

Joins the fleet's existing partial agent registries into one generated view:

  config/fleet/agent-federation-registry.v1.json
  docs/omegafinal/AGENT-FEDERATION-REGISTRY.md

Inputs are listed under ``sources`` in config/fleet/agent-federation.v1.yaml.
Fail-closed: any structural violation (an agent missing from a mandatory
source, conflicting master orchestrators, an external peer holding authority,
a dangling reference) exits non-zero. Gaps that need someone outside the repo
are reported as blockers with an owner, never papered over.

Read-only: it never edits manifests, tool grants or RBAC, and makes no network
calls. Integration status comes only from SuperNode registry evidence.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FEDERATION = ROOT / "config" / "fleet" / "agent-federation.v1.yaml"
JSON_OUT = ROOT / "config" / "fleet" / "agent-federation-registry.v1.json"
MD_OUT = ROOT / "docs" / "omegafinal" / "AGENT-FEDERATION-REGISTRY.md"

GOVERNANCE_MARKER = "korenet:governance:v777"
LEVELS = ("NONE", "ADVISORY", "PROPOSE", "GATED", "OWNER")
ROLES = ("MASTER_ORCHESTRATOR", "ENGINEERING_PRIME", "DELEGATED_WORKER", "SPECIALIST")
DOMAINS = (
    "internalInfrastructure",
    "institutional",
    "financialExecution",
    "security",
    "externalIntelligence",
    "humanApproval",
)
# Part IX.2: no external agent may override financial, security or
# institutional controls through a federation relationship.
EXTERNAL_LOCKED = ("institutional", "financialExecution", "security", "humanApproval")
# Gate/arming surfaces whose holders the registry reports (mirrors
# Scripts/validate_agent_manifests.py CRITICAL_SERVERS plus the golive server).
GATED_SURFACES = (
    "golive-mcp/*",
    "gbcc-mcp/*",
    "koreops-mcp/*",
    "kors-mcp/*",
    "pnr-mcp/*",
    "sovereign-signing-mcp/*",
)
LIVE_STATUSES = {"LIVE_HTTP"}
# Azure SQL MCP that replaces the retired PostgreSQL MCP (epic #7978).
SQL_MCP_SERVER = "sql-mcp"
SQL_MCP_ENDPOINT = "https://mcp-sql.korenet.cloud/mcp"
TABLE_ROW = re.compile(
    r"^\| ([^|]+?) \| `\.github/agents/([a-z0-9-]+)\.agent\.md` \|", re.MULTILINE
)


def _load_yaml(path: Path):
    with path.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def _frontmatter(text: str) -> dict:
    if not text.startswith("---"):
        return {}
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}
    return yaml.safe_load(parts[1]) or {}


def load_sources(federation: dict, root: Path = ROOT) -> dict:
    """Read every source named in the federation file. Pure file reads."""
    src = {k: root / v for k, v in federation["sources"].items()}
    manifests = {}
    for path in sorted(src["agentManifests"].glob("*.agent.md")):
        text = path.read_text(encoding="utf-8")
        manifests[path.name[: -len(".agent.md")]] = {
            "path": path.relative_to(root).as_posix(),
            "frontmatter": _frontmatter(text),
            "governed": GOVERNANCE_MARKER in text,
        }
    fleet_md = src["fleetTable"].read_text(encoding="utf-8")
    candidate_split = fleet_md.find("### Candidate Support Agents")
    table = {}
    for match in TABLE_ROW.finditer(fleet_md):
        section = (
            "candidateSupport"
            if candidate_split != -1 and match.start() > candidate_split
            else "fleet"
        )
        table.setdefault(match.group(2), []).append(
            {"name": match.group(1).strip(), "section": section}
        )
    teams_root = src["teamsManifests"]
    teams = {
        p.name: {"declarativeAgent": (p / "declarative-agent-manifest.json").exists()}
        for p in teams_root.iterdir()
        if p.is_dir() and (p / "manifest.json").exists()
    }
    return {
        "manifests": manifests,
        "table": table,
        "canonical": _load_yaml(src["canonicalRegistry"]),
        "runtime": _load_yaml(src["runtimeContract"]),
        "orchestration": _load_yaml(src["orchestration"]),
        "inheritance": _load_yaml(src["inheritance"]),
        "mesh": _load_yaml(src["meshTopology"]),
        "kalef": _load_yaml(src["capabilityRegistry"]),
        "teams": teams,
        "devin": {p.stem for p in src["devinAgents"].glob("*.md")},
        "supernodes": _load_yaml(src["supernodeRegistry"]),
    }


def _slug_of(manifest_ref: str | None) -> str | None:
    if not manifest_ref:
        return None
    name = Path(manifest_ref).name
    return name[: -len(".agent.md")] if name.endswith(".agent.md") else None


def _orchestration_roles(orch: dict) -> dict[str, str]:
    roles = {}
    for a in orch.get("agents") or []:
        roles[a["slug"]] = "worker"
    support = orch.get("supportTier") or {}
    for slug in support.get("supports") or []:
        roles.setdefault(slug, "supportedOpsTeam")
    for slug in support.get("delegatedAuthorities") or []:
        roles.setdefault(slug, "delegatedAuthority")
    for a in support.get("agents") or []:
        roles.setdefault(a["slug"], "supportWorker")
    authority = (orch.get("orchestrator") or {}).get("authority")
    if authority:
        roles[authority] = "orchestrator"
    return roles


def _master_claims(sources: dict) -> dict[str, str]:
    inh = sources["inheritance"].get("fleet") or {}
    runtime = sources["runtime"].get("dedicatedBoundaries") or {}
    single = [
        slug
        for slug, b in runtime.items()
        if (b or {}).get("runtimeClass") == "sovereign-single-authority"
    ]
    sovereign = [
        a.get("key")
        for a in (sources["mesh"].get("orchestrationGovernance") or {}).get(
            "authorisedAuthorities", []
        )
        if a.get("authority") == "sovereign"
    ]
    return {
        "orchestration-agents.option3.yaml orchestrator.authority": (
            sources["orchestration"].get("orchestrator") or {}
        ).get("authority"),
        "benjii-prime-fleet-inheritance.option3.yaml fleet.prime": inh.get("prime"),
        "benjii-prime-fleet-inheritance.option3.yaml fleet.commander": inh.get(
            "commander"
        ),
        "agent-runtime-contract.v1.yaml sovereign-single-authority": ",".join(single),
        "quantum-sovereign-mesh-topology.option3.yaml sovereign authority": ",".join(
            k for k in sovereign if k
        ),
    }


def _policy_findings(sources: dict) -> list[dict]:
    """Conflicts between fleet config and the directive's Part XX rules.

    These are recommendations to the owner: changing agent memory scope or
    tool inheritance is an AI governance change (AGENTS.md "Always gated").
    """
    findings = []
    caps = sources["inheritance"].get("inheritedCapabilities") or {}
    memory = caps.get("persistentMemory") or {}
    if memory.get("namespaceStrategy") == "shared-benjii-prime" or memory.get(
        "acrossUsers"
    ):
        findings.append(
            {
                "rule": "XX.10 (no unrestricted memory sharing between agents)",
                "source": "config/fleet/benjii-prime-fleet-inheritance.option3.yaml"
                " inheritedCapabilities.persistentMemory",
                "observed": f"namespaceStrategy={memory.get('namespaceStrategy')}, "
                f"acrossUsers={memory.get('acrossUsers')}",
                "recommendation": "Scope VectorMesh namespaces per agent and per "
                "tenant, with explicit read grants between agents; owner decision.",
                "owner": "Bryan (owner)",
            }
        )
    flat = json.dumps(caps)
    if "postgres_read" in flat or "postgres.query" in flat:
        findings.append(
            {
                "rule": "No PostgreSQL (Azure SQL is the only persistence target)",
                "source": "config/fleet/benjii-prime-fleet-inheritance.option3.yaml"
                " inheritedCapabilities (postgres_read)",
                "observed": "fleet-wide inherited tool postgres_read",
                "recommendation": f"Replace with the Azure SQL MCP {SQL_MCP_SERVER} "
                f"({SQL_MCP_ENDPOINT}, read-only sql.query against KoreNetProd); "
                "this is a tool-grant change, so the owner must approve it.",
                "owner": "Bryan (owner)",
            }
        )
    kalef_external = {
        a["agentId"]: a
        for a in sources["kalef"].get("agents") or []
        if a.get("kind") == "external"
    }
    gb = kalef_external.get("general-benjii")
    if gb and "Prime" in (gb.get("agentName") or ""):
        findings.append(
            {
                "rule": "XX.2 (do not represent internal agents as the original "
                "external General Benjii)",
                "source": "config/kalef/agent-registry.v1.yaml general-benjii",
                "observed": f"agentName '{gb.get('agentName')}' reuses the internal "
                "'Benjii Prime' name",
                "recommendation": "Rename to 'General Benjii (original external)' so "
                "the external peer cannot be confused with benjii-prime.",
                "owner": "Engineering (K-ALEF registry)",
            }
        )
    retired = (sources["inheritance"].get("retired") or {}).get("identities") or []
    if "general-benjii" in retired and gb:
        findings.append(
            {
                "rule": "XX.2 / IX.2 (distinct external identity)",
                "source": "config/fleet/benjii-prime-fleet-inheritance.option3.yaml"
                " retired.identities",
                "observed": "'general-benjii' is listed as a retired internal identity "
                "absorbed by benjii-prime, while K-ALEF lists the same id as the "
                "external peer",
                "recommendation": "Use a distinct id for the retired internal persona "
                "(e.g. general-benjii-internal) so retirement cannot be read as "
                "absorbing the external agent.",
                "owner": "Bryan (owner)",
            }
        )
    return findings


def _index(entries: list | None, label: str, errors: list[str]) -> dict[str, dict]:
    index: dict[str, dict] = {}
    for entry in entries or []:
        slug = entry["slug"]
        if slug in index:
            errors.append(f"{label} registers '{slug}' more than once")
        index[slug] = entry
    return index


def build(federation: dict, sources: dict) -> tuple[dict, list[str]]:
    errors: list[str] = []
    matrix = federation["authorityMatrix"]
    manifests = sources["manifests"]
    slugs = set(manifests)

    canonical = _index(
        sources["canonical"].get("agents"), "infra/agent-registry/agents.yaml", errors
    )
    candidates = _index(
        sources["runtime"].get("candidateAgents"),
        "agent-runtime-contract.v1.yaml candidateAgents",
        errors,
    )
    dedicated = sources["runtime"].get("dedicatedBoundaries") or {}
    operators = sources["runtime"].get("operatorBindings") or {}
    orch_roles = _orchestration_roles(sources["orchestration"])
    for label, registered in (
        ("infra/agent-registry/agents.yaml", canonical),
        ("agent-runtime-contract.v1.yaml candidateAgents", candidates),
        ("agent-runtime-contract.v1.yaml dedicatedBoundaries", dedicated),
        ("agent-runtime-contract.v1.yaml operatorBindings", operators),
        ("orchestration-agents.option3.yaml", orch_roles),
    ):
        for slug in sorted(set(registered) - slugs):
            errors.append(f"{label} registers '{slug}' with no agent manifest")
    kalef_by_slug: dict[str, list[dict]] = {}
    kalef_ids = {}
    for a in sources["kalef"].get("agents") or []:
        kalef_ids[a["agentId"]] = a
        slug = _slug_of(a.get("manifest"))
        if a.get("manifest") and slug not in slugs:
            errors.append(
                f"K-ALEF agent '{a['agentId']}' references missing manifest {a['manifest']}"
            )
        if slug:
            kalef_by_slug.setdefault(slug, []).append(a)
    supernode_nodes = sources["supernodes"].get("nodes") or []
    nodes_by_id = {n["id"]: n for n in supernode_nodes}
    nodes_by_agent: dict[str, list[dict]] = {}
    for n in supernode_nodes:
        slug = _slug_of(n.get("agent"))
        if n.get("agent"):
            if slug not in slugs:
                errors.append(
                    f"SuperNode {n['id']} references missing agent manifest {n['agent']}"
                )
            else:
                nodes_by_agent.setdefault(slug, []).append(n)

    # -- authority matrix --------------------------------------------------
    master = matrix.get("masterOrchestrator")
    if master not in slugs:
        errors.append(f"masterOrchestrator '{master}' has no agent manifest")
    roles = matrix.get("roles") or {}
    for slug, role in roles.items():
        if slug not in slugs:
            errors.append(f"authority role for unknown agent '{slug}'")
        if role not in ROLES:
            errors.append(f"agent '{slug}' has unknown role '{role}'")
    masters = [s for s, r in roles.items() if r == "MASTER_ORCHESTRATOR"]
    if masters != [master]:
        errors.append(
            f"rule XX.9: exactly one MASTER_ORCHESTRATOR ({master}) required, got {masters}"
        )
    for claim, value in _master_claims(sources).items():
        if value != master:
            errors.append(
                f"rule XX.9: {claim} = '{value}' conflicts with masterOrchestrator '{master}'"
            )
    domains = matrix.get("domains") or {}
    if set(domains) != set(DOMAINS):
        errors.append(f"authority domains must be exactly {list(DOMAINS)}")
    for name, domain in domains.items():
        levels = domain.get("levels") or {}
        expected = set(ROLES) | {"EXTERNAL"}
        if set(levels) != expected:
            errors.append(f"domain {name}: levels must cover {sorted(expected)}")
        for holder, level in levels.items():
            if level not in LEVELS:
                errors.append(f"domain {name}: {holder} has unknown level '{level}'")
            if level == "OWNER":
                errors.append(
                    f"domain {name}: {holder} holds OWNER; only the human owner can"
                )
        if name in EXTERNAL_LOCKED and levels.get("EXTERNAL") != "NONE":
            errors.append(
                f"rule IX.2: external agents must hold NONE on {name}, got "
                f"{levels.get('EXTERNAL')}"
            )
        if name == "humanApproval" and any(v != "NONE" for v in levels.values()):
            errors.append("rule XX.19: no agent may hold humanApproval authority")
        if name == "financialExecution":
            for holder, level in levels.items():
                if level == "GATED" and holder != "MASTER_ORCHESTRATOR":
                    errors.append(
                        f"financialExecution: only the master orchestrator may be GATED "
                        f"(AGENTS.md 'may arm gates'), not {holder}"
                    )

    # -- agents -----------------------------------------------------------
    for slug in sorted(set(sources["table"]) - slugs):
        errors.append(f"AGENTS.md fleet table lists '{slug}' with no manifest")

    agents = []
    blockers = []
    for slug in sorted(slugs):
        m = manifests[slug]
        fm = m["frontmatter"]
        rows = sources["table"].get(slug) or []
        canon = canonical.get(slug)
        cand = candidates.get(slug)
        if not fm.get("name"):
            errors.append(f"{slug}: manifest has no frontmatter name")
        if not m["governed"]:
            errors.append(
                f"{slug}: manifest lacks embedded governance ({GOVERNANCE_MARKER})"
            )
        if not rows:
            errors.append(f"{slug}: missing from the AGENTS.md fleet table")
        if canon and cand:
            errors.append(
                f"{slug}: both production (agents.yaml) and candidate (runtime contract)"
            )
        if canon and canon.get("tier") == "production":
            lifecycle = "PRODUCTION"
        elif cand:
            lifecycle = "CANDIDATE"
        else:
            lifecycle = "UNREGISTERED"
            errors.append(
                f"{slug}: not in infra/agent-registry/agents.yaml nor runtime-contract candidates"
            )
        if dedicated.get(slug):
            runtime_class = dedicated[slug].get("runtimeClass")
        elif cand:
            runtime_class = cand.get("runtimeClass")
        else:
            runtime_class = sources["runtime"]["defaults"]["runtimeClass"]
        tools = fm.get("tools") or []
        kalef = kalef_by_slug.get(slug) or []
        tags = sorted({t for a in kalef for t in a.get("capabilityTags") or []})
        kdomains = sorted({t for a in kalef for t in a.get("domains") or []})
        aliases = sorted({a["agentId"] for a in kalef if a["agentId"] != slug})
        names = sorted(
            {fm.get("name")}
            | {r["name"] for r in rows}
            | ({canon["displayName"]} if canon and canon.get("displayName") else set())
            - {None}
        )
        teams = sources["teams"].get(slug)
        nodes = nodes_by_agent.get(slug) or []
        live = [n for n in nodes if n.get("status") in LIVE_STATUSES]
        integration = (
            "LIVE_HTTP" if live else (nodes[0]["status"] if nodes else "REPO_ONLY")
        )
        gaps = []

        def gap(kind, owner, requirement):
            gaps.append(kind)
            blockers.append(
                {"agent": slug, "gap": kind, "owner": owner, "requirement": requirement}
            )

        if lifecycle == "CANDIDATE" and not cand.get("identityProvisioned"):
            gap(
                "NO_LIVE_IDENTITY",
                "Bryan (owner) / Engineering",
                "Operator-gated Entra app + bot registration, then add to infra/agent-registry/agents.yaml",
            )
        if not teams:
            gap(
                "NO_TEAMS_MANIFEST",
                "Engineering",
                "Generate a Teams/Copilot manifest (Scripts/generate_teams_botagents_from_registry.py) once registered",
            )
        if not tags:
            gap(
                "NO_CAPABILITY_TAGS",
                "Engineering (K-ALEF registry)",
                "Add capabilityTags for the agent to config/kalef/agent-registry.v1.yaml",
            )
        if slug not in sources["devin"]:
            gap(
                "NO_DEVIN_PROFILE",
                "Engineering",
                "Add .devin/agents/<slug>.md (generated by Scripts/generate_devin_agents.py)",
            )
        if len(names) > 1:
            gaps.append("DISPLAY_NAME_DRIFT")
        if lifecycle == "PRODUCTION" and canon.get("entraProvisionedAt") in (
            None,
            False,
        ):
            gaps.append("ENTRA_PROVISIONING_UNRECORDED")
        agents.append(
            {
                "slug": slug,
                "displayName": fm.get("name"),
                "aliases": aliases,
                "names": names,
                "manifest": m["path"],
                "version": fm.get("version"),
                "model": fm.get("model"),
                "lifecycle": lifecycle,
                "federationRole": roles.get(slug, "SPECIALIST"),
                "orchestrationRole": orch_roles.get(slug),
                "runtimeClass": runtime_class,
                "operatorBinding": slug in operators,
                "identity": {
                    "botIdRecorded": bool(canon and canon.get("botId")),
                    "entraProvisionedAt": (
                        canon.get("entraProvisionedAt") if canon else None
                    ),
                    "observedInTenant": False,
                },
                "registration": {
                    "agentsMd": [r["section"] for r in rows],
                    "canonicalRegistry": bool(canon),
                    "runtimeContract": (
                        "candidate"
                        if cand
                        else ("dedicated" if slug in dedicated else "default")
                    ),
                    "capabilityRegistry": bool(kalef),
                    "teamsManifest": bool(teams),
                    "declarativeAgent": bool(teams and teams["declarativeAgent"]),
                    "devinProfile": slug in sources["devin"],
                },
                "capabilities": {
                    "tags": tags,
                    "domains": kdomains,
                    "domainTopics": sorted((canon or {}).get("domainTopics") or []),
                    "errorTopics": sorted((canon or {}).get("errorTopics") or []),
                    "toolGrantCount": len(tools),
                    "gatedSurfaces": [s for s in GATED_SURFACES if s in tools],
                },
                "supernodes": [n["id"] for n in nodes],
                "integrationStatus": integration,
                "gaps": gaps,
            }
        )

    # -- external peers ----------------------------------------------------
    peers = []
    peer_ids = set()
    for p in federation.get("externalPeers") or []:
        peer_ids.add(p["id"])
        k = kalef_ids.get(p["kalefId"])
        if not k:
            errors.append(
                f"external peer {p['id']}: K-ALEF id '{p['kalefId']}' not found"
            )
            continue
        if k.get("kind") != "external":
            errors.append(f"external peer {p['id']}: K-ALEF entry is not kind external")
        node = nodes_by_id.get(p.get("supernode")) if p.get("supernode") else None
        if p.get("supernode") and not node:
            errors.append(
                f"external peer {p['id']}: SuperNode {p['supernode']} not found"
            )
        if p["id"] in slugs:
            errors.append(
                f"rule XX.2: external peer id '{p['id']}' collides with an internal agent"
            )
        ext = (node or {}).get("externalIdentity") or {}
        verified = bool(ext.get("verified"))
        if verified and not any(
            e.get("authority") in ("OPERATOR", "BANK")
            for e in (node or {}).get("evidence") or []
        ):
            errors.append(
                f"external peer {p['id']}: verified without operator evidence"
            )
        peers.append(
            {
                "id": p["id"],
                "name": k.get("agentName"),
                "provider": k.get("modelProvider"),
                "supernode": p.get("supernode"),
                "status": (node or {}).get("status", "NOT_VERIFIED"),
                "identityVerified": verified,
                "verificationLevel": ext.get("level", 0),
                "authority": {
                    d: domains.get(d, {}).get("levels", {}).get("EXTERNAL")
                    for d in DOMAINS
                },
                "blockers": (
                    [b["requirement"] for b in node.get("blockers") or []]
                    if node
                    else [
                        "No SuperNode record; operator identity, endpoint and scopes not supplied"
                    ]
                ),
            }
        )
    for k in kalef_ids.values():
        if k.get("kind") == "external" and k["agentId"] not in {
            p["kalefId"] for p in federation.get("externalPeers") or []
        }:
            errors.append(
                f"K-ALEF external agent '{k['agentId']}' is not mapped to an external peer"
            )

    # -- directive roster ---------------------------------------------------
    roster = []
    for entry in federation.get("directiveRoster") or []:
        if entry.get("agent"):
            ok = entry["agent"] in slugs
            ref = entry["agent"]
        else:
            ok = entry.get("peer") in peer_ids
            ref = entry.get("peer")
        if not ok:
            errors.append(
                f"directive roster '{entry['name']}' -> '{ref}' does not resolve"
            )
        roster.append(
            {
                "name": entry["name"],
                "kind": "agent" if entry.get("agent") else "externalPeer",
                "ref": ref,
                "note": entry.get("note"),
            }
        )

    # -- capability-based selection index -----------------------------------
    by_tag: dict[str, list[str]] = {}
    by_topic: dict[str, list[str]] = {}
    for a in agents:
        for t in a["capabilities"]["tags"]:
            by_tag.setdefault(t, []).append(a["slug"])
        for t in a["capabilities"]["domainTopics"]:
            by_topic.setdefault(t, []).append(a["slug"])

    counts: dict[str, dict[str, int]] = {
        "lifecycle": {},
        "integrationStatus": {},
        "gaps": {},
    }
    for a in agents:
        for key in ("lifecycle", "integrationStatus"):
            counts[key][a[key]] = counts[key].get(a[key], 0) + 1
        for g in a["gaps"]:
            counts["gaps"][g] = counts["gaps"].get(g, 0) + 1
    declared = sources["canonical"].get("counts") or {}
    count_checks = {
        "agents.yaml counts.productionFleet": declared.get("productionFleet"),
        "quantum-sovereign-mesh-topology fleet.count": (
            sources["mesh"].get("fleet") or {}
        ).get("count"),
    }
    production = counts["lifecycle"].get("PRODUCTION", 0)
    for label, value in count_checks.items():
        if value != production:
            errors.append(
                f"{label} = {value} but {production} production agents are registered"
            )

    registry = {
        "schema": "korenet.agent-federation-registry/v1",
        "generator": "Scripts/build_agent_federation_registry.py",
        "source": "config/fleet/agent-federation.v1.yaml",
        "binding": False,
        "summary": {
            "agents": len(agents),
            "byLifecycle": dict(sorted(counts["lifecycle"].items())),
            "byIntegrationStatus": dict(sorted(counts["integrationStatus"].items())),
            "byGap": dict(sorted(counts["gaps"].items())),
            "externalPeers": len(peers),
            "externalPeersVerified": sum(p["identityVerified"] for p in peers),
        },
        "masterOrchestrator": master,
        "masterOrchestratorClaims": _master_claims(sources),
        "authorityMatrix": {d: domains[d]["levels"] for d in DOMAINS if d in domains},
        "directiveRoster": roster,
        "agents": agents,
        "externalPeers": peers,
        "capabilityIndex": {
            "byTag": dict(sorted(by_tag.items())),
            "byDomainTopic": dict(sorted(by_topic.items())),
        },
        "policyFindings": _policy_findings(sources),
        "observations": federation.get("observations") or [],
        "blockers": blockers,
    }
    return registry, errors


def _table(rows: list[list], header: list[str]) -> list[str]:
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    for r in rows:
        out.append("| " + " | ".join(str(c).replace("|", "\\|") for c in r) + " |")
    return out


def render_markdown(reg: dict) -> str:
    s = reg["summary"]
    lines = [
        "# Agent Federation Registry (OMEGA777 Workstream H)",
        "",
        "> Generated by `Scripts/build_agent_federation_registry.py` from "
        "`config/fleet/agent-federation.v1.yaml` and the fleet sources it names. "
        "Do not edit by hand. Not binding: `AGENTS.md` is the source of record for "
        "agent authority.",
        "",
        "## Summary",
        "",
        f"- Agents: {s['agents']} ({', '.join(f'{k} {v}' for k, v in s['byLifecycle'].items())}).",
        f"- Integration status: {', '.join(f'{k} {v}' for k, v in s['byIntegrationStatus'].items())}. "
        "Only SuperNode registry evidence can raise an agent above REPO_ONLY; "
        "no agent identity has been observed in the Entra tenant by this generator.",
        f"- External AI peers: {s['externalPeers']}, verified: {s['externalPeersVerified']}.",
        f"- Master orchestrator: `{reg['masterOrchestrator']}` (every fleet source agrees).",
        "",
        "## Federation authority matrix (Part IX.2)",
        "",
        "Levels: NONE < ADVISORY < PROPOSE < GATED (confirmation phrase + PNR "
        "preflight, arm never launch). OWNER is human-only and no agent holds it.",
        "",
    ]
    header = ["Domain"] + list(ROLES) + ["EXTERNAL"]
    lines += _table(
        [
            [d] + [lv.get(r) for r in ROLES + ("EXTERNAL",)]
            for d, lv in reg["authorityMatrix"].items()
        ],
        header,
    )
    lines += ["", "## Directive roster (Part IX)", ""]
    agent_by_slug = {a["slug"]: a for a in reg["agents"]}
    peer_by_id = {p["id"]: p for p in reg["externalPeers"]}
    rows = []
    for e in reg["directiveRoster"]:
        if e["kind"] == "agent":
            a = agent_by_slug.get(e["ref"], {})
            rows.append(
                [
                    e["name"],
                    f"`{e['ref']}`",
                    a.get("lifecycle"),
                    a.get("federationRole"),
                    a.get("integrationStatus"),
                    e.get("note") or "",
                ]
            )
        else:
            p = peer_by_id.get(e["ref"], {})
            rows.append(
                [
                    e["name"],
                    f"peer `{e['ref']}`",
                    "EXTERNAL",
                    "EXTERNAL",
                    p.get("status"),
                    f"identity verified: {p.get('identityVerified')}",
                ]
            )
    lines += _table(
        rows,
        ["Directive name", "Registry id", "Lifecycle", "Role", "Integration", "Note"],
    )
    lines += ["", "## External AI peers", ""]
    lines += _table(
        [
            [
                p["id"],
                p["name"],
                p["supernode"] or "-",
                p["status"],
                p["identityVerified"],
                "; ".join(p["blockers"]),
            ]
            for p in reg["externalPeers"]
        ],
        ["Peer", "Name", "SuperNode", "Status", "Verified", "Blocker"],
    )
    lines += ["", "## Agents", ""]
    lines += _table(
        [
            [
                f"`{a['slug']}`",
                a["displayName"],
                a["lifecycle"],
                a["federationRole"],
                a["orchestrationRole"] or "-",
                a["integrationStatus"],
                len(a["capabilities"]["gatedSurfaces"]),
                ", ".join(a["gaps"]) or "-",
            ]
            for a in reg["agents"]
        ],
        [
            "Agent",
            "Name",
            "Lifecycle",
            "Role",
            "Orchestration",
            "Integration",
            "Gated surfaces",
            "Gaps",
        ],
    )
    lines += ["", "## Policy findings (recommendations to the owner)", ""]
    if reg["policyFindings"]:
        lines += _table(
            [
                [f["rule"], f["source"], f["observed"], f["recommendation"], f["owner"]]
                for f in reg["policyFindings"]
            ],
            ["Rule", "Source", "Observed", "Recommendation", "Owner"],
        )
    else:
        lines.append("None.")
    lines += ["", "## Observations (read-only public probes)", ""]
    lines += _table(
        [[o["host"], o["at"], o["result"]] for o in reg["observations"]],
        ["Host", "At", "Result"],
    )
    lines += ["", "## Blockers by owner", ""]
    grouped: dict[tuple[str, str, str], list[str]] = {}
    for b in reg["blockers"]:
        grouped.setdefault((b["owner"], b["gap"], b["requirement"]), []).append(
            b["agent"]
        )
    lines += _table(
        [
            [o, g, r, len(a), ", ".join(f"`{x}`" for x in a)]
            for (o, g, r), a in sorted(grouped.items())
        ],
        ["Owner", "Gap", "Evidence or action needed", "Agents", "Which"],
    )
    lines.append("")
    return "\n".join(lines)


def render(federation: dict, sources: dict) -> tuple[str, str]:
    registry, errors = build(federation, sources)
    if errors:
        raise ValueError("; ".join(errors))
    return json.dumps(registry, indent=2, ensure_ascii=False) + "\n", render_markdown(
        registry
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--federation", type=Path, default=DEFAULT_FEDERATION)
    parser.add_argument(
        "--check", action="store_true", help="fail if outputs are stale"
    )
    args = parser.parse_args(argv)
    federation = _load_yaml(args.federation)
    try:
        json_text, md_text = render(federation, load_sources(federation))
    except ValueError as exc:
        for err in str(exc).split("; "):
            print(f"ERROR: {err}", file=sys.stderr)
        return 1
    outputs = ((JSON_OUT, json_text), (MD_OUT, md_text))
    if args.check:
        stale = [
            str(p.relative_to(ROOT))
            for p, text in outputs
            if not p.exists() or p.read_text(encoding="utf-8") != text
        ]
        if stale:
            print(
                "Stale agent federation outputs: " + ", ".join(stale), file=sys.stderr
            )
            print(
                "Run: python Scripts/build_agent_federation_registry.py",
                file=sys.stderr,
            )
            return 1
        print("Agent federation registry is valid and up to date.")
        return 0
    for p, text in outputs:
        p.write_text(text, encoding="utf-8", newline="\n")
    print(f"Wrote {JSON_OUT.relative_to(ROOT)} and {MD_OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
