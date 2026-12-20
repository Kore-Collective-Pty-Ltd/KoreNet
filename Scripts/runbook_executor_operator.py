#!/usr/bin/env python3
"""Session operator helper for the mTLS-gated mcp-runbook-executor ingress.

Implements the environment contract documented in
deploy/k8s/mcp-runbook-executor/ingress-atomic-access-review.md:

    RUNBOOK_EXECUTOR_CLIENT_CERT_FILE  - client certificate PEM (leaf or chain)
    RUNBOOK_EXECUTOR_CLIENT_KEY_FILE   - matching client private key PEM
    RUNBOOK_EXECUTOR_CA_FILE           - CA bundle used to validate the server
    RUNBOOK_EXECUTOR_TOKEN_FILE        - file containing the bearer token

These are file PATHS, not credential values. The helper:

  * fails before connecting when any reference is missing, unreadable, empty,
    or when the certificate does not match the private key;
  * requires TLS 1.3, full server certificate validation and hostname checks;
  * never follows redirects;
  * restricts requests to the approved executor MCP endpoint
    (RUNBOOK_EXECUTOR_MCP_URL may only select http://localhost for development);
  * sends the bearer token from RUNBOOK_EXECUTOR_TOKEN_FILE as
    ``Authorization: Bearer <token>``.

Usage:
    python Scripts/runbook_executor_operator.py list
    python Scripts/runbook_executor_operator.py call <tool-name> '<json-args>'
    python Scripts/runbook_executor_operator.py call runbooks_listRegistered '{}'

Read-only tools (list, call of non-mutating tools) are the intended session
surface. State-changing calls still require the runbook confirmation phrase,
signed RS256 approval envelope and PNR preflight — this helper does not
weaken any of those gates.
"""

from __future__ import annotations

import json
import os
import ssl
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path

APPROVED_PRODUCTION_ENDPOINT = "https://mcp-runbook-executor.korenet.cloud/mcp"
LOCAL_DEV_ENDPOINT = "http://localhost:9094/mcp"

CREDENTIAL_SETTINGS = (
    "RUNBOOK_EXECUTOR_CLIENT_CERT_FILE",
    "RUNBOOK_EXECUTOR_CLIENT_KEY_FILE",
    "RUNBOOK_EXECUTOR_CA_FILE",
    "RUNBOOK_EXECUTOR_TOKEN_FILE",
)


class OperatorError(Exception):
    pass


def _resolve_endpoint() -> str:
    override = os.environ.get("RUNBOOK_EXECUTOR_MCP_URL", "").strip()
    if not override:
        return APPROVED_PRODUCTION_ENDPOINT
    if override in (APPROVED_PRODUCTION_ENDPOINT, LOCAL_DEV_ENDPOINT):
        return override
    if override.startswith("http://localhost") or override.startswith("http://127.0.0.1"):
        return override
    raise OperatorError(
        "RUNBOOK_EXECUTOR_MCP_URL must be the approved executor endpoint "
        f"({APPROVED_PRODUCTION_ENDPOINT}) or a localhost development endpoint"
    )


def _read_required(setting: str) -> Path:
    filename = os.environ.get(setting, "").strip()
    if not filename:
        raise OperatorError(f"Required executor credential file setting missing: {setting}")
    path = Path(filename)
    try:
        if not path.is_file():
            raise OperatorError(f"Unusable executor credential file setting: {setting}")
        content = path.read_bytes()
    except OSError:
        raise OperatorError(f"Unusable executor credential file setting: {setting}") from None
    text = content.decode("utf-8", "replace").strip()
    if not text:
        raise OperatorError(f"Unusable executor credential file setting: {setting}")
    if setting == "RUNBOOK_EXECUTOR_TOKEN_FILE":
        import re

        if not re.fullmatch(r"[A-Za-z0-9._~+/=-]+", text):
            raise OperatorError(f"Invalid executor credential file content: {setting}")
    return path


