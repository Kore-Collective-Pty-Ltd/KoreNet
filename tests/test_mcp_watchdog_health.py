from __future__ import annotations

import json
import shutil
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "infra" / "mcp-watchdog" / "mcp-health.ps1"
PWSH = shutil.which("pwsh") or shutil.which("powershell")
pytestmark = pytest.mark.skipif(PWSH is None, reason="PowerShell is required")


def _ps_string(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _run(expressions: list[str]) -> list[object]:
    command = (
        "$ErrorActionPreference='Stop'; Set-StrictMode -Version Latest; "
        f". {_ps_string(str(HELPER))}; "
        f"$results = @({'; '.join(expressions)}); "
        "ConvertTo-Json -InputObject $results -Compress -Depth 10"
    )
    result = subprocess.run(
        [PWSH, "-NoProfile", "-Command", command],
        capture_output=True,
        text=True,
        check=False,
        timeout=45,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout.strip().splitlines()[-1])


@pytest.fixture
def http_server():
    routes: dict[str, tuple[int, str, str]] = {}
    requests: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            requests.append(self.path)
            status, content_type, body = routes.get(
                self.path, (404, "application/json", "{}")
            )
            data = body.encode()
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            if status == 302:
                self.send_header("Location", "/mcp")
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, _format: str, *args: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}", routes, requests
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _health_expr(base: str, health: str, mcp: str) -> str:
    return (
        "Test-McpHealth -Name 'test' "
        f"-HealthUrl {_ps_string(base + health if health else '')} "
        f"-McpUrl {_ps_string(base + mcp if mcp else '')} -TimeoutSeconds 2"
    )


def test_http_failures_do_not_fall_back_to_mcp(http_server) -> None:
    base, routes, requests = http_server
    statuses = [302, 400, 401, 403, 429, 500]
    routes["/mcp"] = (200, "application/json", "{}")
    for status in statuses:
        routes[f"/health-{status}"] = (status, "application/json", "{}")

    results = _run(
        [_health_expr(base, f"/health-{status}", "/mcp") for status in statuses]
    )

    for status, result in zip(statuses, results):
        assert result["Healthy"] is False
        assert result["StatusCode"] == status
        assert result["Reason"] == f"HTTP_{status}"
    assert requests == [f"/health-{status}" for status in statuses]


def test_health_body_must_not_declare_failure(http_server) -> None:
    base, routes, requests = http_server
    cases = [
        ("healthy", '{"status":"healthy"}', True, "OK"),
        ("unhealthy", '{"status":"unhealthy"}', False, "DECLARED_UNHEALTHY"),
        ("degraded", '{"status":"degraded"}', False, "DECLARED_UNHEALTHY"),
        ("not-ready", '{"ready":false}', False, "DECLARED_UNHEALTHY"),
        ("not-ok", '{"ok":false}', False, "DECLARED_UNHEALTHY"),
        ("invalid", "not-json", False, "INVALID_HEALTH_JSON"),
        ("scalar", '"healthy"', False, "INVALID_HEALTH_JSON"),
        ("array", '[{"status":"healthy"}]', False, "INVALID_HEALTH_JSON"),
        ("large", "x" * 65537, False, "HEALTH_RESPONSE_TOO_LARGE"),
    ]
    routes["/mcp"] = (200, "application/json", "{}")
    for name, body, _, _ in cases:
        routes[f"/{name}"] = (200, "application/json; charset=utf-8", body)

    results = _run([_health_expr(base, f"/{name}", "/mcp") for name, *_ in cases])

    for (_, _, expected, reason), result in zip(cases, results):
        assert result["Healthy"] is expected
        assert result["Reason"] == reason
    assert requests == [f"/{name}" for name, *_ in cases]


