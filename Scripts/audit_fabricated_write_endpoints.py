"""Audit portal/dashboard write endpoints that fabricate success.

Flags POST/PUT/PATCH handlers that return a success-shaped payload without any
outbound call to a backend (no requests/httpx/aiohttp/urllib/grpc/db write).
Read-only: prints findings, changes nothing.
"""

from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCAN_DIRS = ["services", "api", "apps", "portals"]

WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
SUCCESS_TOKENS = re.compile(
    r"\b(EXECUTED|ACCEPTED|ISSUED|COMPLETED|SUCCESS|SETTLED|CONFIRMED|APPROVED|SENT|CREATED|INITIATED"
    r"|RECONCILED|MATCHED|ANCHORED|POSTED|RELEASED|DELIVERED|CLEARED|VALIDATED|AUTHORIZED|FUNDED)\b"
)
FABRICATION = re.compile(r"\b(os\.urandom|uuid4\(\)|random\.|secrets\.token)")

# Calls that do NOT constitute doing real work — pure construction/formatting.
INERT_CALLS = {
    "jsonify",
    "dict",
    "list",
    "str",
    "int",
    "float",
    "bool",
    "len",
    "hex",
    "upper",
    "lower",
    "strip",
    "get",
    "format",
    "join",
    "append",
    "isoformat",
    "now",
    "utcnow",
    "timestamp",
    "uuid4",
    "urandom",
    "token_hex",
    "sorted",
    "JSONResponse",
    "Response",
    "print",
    "getattr",
    "setattr",
    "isinstance",
    "range",
    "enumerate",
    "zip",
    "min",
    "max",
    "sum",
    "round",
    "abs",
    "any",
    "all",
    # Request-body accessors: reading input is not doing work.
    "get_json",
    "get_data",
    "json",
    "dumps",
    "loads",
    "model_dump",
    "dict_",
    "replace",
    "split",
    "startswith",
    "endswith",
    "title",
    "capitalize",
    # Local computation. Hashing a request and returning the digest as a
    # "signature" is fabrication, not work, so these must not count as a call.
    "sha256",
    "sha1",
    "sha512",
    "md5",
    "blake2b",
    "new",
    "digest",
    "hexdigest",
    "encode",
    "decode",
    "b64encode",
    "b64decode",
    "hmac",
    "compare_digest",
    "uuid1",
    "uuid5",
    "randint",
    "choice",
    "random",
    "uniform",
    "sample",
    "shuffle",
    "time",
    "monotonic",
    "strftime",
    "strptime",
    "fromisoformat",
    "timedelta",
    "items",
    "keys",
    "values",
    "update",
    "pop",
    "copy",
    "extend",
    "count",
    "index",
    "set",
    "tuple",
    "type",
    "repr",
    "ord",
    "chr",
    "map",
    "filter",
    "reversed",
    "Decimal",
    "ljust",
    "rjust",
    "zfill",
    "lstrip",
    "rstrip",
    "splitlines",
}


def _callee_name(node: ast.Call) -> str:
    func = node.func
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return ""


def does_real_work(func_node: ast.AST) -> bool:
    """True if the handler awaits anything or calls a non-inert function.

    Decorators are excluded — the route decorator is not handler work.
    """
    body = getattr(func_node, "body", [])
    for stmt in body:
        for sub in ast.walk(stmt):
            if isinstance(sub, (ast.Await, ast.AsyncWith, ast.With)):
                return True
            if isinstance(sub, ast.Call):
                name = _callee_name(sub)
                if name and name not in INERT_CALLS:
                    return True
    return False


def route_methods(decorator: ast.expr) -> set[str]:
    """Extract HTTP methods from a Flask/FastAPI route decorator."""
    if not isinstance(decorator, ast.Call):
        return set()
    func = decorator.func
    name = ""
    if isinstance(func, ast.Attribute):
        name = func.attr
    if name in {"post", "put", "patch", "delete"}:
        return {name.upper()}
    methods: set[str] = set()
    for kw in decorator.keywords:
        if kw.arg == "methods":
            try:
                for elt in ast.literal_eval(kw.value):
                    methods.add(str(elt).upper())
            except (ValueError, SyntaxError):
                pass
    return methods


def route_path(decorator: ast.expr) -> str:
    if isinstance(decorator, ast.Call) and decorator.args:
        try:
            return str(ast.literal_eval(decorator.args[0]))
        except (ValueError, SyntaxError):
            return "<dynamic>"
    return "<none>"


SKIPPED: list[str] = []


def audit_file(path: Path) -> list[dict]:
    try:
        # utf-8-sig strips a BOM; a BOM makes ast.parse fail and would silently
        # drop the file from the audit.
        source = path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError as exc:
        SKIPPED.append(f"{path}: unreadable: {exc}")
        return []
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        SKIPPED.append(f"{path}: unparseable line {exc.lineno}: {exc.msg}")
        return []

    lines = source.splitlines()
    findings: list[dict] = []

    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for decorator in node.decorator_list:
            methods = route_methods(decorator)
            if not (methods & WRITE_METHODS):
                continue

            start = node.lineno - 1
            end = getattr(node, "end_lineno", node.lineno)
            body = "\n".join(lines[start:end])

            if not SUCCESS_TOKENS.search(body):
                continue
            if does_real_work(node):
                continue

            findings.append(
                {
                    "file": str(path.relative_to(ROOT)),
                    "line": node.lineno,
                    "handler": node.name,
                    "methods": sorted(methods),
                    "route": route_path(decorator),
                    "fabricatesId": bool(FABRICATION.search(body)),
                    "claims": sorted(set(SUCCESS_TOKENS.findall(body))),
                }
            )
            break

    return findings


def main() -> int:
    global ROOT
    import argparse

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("root", nargs="?", default=str(ROOT))
    ap.add_argument(
        "--baseline",
        default=None,
        help='JSON file {"maxFindings": N}; exit 1 when count exceeds it. '
        "The baseline may only shrink — lowering it is the remediation path.",
    )
    args = ap.parse_args()

    ROOT = Path(args.root)

    all_findings: list[dict] = []
    for scan_dir in SCAN_DIRS:
        base = ROOT / scan_dir
        if not base.is_dir():
            continue
        for path in base.rglob("*.py"):
            if any(
                part in {"node_modules", "__pycache__", ".venv"} for part in path.parts
            ):
                continue
            all_findings.extend(audit_file(path))

    all_findings.sort(key=lambda f: (not f["fabricatesId"], f["file"], f["line"]))
    report = {
        "count": len(all_findings),
        "findings": all_findings,
        "skippedCount": len(SKIPPED),
        "skipped": SKIPPED,
    }
    print(json.dumps(report, indent=2))

    if args.baseline:
        baseline_path = Path(args.baseline)
        try:
            baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
            max_findings = int(baseline["maxFindings"])
        except Exception as exc:
            print(f"audit: FATAL: baseline unreadable: {exc}", file=sys.stderr)
            return 2
        if report["count"] > max_findings:
            print(
                f"audit: FAIL: {report['count']} findings exceed baseline "
                f"{max_findings} ({baseline_path})",
                file=sys.stderr,
            )
            return 1
        if report["count"] < max_findings:
            print(
                f"audit: NOTE: {report['count']} findings below baseline "
                f"{max_findings} — shrink the baseline to lock in the gain",
                file=sys.stderr,
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
