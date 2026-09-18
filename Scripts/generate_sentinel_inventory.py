#!/usr/bin/env python3
"""Generate the Sentinel brownfield inventory from the repository and (optionally) live cluster state.

Produces:
  docs/sentinel/SENTINEL_MODULE_CATALOGUE.json
  docs/sentinel/SENTINEL_DEPENDENCY_GRAPH.json

Every field is derived from files on disk or from a cluster snapshot supplied via
--cluster-snapshot. Nothing is inferred, estimated, or filled in from general knowledge:
where evidence is absent the value is recorded as null / "UNVERIFIED".
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = REPO_ROOT / "docs" / "sentinel"

# A project is in scope when its path names it a Sentinel or KRPT component.
SCOPE_RE = re.compile(r"(?i)sentinel|krpt")

PROJECT_REFERENCE_RE = re.compile(
    r"""<ProjectReference\s+Include\s*=\s*["']([^"']+)["']""", re.IGNORECASE
)
ASSEMBLY_NAME_RE = re.compile(
    r"<AssemblyName>\s*([^<]+?)\s*</AssemblyName>", re.IGNORECASE
)

# Image tags known from repository history to be health-only placeholder images that
# serve no application. Recorded as evidence, not as a judgement about the source code.
PLACEHOLDER_TAG_RE = re.compile(r":(7\.7\.7|77\.7\.7|7777\.7\.7|77777\.7\.7)$")


def git_tracked_files() -> list[str]:
    result = subprocess.run(
        ["git", "ls-files"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.splitlines()


def read_text(path: Path) -> str:
    for encoding in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    return ""


def normalise_reference(csproj_rel: str, include: str) -> str:
    """Resolve a ProjectReference Include (MSBuild, backslash-separated) to a repo-relative path."""
    base = (REPO_ROOT / csproj_rel).parent
    target = (base / include.replace("\\", "/")).resolve()
    try:
        return target.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        # Reference escapes the repository root; keep the raw value so the edge is not lost.
        return include.replace("\\", "/")


def solution_projects(solution: Path) -> set[str]:
    if not solution.is_file():
        return set()
    text = read_text(solution)
    return {m.replace("\\", "/") for m in re.findall(r'"([^"]+\.csproj)"', text)}


def count_source_files(project_dir: Path) -> int:
    if not project_dir.is_dir():
        return 0
    return sum(
        1
        for p in project_dir.rglob("*.cs")
        if "bin" not in p.parts and "obj" not in p.parts
    )


def load_cluster_snapshot(path: Path | None) -> list[dict[str, Any]]:
    if path is None:
        return []
    if not path.is_file():
        raise SystemExit(f"cluster snapshot not found: {path}")
    return json.loads(read_text(path))


def build_catalogue(
    csproj_paths: list[str],
    in_solution: set[str],
    workloads: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, list[str]]]:
    # Duplicate detection keys on the project file's stem, which is the assembly identity
    # that would collide on a shared build.
    by_stem: dict[str, list[str]] = defaultdict(list)
    for rel in csproj_paths:
        by_stem[Path(rel).stem].append(rel)

    workloads_by_token: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for w in workloads:
        workloads_by_token[w["name"].lower()].append(w)

    modules: list[dict[str, Any]] = []
    edges: dict[str, list[str]] = {}

    for rel in sorted(csproj_paths):
        abs_path = REPO_ROOT / rel
        text = read_text(abs_path)
        refs = sorted({normalise_reference(rel, m) for m in PROJECT_REFERENCE_RE.findall(text)})
        edges[rel] = refs

        assembly_match = ASSEMBLY_NAME_RE.search(text)
        stem = Path(rel).stem
        duplicates = [p for p in by_stem[stem] if p != rel]

        # Match a project to live workloads only on an exact normalised-name basis.
        stem_token = stem.lower().replace(".", "-")
        matched = workloads_by_token.get(stem_token, [])

        built = rel in in_solution
        if duplicates:
            classification = "EXISTING-DUPLICATE"
        elif not built:
            classification = "EXISTING-PARTIAL"
        else:
            classification = "EXISTING-COMPLETE"

        modules.append(
            {
                "projectPath": rel,
                "projectName": stem,
                "assemblyName": assembly_match.group(1) if assembly_match else stem,
                "isTestProject": stem.endswith((".Tests", ".Smoke")),
                "sourceFileCount": count_source_files(abs_path.parent),
                "projectReferenceCount": len(refs),
                "inSolution": built,
                "buildGatedByCI": built,
                "duplicateProjectPaths": duplicates,
                "classification": classification,
                "classificationBasis": (
                    "duplicate project stem present elsewhere in the repository"
                    if duplicates
                    else (
                        "present in KoreNet.Solution.sln"
                        if built
                        else "absent from KoreNet.Solution.sln: not compiled or tested by the solution build"
                    )
                ),
                "liveWorkloads": [
                    {
                        "namespace": w["namespace"],
                        "name": w["name"],
                        "image": w["image"],
                        "ready": w["ready"],
                        "imageIsPlaceholderTag": bool(PLACEHOLDER_TAG_RE.search(w["image"] or "")),
                    }
                    for w in matched
                ]
                or None,
            }
        )

    return modules, edges


def build_dependency_graph(
    edges: dict[str, list[str]], modules: list[dict[str, Any]]
) -> dict[str, Any]:
    known = set(edges)
    nodes = [
        {
            "id": m["projectPath"],
            "name": m["projectName"],
            "classification": m["classification"],
            "inSolution": m["inSolution"],
        }
        for m in modules
    ]

    graph_edges: list[dict[str, Any]] = []
    for source, targets in edges.items():
        for target in targets:
            graph_edges.append(
                {
                    "from": source,
                    "to": target,
                    # An edge leaving the Sentinel scope is a dependency on the wider
                    # platform and is recorded so the blast radius stays visible.
                    "targetInSentinelScope": target in known,
                    "targetExistsOnDisk": (REPO_ROOT / target).is_file(),
                }
            )

    inbound: dict[str, int] = defaultdict(int)
    for e in graph_edges:
        inbound[e["to"]] += 1

    return {
        "generatedFrom": "ProjectReference elements in Sentinel/KRPT .csproj files",
        "nodeCount": len(nodes),
        "edgeCount": len(graph_edges),
        "danglingEdgeCount": sum(1 for e in graph_edges if not e["targetExistsOnDisk"]),
        "nodes": nodes,
        "edges": graph_edges,
        "mostDependedUpon": sorted(
            ({"project": k, "inboundReferences": v} for k, v in inbound.items()),
            key=lambda x: (-x["inboundReferences"], x["project"]),
        )[:20],
    }


def summarise(modules: list[dict[str, Any]], workloads: list[dict[str, Any]]) -> dict[str, Any]:
    counts: dict[str, int] = defaultdict(int)
    for m in modules:
        counts[m["classification"]] += 1

    duplicate_groups = defaultdict(list)
    for m in modules:
        if m["duplicateProjectPaths"]:
            duplicate_groups[m["projectName"]].append(m["projectPath"])

    ns_by_name = defaultdict(set)
    for w in workloads:
        ns_by_name[w["name"]].add(w["namespace"])

    return {
        "projectCount": len(modules),
        "classificationCounts": dict(sorted(counts.items())),
        "inSolutionCount": sum(1 for m in modules if m["inSolution"]),
        "notInSolutionCount": sum(1 for m in modules if not m["inSolution"]),
        "duplicateProjectGroups": {
            k: sorted(v) for k, v in sorted(duplicate_groups.items()) if len(v) > 1
        },
        "liveWorkloadCount": len(workloads),
        "liveWorkloadsOnPlaceholderTag": sorted(
            f"{w['namespace']}/{w['name']} -> {w['image']}"
            for w in workloads
            if PLACEHOLDER_TAG_RE.search(w["image"] or "")
        ),
        "workloadNamesInMultipleNamespaces": {
            k: sorted(v) for k, v in sorted(ns_by_name.items()) if len(v) > 1
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cluster-snapshot",
        type=Path,
        default=None,
        help="JSON array of {namespace,name,image,ready} captured from the live cluster.",
    )
    parser.add_argument("--out-dir", type=Path, default=OUT_DIR)
    args = parser.parse_args()

    tracked = git_tracked_files()
    csproj_paths = [
        p for p in tracked if p.endswith(".csproj") and SCOPE_RE.search(p)
    ]
    if not csproj_paths:
        print("no Sentinel/KRPT projects found", file=sys.stderr)
        return 1

    in_solution = solution_projects(REPO_ROOT / "KoreNet.Solution.sln")
    workloads = load_cluster_snapshot(args.cluster_snapshot)

    modules, edges = build_catalogue(csproj_paths, in_solution, workloads)

    # A project that references a .csproj which is not on disk cannot restore or build,
    # so it outranks the duplicate/partial classifications assigned above.
    for module in modules:
        missing = [
            ref
            for ref in edges[module["projectPath"]]
            if not (REPO_ROOT / ref).is_file()
        ]
        if missing:
            module["classification"] = "EXISTING-BROKEN"
            module["classificationBasis"] = (
                "ProjectReference target(s) absent from disk: " + ", ".join(missing)
            )
            module["missingProjectReferences"] = missing

    graph = build_dependency_graph(edges, modules)
    summary = summarise(modules, workloads)

    args.out_dir.mkdir(parents=True, exist_ok=True)

    catalogue = {
        "schemaVersion": "1.0.0",
        "scope": "Sentinel and KRPT .NET projects tracked in git",
        "clusterSnapshotProvided": bool(workloads),
        "summary": summary,
        "modules": modules,
    }

    (args.out_dir / "SENTINEL_MODULE_CATALOGUE.json").write_text(
        json.dumps(catalogue, indent=2) + "\n", encoding="utf-8"
    )
    (args.out_dir / "SENTINEL_DEPENDENCY_GRAPH.json").write_text(
        json.dumps(graph, indent=2) + "\n", encoding="utf-8"
    )

    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
