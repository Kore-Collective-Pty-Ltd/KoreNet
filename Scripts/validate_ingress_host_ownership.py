#!/usr/bin/env python3
"""Detect contested Ingress hostname ownership across repo-tracked manifests.

WHY THIS EXISTS
---------------
nginx-ingress does not reject a duplicate hostname claim. When two Ingress
objects declare the same ``spec.rules[].host``, the controller awards the host
to the one with the **oldest** ``metadata.creationTimestamp`` and silently
ignores every other claimant. The losing Ingress still reports ``Synced`` in
ArgoCD and ``Valid`` in ``kubectl describe`` while being completely inert:
chart-level changes to its auth, TLS or timeout annotations do nothing at all.

Recorded instance: ``ledger-truth.korenet.cloud`` is claimed by both
``default/ledger-truth`` and ``korenet/korenet-akskoreneet-ledger-truth``. The
older ``default`` object wins; the Helm/ArgoCD-managed one is dead weight.

THE WILDCARD FALSE-GREEN TRAP
-----------------------------
A wildcard Ingress (``korenet/korenet-cloud-wildcard``, see
``k8s/korenet-cloud-wildcard-ingress.yaml``) matches ``*.korenet.cloud`` and
forwards to ``korenet-api``. Consequently **any undefined ``*.korenet.cloud``
hostname returns HTTP 200 with korenet-api's health document**, byte-identical
to ``api.korenet.cloud/health``. A hostname that no Ingress defines therefore
looks perfectly healthy to a probe.

    A 200 from ``<anything>.korenet.cloud/health`` is NOT evidence that the
    host is routed to the service you think it is. It is not even evidence the
    host exists. Confirm an Ingress defines the host — which is exactly what
    this tool reports — before treating a health probe as a green signal.

Readiness tooling must refuse to score a host that has no defining Ingress
rather than recording the wildcard's answer as that host's health.

WHAT THIS TOOL DOES
-------------------
Read-only. It parses every repo-tracked Ingress manifest and reports:

  (a) DUPLICATE  — two or more distinct Ingress objects claiming one host.
  (b) SHADOW     — a duplicate where one claimant is named ``<n>`` and another
                   ``<release>-<n>`` (e.g. ``ledger-truth`` vs
                   ``korenet-akskoreneet-ledger-truth``). This is the specific
                   bare-name / umbrella-release collision recorded above, where
                   the Helm-managed object is usually the inert loser.

It does **not** and cannot say which claimant wins. nginx resolves ownership by
``creationTimestamp``, which does not exist until an object is applied to a
cluster. Two manifests in a repository have no age. The report therefore names
the conflict and states that the winner is decided at apply time — it never
guesses.

STATIC-ANALYSIS LIMITS (read these before trusting a clean run)
--------------------------------------------------------------
* **Helm templates are resolved statically, not rendered.** ``host:`` values of
  the form ``{{ .host | quote }}`` inside ``range .Values.<key>.hosts`` and
  ``{{ .Values.<path> }}`` are resolved by reading ``values.yaml`` and applying
  Helm's parent-overrides-subchart precedence. Anything else — a host built
  from a loop variable defined outside the Ingress document, a ``tpl`` call, a
  computed subdomain — is reported as UNRESOLVED and excluded from conflict
  detection. An unresolved host can still collide at apply time.
* **Only the default ``values.yaml`` chain is read.** Regional overlays
  (``values-francecentral.yaml`` and friends) and ``--set`` arguments are not
  applied, so a host that only exists in a regional overlay is invisible here.
* **Release names are assumed, not known.** Helm's ``<chart>.fullname`` needs a
  release name, which lives in the ArgoCD Application, not the chart. Charts
  under the umbrella default to ``korenet-akskoreneet`` (override with
  ``--release``); a derived name is flagged as such in the report.
* **Cluster snapshots and rendered output are skipped by default.**
  ``deploy/staging/prod-*.yaml`` are ``kubectl get -o yaml`` dumps and
  ``Infrastructure/helm/korenet-umbrella/rendered*.yaml`` is generated Helm
  output. Both are derived copies of manifests already in scope, so including
  them manufactures phantom duplicates against their own sources. Pass
  ``--include-generated`` to analyse them anyway.
* A clean run means no duplicate is *detectable statically*. It is not proof
  that the live cluster has no contested host — that requires reading
  ``creationTimestamp`` from the cluster, which is an owner-gated operation.

USAGE
-----
    python Scripts/validate_ingress_host_ownership.py            # human report
    python Scripts/validate_ingress_host_ownership.py --json     # machine JSON
    python Scripts/validate_ingress_host_ownership.py --include-generated

Exit status: 0 = no duplicate host claims, 1 = duplicates found, 2 = usage or
I/O failure. Nothing is written, applied or mutated.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Iterator, Sequence

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent

# Release name Helm uses for charts under the umbrella. Not discoverable from
# the chart; it lives in the ArgoCD Application. Overridable via --release.
DEFAULT_UMBRELLA_RELEASE = "korenet-akskoreneet"

# Live-cluster dumps and generated Helm render output. Derived copies of
# manifests that are already in scope; including them fabricates duplicates.
GENERATED_PATH_PREFIXES: tuple[str, ...] = (
    "deploy/staging/",
    "archive/",
)
GENERATED_PATH_SUBSTRINGS: tuple[str, ...] = (
    "/rendered.yaml",
    "/rendered-clean.yaml",
    "/generated-manifests",
)

_DOC_SEPARATOR = re.compile(r"^---\s*$")
_KIND_INGRESS = re.compile(r"^\s*kind:\s*[\"']?Ingress[\"']?\s*$")
_HOST_LINE = re.compile(r"^(\s*)-?\s*host:\s*(.+?)\s*$")
_NAME_LINE = re.compile(r"^\s{2}name:\s*(.+?)\s*$")
_NAMESPACE_LINE = re.compile(r"^\s{2}namespace:\s*(.+?)\s*$")
_RANGE_HOSTS = re.compile(r"\{\{-?\s*range\s+\.Values\.([A-Za-z0-9_.\-]+)\s*-?\}\}")
_VALUES_REF = re.compile(r"\{\{-?\s*\.Values\.([A-Za-z0-9_.\-]+)")
_FULLNAME_INCLUDE = re.compile(r'\{\{-?\s*include\s+"([A-Za-z0-9_.\-]+)\.fullname"')
_TEMPLATE_MARKER = "{{"


@dataclass(frozen=True)
class Claim:
    """One Ingress object's claim on one hostname."""

    host: str
    path: str
    ingress_name: str
    namespace: str
    line: int
    source: str  # "static" | "helm-template"
    name_is_derived: bool = False
    host_is_derived: bool = False

    @property
    def object_key(self) -> tuple[str, str]:
        """Identity of the Kubernetes object, not of the file declaring it."""
        return (self.namespace, self.ingress_name)

    def to_dict(self) -> dict[str, Any]:
        return {
            "host": self.host,
            "path": self.path,
            "ingressName": self.ingress_name,
            "namespace": self.namespace,
            "line": self.line,
            "source": self.source,
            "nameIsDerived": self.name_is_derived,
            "hostIsDerived": self.host_is_derived,
        }


