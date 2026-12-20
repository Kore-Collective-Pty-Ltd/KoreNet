"""OPERATIONS drift detector.

Three operational invariants:

``MASKED_BUILD_STEP``
    A build, restore, publish or test command whose failure has been suppressed
    — ``|| true``, ``; exit 0``, ``continue-on-error: true``,
    ``-ErrorAction SilentlyContinue``, ``ContinueOnError``. A masked build step
    is a green pipeline over a broken artifact, which is the most expensive
    false signal a delivery system can produce.

``STUB_IMAGE_REFERENCE``
    A deployable manifest pinned to a mutable or stub tag. ``:latest`` makes the
    running artifact unknowable; ``7.7.7`` is this estate's placeholder image and
    has already produced crash-looping workloads. Images ship to a new immutable
    tag or a digest.

``UNCONDITIONAL_200_HEALTH``
    A health, readiness or liveness endpoint that returns success without
    checking a single dependency. This is the repository-side generalisation of
    ``_scan_health_spoof.py``, which could only see the defect after it was
    already running in a cluster, and it is the defect recorded as G-P0-003.
"""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import (  # noqa: E402
    DriftReport,
    is_self_excluded,
    iter_files,
    own_nodes,
    parse_python,
    read_text,
    relpath,
    run_cli,
    yaml_documents,
    yaml_scalar,
)

DETECTOR = "operations"

# --------------------------------------------------------------------------
# MASKED_BUILD_STEP
# --------------------------------------------------------------------------

BUILD_COMMAND = re.compile(
    r"\b(?:dotnet\s+(?:restore|build|publish|test|pack)"
    # ``msbuild`` must be the invoked command, not a glued fragment of a
    # path or identifier such as ``edge-msbuild``/``MSBUILDDEBUGPATH``: the
    # failure-diagnostics finders that scan build-output directories were
    # otherwise indistinguishable from a suppressed build step.
    r"|(?<![-\w])msbuild"
    r"|npm\s+(?:ci|install|run\s+build|test)"
    r"|yarn\s+(?:install|build|test)"
    r"|pnpm\s+(?:install|build|test)"
    r"|pytest|python\s+-m\s+pytest"
    r"|go\s+(?:build|test)"
    r"|mvn\s+(?:package|verify|test)"
    r"|gradle\s+\w*build"
    r"|docker\s+build"
    r"|helm\s+(?:lint|template|upgrade))\b",
    re.IGNORECASE,
)
MASK = re.compile(
    r"\|\|\s*true\b|\|\|\s*exit\s+0\b|;\s*exit\s+0\b|\|\|\s*:\s*$"
    r"|-ErrorAction\s+SilentlyContinue|\$ErrorActionPreference\s*=\s*[\"']?SilentlyContinue"
    r"|--?ContinueOnError|\bset\s+\+e\b|2>\s*/dev/null\s*\|\|\s*true",
    re.IGNORECASE,
)
_CONTINUE_ON_ERROR = re.compile(r"^\s*continue-on-error:\s*true\s*$", re.IGNORECASE)

BUILD_FILE_SUFFIXES = (".yml", ".yaml", ".sh", ".ps1", ".bat", ".cmd", ".mk")


def _masked_build_steps(root: Path, report: DriftReport) -> None:
    candidates = list(
        iter_files(
            root,
            report=report,
            suffixes=BUILD_FILE_SUFFIXES,
            names=("Dockerfile", "Makefile"),
        )
    )
    for path in candidates:
        rel = relpath(path, root)
        if is_self_excluded(rel):
            continue
        text = read_text(path, report, rel)
        if text is None:
            continue
        lines = text.splitlines()
        seen: dict[str, int] = {}

        def emit(symbol: str, detail: str) -> None:
            ordinal = seen.get(symbol, 0)
            seen[symbol] = ordinal + 1
            report.add("MASKED_BUILD_STEP", rel, symbol, ordinal, detail=detail)

        for index, line in enumerate(lines):
            command = BUILD_COMMAND.search(line)
            if command and MASK.search(line):
                emit(
                    command.group(0).split()[0].lower(),
                    "build/test command with its failure suppressed inline",
                )
                continue
            if _CONTINUE_ON_ERROR.match(line):
                # A YAML step marked continue-on-error only matters when the
                # step actually builds or tests something.
                window = "\n".join(lines[max(0, index - 12) : index + 12])
                found = BUILD_COMMAND.search(window)
                if found:
                    emit(
                        found.group(0).split()[0].lower(),
                        "continue-on-error: true on a build/test step",
                    )


