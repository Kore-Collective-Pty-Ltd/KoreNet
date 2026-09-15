from __future__ import annotations

import importlib
import socket
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

FASTAPI_ROOT = Path(__file__).resolve().parents[1] / "api" / "fastapi"
if str(FASTAPI_ROOT) not in sys.path:
    sys.path.insert(0, str(FASTAPI_ROOT))

import korenet_api_proxy  # noqa: E402

from korenet_infrastructure.sovereign import gba_orchestrator  # noqa: E402
from korenet_infrastructure.sovereign import mass_activation  # noqa: E402


def _proxy_client(*, preserve_response: bool = False) -> TestClient:
    app = FastAPI()

    @app.api_route(
        "/proxy-check",
        methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    )
    async def proxy_check(request: Request) -> Any:
        return await korenet_api_proxy.proxy_to_korenet_api(
            request.method,
            "/api/v1/health",
            request,
            preserve_response=preserve_response,
        )

    return TestClient(app)


class _StubTeamsIntegration:
    @staticmethod
    def route_payment_error_to_teams(
        code: str, message: str, *, severity: str, metadata: dict[str, Any]
    ) -> dict[str, str]:
        return {"status": "SENT"}


@pytest.fixture(autouse=True)
def _stub_teams_integration(monkeypatch: pytest.MonkeyPatch) -> None:
    # Every proxy-failure path requires EventBus + Teams routing to succeed
    # before it will raise the intended HTTPException; stub both so tests
    # exercise that path instead of the internal "adapter missing" guards.
    # Tests that need to inspect what was published still override
    # _event_bus_publish themselves, which simply takes precedence.
    monkeypatch.setattr(
        korenet_api_proxy,
        "get_teams_graph_integration",
        lambda: _StubTeamsIntegration(),
    )
    monkeypatch.setattr(
        korenet_api_proxy,
        "_event_bus_publish",
        lambda topic, payload: None,
    )