@dataclass(frozen=True)
class Unresolved:
    """A templated host expression this tool declined to guess at."""

    expression: str
    path: str
    line: int

    def to_dict(self) -> dict[str, Any]:
        return {"expression": self.expression, "path": self.path, "line": self.line}


@dataclass(frozen=True)
class Conflict:
    host: str
    claims: tuple[Claim, ...]
    shadow_pairs: tuple[tuple[str, str], ...] = field(default=())

    def to_dict(self) -> dict[str, Any]:
        return {
            "host": self.host,
            "claimantCount": len({c.object_key for c in self.claims}),
            "claims": [c.to_dict() for c in self.claims],
            "shadowPairs": [list(p) for p in self.shadow_pairs],
            "winner": None,
            "winnerNote": (
                "Undetermined. nginx awards a contested host to the Ingress with "
                "the oldest metadata.creationTimestamp, which does not exist until "
                "apply time. Not inferable from the repository."
            ),
        }


def tracked_yaml_files(root: Path) -> list[str]:
    """Repo-tracked YAML paths, repo-relative and posix-separated.

    Falls back to a filesystem walk when git is unavailable so the validator
    still works from an exported tree.
    """
    try:
        completed = subprocess.run(
            ["git", "ls-files", "-z", "*.yaml", "*.yml"],
            capture_output=True,
            cwd=root,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return sorted(
            p.relative_to(root).as_posix()
            for pattern in ("**/*.yaml", "**/*.yml")
            for p in root.glob(pattern)
            if ".git" not in p.parts
        )
    return sorted(
        entry for entry in completed.stdout.decode("utf-8").split("\0") if entry
    )


def is_generated(rel_path: str) -> bool:
    if rel_path.startswith(GENERATED_PATH_PREFIXES):
        return True
    return any(marker in rel_path for marker in GENERATED_PATH_SUBSTRINGS)


def looks_like_cluster_snapshot(text: str) -> bool:
    """A ``kubectl get -o yaml`` dump rather than a source manifest."""
    head = text[:4096]
    return "resourceVersion:" in head and "uid:" in head


def split_documents(text: str) -> Iterator[tuple[int, list[str]]]:
    """Yield ``(first_line_number, lines)`` for each YAML document."""
    lines = text.splitlines()
    start = 0
    current: list[str] = []
    for index, line in enumerate(lines):
        if _DOC_SEPARATOR.match(line):
            if current:
                yield start + 1, current
            current = []
            start = index + 1
            continue
        current.append(line)
    if current:
        yield start + 1, current


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        existing = merged.get(key)
        if isinstance(existing, dict) and isinstance(value, dict):
            merged[key] = _deep_merge(existing, value)
        else:
            merged[key] = value
    return merged


def _load_yaml_mapping(path: Path) -> dict[str, Any]:
    try:
        loaded = yaml.safe_load(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, yaml.YAMLError):
        return {}
    return loaded if isinstance(loaded, dict) else {}


class ChartResolver:
    """Resolves ``.Values`` references for a chart, honouring Helm precedence.

    Helm gives a parent chart's values for a subchart priority over the
    subchart's own ``values.yaml``. Getting this backwards produces confident
    but wrong hostnames, so the merge walks the whole ``charts/`` nesting chain
    from the outermost parent inward.
    """

    def __init__(self, root: Path, release: str) -> None:
        self._root = root
        self._release = release
        self._cache: dict[Path, tuple[str, dict[str, Any]] | None] = {}

    def chart_context(self, manifest: Path) -> tuple[str, dict[str, Any]] | None:
        chart_dir = self._chart_dir(manifest)
        if chart_dir is None:
            return None
        if chart_dir in self._cache:
            return self._cache[chart_dir]
        chart_name = _load_yaml_mapping(chart_dir / "Chart.yaml").get("name")
        if not isinstance(chart_name, str) or not chart_name:
            chart_name = chart_dir.name
        values = _load_yaml_mapping(chart_dir / "values.yaml")
        for parent_dir, subchart_name in self._parent_chain(chart_dir):
            parent_values = _load_yaml_mapping(parent_dir / "values.yaml")
            override = parent_values.get(subchart_name)
            if isinstance(override, dict):
                values = _deep_merge(values, override)
        result = (chart_name, values)
        self._cache[chart_dir] = result
        return result

    def _chart_dir(self, manifest: Path) -> Path | None:
        for candidate in manifest.parents:
            if (candidate / "Chart.yaml").is_file():
                return candidate
            if candidate == self._root:
                break
        return None

    @staticmethod
    def _parent_chain(chart_dir: Path) -> list[tuple[Path, str]]:
        """Ancestor charts, outermost first, as ``(parent_dir, subchart_key)``."""
        chain: list[tuple[Path, str]] = []
        current = chart_dir
        while current.parent.name == "charts":
            parent_dir = current.parent.parent
            if not (parent_dir / "Chart.yaml").is_file():
                break
            chain.append((parent_dir, current.name))
            current = parent_dir
        chain.reverse()
        return chain

    def fullname(self, chart_name: str, values: dict[str, Any]) -> str:
        """Helm's conventional ``<chart>.fullname``, with the release assumed."""
        override = values.get("fullnameOverride")
        if isinstance(override, str) and override:
            return override[:63].rstrip("-")
        name = values.get("nameOverride")
        base = name if isinstance(name, str) and name else chart_name
        release = self._release
        ingress_values = values.get("ingress")
        if isinstance(ingress_values, dict):
            owner = ingress_values.get("ownerRelease")
            if isinstance(owner, str) and owner:
                release = owner
        if base in release:
            return release[:63].rstrip("-")
        return f"{release}-{base}"[:63].rstrip("-")


def lookup_values_path(values: dict[str, Any], dotted: str) -> Any:
    current: Any = values
    for segment in dotted.split("."):
        if not isinstance(current, dict) or segment not in current:
            return None
        current = current[segment]
    return current


def _scalar_host(value: Any) -> str | None:
    if isinstance(value, str) and value.strip() and "{{" not in value:
        return value.strip()
    return None


def parse_static_document(
    rel_path: str, first_line: int, lines: Sequence[str]
) -> list[Claim]:
    """Parse a document with no Go-template markers via real YAML parsing."""
    try:
        docs = list(yaml.safe_load_all("\n".join(lines)))
    except yaml.YAMLError:
        return []
    claims: list[Claim] = []
    for doc in docs:
        for ingress in _iter_ingress_objects(doc):
            metadata = ingress.get("metadata") or {}
            name = metadata.get("name")
            namespace = metadata.get("namespace")
            spec = ingress.get("spec") or {}
            rules = spec.get("rules")
            if not isinstance(rules, list):
                continue
            for rule in rules:
                if not isinstance(rule, dict):
                    continue
                host = _scalar_host(rule.get("host"))
                if host is None:
                    continue
                claims.append(
                    Claim(
                        host=host,
                        path=rel_path,
                        ingress_name=str(name) if name else "<unnamed>",
                        namespace=str(namespace) if namespace else "<unset>",
                        line=first_line,
                        source="static",
                    )
                )
    return claims


def _iter_ingress_objects(doc: Any) -> Iterator[dict[str, Any]]:
    if not isinstance(doc, dict):
        return
    kind = doc.get("kind")
    if kind == "Ingress":
        yield doc
        return
    items = doc.get("items")
    if isinstance(items, list):
        for item in items:
            yield from _iter_ingress_objects(item)


def parse_template_document(
    rel_path: str,
    first_line: int,
    lines: Sequence[str],
    chart_name: str | None,
    values: dict[str, Any],
    resolver: ChartResolver | None,
) -> tuple[list[Claim], list[Unresolved]]:
    """Scan a Helm template document line by line.

    A template is not valid YAML, so this reads structure from indentation and
    the enclosing ``range`` expression rather than parsing. It resolves only
    the two forms this repository actually uses and refuses the rest.
    """
    claims: list[Claim] = []
    unresolved: list[Unresolved] = []
    name_raw: str | None = None
    namespace_raw: str | None = None
    range_stack: list[str] = []

    for offset, line in enumerate(lines):
        range_match = _RANGE_HOSTS.search(line)
        if range_match:
            range_stack.append(range_match.group(1))
        elif "{{- end }}" in line or "{{ end }}" in line:
            if range_stack:
                range_stack.pop()

        if name_raw is None:
            name_match = _NAME_LINE.match(line)
            if name_match:
                name_raw = name_match.group(1)
        if namespace_raw is None:
            namespace_match = _NAMESPACE_LINE.match(line)
            if namespace_match:
                namespace_raw = namespace_match.group(1)

        host_match = _HOST_LINE.match(line)
        if not host_match:
            continue
        raw_host = host_match.group(2).strip().strip('"').strip("'")
        line_no = first_line + offset

        if _TEMPLATE_MARKER not in raw_host:
            resolved_hosts: list[str] = [raw_host]
            derived = False
        else:
            resolved_hosts, derived = _resolve_templated_host(
                raw_host, range_stack, values
            )
            if not resolved_hosts:
                unresolved.append(Unresolved(raw_host, rel_path, line_no))
                continue

        ingress_name, name_derived = _resolve_name(
            name_raw, chart_name, values, resolver
        )
        namespace = _resolve_namespace(namespace_raw, values)
        for host in resolved_hosts:
            claims.append(
                Claim(
                    host=host,
                    path=rel_path,
                    ingress_name=ingress_name,
                    namespace=namespace,
                    line=line_no,
                    source="helm-template",
                    name_is_derived=name_derived,
                    host_is_derived=derived,
                )
            )
    return claims, unresolved


def _resolve_templated_host(
    raw_host: str, range_stack: Sequence[str], values: dict[str, Any]
) -> tuple[list[str], bool]:
    """Resolve the two templated host forms used here; refuse anything else."""
    values_ref = _VALUES_REF.search(raw_host)
    if values_ref:
        host = _scalar_host(lookup_values_path(values, values_ref.group(1)))
        return ([host], True) if host else ([], True)

    # `- host: {{ .host | quote }}` inside `range .Values.<key>`
    if ".host" in raw_host and range_stack:
        collection = lookup_values_path(values, range_stack[-1])
        if isinstance(collection, list):
            hosts = [
                host
                for entry in collection
                if isinstance(entry, dict)
                and (host := _scalar_host(entry.get("host"))) is not None
            ]
            return hosts, True
    return [], True


def _resolve_name(
    name_raw: str | None,
    chart_name: str | None,
    values: dict[str, Any],
    resolver: ChartResolver | None,
) -> tuple[str, bool]:
    if not name_raw:
        return "<unnamed>", False
    stripped = name_raw.strip().strip('"').strip("'")
    if _TEMPLATE_MARKER not in stripped:
        return stripped, False
    include_match = _FULLNAME_INCLUDE.search(stripped)
    if include_match and resolver is not None and chart_name is not None:
        base = resolver.fullname(chart_name, values)
        suffix = stripped[include_match.end() :]
        trailing = re.sub(r"^[^}]*\}\}", "", suffix).strip()
        return (base + trailing) if trailing else base, True
    values_ref = _VALUES_REF.search(stripped)
    if values_ref:
        resolved = _scalar_host(lookup_values_path(values, values_ref.group(1)))
        if resolved:
            return resolved, True
    return stripped, True


def _resolve_namespace(namespace_raw: str | None, values: dict[str, Any]) -> str:
    if not namespace_raw:
        return "<unset>"
    stripped = namespace_raw.strip().strip('"').strip("'")
    if _TEMPLATE_MARKER not in stripped:
        return stripped
    values_ref = _VALUES_REF.search(stripped)
    if values_ref:
        resolved = _scalar_host(lookup_values_path(values, values_ref.group(1)))
        if resolved:
            return resolved
    return "<templated>"


def collect_claims(
    root: Path,
    *,
    include_generated: bool = False,
    release: str = DEFAULT_UMBRELLA_RELEASE,
) -> tuple[list[Claim], list[Unresolved], list[str]]:
    """Walk repo-tracked YAML and return (claims, unresolved hosts, skipped)."""
    resolver = ChartResolver(root, release)
    claims: list[Claim] = []
    unresolved: list[Unresolved] = []
    skipped: list[str] = []

    for rel_path in tracked_yaml_files(root):
        if not include_generated and is_generated(rel_path):
            skipped.append(rel_path)
            continue
        path = root / rel_path
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if "kind: Ingress" not in text and 'kind: "Ingress"' not in text:
            continue
        if not include_generated and looks_like_cluster_snapshot(text):
            skipped.append(rel_path)
            continue

        context = resolver.chart_context(path)
        chart_name = context[0] if context else None
        values = context[1] if context else {}

        for first_line, doc_lines in split_documents(text):
            if not any(_KIND_INGRESS.match(line) for line in doc_lines):
                continue
            if any(_TEMPLATE_MARKER in line for line in doc_lines):
                doc_claims, doc_unresolved = parse_template_document(
                    rel_path, first_line, doc_lines, chart_name, values, resolver
                )
                claims.extend(doc_claims)
                unresolved.extend(doc_unresolved)
            else:
                claims.extend(parse_static_document(rel_path, first_line, doc_lines))
    return claims, unresolved, skipped


def _shadow_pairs(names: Iterable[str]) -> tuple[tuple[str, str], ...]:
    """Names where one is a release-prefixed variant of another bare name.

    ``ledger-truth`` vs ``korenet-akskoreneet-ledger-truth`` is the recorded
    collision shape: a bare object in ``default`` and the umbrella's Helm copy.
    """
    unique = sorted(set(names))
    pairs: list[tuple[str, str]] = []
    for bare in unique:
        for variant in unique:
            if variant != bare and variant.endswith(f"-{bare}"):
                pairs.append((bare, variant))
    return tuple(pairs)


def find_conflicts(claims: Sequence[Claim]) -> list[Conflict]:
    by_host: dict[str, list[Claim]] = {}
    for claim in claims:
        by_host.setdefault(claim.host, []).append(claim)

    conflicts: list[Conflict] = []
    for host, host_claims in by_host.items():
        distinct_objects = {c.object_key for c in host_claims}
        if len(distinct_objects) < 2:
            continue
        ordered = tuple(
            sorted(host_claims, key=lambda c: (c.namespace, c.ingress_name, c.path))
        )
        conflicts.append(
            Conflict(
                host=host,
                claims=ordered,
                shadow_pairs=_shadow_pairs(name for _, name in distinct_objects),
            )
        )
    conflicts.sort(key=lambda c: c.host)
    return conflicts


def build_report(
    root: Path,
    *,
    include_generated: bool = False,
    release: str = DEFAULT_UMBRELLA_RELEASE,
) -> dict[str, Any]:
    claims, unresolved, skipped = collect_claims(
        root, include_generated=include_generated, release=release
    )
    conflicts = find_conflicts(claims)
    shadow_conflicts = [c for c in conflicts if c.shadow_pairs]
    return {
        "schemaVersion": 1,
        "assumedRelease": release,
        "includeGenerated": include_generated,
        "filesSkippedAsGenerated": len(skipped),
        "hostsClaimed": len({c.host for c in claims}),
        "claimCount": len(claims),
        "unresolvedTemplatedHostCount": len(unresolved),
        "unresolvedTemplatedHosts": [u.to_dict() for u in unresolved],
        "duplicateHostCount": len(conflicts),
        "shadowPairHostCount": len(shadow_conflicts),
        "duplicates": [c.to_dict() for c in conflicts],
        "winnerDetermination": (
            "APPLY-TIME. nginx awards a contested host to the Ingress with the "
            "oldest metadata.creationTimestamp. A repository manifest has no "
            "creationTimestamp, so this tool reports the conflict and does not "
            "predict the winner."
        ),
        "wildcardFalseGreenWarning": (
            "A wildcard *.korenet.cloud Ingress answers undefined hosts with "
            "korenet-api's health document. A 200 from a host that appears in no "
            "Ingress is a false green, not a healthy route."
        ),
    }


def render_text(report: dict[str, Any]) -> str:
    out: list[str] = []
    out.append("Ingress host ownership validation")
    out.append("=" * 34)
    out.append(f"  hosts claimed            : {report['hostsClaimed']}")
    out.append(f"  total claims             : {report['claimCount']}")
    out.append(f"  duplicate hosts          : {report['duplicateHostCount']}")
    out.append(f"  of which shadow pairs    : {report['shadowPairHostCount']}")
    out.append(f"  unresolved templated     : {report['unresolvedTemplatedHostCount']}")
    out.append(f"  generated files skipped  : {report['filesSkippedAsGenerated']}")
    out.append(f"  assumed helm release     : {report['assumedRelease']}")
    out.append("")

    for duplicate in report["duplicates"]:
        out.append(f"DUPLICATE  {duplicate['host']}")
        for claim in duplicate["claims"]:
            flags = []
            if claim["nameIsDerived"]:
                flags.append("name-derived")
            if claim["hostIsDerived"]:
                flags.append("host-derived")
            suffix = f"  [{', '.join(flags)}]" if flags else ""
            out.append(
                f"    {claim['namespace']}/{claim['ingressName']}"
                f"  <- {claim['path']}:{claim['line']} ({claim['source']}){suffix}"
            )
        for bare, variant in duplicate["shadowPairs"]:
            out.append(f"    SHADOW: '{bare}' and release variant '{variant}'")
        out.append(f"    WINNER: {duplicate['winnerNote']}")
        out.append("")

    if report["unresolvedTemplatedHostCount"]:
        out.append("UNRESOLVED templated hosts (excluded from conflict detection):")
        for item in report["unresolvedTemplatedHosts"]:
            out.append(f"    {item['path']}:{item['line']}  {item['expression']}")
        out.append("")

    out.append(f"WINNER DETERMINATION: {report['winnerDetermination']}")
    out.append(f"WILDCARD TRAP: {report['wildcardFalseGreenWarning']}")
    return "\n".join(out)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Detect contested Ingress hostname ownership (read-only)."
    )
    parser.add_argument("--root", type=Path, default=REPO_ROOT)
    parser.add_argument(
        "--include-generated",
        action="store_true",
        help="Also analyse cluster snapshots and rendered Helm output.",
    )
    parser.add_argument(
        "--release",
        default=DEFAULT_UMBRELLA_RELEASE,
        help="Helm release name assumed when resolving <chart>.fullname.",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON.")
    args = parser.parse_args(argv)

    try:
        report = build_report(
            args.root.resolve(),
            include_generated=args.include_generated,
            release=args.release,
        )
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    print(json.dumps(report, indent=2) if args.json else render_text(report))
    return 1 if report["duplicateHostCount"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