# --------------------------------------------------------------------------
# STUB_IMAGE_REFERENCE
# --------------------------------------------------------------------------

STUB_TAGS = {
    "latest",
    "stub",
    "placeholder",
    "dev",
    "local",
    "temp",
    "tmp",
    "test",
    "todo",
    "main",
    "master",
    "7.7.7",
    "0.0.0",
    "0.0.1-stub",
}
_IMAGE_LINE = re.compile(r"^\s*-?\s*image:\s*[\"']?([^\"'\s]+)[\"']?\s*$")
_IMAGE_TAG_FIELD = re.compile(r"^\s*tag:\s*[\"']?([A-Za-z0-9._\-]+)[\"']?\s*$")
_TEMPLATED = re.compile(r"\{\{|\$\{|\$\(")
_BLOCK_SCALAR = re.compile(r"^[>|][+-]?\d?$")
DEPLOYABLE_KINDS = {"Deployment", "StatefulSet", "DaemonSet", "CronJob", "Job", "Pod"}


def _stub_images(root: Path, report: DriftReport) -> None:
    for path in iter_files(root, report=report, suffixes=(".yaml", ".yml")):
        rel = relpath(path, root)
        if is_self_excluded(rel):
            continue
        text = read_text(path, report, rel)
        if text is None:
            continue
        is_values = path.name.lower().startswith("values")
        seen: dict[str, int] = {}

        def emit(symbol: str, detail: str) -> None:
            ordinal = seen.get(symbol, 0)
            seen[symbol] = ordinal + 1
            report.add("STUB_IMAGE_REFERENCE", rel, symbol, ordinal, detail=detail)

        for _, doc in yaml_documents(text):
            kind = yaml_scalar(doc, "kind")
            deployable = (
                is_values
                or (kind in DEPLOYABLE_KINDS)
                or ("image:" in doc and kind is None)
            )
            if not deployable:
                continue
            for line in doc.splitlines():
                image_match = _IMAGE_LINE.match(line)
                if image_match:
                    reference = image_match.group(1)
                    if _TEMPLATED.search(reference) or "@sha256:" in reference:
                        continue
                    # ``image: >-`` / ``image: |`` opens a block scalar (prose), not a reference.
                    if _BLOCK_SCALAR.match(reference):
                        continue
                    _, _, tail = reference.rpartition("/")
                    repo, sep, tag = tail.partition(":")
                    tag = tag if sep else "latest"
                    if tag.lower() in STUB_TAGS:
                        emit(
                            f"{repo}:{tag}", "workload pinned to a mutable or stub tag"
                        )
                    continue
                tag_match = _IMAGE_TAG_FIELD.match(line)
                if tag_match and is_values:
                    tag = tag_match.group(1)
                    if not _TEMPLATED.search(tag) and tag.lower() in STUB_TAGS:
                        emit(f"tag:{tag}", "chart values pin a mutable or stub tag")


# --------------------------------------------------------------------------
# UNCONDITIONAL_200_HEALTH
# --------------------------------------------------------------------------

HEALTH_ROUTE = re.compile(
    r"/?(health|healthz|ready|readyz|readiness|live|livez|liveness|ping|status)/?$",
    re.IGNORECASE,
)
HEALTH_NAME = re.compile(
    r"^(get_?)?(health|healthz|ready|readyz|readiness|live|livez|liveness)(_?check)?$",
    re.IGNORECASE,
)

