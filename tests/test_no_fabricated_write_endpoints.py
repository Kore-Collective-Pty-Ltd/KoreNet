"""Regression guard for G-P0-016 — fabricated write endpoints.

A write endpoint that returns ``EXECUTED``, ``SETTLED`` or ``ISSUED`` without
calling anything is indistinguishable, downstream, from an operation that really
happened. The worst variant minted an ``0x``-prefixed transaction hash and an
escrow contract address inside a *verification* portal.

Three independent checks, each with a baseline that may only decrease:

1. The repo-wide AST audit (``Scripts/audit_fabricated_write_endpoints.py``)
   must find no handler returning a success shape with no downstream call, and
   must not silently skip a file — a skipped file is a hole in the audit, not a
   pass.
2. No write handler in the affected portals may mint an identifier shaped like a
   transaction hash, settlement reference or contract address.
3. The specific routes named in G-P0-016 must be fail-closed.
"""

from __future__ import annotations

import ast
import importlib.util
import re
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
AUDIT_SCRIPT = REPO_ROOT / "Scripts" / "audit_fabricated_write_endpoints.py"
GUARD_MODULE = REPO_ROOT / "services" / "shared" / "fabricated_write_guard.py"

# Baselines may only decrease. Raising either is a regression, not a fix.
FABRICATED_WRITE_ENDPOINT_BASELINE = 0
MINTED_IDENTIFIER_BASELINE = 0

PORTAL_FILES = (
    Path("services/superadmin-dashboard/app.py"),
    Path("services/verification-portal/app.py"),
    Path("services/command-dashboard/app.py"),
)

# Routes G-P0-016 named explicitly. Each must be fail-closed, not synthesised.
FAIL_CLOSED_ROUTES = {
    "services/superadmin-dashboard/app.py": [
        "/api/v1/payments/initiate",
        "/api/v1/cards/issue",
        "/api/v1/crypto/trade",
    ],
    "services/verification-portal/app.py": [
        "/api/ai/persona/<persona>",
        "/api/action/<action>",
        "/api/orchestrate/transaction",
        "/api/orchestrate/validate",
        "/api/transfer/crypto",
        "/api/transfer/payment",
        "/api/trace/deep-root",
        "/api/trace/hummingbird",
        "/api/trace/sniff",
        "/api/trace/downstream",
        "/api/transaction/clone",
        "/api/orchestrate/cross-level",
    ],
    "services/command-dashboard/app.py": [
        "/api/v1/ops/trace",
        "/api/v1/ops/transaction",
        "/api/v1/ops/settle",
        "/api/v1/ops/escrow",
        "/api/v1/ops/deploy",
    ],
}

# Routes G-P0-016 named that have since been wired to a real backend (#8224).
# They must forward to that backend and return its answer verbatim, never a
# locally synthesised result.
UPSTREAM_PROXY_ROUTES = {
    "/api/v1/ops/reconcile": (
        "services/command-dashboard/operations.py",
        "/api/koreledger/reconcile",
    ),
}

# Verify routes G-P0-016 named that have since been wired to real evidence
# adapters in services/verification-portal/external_verifiers.py — a live EVM
# JSON-RPC receipt lookup and the KoreCert register. They are no longer
# refusals, so they are held to a stricter contract than the guard: the
# handler must surface only what the verifier returned, fail closed with
# 503/502 when the evidence source is unavailable or broken, and never mint
# transaction hashes, confirmations or certificate fields of its own.
WIRED_VERIFIER_ROUTES = {
    "/api/verify/blockchain": "verify_blockchain_transaction",
    "/api/verify/certificate": "verify_korecert_certificate",
}
VERIFIER_PORTAL = "services/verification-portal/app.py"

WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}

# Prefixes that make a minted value look like a real financial artefact.
ARTEFACT_PREFIX = re.compile(
    r"(0x|KORE-TXN-|KORE-CRD-|TRD-|ESC-|LICK-|RECON-|ORCH-|CLONE-|DEV-|TXN-|UETR-)",
    re.IGNORECASE,
)
RANDOM_SOURCE = re.compile(
    r"\b(uuid4|urandom|token_hex|token_urlsafe|hexdigest|randint|randrange|choice)\b"
)


def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader, f"cannot load {path}"
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def audit():
    """The production audit module, rooted at the repository under test."""
    assert AUDIT_SCRIPT.is_file(), f"audit script missing: {AUDIT_SCRIPT}"
    module = _load_module(AUDIT_SCRIPT, "_g_p0_016_audit")
    # ROOT is derived from sys.argv at import time, which under pytest is a test
    # path. Without this the audit walks the wrong tree and reports a false pass.
    module.ROOT = REPO_ROOT
    module.SKIPPED.clear()
    return module