def test_html_health_response_is_not_a_healthy_service(http_server) -> None:
    base, routes, requests = http_server
    routes["/health"] = (200, "text/html; charset=utf-8", "<html>Sign in</html>")
    routes["/mcp"] = (200, "application/json", "{}")

    result = _run([_health_expr(base, "/health", "/mcp")])[0]

    assert result["Healthy"] is False
    assert result["Reason"] == "INVALID_HEALTH_CONTENT_TYPE"
    assert requests == ["/health"]


def test_missing_health_endpoint_uses_only_valid_mcp_response(http_server) -> None:
    base, routes, requests = http_server
    cases = [
        ("json", 200, "application/json", True, "OK"),
        ("sse", 200, "text/event-stream", True, "OK"),
        ("html", 200, "text/html", False, "INVALID_MCP_CONTENT_TYPE"),
        ("method", 405, "application/json", False, "HTTP_405"),
    ]
    for name, status, content_type, _, _ in cases:
        routes[f"/mcp-{name}"] = (status, content_type, "{}")

    results = _run(
        [_health_expr(base, "/missing", f"/mcp-{name}") for name, *_ in cases]
    )

    for (_, _, _, expected, reason), result in zip(cases, results):
        assert result["Healthy"] is expected
        assert result["Reason"] == reason
    assert requests == [
        item for name, *_ in cases for item in ("/missing", f"/mcp-{name}")
    ]


def test_unreachable_and_missing_endpoints_fail_closed() -> None:
    results = _run(
        [
            "Test-McpHealth -Name 'test' -HealthUrl '' -McpUrl '' -TimeoutSeconds 2",
            _health_expr("http://127.0.0.1:1", "/health", ""),
        ]
    )
    assert [result["Reason"] for result in results] == [
        "INVALID_CONFIGURATION",
        "CONNECTION_FAILED",
    ]
    assert all(result["Healthy"] is False for result in results)


def test_invalid_or_unavailable_client_certificate_fails_closed() -> None:
    results = _run(
        [
            "$env:KORENET_MCP_CLIENT_CERT_THUMBPRINT='invalid'; "
            + _health_expr("https://127.0.0.1:1", "/health", ""),
            "$env:KORENET_MCP_CLIENT_CERT_THUMBPRINT=('0' * 40); "
            + _health_expr("https://127.0.0.1:1", "/health", ""),
        ]
    )

    assert [result["Reason"] for result in results] == [
        "INVALID_CLIENT_CERTIFICATE",
        "CLIENT_CERTIFICATE_UNAVAILABLE",
    ]
    assert all(result["Healthy"] is False for result in results)


def test_only_loopback_endpoints_are_locally_restartable() -> None:
    cases = [
        (["http://127.0.0.1:9000/health", "http://localhost:9000/mcp"], True),
        (["http://[::1]:9000/health"], True),
        (["https://example.com/localhost"], False),
        (["http://localhost.example.com/health"], False),
        (["http://127.0.0.1:9000/health", "https://example.com/mcp"], False),
        ([], False),
    ]
    expressions = [
        f"Test-McpLocalEndpointSet -Urls @({','.join(_ps_string(url) for url in urls)})"
        for urls, _ in cases
    ]
    assert _run(expressions) == [expected for _, expected in cases]


def test_restart_budget_and_cooldown() -> None:
    cases = [
        (0, 0, False, "restart"),
        (1, 59, False, "cooldown"),
        (1, 60, False, "restart"),
        (2, 60, False, "escalate"),
        (2, 60, True, "exhausted"),
    ]
    expressions = [
        "Get-McpRestartDecision "
        f"-Attempts {attempts} -MaxAttempts 2 "
        "-LastRestartUtc ([datetime]'2026-01-01T00:00:00Z') "
        f"-NowUtc (([datetime]'2026-01-01T00:00:00Z').AddSeconds({seconds})) "
        f"-CooldownSeconds 60 -Escalated ${str(escalated).lower()}"
        for attempts, seconds, escalated, _ in cases
    ]
    assert _run(expressions) == [expected for _, _, _, expected in cases]