def _allow_public_gateway(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KORENET_API_UPSTREAM", "https://gateway.example.test/root/")
    monkeypatch.setenv(
        "KORENET_API_UPSTREAM_ALLOWED_HOSTS",
        "gateway.example.test",
    )
    monkeypatch.delenv("KORENET_API_URL", raising=False)
    monkeypatch.setattr(
        korenet_api_proxy.socket,
        "getaddrinfo",
        lambda *args, **kwargs: [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", 443))
        ],
    )


def test_missing_endpoint_configuration_fails_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("KORENET_API_UPSTREAM", raising=False)
    monkeypatch.delenv("KORENET_API_URL", raising=False)
    monkeypatch.delenv("KORENET_API_UPSTREAM_ALLOWED_HOSTS", raising=False)
    published: list[tuple[str, dict[str, Any]]] = []
    monkeypatch.setattr(
        korenet_api_proxy,
        "_event_bus_publish",
        lambda topic, payload: published.append((topic, payload)),
    )

    response = _proxy_client().get(
        "/proxy-check",
        headers={"X-Correlation-Id": "corr-missing-upstream"},
    )

    assert response.status_code == 503
    detail = response.json()["detail"]
    assert detail["error"] == "KORENET_API_UPSTREAM_NOT_CONFIGURED"
    assert detail["endpoint"] == "/api/v1/health"
    assert detail["correlationId"] == "corr-missing-upstream"
    assert detail["eventType"] == "KORENET_API_PROXY_FAILURE"
    assert published[0][0] == "korenet-infrastructure-errors"
    event = published[0][1]
    assert event["correlationId"] == "corr-missing-upstream"
    assert event["severity"] == "ERROR"
    assert event["timestampUtc"]
    assert event["source"] == "korenet_api_proxy"
    assert event["error"]["code"] == "KORENET_API_UPSTREAM_NOT_CONFIGURED"
    assert event["context"]["endpoint"] == "/api/v1/health"


def test_configured_endpoint_routes_correctly(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}

    class _Response:
        status_code = 200
        content = b'{"status":"ok"}'
        text = '{"status":"ok"}'
        headers = {"content-type": "application/json"}

        @staticmethod
        def json() -> dict[str, str]:
            return {"status": "ok"}

    class _AsyncClient:
        def __init__(self, **kwargs: Any) -> None:
            captured["client_kwargs"] = kwargs

        async def __aenter__(self) -> "_AsyncClient":
            return self

        async def __aexit__(self, *args: Any) -> None:
            return None

        async def request(self, method: str, url: str, **kwargs: Any) -> _Response:
            captured.update(method=method, url=url, request_kwargs=kwargs)
            return _Response()

    _allow_public_gateway(monkeypatch)
    monkeypatch.setattr(korenet_api_proxy.httpx, "AsyncClient", _AsyncClient)

    response = _proxy_client().post(
        "/proxy-check?probe=1&probe=2",
        content=b"raw-body",
        headers={
            "Authorization": "Bearer test-token",
            "Connection": "X-Remove",
            "Keep-Alive": "timeout=5",
            "X-Correlation-Id": "corr-forwarding",
            "X-Forwarded-For": "127.0.0.1",
            "X-Real-IP": "127.0.0.1",
            "X-Remove": "remove-me",
        },
    )

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert captured["method"] == "POST"
    assert captured["url"] == "https://gateway.example.test/root/api/v1/health"
    request_kwargs = captured["request_kwargs"]
    assert request_kwargs["params"] == [("probe", "1"), ("probe", "2")]
    assert request_kwargs["content"] == b"raw-body"
    forwarded_headers = {
        key.lower(): value for key, value in request_kwargs["headers"].items()
    }
    assert forwarded_headers["authorization"] == "Bearer test-token"
    assert forwarded_headers["x-correlation-id"] == "corr-forwarding"
    assert "connection" not in forwarded_headers
    assert "keep-alive" not in forwarded_headers
    assert "x-forwarded-for" not in forwarded_headers
    assert "x-real-ip" not in forwarded_headers
    assert "x-remove" not in forwarded_headers


@pytest.mark.parametrize(
    ("upstream", "allowlist", "resolved_address", "expected_error"),
    [
        (
            "https://user:secret@gateway.example.test",
            "gateway.example.test",
            "8.8.8.8",
            "KORENET_API_UPSTREAM_INVALID",
        ),
        (
            "https://gateway.example.test?target=internal",
            "gateway.example.test",
            "8.8.8.8",
            "KORENET_API_UPSTREAM_INVALID",
        ),
        (
            "https://gateway.example.test#internal",
            "gateway.example.test",
            "8.8.8.8",
            "KORENET_API_UPSTREAM_INVALID",
        ),
        (
            "http://127.0.0.1:8080",
            "127.0.0.1",
            "127.0.0.1",
            "KORENET_API_UPSTREAM_ADDRESS_FORBIDDEN",
        ),
        (
            "https://gateway.example.test",
            "gateway.example.test",
            "10.0.0.8",
            "KORENET_API_UPSTREAM_ADDRESS_FORBIDDEN",
        ),
        (
            "http://169.254.169.254/latest/meta-data",
            "169.254.169.254",
            "169.254.169.254",
            "KORENET_API_UPSTREAM_ADDRESS_FORBIDDEN",
        ),
        (
            "https://metadata.google.internal",
            "metadata.google.internal",
            "8.8.8.8",
            "KORENET_API_UPSTREAM_ADDRESS_FORBIDDEN",
        ),
        (
            "https://not-allowed.example.test",
            "gateway.example.test",
            "8.8.8.8",
            "KORENET_API_UPSTREAM_HOST_NOT_ALLOWED",
        ),
    ],
)
def test_ssrf_upstreams_fail_closed(
    monkeypatch: pytest.MonkeyPatch,
    upstream: str,
    allowlist: str,
    resolved_address: str,
    expected_error: str,
) -> None:
    monkeypatch.setenv("KORENET_API_UPSTREAM", upstream)
    monkeypatch.setenv("KORENET_API_UPSTREAM_ALLOWED_HOSTS", allowlist)
    monkeypatch.delenv("KORENET_API_URL", raising=False)
    monkeypatch.setattr(
        korenet_api_proxy.socket,
        "getaddrinfo",
        lambda *args, **kwargs: [
            (
                socket.AF_INET,
                socket.SOCK_STREAM,
                6,
                "",
                (resolved_address, 443),
            )
        ],
    )

    response = _proxy_client().get("/proxy-check")

    assert response.status_code == 503
    assert response.json()["detail"]["error"] == expected_error


def test_allowlisted_kubernetes_service_dns_accepts_private_resolution(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    hostname = "korenet-korenet-api.default.svc.cluster.local"
    monkeypatch.setenv("KORENET_API_UPSTREAM", f"http://{hostname}:8080")
    monkeypatch.setenv("KORENET_API_UPSTREAM_ALLOWED_HOSTS", hostname)
    monkeypatch.setattr(
        korenet_api_proxy.socket,
        "getaddrinfo",
        lambda *args, **kwargs: [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.25", 8080))
        ],
    )

    assert korenet_api_proxy.validate_proxy_configuration() == (
        f"http://{hostname}:8080"
    )


def test_network_failure_is_generic_and_published(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    published: list[tuple[str, dict[str, Any]]] = []

    class _FailingClient:
        def __init__(self, **kwargs: Any) -> None:
            pass

        async def __aenter__(self) -> "_FailingClient":
            return self

        async def __aexit__(self, *args: Any) -> None:
            return None

        async def request(self, method: str, url: str, **kwargs: Any) -> Any:
            request = korenet_api_proxy.httpx.Request(method, url)
            raise korenet_api_proxy.httpx.ConnectError(
                "internal network detail",
                request=request,
            )

    _allow_public_gateway(monkeypatch)
    monkeypatch.setattr(korenet_api_proxy.httpx, "AsyncClient", _FailingClient)
    monkeypatch.setattr(
        korenet_api_proxy,
        "_event_bus_publish",
        lambda topic, payload: published.append((topic, payload)),
    )

    response = _proxy_client().get(
        "/proxy-check",
        headers={"X-Correlation-Id": "corr-network"},
    )

    assert response.status_code == 502
    assert response.json()["detail"]["error"] == "KORENET_API_UPSTREAM_UNAVAILABLE"
    assert "internal network detail" not in response.text
    assert published[0][1]["correlationId"] == "corr-network"


def test_upstream_5xx_detail_is_sanitized(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class _Response:
        status_code = 503
        content = b'{"detail":"database password leaked"}'
        text = '{"detail":"database password leaked"}'
        headers = {"content-type": "application/json"}

        @staticmethod
        def json() -> dict[str, str]:
            return {"detail": "database password leaked"}

    class _AsyncClient:
        def __init__(self, **kwargs: Any) -> None:
            pass

        async def __aenter__(self) -> "_AsyncClient":
            return self

        async def __aexit__(self, *args: Any) -> None:
            return None

        async def request(self, method: str, url: str, **kwargs: Any) -> _Response:
            return _Response()

    _allow_public_gateway(monkeypatch)
    monkeypatch.setattr(korenet_api_proxy.httpx, "AsyncClient", _AsyncClient)

    response = _proxy_client(preserve_response=True).get("/proxy-check")

    assert response.status_code == 502
    assert response.json()["detail"]["error"] == "KORENET_API_UPSTREAM_FAILURE"
    assert "database password" not in response.text


def test_real_app_readiness_tracks_proxy_configuration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _allow_public_gateway(monkeypatch)
    unrelated_main = ModuleType("main")
    monkeypatch.setitem(sys.modules, "main", unrelated_main)
    spec = importlib.util.spec_from_file_location("gateway_readiness_test_main", FASTAPI_ROOT / "main.py")
    assert spec is not None and spec.loader is not None
    gateway_main = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gateway_main)

    with TestClient(gateway_main.app) as client:
        ready = client.get("/readyz")
        assert ready.status_code == 200
        assert ready.json()["status"] == "ready"

        monkeypatch.delenv("KORENET_API_UPSTREAM_ALLOWED_HOSTS")
        not_ready = client.get("/readyz")
        assert not_ready.status_code == 503
        assert not_ready.json()["error"] == (
            "KORENET_API_UPSTREAM_ALLOWLIST_NOT_CONFIGURED"
        )
    assert sys.modules["main"] is unrelated_main


def test_gba_defaults_disarmed_and_blocks_execution(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _unexpected_post(*args: Any, **kwargs: Any) -> dict[str, Any]:
        pytest.fail("disarmed GBA must not call an upstream")

    monkeypatch.setattr(gba_orchestrator, "_http_post", _unexpected_post)
    published: list[tuple[str, dict[str, Any]]] = []
    monkeypatch.setattr(
        gba_orchestrator,
        "_eb_publish",
        lambda topic, payload: published.append((topic, payload)),
    )
    orchestrator = gba_orchestrator.GBAOrchestrator()

    gba_status = orchestrator.status()
    assert gba_status["armed"] is False
    assert gba_status["autonomous"] is False
    assert gba_status["rails_configured"] == 31
    assert gba_status["rails_wired"] == 0
    assert gba_status["correspondents_wired"] == 0
    with pytest.raises(RuntimeError, match="GBA is disarmed"):
        orchestrator.orchestrate()
    with pytest.raises(RuntimeError, match="perpetual orchestration is disarmed"):
        orchestrator.start_perpetual()
    assert all(topic == "korenet-infrastructure-errors" for topic, _ in published)
    assert {event["error"]["code"] for _, event in published} == {
        "GBA_DISARMED",
        "GBA_PERPETUAL_DISARMED",
    }


def test_mass_activation_keeps_gba_disarmed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    published: list[tuple[str, dict[str, Any]]] = []
    activation = mass_activation.MASSActivation()

    def _armed(system: str) -> mass_activation.SystemArmResult:
        return mass_activation.SystemArmResult(
            system, True, True, "2026-08-15T00:00:00Z"
        )

    monkeypatch.setattr(
        activation,
        "_arm_gbcc",
        lambda: _armed("GBCC_AUTONOMOUS"),
    )
    monkeypatch.setattr(
        activation,
        "_arm_kors",
        lambda: _armed("KORS_AUTONOMOUS"),
    )
    monkeypatch.setattr(
        activation,
        "_arm_sentinel",
        lambda: _armed("SENTINEL_AUTONOMOUS"),
    )
    monkeypatch.setattr(
        activation,
        "_arm_watchdog",
        lambda: _armed("KORS_WATCHDOG_SENTINEL"),
    )
    monkeypatch.setattr(
        mass_activation,
        "_http_post",
        lambda *args, **kwargs: {"status_code": 200, "ok": True, "body": ""},
    )
    monkeypatch.setattr(
        mass_activation,
        "_save_evidence",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        mass_activation,
        "_eb_publish",
        lambda topic, payload: published.append((topic, payload)),
    )

    report = activation.activate()

    gba_result = next(
        result for result in report.results if result.system == "GBA_ORCHESTRATOR"
    )
    assert gba_result.armed is False
    assert gba_result.perpetual_started is False
    assert report.systems_armed == 4
    assert report.systems_total == 5
    assert report.mass_active is False
    assert activation.status()["gba"] == {
        "status": "DISARMED",
        "reason": "canonical governed arm provider unavailable",
    }
    gba_events = [
        event for topic, event in published if topic == "korenet-infrastructure-errors"
    ]
    assert gba_events[0]["error"]["code"] == ("GBA_GOVERNED_ARM_PROVIDER_UNAVAILABLE")
