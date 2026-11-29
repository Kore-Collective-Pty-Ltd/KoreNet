"""ARCHITECTURE drift detector.

Three structural invariants, all computed from declaration files on disk:

``DUPLICATE_COMPONENT_IDENTITY``
    One component identity — a Chart name, an npm package name, a .NET assembly
    name — declared from two or more directories. This repository already
    carries duplicate-name groups and a split-brain deployment topology that
    grew exactly this way: a second implementation appears, both answer to the
    same name, and which one is live becomes a matter of opinion.

``WORKLOAD_MULTIPLE_OWNERS``
    The same Kubernetes workload name defined under two different chart or
    manifest roots. Two owners means two sources of truth, and the loser is
    reverted by the next apply without anyone noticing.

``COMPONENT_LOST_CI_REFERENCE``
    A component that ships a Dockerfile and declares an identity, but whose
    identity appears nowhere in any CI workflow or pipeline. Nothing builds it,
    so whatever is running was built by hand and drifts from source silently.

The detector never asks a component what it is. It reads the file that declares
it.
"""

from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import (  # noqa: E402
    DriftReport,
    is_self_excluded,
    iter_files,
    metadata_name,
    read_text,
    relpath,
    run_cli,
    yaml_documents,
    yaml_scalar,
)

DETECTOR = "architecture"

WORKLOAD_KINDS = {"Deployment", "StatefulSet", "DaemonSet", "CronJob", "Job"}

# Directories whose YAML is a rendered snapshot or an example, not an owner.
NON_OWNING_PARTS = {
    "examples",
    "example",
    "samples",
    "sample",
    "docs",
    "tests",
    "test",
    "rendered",
    "staging",
}

_ASSEMBLY_NAME = re.compile(r"<AssemblyName>\s*([^<\s]+)\s*</AssemblyName>")
_TEMPLATED = re.compile(r"\{\{|\$\{|\$\(")

# Identities too generic to mean anything as a name — sharing them is not drift.
GENERIC_IDENTITIES = {
    "app",
    "api",
    "web",
    "server",
    "client",
    "common",
    "core",
    "shared",
    "lib",
    "src",
    "test",
    "tests",
    "tool",
    "tools",
    "utils",
    "main",
    "root",
    "chart",
    "service",
    "services",
    "frontend",
    "backend",
    "portal",
    "worker",
    "sdk",
    "types",
    "config",
    "scripts",
    "temp",
    "tmp",
    "demo",
    "sample",
    "examples",
}


def _ci_corpus(root: Path, report: DriftReport) -> str:
    """Everything CI could plausibly reference a component from, concatenated."""
    chunks: list[str] = []
    for path in iter_files(root, report=report, suffixes=(".yml", ".yaml", ".json")):
        rel = relpath(path, root)
        if is_self_excluded(rel):
            continue
        name = path.name.lower()
        if rel.startswith((".github/workflows/", ".azuredevops/")) or (
            path.suffix.lower() in {".yaml", ".yml"} and "pipeline" in name
        ):
            text = read_text(path, report, rel)
            if text is not None:
                chunks.append(text)
    return "\n".join(chunks).lower()


def _identities(root: Path, report: DriftReport) -> list[tuple[str, str, str]]:
    """``(identity, kind, relative directory)`` for every declaration found."""
    out: list[tuple[str, str, str]] = []

    for path in iter_files(
        root, report=report, names=("Chart.yaml", "package.json"), suffixes=(".csproj",)
    ):
        rel = relpath(path, root)
        if is_self_excluded(rel):
            continue
        text = read_text(path, report, rel)
        if text is None:
            continue
        directory = str(Path(rel).parent.as_posix())

        if path.name == "Chart.yaml":
            name = yaml_scalar(text, "name")
            if name and not _TEMPLATED.search(name):
                out.append((name.strip().lower(), "chart", directory))
        elif path.name == "package.json":
            try:
                data = json.loads(text)
            except (json.JSONDecodeError, ValueError) as exc:
                report.unreadable(rel, f"json parse failed: {exc.__class__.__name__}")
                continue
            if isinstance(data, dict):
                name = data.get("name")
                if isinstance(name, str) and name.strip():
                    out.append((name.strip().lower(), "npm", directory))
        else:
            m = _ASSEMBLY_NAME.search(text)
            name = m.group(1) if m else path.stem
            out.append((name.strip().lower(), "assembly", directory))

    return out