def _parse(path: Path) -> tuple[ast.Module, list[str]]:
    # utf-8-sig: services/superadmin-dashboard/app.py carries a BOM, and a BOM
    # makes ast.parse raise on U+FEFF — silently dropping the file G-P0-016
    # cares about most.
    source = path.read_text(encoding="utf-8-sig")
    return ast.parse(source), source.splitlines()


def _write_handlers(module: ast.Module, audit_mod):
    for node in ast.walk(module):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for decorator in node.decorator_list:
            methods = audit_mod.route_methods(decorator)
            if methods & WRITE_METHODS:
                yield node, audit_mod.route_path(decorator)
                break


def test_portal_sources_parse_with_bom(audit):
    """A BOM must not remove a file from the audit's reach."""
    for rel in PORTAL_FILES:
        path = REPO_ROOT / rel
        assert path.is_file(), f"in-scope file missing: {rel}"
        _parse(path)  # raises if the BOM is mishandled


def test_audit_skips_nothing(audit):
    """A skipped file is an unmeasured file, which is not a pass."""
    findings = []
    for scan_dir in audit.SCAN_DIRS:
        base = REPO_ROOT / scan_dir
        if not base.is_dir():
            continue
        for path in base.rglob("*.py"):
            if any(p in {"node_modules", "__pycache__", ".venv"} for p in path.parts):
                continue
            findings.extend(audit.audit_file(path))
    assert audit.SKIPPED == [], f"audit could not read/parse: {audit.SKIPPED}"


def test_no_fabricated_write_endpoints(audit):
    """Repo-wide: no write handler returns a success shape with no backend call."""
    findings = []
    for scan_dir in audit.SCAN_DIRS:
        base = REPO_ROOT / scan_dir
        if not base.is_dir():
            continue
        for path in base.rglob("*.py"):
            if any(p in {"node_modules", "__pycache__", ".venv"} for p in path.parts):
                continue
            findings.extend(audit.audit_file(path))

    detail = "\n".join(
        f"  {f['file']}:{f['line']} {f['route']} claims {f['claims']}"
        f"{' MINTS-ID' if f['fabricatesId'] else ''}"
        for f in findings
    )
    assert len(findings) <= FABRICATED_WRITE_ENDPOINT_BASELINE, (
        f"{len(findings)} fabricated write endpoint(s); baseline is "
        f"{FABRICATED_WRITE_ENDPOINT_BASELINE} and may only decrease:\n{detail}"
    )


def test_write_handlers_mint_no_financial_identifiers(audit):
    """No write handler may synthesise a value shaped like a real artefact.

    A ``0x``-prefixed hex string or an ``ESC-``/``LICK-`` reference built from
    ``uuid4`` is what an evidence pack or a reconciliation later gets built on.
    """
    offenders: list[str] = []
    for rel in PORTAL_FILES:
        tree, lines = _parse(REPO_ROOT / rel)
        for node, route in _write_handlers(tree, audit):
            body = "\n".join(
                lines[node.lineno - 1 : getattr(node, "end_lineno", node.lineno)]
            )
            for literal in ast.walk(node):
                if not isinstance(literal, ast.JoinedStr):
                    continue
                text = "".join(
                    v.value for v in literal.values if isinstance(v, ast.Constant)
                )
                interpolated = "".join(
                    ast.unparse(v)
                    for v in literal.values
                    if isinstance(v, ast.FormattedValue)
                )
                if ARTEFACT_PREFIX.match(text.strip()) and RANDOM_SOURCE.search(
                    interpolated
                ):
                    offenders.append(
                        f"  {rel.as_posix()}:{literal.lineno} {route} mints {text!r}"
                    )
            del body

    assert len(offenders) <= MINTED_IDENTIFIER_BASELINE, (
        f"{len(offenders)} minted financial identifier(s); baseline is "
        f"{MINTED_IDENTIFIER_BASELINE} and may only decrease:\n" + "\n".join(offenders)
    )


def test_named_routes_are_fail_closed(audit):
    """The routes G-P0-016 named must refuse, not synthesise."""
    missing: list[str] = []
    unguarded: list[str] = []

    for rel, routes in FAIL_CLOSED_ROUTES.items():
        tree, lines = _parse(REPO_ROOT / rel)
        found = {}
        for node, route in _write_handlers(tree, audit):
            body = "\n".join(
                lines[node.lineno - 1 : getattr(node, "end_lineno", node.lineno)]
            )
            found[route] = body
        for route in routes:
            if route not in found:
                missing.append(f"{rel}:{route}")
            elif "unimplemented_write" not in found[route]:
                unguarded.append(f"{rel}:{route}")

    assert not missing, f"route(s) disappeared rather than being fixed: {missing}"
    assert not unguarded, f"route(s) no longer fail-closed: {unguarded}"