def _check_cert_key_pair(cert_path: Path, key_path: Path) -> None:
    from cryptography import x509
    from cryptography.hazmat.primitives import serialization

    try:
        cert = x509.load_pem_x509_certificates(cert_path.read_bytes())[0]
        key = serialization.load_pem_private_key(key_path.read_bytes(), password=None)
    except Exception:
        raise OperatorError(
            "Executor client certificate/key parsing failed"
        ) from None
    # Direct public-key comparison (works for RSA and EC).
    cert_pub = cert.public_key().public_bytes(
        serialization.Encoding.DER,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    key_pub = key.public_key().public_bytes(
        serialization.Encoding.DER,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    if cert_pub != key_pub:
        raise OperatorError("Executor client certificate/key do not match")


def _load_credentials() -> tuple[Path, Path, Path, str]:
    paths = {setting: _read_required(setting) for setting in CREDENTIAL_SETTINGS[:3]}
    _check_cert_key_pair(paths[CREDENTIAL_SETTINGS[0]], paths[CREDENTIAL_SETTINGS[1]])
    token = _read_required(CREDENTIAL_SETTINGS[3]).read_text(encoding="utf-8").strip()
    return (
        paths[CREDENTIAL_SETTINGS[0]],
        paths[CREDENTIAL_SETTINGS[1]],
        paths[CREDENTIAL_SETTINGS[2]],
        token,
    )


def _ssl_context(cert: Path, key: Path, ca: Path, endpoint: str) -> ssl.SSLContext:
    is_https = endpoint.startswith("https://")
    if is_https:
        ctx = ssl.create_default_context(ssl.Purpose.SERVER_AUTH)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_3
        ctx.load_verify_locations(cafile=str(ca))
        ctx.load_cert_chain(certfile=str(cert), keyfile=str(key))
        ctx.check_hostname = True
        ctx.verify_mode = ssl.CERT_REQUIRED
        return ctx
    # Localhost development only: plain HTTP, no TLS material required.
    return ssl.create_default_context()


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D102
        return None


def _post_json(url: str, payload: dict, headers: dict, timeout: int, ctx: ssl.SSLContext):
    opener = urllib.request.build_opener(
        urllib.request.HTTPSHandler(context=ctx), _NoRedirect()
    )
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            **headers,
        },
        method="POST",
    )
    try:
        resp = opener.open(req, timeout=timeout)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:2000]
        raise OperatorError(f"HTTP {exc.code} from executor endpoint: {detail}") from None
    raw = resp.read().decode("utf-8", "replace")
    return raw, resp.headers.get("mcp-session-id")


def _extract_json_payload(raw: str):
    text = raw.lstrip()
    if text.startswith("{") or text.startswith("["):
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
    # SSE framed response: take the last data: line carrying JSON.
    for line in reversed(raw.splitlines()):
        if line.startswith("data:"):
            data = line[5:].strip()
            if data and data != "[DONE]":
                try:
                    return json.loads(data)
                except json.JSONDecodeError:
                    continue
    raise OperatorError(f"Unparseable MCP response: {raw[:500]}")


def _rpc(method: str, params: dict | None, req_id: int, session_id: str | None) -> dict:
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "method": method,
        "params": params or {},
    }


def _notify(method: str) -> dict:
    return {"jsonrpc": "2.0", "method": method}


def run(tool: str, arguments: dict, timeout: int = 300) -> dict:
    endpoint = _resolve_endpoint()
    cert, key, ca, token = _load_credentials()
    ctx = _ssl_context(cert, key, ca, endpoint)
    headers = {"Authorization": f"Bearer {token}"}
    session_id: str | None = None

    # initialize
    init = _rpc(
        "initialize",
        {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": "runbook-operator-helper", "version": "1.0.0"},
        },
        1,
        session_id,
    )
    raw, session_id = _post_json(endpoint, init, headers, timeout, ctx)
    _extract_json_payload(raw)
    if session_id:
        headers["mcp-session-id"] = session_id

    # notifications/initialized
    try:
        _post_json(endpoint, _notify("notifications/initialized"), headers, timeout, ctx)
    except OperatorError:
        # Some endpoints answer 202 with no body; treat parse issues as fatal only
        # for actual JSON-RPC calls below.
        pass

    if tool == "list":
        method, params, req_id = "tools/list", {}, 2
    else:
        method, params, req_id = "tools/call", {"name": tool, "arguments": arguments}, 2

    raw, _ = _post_json(endpoint, _rpc(method, params, req_id, session_id), headers, timeout, ctx)
    return _extract_json_payload(raw)


def main() -> int:
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return 2
    command = args[0]
    try:
        if command == "list":
            result = run("list", {})
        elif command == "call":
            if len(args) < 2:
                raise OperatorError("call requires a tool name")
            tool_name = args[1]
            raw_args = args[2] if len(args) > 2 else "{}"
            try:
                arguments = json.loads(raw_args)
            except json.JSONDecodeError:
                raise OperatorError("tool arguments must be a JSON object") from None
            if not isinstance(arguments, dict):
                raise OperatorError("tool arguments must be a JSON object")
            result = run(tool_name, arguments)
        else:
            raise OperatorError(f"unknown command: {command}")
    except OperatorError as exc:
        print(json.dumps({"status": "ERROR", "error": str(exc)}))
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