# Construction and formatting. A handler that only calls these has checked
# nothing, whatever its response body claims.
INERT_CALLS = {
    "jsonify",
    "dict",
    "list",
    "str",
    "int",
    "float",
    "bool",
    "len",
    "JSONResponse",
    "Response",
    "PlainTextResponse",
    "isoformat",
    "now",
    "utcnow",
    "time",
    "format",
    "join",
    "get",
    "items",
    "keys",
    "values",
    "getenv",
    "environ",
    "uuid4",
    "dumps",
    "loads",
    "Ok",
    "make_response",
    "HTMLResponse",
}


def _python_health(root: Path, report: DriftReport) -> None:
    for path in iter_files(root, report=report, suffixes=(".py",)):
        rel = relpath(path, root)
        if is_self_excluded(rel):
            continue
        text = read_text(path, report, rel)
        if text is None:
            continue
        lowered = text.lower()
        if not any(
            tok in lowered for tok in ("health", "readyz", "livez", "readiness")
        ):
            continue
        tree = parse_python(text, path, report, rel)
        if tree is None:
            continue

        seen: dict[str, int] = {}
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            routes = [_route_of(d) for d in node.decorator_list]
            routes = [r for r in routes if r]
            named_health = bool(HEALTH_NAME.match(node.name))
            routed_health = any(HEALTH_ROUTE.search(r) for r in routes)
            if not (named_health or routed_health):
                continue
            if not routes and not named_health:
                continue
            if _checks_something(node):
                continue
            ordinal = seen.get(node.name, 0)
            seen[node.name] = ordinal + 1
            report.add(
                "UNCONDITIONAL_200_HEALTH",
                rel,
                node.name,
                ordinal,
                detail="health handler returns success without checking a dependency",
            )


def _route_of(decorator: ast.expr) -> str:
    if isinstance(decorator, ast.Call) and decorator.args:
        arg = decorator.args[0]
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            return arg.value
    return ""


def _checks_something(fn: ast.AST) -> bool:
    for node in own_nodes(fn):
        if isinstance(node, (ast.Await, ast.AsyncWith, ast.With, ast.Try)):
            return True
        if isinstance(node, ast.Call):
            name = getattr(node.func, "id", None) or getattr(node.func, "attr", None)
            if name and name not in INERT_CALLS:
                return True
    return False


_CS_HEALTH_MAP = re.compile(
    r"Map(?:Get|Methods)\s*\(\s*\"(?P<route>[^\"]*(?:health|ready|live)[^\"]*)\"\s*,\s*"
    r"(?:\(\s*\)|async\s*\(\s*\))\s*=>\s*(?P<body>Results\.Ok\([^;]*?\)|Task\.FromResult\([^;]*?\))\s*\)",
    re.IGNORECASE,
)


def _csharp_health(root: Path, report: DriftReport) -> None:
    for path in iter_files(root, report=report, suffixes=(".cs",)):
        rel = relpath(path, root)
        if is_self_excluded(rel):
            continue
        text = read_text(path, report, rel)
        if text is None:
            continue
        if "health" not in text.lower() and "readyz" not in text.lower():
            continue
        seen: dict[str, int] = {}
        for match in _CS_HEALTH_MAP.finditer(text):
            body = match.group("body")
            # A lambda whose entire body is a literal response has consulted
            # nothing; any method call in it means it at least asked something.
            if re.search(r"\w+\s*\.\s*\w+\s*\(", body.replace("Results.Ok(", "", 1)):
                continue
            route = match.group("route")
            ordinal = seen.get(route, 0)
            seen[route] = ordinal + 1
            report.add(
                "UNCONDITIONAL_200_HEALTH",
                rel,
                route,
                ordinal,
                detail="minimal-API health route returns a literal 200",
            )


def scan(root: Path) -> DriftReport:
    report = DriftReport(DETECTOR, str(root))
    _masked_build_steps(root, report)
    _stub_images(root, report)
    _python_health(root, report)
    _csharp_health(root, report)
    return report


if __name__ == "__main__":
    raise SystemExit(run_cli(DETECTOR, scan))
