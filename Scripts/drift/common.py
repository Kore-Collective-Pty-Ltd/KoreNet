"""Shared machinery for the four KoreNet drift detectors.

Three properties are enforced here rather than left to each detector:

1. **Truth without cooperation.** Every detector is handed a filesystem root and
   derives its verdict from the bytes on disk. There is no hook by which a
   component, a manifest or an agent declares itself compliant, so there is
   nothing to talk the detector past.

2. **A baseline that only shrinks.** Findings are keyed on
   ``rule|path|symbol#ordinal`` — never on a line number, because editing a line
   above a finding would otherwise fabricate a new one. A key absent from the
   baseline fails the build; a baseline key absent from the scan also fails,
   because a baseline full of entries that no longer exist stops meaning
   anything.

3. **Nothing is skipped silently.** A file the detector cannot read or parse is
   emitted as an ``UNPARSEABLE`` finding and therefore lands in the same ratchet
   as a real defect. A scanner that quietly drops the one file it could not
   handle reports zero and is worse than no scanner — that failure has already
   happened in this repository.

Exit codes follow the read-only verifier model used by
``docs/runbooks/tools/golive_readiness_check.py``: ``0`` clean, ``2`` drift or
an incomplete scan or unusable baseline, ``3`` internal error. Absent baseline
means every finding is new, which fails. UNPARSEABLE findings make the scan
incomplete even when baselined; an incomplete scan cannot prove entries stale
or rewrite the baseline.
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import sys
import uuid
import warnings
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterable, Iterator, Sequence

REPO_ROOT = Path(__file__).resolve().parents[2]
BASELINE_DIR = Path(__file__).resolve().parent / "baselines"

#: Rule emitted when a candidate file could not be read or parsed. It is a
#: finding, not a log line, so it cannot be ignored.
UNPARSEABLE = "UNPARSEABLE"

EXIT_CLEAN = 0
EXIT_DRIFT = 2
EXIT_ERROR = 3
MAX_INPUT_BYTES = 32_000_000
NDJSON_INPUTS = frozenset({"bic_directory_raw.json"})

# Build output, vendored code and evidence archives. Mirrors the prune set in
# Scripts/omega_gap_matrix/discover.py so both scanners agree on what a
# first-party file is.
PRUNE_DIR_NAMES = {
    ".git",
    ".vs",
    ".vscode",
    ".idea",
    ".github-cache",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "bin",
    "obj",
    "dist",
    "build",
    "out",
    "venv",
    ".venv",
    "env",
    "site-packages",
    "packages",
    "TestResults",
    "coverage",
    ".nuget",
    "vendor",
    "third_party",
    "__blobstorage__",
    ".artifacts",
    "artifacts",
    "evidence",
    "evidence_archive",
    "audit_packs",
    "deliverables",
    "Deliverables_Final",
    "Deliverables_Real",
    "documentation_output",
    "forensic_packages",
    "kip_reports",
    "payment_pdfs",
    "output_pdfs",
    "welcome-packs",
    "signed_transactions",
    "transfer_artifacts",
    "payment_artifacts",
    "runbook_artifacts",
    "_publish",
    "_rollback",
    "_manifests",
    "Quarantine",
    "archive",
    # retired/ is the verbatim dead-archive tree the owner declared
    # guard-allowlisted when retiring the PG-dialect migrations there
    # (afcf0a38f1); scanning immutable historical files for live drift is
    # meaningless, same class as archive/ above.
    "retired",
    "kn-purge",
    "Receipts",
    "receipts",
    "Migrations",
    "migrations",
    "migrations-sql",
    ".acr",
    # generated ACR/build-context mirrors — declared never-source in .gitignore
    ".vp-ctx",
    ".wave26-ctx",
    ".wave27-modctx",
    "korenet-fresh",
}

PRUNE_DIR_PATTERNS = [
    re.compile(r"^_?\d{2,}[a-z_]*_\d{6,}$"),  # 100m_usdt_..._20251226
    re.compile(r"_\d{8}_\d{6}$"),  # foo_20260102_140138
    re.compile(r"_\d{10}$"),  # foo_1764769745
    re.compile(r"^\.tmp"),
    re.compile(r"^\.az"),
    re.compile(r"^\.buildctx"),
    re.compile(r"^\.acr$"),
    re.compile(r"^\.wt-"),
]

# The detectors' own pattern vocabulary is not repository drift. Excluded by
# relative path so a planted positive under a temporary root is still found.
SELF_EXCLUDED_PREFIXES = (
    "Scripts/drift/",
    "tests/test_drift_detectors.py",
    "tests/drift/",
)


def _prune(name: str) -> bool:
    if name == ".azuredevops":
        return False
    if name in PRUNE_DIR_NAMES:
        return True
    return any(p.search(name) for p in PRUNE_DIR_PATTERNS)


def iter_files(
    root: Path,
    *,
    report: DriftReport,
    suffixes: Iterable[str] = (),
    names: Iterable[str] = (),
) -> Iterator[Path]:
    """Yield candidate files under ``root``, pruning build output as we descend.

    ``rglob`` would walk .git and node_modules in full and only then let a filter
    reject them, which is most of the runtime on a tree this size.

    Size and readability checks belong to :func:`read_text`, after the caller's
    scope exclusions. Traversal failures are reported here, never silently lost.
    """
    wanted_suffixes = {s.lower() for s in suffixes}
    wanted_names = set(names)

    def walk_error(exc: OSError) -> None:
        path = Path(exc.filename) if exc.filename is not None else root
        report.unreadable(
            relpath(path, Path(report.root)),
            f"directory traversal failed: {exc.__class__.__name__}",
        )

    for dirpath, dirnames, filenames in os.walk(root, onerror=walk_error):
        here = Path(dirpath)
        dirnames[:] = sorted(
            name
            for name in dirnames
            if not _prune(name)
            and not is_self_excluded(relpath(here / name, Path(report.root)) + "/")
        )
        for filename in sorted(filenames):
            if wanted_names and filename in wanted_names:
                pass
            elif wanted_suffixes and Path(filename).suffix.lower() in wanted_suffixes:
                pass
            else:
                continue
            path = here / filename
            yield path


def relpath(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def is_self_excluded(rel: str) -> bool:
    return rel.startswith(SELF_EXCLUDED_PREFIXES)


@dataclass(frozen=True)
class Finding:
    """One drift observation.

    ``detail`` is evidence for a human and is deliberately excluded from
    :attr:`key`, so rewording a message does not churn every baseline.
    """

    rule: str
    path: str
    symbol: str = ""
    ordinal: int = 0
    detail: str = ""

    @property
    def key(self) -> str:
        return f"{self.rule}|{self.path}|{self.symbol}#{self.ordinal}"

    def as_dict(self) -> dict:
        return {
            "rule": self.rule,
            "path": self.path,
            "symbol": self.symbol,
            "ordinal": self.ordinal,
            "detail": self.detail,
            "key": self.key,
        }


@dataclass
class DriftReport:
    """Result of one detector run over one root."""

    detector: str
    root: str
    findings: list[Finding] = field(default_factory=list)

    def add(self, *args, **kwargs) -> None:
        self.findings.append(Finding(*args, **kwargs))

    def unreadable(self, rel: str, reason: str) -> None:
        """Record a file the detector could not process.

        Emitted as a finding on purpose: an unparseable file is an unmeasured
        file, and an unmeasured file is exactly where a defect hides.
        """
        finding = Finding(UNPARSEABLE, rel, detail=reason)
        if not any(existing.key == finding.key for existing in self.unparseable):
            self.findings.append(finding)

    @property
    def scan_complete(self) -> bool:
        return not self.unparseable

    @property
    def keys(self) -> set[str]:
        return {f.key for f in self.findings}

    @property
    def unparseable(self) -> list[Finding]:
        return [f for f in self.findings if f.rule == UNPARSEABLE]

    def by_rule(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for f in self.findings:
            counts[f.rule] = counts.get(f.rule, 0) + 1
        return dict(sorted(counts.items()))


# --------------------------------------------------------------------------
# Reading
# --------------------------------------------------------------------------


def _reject_json_constant(value: str):
    raise ValueError("Nonstandard JSON numeric constant")


def read_text(
    path: Path,
    report: DriftReport,
    rel: str,
    *,
    max_bytes: int = MAX_INPUT_BYTES,
) -> str | None:
    """Decode a source file, reporting rather than skipping on failure.

    Several ``Common.Fabric`` C# files in this repository are not valid UTF-8.
    ``errors="replace"`` would hide that; the two-step here keeps byte-exact
    latin-1 as the fallback so ASCII patterns still match, and records that the
    file needed it.

    The byte limit applies only after caller exclusions. Read at most one byte
    past the limit, including when a file grows after stat, and never scan a
    truncated prefix as if it were the complete file.
    """
    try:
        if path.stat().st_size > max_bytes:
            report.unreadable(rel, f"oversize: exceeds {max_bytes} byte scan limit")
            return None
        with path.open("rb") as stream:
            raw = stream.read(max_bytes + 1)
    except (OSError, OverflowError) as exc:
        report.unreadable(rel, f"unreadable: {exc.__class__.__name__}")
        return None
    if len(raw) > max_bytes:
        report.unreadable(rel, f"oversize: exceeds {max_bytes} byte scan limit")
        return None
    if raw.startswith((b"\xff\xfe\x00\x00", b"\x00\x00\xfe\xff")):
        encoding = "utf-32"
    elif raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        encoding = "utf-16"
    else:
        encoding = "utf-8-sig"
    if path.suffix.lower() == ".py" and encoding != "utf-8-sig":
        report.unreadable(rel, f"unsupported Python source encoding: {encoding}")
        return None
    try:
        text = raw.decode(encoding)
    except UnicodeDecodeError:
        if encoding != "utf-8-sig":
            report.unreadable(rel, f"invalid {encoding} text")
            return None
        report.unreadable(rel, "not valid utf-8; scanned as latin-1")
        text = raw.decode("latin-1")
    if "\x00" in text:
        report.unreadable(rel, "binary content in a text-suffixed file")
        return None
    if path.suffix.lower() == ".json":
        try:
            if rel in NDJSON_INPUTS:
                records = 0
                for line in text.splitlines():
                    if not line.strip():
                        continue
                    if not isinstance(
                        json.loads(line, parse_constant=_reject_json_constant), dict
                    ):
                        raise ValueError("NDJSON record must be an object")
                    records += 1
                if not records:
                    raise ValueError("NDJSON input is empty")
            else:
                json.loads(text, parse_constant=_reject_json_constant)
        except (ValueError, RecursionError):
            report.unreadable(rel, "invalid JSON syntax")
    return text


def parse_python(source: str, path: Path, report: DriftReport, rel: str):
    """Parse Python source, emitting UNPARSEABLE rather than returning nothing."""
    try:
        with warnings.catch_warnings():
            # Scanned files contain bad escapes of their own; their warnings are
            # not this detector's output.
            warnings.simplefilter("ignore", SyntaxWarning)
            return ast.parse(source)
    except (SyntaxError, ValueError, RecursionError) as exc:
        report.unreadable(rel, f"python parse failed: {exc.__class__.__name__}")
        return None


_FUNC = (ast.FunctionDef, ast.AsyncFunctionDef)


def own_nodes(fn: ast.AST) -> Iterator[ast.AST]:
    """Nodes belonging to ``fn`` itself: its body, not its decorators, and not
    functions nested inside it.

    Decorators are excluded because a route decorator is not handler work — a
    handler that only evaluates ``@app.get("/healthz")`` has still checked
    nothing.
    """
    seed = getattr(fn, "body", None)
    stack = list(seed) if seed is not None else list(ast.iter_child_nodes(fn))
    while stack:
        node = stack.pop()
        if isinstance(node, _FUNC):
            continue
        yield node
        stack.extend(ast.iter_child_nodes(node))


_YAML_DOC_SPLIT = re.compile(r"^---\s*$", re.M)


def yaml_documents(text: str) -> list[tuple[int, str]]:
    """Split a multi-document YAML file, keeping each document's line offset.

    A real YAML parse is avoided deliberately: Helm templates are not valid YAML
    until rendered, and a parser that refuses them would blind the detector to
    every templated manifest in the estate.
    """
    docs: list[tuple[int, str]] = []
    offset = 0
    for chunk in _YAML_DOC_SPLIT.split(text):
        docs.append((offset, chunk))
        offset += chunk.count("\n") + 1
    return docs


_TOP_KEY = re.compile(r"^([A-Za-z_][A-Za-z0-9_.\-]*):\s*(.*)$")


def yaml_scalar(doc: str, key: str) -> str | None:
    """Value of a top-level scalar key, or None. Tolerates Helm templating."""
    for line in doc.splitlines():
        m = _TOP_KEY.match(line)
        if m and m.group(1) == key:
            value = m.group(2).strip().strip("'\"")
            return value or None
    return None


def metadata_name(doc: str) -> str | None:
    """``metadata.name`` of a Kubernetes document, or None when templated."""
    in_metadata = False
    for line in doc.splitlines():
        if _TOP_KEY.match(line):
            in_metadata = line.startswith("metadata:")
            continue
        if not in_metadata:
            continue
        m = re.match(r"^\s{1,4}name:\s*(.+?)\s*$", line)
        if m:
            value = m.group(1).strip().strip("'\"")
            return value or None
    return None


# --------------------------------------------------------------------------
# Baseline ratchet
# --------------------------------------------------------------------------


def baseline_path(detector: str) -> Path:
    return BASELINE_DIR / f"{detector}.txt"


def read_baseline(detector: str) -> set[str] | None:
    """Baseline keys, or None when the file is absent.

    None is distinct from empty: an absent baseline is a broken installation and
    must fail, not be treated as a clean slate.
    """
    path = baseline_path(detector)
    if not path.exists():
        return None
    return {
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    }


def write_baseline(detector: str, keys: Iterable[str], *, header: str = "") -> Path:
    path = baseline_path(detector)
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        f"# {detector} drift baseline — accepted pre-existing findings.",
        "# This file may only SHRINK. A new key fails CI; a key here that no",
        "# longer matches also fails, so the list cannot silently rot.",
    ]
    if header:
        lines.append(f"# {header}")
    lines.append("")
    lines.extend(sorted(set(keys)))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return path


def ratchet(
    report: DriftReport, baseline: set[str] | None
) -> tuple[list[str], list[str]]:
    """Return ``(new, stale)`` keys; incomplete scans cannot prove keys stale."""
    if baseline is None:
        return sorted(report.keys), []
    found = report.keys
    return sorted(found - baseline), (
        sorted(baseline - found) if report.scan_complete else []
    )


# --------------------------------------------------------------------------
# Evidence + CLI
# --------------------------------------------------------------------------


def evidence(
    report: DriftReport,
    new: Sequence[str],
    stale: Sequence[str],
    *,
    baseline_present: bool,
    correlation_id: str,
) -> dict:
    severity = "LOW"
    if stale:
        severity = "MEDIUM"
    if new or not baseline_present or not report.scan_complete:
        severity = "HIGH"
    return {
        "source": f"drift/{report.detector}",
        "eventType": "drift.scan.completed",
        "correlationId": correlation_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "severity": severity,
        "detector": report.detector,
        "root": report.root,
        "baselinePresent": baseline_present,
        "scanComplete": report.scan_complete,
        "findingCount": len(report.findings),
        "unparseableCount": len(report.unparseable),
        "byRule": report.by_rule(),
        "newCount": len(new),
        "new": list(new),
        "staleCount": len(stale),
        "stale": list(stale),
        "findings": [f.as_dict() for f in sorted(report.findings, key=lambda f: f.key)],
    }


ScanFn = Callable[[Path], DriftReport]


def run_cli(detector: str, scan: ScanFn, argv: Sequence[str] | None = None) -> int:
    """Read-only CLI wrapper. Mutates nothing but its own baseline file."""
    parser = argparse.ArgumentParser(description=f"KoreNet {detector} drift detector")
    parser.add_argument("--root", default=str(REPO_ROOT), help="tree to scan")
    parser.add_argument("--json", dest="json_out", help="write evidence JSON here")
    parser.add_argument(
        "--update-baseline",
        action="store_true",
        help="rewrite the baseline from this scan (review the diff — it may only shrink)",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)
    correlation_id = os.environ.get("DRIFT_CORRELATION_ID") or str(uuid.uuid4())

    try:
        report = scan(Path(args.root).resolve())
    except Exception as exc:  # noqa: BLE001 — a crashed detector must not read as clean
        print(
            json.dumps(
                {
                    "source": f"drift/{detector}",
                    "eventType": "drift.scan.failed",
                    "correlationId": correlation_id,
                    "severity": "CRITICAL",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "error": f"{exc.__class__.__name__}: {exc}",
                }
            ),
            file=sys.stderr,
        )
        return EXIT_ERROR

    if args.update_baseline and report.scan_complete:
        path = write_baseline(detector, report.keys)
        print(f"wrote {path} ({len(report.keys)} keys)")
        return EXIT_CLEAN

    baseline = read_baseline(detector)
    new, stale = ratchet(report, baseline)
    payload = evidence(
        report,
        new,
        stale,
        baseline_present=baseline is not None,
        correlation_id=correlation_id,
    )

    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(payload, indent=2), encoding="utf-8", newline="\n")

    print(json.dumps({k: v for k, v in payload.items() if k != "findings"}, indent=2))

    if not report.scan_complete:
        print(
            "\nFAIL: incomplete scan; baseline acceptance cannot make it clean.",
            file=sys.stderr,
        )
        return EXIT_DRIFT
    if baseline is None:
        print(
            f"\nFAIL: no baseline at {baseline_path(detector)} — fail-closed.",
            file=sys.stderr,
        )
        return EXIT_DRIFT
    if new:
        print(f"\nFAIL: {len(new)} new {detector} drift finding(s):", file=sys.stderr)
        for key in new:
            print(f"  {key}", file=sys.stderr)
        return EXIT_DRIFT
    if stale:
        print(
            f"\nFAIL: {len(stale)} stale baseline entr(ies) — remove them:",
            file=sys.stderr,
        )
        for key in stale:
            print(f"  {key}", file=sys.stderr)
        return EXIT_DRIFT
    return EXIT_CLEAN
