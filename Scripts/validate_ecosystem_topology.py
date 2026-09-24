"""Validate the Phase 0 federation index without asserting runtime readiness."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
TOPOLOGY = Path("architecture/topology/kore-ecosystem-topology.yaml")
COLLECTIONS = (
    "domains", "services", "resources", "databases", "events", "agents",
    "nodes", "gateways", "banks", "countries", "kingdoms", "programmes",
    "dependencies", "evidence", "certifications", "relationships",
)
STATES = {
    "CODE_DEFINED", "RESOURCE_DISCOVERED", "RESOURCE_PROVISIONED",
    "RESOURCE_HEALTHY", "RESOURCE_CERTIFIED", "BLOCKED_BY_EXTERNAL_DEPENDENCY",
}
DEPENDENCY_FIELDS = {
    "capability", "institution", "owner", "requirement", "evidenceRequired",
    "requestedAt", "dueAt", "receivedAt", "expiry", "status", "impact",
}


def source_path(root: Path, value: str) -> Path:
    if not isinstance(value, str) or not value or "\\" in value:
        raise ValueError("Source must be a nonempty repository-relative POSIX path")
    path = (root / value).resolve()
    if Path(value).is_absolute() or not path.is_relative_to(root.resolve()):
        raise ValueError(f"Source escapes repository: {value}")
    if not path.is_file():
        raise ValueError(f"Source does not exist: {value}")
    return path


def load_topology(path: Path) -> dict:
    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(document, dict):
        raise ValueError("Topology must be an object")
    return document


def resolve(document: dict, root: Path) -> dict:
    resolved = copy.deepcopy(document)
    adapters = {
        "service-inventory": ("services", "services", "key"),
        "agent-registry": ("agents", "agents", "slug"),
    }
    for catalog in document.get("catalogs", []):
        adapter = catalog["adapter"]
        if adapter not in adapters:
            raise ValueError(f"Unsupported catalog adapter: {adapter}")
        source = source_path(root, catalog["source"])
        data = load_topology(source)
        field, collection, key = adapters[adapter]
        entries = data.get(field)
        if not isinstance(entries, list):
            raise ValueError(f"{catalog['source']}: {field} must be a list")
        for entry in entries:
            if not isinstance(entry, dict) or not isinstance(entry.get(key), str):
                raise ValueError(f"{catalog['source']}: invalid {key}")
            resolved[collection].append({
                "id": f"{collection}:{entry[key]}",
                "name": entry.get("displayName", entry[key]),
                "state": "CODE_DEFINED",
                "claim": "CATALOG_DECLARATION_ONLY",
                "sources": [catalog["source"]],
                "sourceKey": entry[key],
                "declaredDomain": entry.get("domain"),
            })
    paths = sorted({source for collection in COLLECTIONS for entry in resolved[collection] for source in entry.get("sources", [])})
    for source in paths:
        resolved["evidence"].append({
            "id": f"source:{source}",
            "provenance": "OBSERVED",
            "scope": "REPOSITORY_FILE",
            "source": source,
            "sha256": hashlib.sha256(source_path(root, source).read_bytes()).hexdigest(),
        })
    return resolved


def validate(document: dict, root: Path) -> list[str]:
    errors: list[str] = []
    if document.get("version") != 1 or document.get("phase") != 0:
        errors.append("Only version 1 Phase 0 discovery documents are supported")
    if document.get("evidenceScope") != "REPOSITORY_DECLARATIONS_ONLY":
        errors.append("Phase 0 index must not claim runtime or external verification")
    records: dict[str, dict] = {}
    kinds: dict[str, str] = {}
    for collection in COLLECTIONS:
        entries = document.get(collection)
        if not isinstance(entries, list):
            errors.append(f"{collection}: required list")
            continue
        for entry in entries:
            if not isinstance(entry, dict):
                errors.append(f"{collection}: record must be an object")
                continue
            identity = entry.get("id")
            if not isinstance(identity, str) or not identity.strip():
                errors.append(f"{collection}: nonempty id required")
                continue
            if identity in records:
                errors.append(f"{identity}: duplicate identity")
                continue
            records[identity] = entry
            kinds[identity] = collection
    for identity, entry in records.items():
        kind = kinds[identity]
        if kind == "dependencies":
            for field in sorted(DEPENDENCY_FIELDS - entry.keys()):
                errors.append(f"{identity}: missing dependency field {field}")
            for field in ("capability", "owner", "requirement", "evidenceRequired", "status", "impact"):
                if not isinstance(entry.get(field), str) or not entry[field].strip():
                    errors.append(f"{identity}: nonempty {field} required")
        elif kind == "relationships":
            for field in ("from", "to"):
                if entry.get(field) not in records:
                    errors.append(f"{identity}: dangling {field} reference")
            if entry.get("basis") != "DECLARED":
                errors.append(f"{identity}: relationship must be labelled DECLARED")
        elif kind == "certifications":
            if entry.get("status") != "NOT_EVALUATED":
                errors.append(f"{identity}: repository validation cannot issue certification")
            if entry.get("subject") not in records:
                errors.append(f"{identity}: dangling subject reference")
        elif kind == "evidence":
            if entry.get("provenance") != "OBSERVED" or entry.get("scope") != "REPOSITORY_FILE":
                errors.append(f"{identity}: evidence must identify its repository-only scope")
            try:
                path = source_path(root, entry.get("source"))
                actual = hashlib.sha256(path.read_bytes()).hexdigest()
                if actual != entry.get("sha256"):
                    errors.append(f"{identity}: evidence hash mismatch")
            except ValueError as error:
                errors.append(f"{identity}: {error}")
        else:
            state = entry.get("state")
            if state not in STATES:
                errors.append(f"{identity}: invalid implementation state")
            elif state not in {"CODE_DEFINED", "BLOCKED_BY_EXTERNAL_DEPENDENCY"}:
                errors.append(f"{identity}: runtime state requires a separate verified collector")
            if state == "CODE_DEFINED":
                sources = entry.get("sources")
                if not isinstance(sources, list) or not sources:
                    errors.append(f"{identity}: CODE_DEFINED requires source files")
                else:
                    for source in sources:
                        try:
                            source_path(root, source)
                        except ValueError as error:
                            errors.append(f"{identity}: {error}")
            if state == "BLOCKED_BY_EXTERNAL_DEPENDENCY":
                dependencies = entry.get("dependencyIds")
                if not isinstance(dependencies, list) or not dependencies:
                    errors.append(f"{identity}: blocked state requires named dependencies")
                elif any(kinds.get(reference) != "dependencies" for reference in dependencies):
                    errors.append(f"{identity}: unknown dependency")
            if "domain" in entry and kinds.get(entry["domain"]) != "domains":
                errors.append(f"{identity}: unknown domain")
    return errors


def render_markdown(document: dict) -> str:
    lines = [
        "# Kore Ecosystem Architecture Index", "",
        "Generated from the canonical topology and referenced domain catalogs.",
        "Scope: REPOSITORY_DECLARATIONS_ONLY. Certification: NOT_EVALUATED.",
        "CODE_DEFINED here means a source declaration exists, not that a domain is implemented.",
        "No runtime health, bank connectivity, accounting balance or launch authority is inferred.",
        "", "## Source-of-Truth Boundaries", "",
        "| Fact | Authority |", "| --- | --- |",
    ]
    for boundary in document.get("authorities", []):
        lines.append(f"| {boundary['fact']} | {boundary['authority']} |")
    for collection in COLLECTIONS:
        if collection in {"evidence", "relationships", "certifications"}:
            continue
        lines.extend(["", f"## {collection.title()}", ""])
        if not document[collection]:
            lines.append("Not inventoried in this repository snapshot; absence is not established.")
            continue
        for entry in document[collection]:
            lines.append(f"- **{entry.get('name', entry['id'])}**: {entry.get('state', entry.get('status'))}")
            for source in entry.get("sources", []):
                lines.append(f"  Source: [{source}](../../{source}).")
            if collection == "dependencies":
                lines.append(f"  Owner: {entry['owner']}. Required: {entry['evidenceRequired']}. Expiry: {entry['expiry']}.")
    lines.extend(["", "## Reconciliation Decisions", ""])
    for decision in document.get("reconciliation", []):
        lines.append(f"- **{decision['subject']}**: {decision['decision']}")
    lines.extend(["", "## Dependency-Ordered Work", ""])
    for phase in document.get("phases", []):
        lines.append(f"- Phase {phase['phase']}: {phase['work']}")
    return "\n".join(lines) + "\n"


def diagram(document: dict, domain_ids: list[str]) -> str:
    selected = [entry for entry in document["domains"] if entry["id"] in domain_ids]
    aliases = {entry["id"]: f"node{index}" for index, entry in enumerate(selected)}
    lines = ["digraph ecosystem {", 'graph [rankdir=LR, label="DECLARED topology | NOT runtime verification", labelloc=t, bgcolor="white"];', 'node [shape=box, style=filled, fillcolor="#E6F2ED", fontname="Helvetica"];']
    for entry in selected:
        label = json.dumps(entry.get("name", entry["id"]) + "\n" + entry["state"])
        lines.append(f"{aliases[entry['id']]} [label={label}];")
    for edge in document["relationships"]:
        if edge["from"] in aliases and edge["to"] in aliases:
            lines.append(f"{aliases[edge['from']]} -> {aliases[edge['to']]} [label={json.dumps(edge['type'])}];")
    return "\n".join(lines + ["}", ""])


def generate(document: dict, root: Path, output: Path) -> dict[str, str]:
    resolved = resolve(document, root)
    errors = validate(resolved, root)
    if errors:
        raise ValueError("; ".join(errors))
    artifacts = {
        "snapshot.json": json.dumps(resolved, indent=2, sort_keys=True) + "\n",
        "architecture.md": render_markdown(resolved),
    }
    for view in resolved.get("views", []):
        name = view["id"]
        if not isinstance(name, str) or not name.replace("-", "").isalnum():
            raise ValueError("Invalid diagram view identifier")
        if not view["domains"] or any(identity not in {entry["id"] for entry in resolved["domains"]} for identity in view["domains"]):
            raise ValueError(f"{name}: unknown or empty domain selection")
        artifacts[f"{name}.dot"] = diagram(resolved, view["domains"])
    output.mkdir(parents=True, exist_ok=True)
    for name, content in artifacts.items():
        (output / name).write_text(content, encoding="utf-8", newline="\n")
    return artifacts


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--topology", type=Path, default=TOPOLOGY)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    document = load_topology(args.root / args.topology)
    errors = validate(resolve(document, args.root), args.root)
    if not errors and args.output_dir:
        generate(document, args.root, args.output_dir)
    print(json.dumps({"validation": "FAIL" if errors else "PASS", "scope": "REPOSITORY_DECLARATIONS_ONLY", "certification": "NOT_EVALUATED", "errors": errors}))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())