def test_guard_returns_a_refusal_not_a_success():
    """The shared guard must answer with a server-side failure and a reason."""
    guard = _load_module(GUARD_MODULE, "_g_p0_016_guard")
    payload, status = guard.unimplemented_write(
        "payment.initiate", "KoreRouter", previously="ACCEPTED with a minted id"
    )
    assert status >= 500, f"guard must fail closed, got HTTP {status}"
    assert payload["status"] == "NOT_IMPLEMENTED"
    assert payload["error"] == "no_backend_integration"
    assert payload["requiredBackend"] == "KoreRouter"
    assert "previouslyAsserted" in payload

    with pytest.raises(ValueError):
        guard.unimplemented_write("", "KoreRouter")


@pytest.mark.parametrize("orchestrator_enabled", [False, True])
@pytest.mark.parametrize(
    "portal,route",
    [
        (portal, route)
        for portal, routes in FAIL_CLOSED_ROUTES.items()
        if portal != "services/superadmin-dashboard/app.py"
        for route in routes
    ],
)
def test_portal_refusal_handlers_execute_without_backends(
    audit, portal, route, orchestrator_enabled
):
    """Execute only the handler AST, never portal startup or network integrations."""
    tree, _ = _parse(REPO_ROOT / portal)
    handlers = [node for node, path in _write_handlers(tree, audit) if path == route]
    assert len(handlers) == 1, f"expected exactly one handler for {portal}:{route}"
    handler = handlers[0]
    handler.decorator_list = []
    guard = _load_module(GUARD_MODULE, "_g_p0_016_handler_guard")
    namespace = {
        "__builtins__": {},
        "jsonify": lambda payload: payload,
        "unimplemented_write": guard.unimplemented_write,
        "ORCHESTRATOR_ENABLED": orchestrator_enabled,
    }
    isolated = ast.Module(body=[handler], type_ignores=[])
    exec(compile(isolated, str(REPO_ROOT / portal), "exec"), namespace)
    arguments = (
        [
            "settlement-expert",
            "compliance-officer",
            "blockchain-analyst",
            "risk-manager",
            "operations-lead",
            "fraud-detective",
            "unknown",
        ]
        if "<persona>" in route
        else (
            ["release-escrow", "force-settlement", "compliance-check"]
            if "<action>" in route
            else [None]
        )
    )
    for argument in arguments:
        payload, status = (
            namespace[handler.name](argument)
            if argument is not None
            else namespace[handler.name]()
        )
        assert status == 501
        assert payload["status"] == "NOT_IMPLEMENTED"
        assert payload["error"] == "no_backend_integration"
        assert payload["requiredBackend"]
        assert payload.get("success") is not True
        assert payload.get("valid") is not True
        assert not {
            "transaction_id",
            "transaction_hash",
            "uetr",
            "contract_address",
            "lick_signature",
            "validation_results",
            "predictions",
            "confidence",
            "risk_score",
            "validations",
            "modules_executed",
            "ai_insights",
        }.intersection(payload)


@pytest.mark.parametrize("route", sorted(UPSTREAM_PROXY_ROUTES))
def test_proxied_routes_return_only_the_upstream_answer(audit, route):
    """A route moved off the refusal guard must be a pure upstream pass-through."""
    rel, upstream = UPSTREAM_PROXY_ROUTES[route]
    tree, _ = _parse(REPO_ROOT / rel)
    handlers = [node for node, path in _write_handlers(tree, audit) if path == route]
    assert len(handlers) == 1, f"expected exactly one handler for {rel}:{route}"
    handler = handlers[0]
    handler.decorator_list = []

    calls = []
    sentinel = object()

    class _Request:
        @staticmethod
        def get_json(silent=False):
            return {"scope": "CORE:KORE"}

    def proxy_json(method, path, body=None, **_):
        calls.append((method, path, body))
        return sentinel

    namespace = {
        "__builtins__": {"str": str},
        "request": _Request,
        "proxy_json": proxy_json,
        "Response": object,
    }
    isolated = ast.Module(body=[handler], type_ignores=[])
    exec(compile(isolated, str(REPO_ROOT / rel), "exec"), namespace)

    assert namespace[handler.name]() is sentinel
    assert calls == [
        ("POST", upstream, {"sourceLedger": "CORE", "targetLedger": "KORE"})
    ]

    # The dashboard's synthetic-ops refusal must exempt only this exact path.
    app_source = (REPO_ROOT / "services/command-dashboard/app.py").read_text(
        encoding="utf-8-sig"
    )
    assert f'request.path != "{route}"' in app_source


