#!/usr/bin/env python3
"""SuperNode lifecycle controller, federation topology and cluster integration.

OMEGA777 Workstream C. Derives, from evidence only:

* the Part IV lifecycle stage of every registry node (sequential; a node sits
  at its last contiguous PASS and the next stage names the evidence and owner
  it is waiting on);
* the hierarchical federation topology (Part II) and the edges the
  deployment factory turns into NetworkPolicy;
* cluster integration: which nodes are observed on which cluster, and which
  clusters declared in Infrastructure/helm/cluster-topology.yaml were never
  observed.

Inputs: config/supernodes/{supernode-registry,deployment-factory,
cluster-placement}.v1.yaml. Output is deterministic (no timestamps) so CI can
detect drift. Read-only: never contacts a cluster, bank or agent.

  python Scripts/supernode_infrastructure.py          # write outputs
  python Scripts/supernode_infrastructure.py --check  # fail on drift
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "validate_supernode_registry", ROOT / "Scripts" / "validate_supernode_registry.py"
)
registry_validator = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(registry_validator)

FACTORY = ROOT / "config" / "supernodes" / "deployment-factory.v1.yaml"
PLACEMENT = ROOT / "config" / "supernodes" / "cluster-placement.v1.yaml"
JSON_OUT = ROOT / "config" / "supernodes" / "infrastructure-state.v1.json"
MD_OUT = ROOT / "docs" / "omegafinal" / "SUPERNODE-INFRASTRUCTURE.md"

PASS, FAIL, NOT_EVIDENCED, NA = "PASS", "FAIL", "NOT_EVIDENCED", "N/A"
UNDISCOVERED = {"NOT_FOUND", "PLANNED", "UNCLAIMED"}
CONTROL_STATUSES = {"ENFORCED_BY_FACTORY", "PARTIAL", "NOT_IMPLEMENTED"}
PLACEMENT_STATUSES = {"OBSERVED", "DECLARED"}
RULES = {"discovered", "classified", "provisioned", "registered", "retirement_decision"}


def load_yaml(path: Path) -> dict:
    with path.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def load_inputs() -> tuple[dict, dict, dict]:
    return (
        load_yaml(registry_validator.DEFAULT_REGISTRY),
        load_yaml(FACTORY),
        load_yaml(PLACEMENT),
    )


# ------------------------------------------------------------------ evidence
def evidence_kinds(node: dict) -> set[str]:
    """Evidence kinds backed by an allowed authority; failed probes excluded."""
    allowed = registry_validator.EVIDENCE_AUTHORITIES
    return {
        ev.get("kind")
        for ev in node.get("evidence") or []
        if ev.get("authority") in allowed.get(ev.get("kind"), ())
        and (
            ev.get("kind") not in registry_validator.PROBE_KINDS
            or ev.get("result") == "OK"
        )
    }


def resolve_class(node: dict, factory: dict) -> dict | None:
    for cls in factory["classes"]:
        if (
            cls["category"] == node.get("category")
            and node.get("hosting") in cls["hosting"]
        ):
            return cls
    return None


def observed_placements(node_id: str, placement: dict) -> list[dict]:
    return [
        p
        for p in placement.get("placements") or []
        if p["node"] == node_id and p.get("status") == "OBSERVED"
    ]


# ----------------------------------------------------------------- lifecycle
def _requirement(stage: dict, category: str) -> list[list[str]] | None:
    for req in stage.get("requirements") or []:
        cats = (req.get("when") or {}).get("categories")
        if cats is None or category in cats:
            return req["anyOf"]
    return None


def _owner(stage: dict, node: dict) -> str:
    if node.get("hosting") == "EXTERNAL_OPERATOR" and stage.get("ownerExternal"):
        return stage["ownerExternal"]
    return (stage.get("ownerByCategory") or {}).get(
        node.get("category"), stage["owner"]
    )


def _rule(rule: str, node: dict, factory: dict, placement: dict) -> tuple[str, str]:
    external = node.get("hosting") == "EXTERNAL_OPERATOR"
    if rule == "discovered":
        if node.get("status") in UNDISCOVERED:
            return FAIL, f"registry status {node['status']}"
        return PASS, ""
    if rule == "classified":
        cls = resolve_class(node, factory)
        if cls is None:
            return FAIL, "no factory class for (category, hosting)"
        return PASS, f"class {cls['id']}"
    if rule == "registered":
        return PASS, "canonical registry record"
    if rule == "provisioned":
        if external:
            if (node.get("externalIdentity") or {}).get("verified") is True:
                return PASS, "external operator identity verified"
            return NOT_EVIDENCED, "external operator identity not verified"
        if node.get("status") == "CONNECTOR_MISSING":
            return FAIL, "no connector exists"
        kinds = evidence_kinds(node)
        obs = observed_placements(node["id"], placement)
        if obs:
            return PASS, "workload observed " + ", ".join(
                f"{p['cluster']}/{p['namespace']}/{p['workload']} {p.get('ready', '')}".strip()
                for p in obs
            )
        if "BANK_STATEMENT" in kinds:
            return PASS, "bank-originated data received"
        if "HTTP_PROBE" in kinds:
            return PASS, "public HTTP probe OK"
        return NOT_EVIDENCED, "no observed workload, probe or bank data"
    if rule == "retirement_decision":
        for r in placement.get("retirements") or []:
            if r.get("node") == node["id"] and r.get("decidedBy") and r.get("ref"):
                return PASS, f"retirement decided by {r['decidedBy']}"
        return NA, "no retirement decision recorded"
    raise ValueError(f"unknown lifecycle rule {rule!r}")


def evaluate_stage(stage: dict, node: dict, factory: dict, placement: dict) -> dict:
    if stage.get("rule"):
        result, detail = _rule(stage["rule"], node, factory, placement)
        missing: list[str] = []
    else:
        sets = _requirement(stage, node.get("category"))
        if sets is None:
            return {"stage": stage["id"], "result": NA, "detail": "", "missing": []}
        kinds = evidence_kinds(node)
        done = next((s for s in sets if set(s) <= kinds), None)
        if done:
            result, detail, missing = PASS, "evidence: " + ", ".join(done), []
        else:
            result = NOT_EVIDENCED
            missing = sorted(set(sets[0]) - kinds)
            detail = "needs " + " or ".join("+".join(s) for s in sets)
    return {
        "stage": stage["id"],
        "result": result,
        "detail": detail,
        "missing": missing,
        "owner": _owner(stage, node),
    }


def lifecycle(node: dict, factory: dict, placement: dict) -> dict:
    lc = factory["lifecycle"]
    onboarding = [evaluate_stage(s, node, factory, placement) for s in lc["onboarding"]]
    current, nxt = None, None
    for res in onboarding:
        if res["result"] in (PASS, NA):
            current = res["stage"]
            continue
        nxt = res
        break
    active = nxt is None
    operate = [
        (
            evaluate_stage(s, node, factory, placement)
            if active
            else {"stage": s["id"], "result": NA, "detail": "node not active"}
        )
        for s in lc["operate"]
    ]
    exit_ = [evaluate_stage(s, node, factory, placement) for s in lc["exit"]]
    retired = any(r["result"] == PASS for r in exit_)
    return {
        "currentStage": (
            "CONTROLLED_RETIREMENT" if retired else current or "NOT_STARTED"
        ),
        "nextStage": None if (active or retired) else nxt["stage"],
        "waitingOn": (
            None
            if (active or retired)
            else {"owner": nxt["owner"], "detail": nxt["detail"]}
        ),
        "onboarding": onboarding,
        "operate": operate,
        "exit": exit_,
    }


# ------------------------------------------------------------------ topology
def topology(registry: dict, factory: dict) -> dict:
    """Hierarchical federation edges. Edges are desired state, not observed
    connectivity: each carries `observed: false` unless the source node holds
    BIDIRECTIONAL_CONNECTIVITY or FEDERATION_HANDSHAKE evidence."""
    topo = factory["topology"]
    nodes = {n["id"]: n for n in registry["nodes"]}
    classes = {c["id"]: c for c in factory["classes"]}
    by_class: dict[str, list[str]] = {}
    for n in registry["nodes"]:
        cls = resolve_class(n, factory)
        if cls:
            by_class.setdefault(cls["id"], []).append(n["id"])
    root, orch = topo["root"], topo["aiOrchestrator"]
    edges, gaps = [], []

    def coordinator(cls: dict) -> tuple[str | None, str]:
        target = cls.get("coordinatedBy")
        seen = []
        while target and target != "AI_ORCHESTRATOR":
            seen.append(target)
            members = sorted(by_class.get(target, []))
            if root in members:
                return root, (
                    "no class "
                    + "/".join(seen[:-1])
                    + " SuperNode registered; falls back to root"
                    if len(seen) > 1
                    else ""
                )
            if len(members) == 1:
                return members[0], ""
            if members:
                return None, f"{len(members)} class-{target} nodes; assignment needed"
            target = classes[target].get("coordinatedBy")
        if target == "AI_ORCHESTRATOR":
            return orch, ""
        return root, (
            "no class " + "/".join(seen) + " SuperNode registered; falls back to root"
            if seen
            else ""
        )

    for n in registry["nodes"]:
        nid = n["id"]
        cls = resolve_class(n, factory)
        if cls is None or nid == root:
            continue
        kinds = evidence_kinds(n)
        observed = bool({"BIDIRECTIONAL_CONNECTIVITY", "FEDERATION_HANDSHAKE"} & kinds)
        if n.get("hosting") == "EXTERNAL_OPERATOR":
            group = n.get("federationGroup")
            gw = (topo.get("federationGateways") or {}).get(group)
            if gw:
                edges.append(_edge(nid, gw, "FEDERATION_GATEWAY", observed))
            else:
                gaps.append({"node": nid, "gap": f"no federation gateway for {group}"})
            continue
        if nid == orch:
            target, gap = root, ""
        else:
            target, gap = coordinator(cls)
        if gap:
            gaps.append({"node": nid, "gap": gap})
        if target and target != nid:
            edges.append(_edge(nid, target, "COORDINATED_BY", observed))
        caps = n.get("capabilities") or {}
        if any(v == "WRITE_GATED" for v in caps.values()):
            for cp in topo.get("controlPoints") or []:
                if cp.get("edgeWhenCapability") == "WRITE_GATED":
                    edges.append(_edge(nid, cp["id"], "WRITE_GATE", False))

    violations = []
    for e in edges:
        src, dst = nodes.get(e["from"]), nodes.get(e["to"])
        if not src or not dst:
            continue
        for rule in topo.get("forbiddenEdges") or []:
            if src["category"] in rule["from"] and dst["category"] in rule["to"]:
                violations.append({**e, "rule": rule["rule"]})
    return {
        "root": root,
        "aiOrchestrator": orch,
        "controlPoints": [cp["id"] for cp in topo.get("controlPoints") or []],
        "edges": edges,
        "gaps": gaps,
        "violations": violations,
    }


def _edge(src: str, dst: str, kind: str, observed: bool) -> dict:
    return {"from": src, "to": dst, "kind": kind, "observed": observed}


def dependency_order(registry: dict, factory: dict) -> list[str]:
    """Coordinator-first order of factory-deployable (non-external) nodes."""
    topo = topology(registry, factory)
    parent = {
        e["from"]: e["to"]
        for e in topo["edges"]
        if e["kind"] in ("COORDINATED_BY", "FEDERATION_GATEWAY")
    }

    def depth(nid: str) -> int:
        d, seen = 0, set()
        while nid in parent and nid not in seen:
            seen.add(nid)
            nid = parent[nid]
            d += 1
        return d

    return sorted(
        (n["id"] for n in registry["nodes"] if n.get("hosting") != "EXTERNAL_OPERATOR"),
        key=lambda i: (depth(i), i),
    )


# ------------------------------------------------------------------ clusters
def clusters(placement: dict) -> dict:
    declared_path = ROOT / placement["declaredTopology"]
    declared = load_yaml(declared_path)
    names = []
    for key, val in declared.items():
        if not key.startswith("tier"):
            continue
        entries = val if isinstance(val, list) else (val or {}).get("clusters") or []
        names += [c["clusterName"] for c in entries if "clusterName" in c]
    known = {c["id"] for c in placement["clusters"]}
    by_cluster: dict[str, list[str]] = {}
    for p in placement.get("placements") or []:
        if p.get("status") == "OBSERVED":
            by_cluster.setdefault(p["cluster"], []).append(p["node"])
    return {
        "clusters": [
            {
                "id": c["id"],
                "status": c["status"],
                "observedNodes": sorted(by_cluster.get(c["id"], [])),
                "drift": c.get("drift"),
            }
            for c in placement["clusters"]
        ],
        "declaredNotObserved": sorted(n for n in names if n not in known),
        "declaredTotal": len(names),
    }


# ---------------------------------------------------------------- validation
def validate(registry: dict, factory: dict, placement: dict) -> list[str]:
    errors = list(registry_validator.validate(registry))
    ids = {n["id"] for n in registry["nodes"]}
    kinds = set(registry_validator.EVIDENCE_AUTHORITIES)
    class_ids = {c["id"] for c in factory["classes"]}
    for c in factory["classes"]:
        if c["category"] not in registry_validator.CATEGORIES:
            errors.append(f"class {c['id']}: unknown category {c['category']!r}")
        for h in c["hosting"]:
            if h not in registry_validator.HOSTING:
                errors.append(f"class {c['id']}: unknown hosting {h!r}")
        parent = c.get("coordinatedBy")
        if parent and parent != "AI_ORCHESTRATOR" and parent not in class_ids:
            errors.append(f"class {c['id']}: unknown coordinator class {parent!r}")
        if c["profile"] not in factory["profiles"]:
            errors.append(f"class {c['id']}: unknown profile {c['profile']!r}")
    pairs = [(c["category"], h) for c in factory["classes"] for h in c["hosting"]]
    if len(pairs) != len(set(pairs)):
        errors.append("classes overlap on (category, hosting)")
    lc = factory["lifecycle"]
    for stage in lc["onboarding"] + lc["operate"] + lc["exit"]:
        if stage.get("rule") and stage["rule"] not in RULES:
            errors.append(f"stage {stage['id']}: unknown rule {stage['rule']!r}")
        for req in stage.get("requirements") or []:
            for s in req["anyOf"]:
                for k in s:
                    if k not in kinds:
                        errors.append(f"stage {stage['id']}: unknown evidence {k!r}")
        if not stage.get("rule") and not stage.get("requirements"):
            errors.append(f"stage {stage['id']}: no rule or requirements")
    if len(lc["onboarding"]) + len(lc["operate"]) + len(lc["exit"]) != 19:
        errors.append("Part IV defines 19 lifecycle stages")
    topo = factory["topology"]
    for ref in [topo["root"], topo["aiOrchestrator"]] + [
        g for g in (topo.get("federationGateways") or {}).values() if g
    ]:
        if ref not in ids:
            errors.append(f"topology references unknown node {ref!r}")
    for ctl in factory["deploymentControls"]:
        if ctl["status"] not in CONTROL_STATUSES:
            errors.append(f"control {ctl['id']}: unknown status {ctl['status']!r}")
        if ctl["status"] != "ENFORCED_BY_FACTORY" and not ctl.get("owner"):
            errors.append(f"control {ctl['id']}: unenforced control needs an owner")
    cluster_ids = {c["id"] for c in placement["clusters"]}
    for c in placement["clusters"]:
        if c["status"] not in PLACEMENT_STATUSES:
            errors.append(f"cluster {c['id']}: unknown status {c['status']!r}")
        if c["status"] == "OBSERVED" and not (c.get("observed") or {}).get("ref"):
            errors.append(f"cluster {c['id']}: OBSERVED needs observed.ref")
    for p in placement.get("placements") or []:
        if p["node"] not in ids:
            errors.append(f"placement: unknown node {p['node']!r}")
        if p["cluster"] not in cluster_ids:
            errors.append(f"placement {p['node']}: unknown cluster {p['cluster']!r}")
        if p.get("status") not in PLACEMENT_STATUSES:
            errors.append(f"placement {p['node']}: unknown status {p.get('status')!r}")
        if p.get("status") == "OBSERVED":
            if not (p.get("observedAt") and p.get("ref")):
                errors.append(f"placement {p['node']}: OBSERVED needs observedAt+ref")
            obs_cluster = next(
                (c for c in placement["clusters"] if c["id"] == p["cluster"]), None
            )
            if obs_cluster is not None and obs_cluster["status"] != "OBSERVED":
                errors.append(
                    f"placement {p['node']}: OBSERVED on unobserved cluster {p['cluster']}"
                )
    for r in placement.get("retirements") or []:
        if r.get("node") not in ids:
            errors.append(f"retirement: unknown node {r.get('node')!r}")
    if not errors:
        for v in topology(registry, factory)["violations"]:
            errors.append(f"forbidden edge {v['from']} -> {v['to']} ({v['rule']})")
    return errors


# --------------------------------------------------------------------- build
def build(registry: dict, factory: dict, placement: dict) -> dict:
    errors = validate(registry, factory, placement)
    if errors:
        raise ValueError("; ".join(errors))
    rows, by_stage, drift = [], {}, []
    for n in registry["nodes"]:
        cls = resolve_class(n, factory)
        lc = lifecycle(n, factory, placement)
        by_stage[lc["currentStage"]] = by_stage.get(lc["currentStage"], 0) + 1
        obs = observed_placements(n["id"], placement)
        if obs and n["status"] in ("REPO_ONLY", "NOT_FOUND"):
            drift.append(
                {
                    "node": n["id"],
                    "registryStatus": n["status"],
                    "observation": f"workload observed {obs[0]['observedAt']} "
                    f"({obs[0]['cluster']}/{obs[0]['namespace']}/{obs[0]['workload']})",
                }
            )
        rows.append(
            {
                "id": n["id"],
                "class": cls["id"] if cls else None,
                "category": n["category"],
                "hosting": n["hosting"],
                "status": n["status"],
                "deployableByFactory": n["hosting"] != "EXTERNAL_OPERATOR",
                **lc,
            }
        )
    return {
        "schema": "korenet.supernode-infrastructure-state/v1",
        "generator": "Scripts/supernode_infrastructure.py",
        "sources": {
            "registry": "config/supernodes/supernode-registry.v1.yaml",
            "factory": "config/supernodes/deployment-factory.v1.yaml",
            "placement": "config/supernodes/cluster-placement.v1.yaml",
        },
        "summary": {
            "nodes": len(rows),
            "active": sum(1 for r in rows if r["nextStage"] is None),
            "byCurrentStage": dict(sorted(by_stage.items())),
        },
        "nodes": rows,
        "deploymentOrder": dependency_order(registry, factory),
        "topology": topology(registry, factory),
        "clusters": clusters(placement),
        "registryDrift": drift,
        "deploymentControls": factory["deploymentControls"],
    }


def _table(rows: list[dict], cols: list[tuple[str, str]]) -> list[str]:
    out = ["| " + " | ".join(h for h, _ in cols) + " |", "|" + "---|" * len(cols)]
    for r in rows:
        out.append(
            "| "
            + " | ".join(str(r.get(k) if r.get(k) is not None else "") for _, k in cols)
            + " |"
        )
    return out


def render_markdown(state: dict, factory: dict) -> str:
    stages = [s["id"] for s in factory["lifecycle"]["onboarding"]]
    short = {s: s.replace("_", " ").title() for s in stages}
    s = state["summary"]
    lines = [
        "# OMEGA777 Workstream C: SuperNode infrastructure state",
        "",
        "Generated by `Scripts/supernode_infrastructure.py` from the SuperNode",
        "registry, `config/supernodes/deployment-factory.v1.yaml` and",
        "`config/supernodes/cluster-placement.v1.yaml`. Do not edit by hand.",
        "A lifecycle stage is `PASS` only when the registry or an OBSERVED",
        "cluster placement carries the evidence the factory names for it.",
        "Topology edges are desired state, not observed connectivity.",
        "",
        f"**Nodes:** {s['nodes']}. **Active (all onboarding stages passed):** "
        f"{s['active']}. **By current stage:** "
        + ", ".join(f"{k} {v}" for k, v in s["byCurrentStage"].items())
        + ".",
        "",
        "## Lifecycle (Part IV onboarding stages)",
        "",
    ]
    flat = []
    for r in state["nodes"]:
        row = {"id": r["id"], "class": r["class"]}
        for res in r["onboarding"]:
            row[res["stage"]] = res["result"]
        flat.append(row)
    lines += _table(
        flat, [("Node", "id"), ("Class", "class")] + [(short[x], x) for x in stages]
    )
    lines += ["", "## Next stage and who it waits on", ""]
    waiting = [
        {
            "id": r["id"],
            "current": r["currentStage"],
            "next": r["nextStage"] or "(active)",
            "owner": (r["waitingOn"] or {}).get("owner", ""),
            "detail": (r["waitingOn"] or {}).get("detail", ""),
        }
        for r in state["nodes"]
    ]
    lines += _table(
        waiting,
        [
            ("Node", "id"),
            ("Current", "current"),
            ("Next", "next"),
            ("Owner", "owner"),
            ("Needs", "detail"),
        ],
    )
    topo = state["topology"]
    lines += [
        "",
        "## Federation topology (Part II, hierarchical)",
        "",
        f"Root: `{topo['root']}`. AI orchestrator: `{topo['aiOrchestrator']}`. "
        f"Control points: {', '.join('`' + c + '`' for c in topo['controlPoints'])}. "
        f"Edges: {len(topo['edges'])} "
        f"({sum(1 for e in topo['edges'] if e['observed'])} observed). "
        f"Forbidden-edge violations: {len(topo['violations'])}.",
        "",
    ]
    lines += _table(
        topo["edges"],
        [("From", "from"), ("To", "to"), ("Kind", "kind"), ("Observed", "observed")],
    )
    lines += ["", "### Topology gaps", ""]
    lines += _table(topo["gaps"], [("Node", "node"), ("Gap", "gap")])
    cl = state["clusters"]
    lines += ["", "## Cluster integration", ""]
    lines += _table(
        [
            {**c, "nodes": ", ".join(c["observedNodes"]) or "none"}
            for c in cl["clusters"]
        ],
        [
            ("Cluster", "id"),
            ("Status", "status"),
            ("Observed nodes", "nodes"),
            ("Drift", "drift"),
        ],
    )
    lines += [
        "",
        f"`{factory['sources']['placement']}` covers {len(cl['clusters'])} clusters. "
        f"`Infrastructure/helm/cluster-topology.yaml` declares {cl['declaredTotal']}; "
        f"{len(cl['declaredNotObserved'])} of them are NOT_OBSERVED: "
        + ", ".join(f"`{n}`" for n in cl["declaredNotObserved"])
        + ".",
        "",
        "## Registry drift (for the registry owner)",
        "",
    ]
    lines += _table(
        state["registryDrift"],
        [
            ("Node", "node"),
            ("Registry status", "registryStatus"),
            ("Observation", "observation"),
        ],
    )
    lines += ["", "## Deployment controls (Part XVII 17.2)", ""]
    lines += _table(
        state["deploymentControls"],
        [
            ("Control", "id"),
            ("Status", "status"),
            ("Detail", "detail"),
            ("Ref", "ref"),
            ("Owner", "owner"),
        ],
    )
    lines += ["", "## Dependency-aware deployment order", ""]
    lines += [", ".join(f"`{n}`" for n in state["deploymentOrder"])]
    return "\n".join(lines) + "\n"


def render(registry: dict, factory: dict, placement: dict) -> tuple[str, str]:
    state = build(registry, factory, placement)
    return (
        json.dumps(state, indent=2, ensure_ascii=False) + "\n",
        render_markdown(state, factory),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="fail if outputs are stale"
    )
    args = parser.parse_args(argv)
    try:
        json_text, md_text = render(*load_inputs())
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    outputs = ((JSON_OUT, json_text), (MD_OUT, md_text))
    stale = [
        str(p.relative_to(ROOT))
        for p, t in outputs
        if not p.exists() or p.read_text(encoding="utf-8") != t
    ]
    if args.check:
        if stale:
            print(
                "Stale SuperNode infrastructure outputs: " + ", ".join(stale),
                file=sys.stderr,
            )
            print("Run: python Scripts/supernode_infrastructure.py", file=sys.stderr)
            return 1
        print("SuperNode infrastructure state is up to date.")
        return 0
    for p, t in outputs:
        p.write_text(t, encoding="utf-8", newline="\n")
    print(f"Wrote {JSON_OUT.relative_to(ROOT)} and {MD_OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
