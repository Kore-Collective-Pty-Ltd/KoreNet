#!/usr/bin/env python3
"""Generate deterministic Kubernetes runtime configuration for all agent manifests."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import yaml

REPO = Path(__file__).resolve().parents[1]
REGISTRY = REPO / "infra" / "agent-registry" / "agents.yaml"
CONTRACT = REPO / "config" / "fleet" / "agent-runtime-contract.v1.yaml"
MANIFESTS = REPO / ".github" / "agents"
DEFAULT_OUTPUT = (
    REPO
    / "Infrastructure"
    / "helm"
    / "korenet-umbrella"
    / "charts"
    / "teams-integration"
    / "templates"
    / "agent-runtime-configmap.yaml"
)


def _load_yaml(path: Path) -> dict[str, Any]:
    value = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path} must contain a YAML object")
    return value


def _frontmatter(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    parts = text.split("---", 2)
    if len(parts) != 3:
        raise ValueError(f"{path} has no YAML frontmatter")
    value = yaml.safe_load(parts[1])
    if not isinstance(value, dict):
        raise ValueError(f"{path} frontmatter must be an object")
    return value


def build_runtime_registry() -> dict[str, Any]:
    registry = _load_yaml(REGISTRY)
    contract = _load_yaml(CONTRACT)
    defaults = contract["defaults"]
    boundaries = contract.get("dedicatedBoundaries", {})
    candidates = {item["slug"]: item for item in contract.get("candidateAgents", [])}

    records: list[dict[str, Any]] = []
    seen: set[str] = set()
    for agent in registry.get("agents", []):
        if agent.get("tier") != "production":
            continue
        slug = agent["slug"]
        seen.add(slug)
        records.append(
            _runtime_record(
                slug=slug,
                display_name=agent["displayName"],
                lifecycle="production",
                identity_registered=True,
                defaults=defaults,
                boundary=boundaries.get(slug, {}),
            )
        )

    for slug, candidate in candidates.items():
        if slug in seen:
            raise ValueError(f"candidate {slug} duplicates a production identity")
        seen.add(slug)
        records.append(
            _runtime_record(
                slug=slug,
                display_name=candidate["displayName"],
                lifecycle=candidate["lifecycle"],
                identity_registered=bool(candidate.get("identityProvisioned")),
                defaults=defaults,
                boundary={**boundaries.get(slug, {}), **candidate},
            )
        )

    manifest_slugs = {
        path.name.removesuffix(".agent.md") for path in MANIFESTS.glob("*.agent.md")
    }
    if seen != manifest_slugs:
        raise ValueError(
            "runtime identities and manifests differ: "
            f"missing={sorted(seen - manifest_slugs)}, extra={sorted(manifest_slugs - seen)}"
        )

    return {
        "version": contract["version"],
        "sourceUpdatedAt": str(contract["updatedAt"]),
        "productionCount": sum(r["lifecycle"] == "production" for r in records),
        "candidateCount": sum(r["lifecycle"] == "candidate" for r in records),
        "agents": sorted(records, key=lambda item: item["slug"]),
    }


def _runtime_record(
    *,
    slug: str,
    display_name: str,
    lifecycle: str,
    identity_registered: bool,
    defaults: dict[str, Any],
    boundary: dict[str, Any],
) -> dict[str, Any]:
    manifest_path = MANIFESTS / f"{slug}.agent.md"
    frontmatter = _frontmatter(manifest_path)
    tools = frontmatter.get("tools")
    if not isinstance(tools, list) or not all(isinstance(tool, str) for tool in tools):
        raise ValueError(f"{manifest_path} tools must be a string array")
    record = {
        "slug": slug,
        "displayName": display_name,
        "lifecycle": lifecycle,
        "identityRegistered": identity_registered,
        "manifestPath": f".github/agents/{slug}.agent.md",
        "runtimeClass": boundary.get("runtimeClass", defaults["runtimeClass"]),
        "moduleOwnership": boundary.get("moduleOwnership", defaults["moduleOwnership"]),
        "controlPlaneOwnership": boundary.get(
            "controlPlaneOwnership", defaults["controlPlaneOwnership"]
        ),
        "toolCount": len(tools),
        "governanceEmbedded": defaults["governanceEmbeddedInManifest"],
    }
    if boundary.get("nodeIdentity"):
        record["nodeIdentity"] = boundary["nodeIdentity"]
    if boundary.get("agentId"):
        record["agentId"] = boundary["agentId"]
    return record


def render_configmap(runtime_registry: dict[str, Any]) -> str:
    registry_json = json.dumps(runtime_registry, indent=2, sort_keys=True) + "\n"
    digest = hashlib.sha256(registry_json.encode("utf-8")).hexdigest()
    document = {
        "apiVersion": "v1",
        "kind": "ConfigMap",
        "metadata": {
            "name": "korenet-agent-runtime-registry",
            "labels": {"app.kubernetes.io/part-of": "korenet-agent-fleet"},
            "annotations": {"korenet.cloud/runtime-registry-sha256": digest},
        },
        "data": {"runtime-registry.json": registry_json},
    }
    return (
        "# AUTO-GENERATED - run python Scripts/generate_agent_runtime_configmap.py\n"
        + yaml.safe_dump(document, sort_keys=False, width=1000)
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    runtime_registry = build_runtime_registry()
    output.write_text(render_configmap(runtime_registry), encoding="utf-8")
    print(
        json.dumps(
            {
                "output": str(output),
                "productionCount": runtime_registry["productionCount"],
                "candidateCount": runtime_registry["candidateCount"],
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