def _verify_handler_node(audit, route):
    tree, _ = _parse(REPO_ROOT / VERIFIER_PORTAL)
    handlers = [node for node, path in _write_handlers(tree, audit) if path == route]
    assert len(handlers) == 1, f"expected exactly one handler for {VERIFIER_PORTAL}:{route}"
    handler = handlers[0]
    handler.decorator_list = []
    return handler


def _exec_verify_handler(audit, route, verifier_fn):
    """Execute one wired verify handler with a stubbed external_verifiers module.

    The verifier is the only source of truth the handler may consult; the stub
    records the call and returns/raises exactly what the test scenario needs.
    """
    import types

    handler = _verify_handler_node(audit, route)
    verifier_name = WIRED_VERIFIER_ROUTES[route]

    class VerificationSourceUnavailable(RuntimeError):
        pass

    class VerificationSourceError(RuntimeError):
        pass

    fake = types.ModuleType("external_verifiers")
    fake.VerificationSourceUnavailable = VerificationSourceUnavailable
    fake.VerificationSourceError = VerificationSourceError
    setattr(fake, verifier_name, verifier_fn)

    class _Request:
        @staticmethod
        def get_json(silent=False):
            return {
                "hash": "0x" + "ab" * 32,
                "network": "ethereum",
                "anchor": None,
                "cert_id": "KC-1",
                "cert_type": "diploma",
                "signature": "sig",
            }

    namespace = {
        "__builtins__": {"__import__": __import__, "str": str},
        "request": _Request,
        "jsonify": lambda payload: payload,
    }
    isolated = ast.Module(body=[handler], type_ignores=[])
    exec(compile(isolated, str(REPO_ROOT / VERIFIER_PORTAL), "exec"), namespace)

    import sys as _sys

    token = object()
    prior = _sys.modules.get("external_verifiers", token)
    _sys.modules["external_verifiers"] = fake
    try:
        outcome = namespace[handler.name]()
    finally:
        if prior is token:
            _sys.modules.pop("external_verifiers", None)
        else:
            _sys.modules["external_verifiers"] = prior

    if isinstance(outcome, tuple):
        return outcome[0], outcome[1]
    return outcome, 200


# Fields no verify handler may ever invent on its own.
_MINTED_VERIFY_FIELDS = {
    "transaction_hash",
    "contract_address",
    "block_number",
    "confirmations",
    "uetr",
    "lick_signature",
}


@pytest.mark.parametrize("route", sorted(WIRED_VERIFIER_ROUTES))
def test_wired_verify_routes_fail_closed_when_verifier_unavailable(audit, route):
    """No configured evidence source must surface as 503, never as a result."""

    def verifier(**_kwargs):
        import sys as _sys

        raise _sys.modules["external_verifiers"].VerificationSourceUnavailable(
            "no endpoint configured"
        )

    payload, status = _exec_verify_handler(audit, route, verifier)
    assert status == 503, f"{route} must fail closed with 503, got {status}"
    assert payload.get("valid") is not True
    assert payload.get("success") is not True
    assert not _MINTED_VERIFY_FIELDS.intersection(payload), (
        f"{route} invented evidence fields with no verifier configured"
    )


@pytest.mark.parametrize("route", sorted(WIRED_VERIFIER_ROUTES))
def test_wired_verify_routes_fail_closed_when_verifier_errors(audit, route):
    """A broken evidence source must surface as 502, never as a result."""

    def verifier(**_kwargs):
        import sys as _sys

        raise _sys.modules["external_verifiers"].VerificationSourceError(
            "upstream unreachable"
        )

    payload, status = _exec_verify_handler(audit, route, verifier)
    assert status == 502, f"{route} must fail closed with 502, got {status}"
    assert payload.get("valid") is not True
    assert payload.get("success") is not True
    assert not _MINTED_VERIFY_FIELDS.intersection(payload)


@pytest.mark.parametrize("route", sorted(WIRED_VERIFIER_ROUTES))
def test_wired_verify_routes_return_only_verifier_evidence(audit, route):
    """The handler must pass the verifier's answer through, not embellish it."""
    evidence = {
        "valid": True,
        "status": "confirmed-by-upstream",
        "detail": "sentinel-evidence-payload",
    }

    def verifier(**_kwargs):
        return dict(evidence)

    payload, status = _exec_verify_handler(audit, route, verifier)
    assert status == 200
    for key, value in evidence.items():
        assert payload.get(key) == value, (
            f"{route} must return the verifier's {key} verbatim"
        )
    # Nothing the verifier did not produce may appear, beyond echoing the
    # caller-supplied certificate category on the certificate route.
    echo = {"cert_type"} if route == "/api/verify/certificate" else set()
    extra = set(payload) - set(evidence) - echo
    assert not extra, f"{route} added fields the verifier did not return: {extra}"