def _workload_owners(root: Path, report: DriftReport) -> dict[str, set[str]]:
    """Workload name -> set of owning manifest roots."""
    owners: dict[str, set[str]] = defaultdict(set)
    for path in iter_files(root, report=report, suffixes=(".yaml", ".yml")):
        rel = relpath(path, root)
        if is_self_excluded(rel):
            continue
        parts = set(Path(rel).parts)
        if parts & NON_OWNING_PARTS:
            continue
        # A strategic-merge / kustomize patch amends a workload; it does not own one.
        # The patch either says so in its filename or lives in a patches directory —
        # kubectl patch files carry no marker in their name when the directory
        # already declares what they are.
        if "patch" in path.name.lower() or parts & {"patch", "patches"}:
            continue
        text = read_text(path, report, rel)
        if text is None or "kind:" not in text:
            continue
        for _, doc in yaml_documents(text):
            kind = yaml_scalar(doc, "kind")
            if kind not in WORKLOAD_KINDS:
                continue
            name = metadata_name(doc)
            if not name or _TEMPLATED.search(name):
                continue
            owners[name.lower()].add(_owning_root(rel))
    return owners


def _owning_root(rel: str) -> str:
    """The directory that owns a manifest: the chart root, else its parent."""
    parts = Path(rel).parts
    for i, part in enumerate(parts):
        if part in {"templates", "manifests", "k8s", "kubernetes"} and i:
            return Path(*parts[:i]).as_posix()
    return Path(rel).parent.as_posix()


def scan(root: Path) -> DriftReport:
    report = DriftReport(DETECTOR, str(root))

    declarations = _identities(root, report)
    by_identity: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for identity, kind, directory in declarations:
        if identity in GENERIC_IDENTITIES or len(identity) < 3:
            continue
        by_identity[identity].append((directory, kind))

    for identity, places in sorted(by_identity.items()):
        directories = sorted({d for d, _ in places})
        if len(directories) < 2:
            continue
        # The first directory alphabetically is treated as the incumbent, so
        # deleting a duplicate removes exactly its own baseline key.
        for directory in directories[1:]:
            kinds = sorted({k for d, k in places if d == directory})
            report.add(
                "DUPLICATE_COMPONENT_IDENTITY",
                directory,
                identity,
                detail=f"also declared at {directories[0]} (as {'/'.join(kinds)})",
            )

    for name, owners in sorted(_workload_owners(root, report).items()):
        if len(owners) < 2:
            continue
        ordered = sorted(owners)
        for owner in ordered[1:]:
            report.add(
                "WORKLOAD_MULTIPLE_OWNERS",
                owner,
                name,
                detail=f"also owned by {ordered[0]}",
            )

    corpus = _ci_corpus(root, report)
    dockerised = {
        Path(relpath(p, root)).parent.as_posix()
        for p in iter_files(root, report=report, names=("Dockerfile",))
        if not is_self_excluded(relpath(p, root))
        and read_text(p, report, relpath(p, root)) is not None
    }
    for identity, places in sorted(by_identity.items()):
        for directory in sorted({d for d, _ in places}):
            if directory not in dockerised:
                continue
            if any(
                re.search(
                    r"(?<![a-z0-9_.-])" + re.escape(reference) + r"(?![a-z0-9_-])",
                    corpus,
                )
                for reference in (identity, directory.lower())
            ):
                continue
            report.add(
                "COMPONENT_LOST_CI_REFERENCE",
                directory,
                identity,
                detail="ships a Dockerfile but no workflow or pipeline references it",
            )

    return report


if __name__ == "__main__":
    raise SystemExit(run_cli(DETECTOR, scan))
