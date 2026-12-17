"""Forward legacy FastAPI routes to the live KoreNet.API gateway."""

from __future__ import annotations

import ipaddress
import json
import logging
import os
import socket
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlsplit
from uuid import uuid4

from fastapi import HTTPException, Request, Response, status

try:
    import httpx
except ImportError:  # pragma: no cover - optional in some dev shells
    httpx = None


logger = logging.getLogger("KoreNet.ApiProxy")

INFRASTRUCTURE_ERROR_TOPIC = "korenet-infrastructure-errors"
BODY_CAPABLE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
HOP_BY_HOP_HEADERS = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailer",
    "transfer-encoding",
    "upgrade",
}
SPOOFABLE_FORWARDING_HEADERS = {
    "forwarded",
    "via",
    "x-forwarded-for",
    "x-forwarded-host",
    "x-forwarded-port",
    "x-forwarded-proto",
    "x-original-forwarded-for",
    "x-original-host",
    "x-real-ip",
}
METADATA_HOSTNAMES = {
    "instance-data.ec2.internal",
    "metadata.azure.internal",
    "metadata.google.internal",
}

try:
    from korenet_infrastructure.middleware.event_bus_singleton import (
        _publish as _event_bus_publish,
    )
except ImportError:  # pragma: no cover - sparse test trees may omit the adapter
    _event_bus_publish = None

try:
    from korenet_infrastructure.sovereign.teams_graph_integration import (
        get_teams_graph_integration,
    )
except ImportError:  # pragma: no cover - sparse test trees may omit the adapter
    get_teams_graph_integration = None


class UpstreamConfigurationError(ValueError):
    """Raised when the KoreNet.API upstream is missing or unsafe to use."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _normalize_hostname(hostname: str) -> str:
    try:
        return hostname.rstrip(".").encode("idna").decode("ascii").lower()
    except UnicodeError as exc:
        raise UpstreamConfigurationError(
            "KORENET_API_UPSTREAM_INVALID",
            "KoreNet.API upstream hostname is invalid",
        ) from exc


def _allowed_upstream_hosts() -> set[str]:
    configured = os.getenv("KORENET_API_UPSTREAM_ALLOWED_HOSTS", "")
    hosts = {
        _normalize_hostname(host.strip())
        for host in configured.split(",")
        if host.strip()
    }
    if not hosts:
        raise UpstreamConfigurationError(
            "KORENET_API_UPSTREAM_ALLOWLIST_NOT_CONFIGURED",
            "KORENET_API_UPSTREAM_ALLOWED_HOSTS must contain at least one hostname",
        )
    return hosts


def _is_kubernetes_service_hostname(hostname: str) -> bool:
    return hostname.endswith(".svc") or ".svc." in hostname


def _address_is_forbidden(address: str, *, kubernetes_service: bool) -> bool:
    ip = ipaddress.ip_address(address.split("%", 1)[0])
    if ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_unspecified:
        return True
    if ip.is_private:
        return not kubernetes_service
    return ip.is_reserved or not ip.is_global


def _validate_hostname_resolution(hostname: str, port: int) -> None:
    try:
        literal_address = ipaddress.ip_address(hostname.split("%", 1)[0])
    except ValueError:
        literal_address = None

    kubernetes_service = _is_kubernetes_service_hostname(hostname)
    if literal_address is not None:
        if _address_is_forbidden(str(literal_address), kubernetes_service=False):
            raise UpstreamConfigurationError(
                "KORENET_API_UPSTREAM_ADDRESS_FORBIDDEN",
                "KoreNet.API upstream address is not permitted",
            )
        return

    try:
        resolved = socket.getaddrinfo(
            hostname,
            port,
            type=socket.SOCK_STREAM,
        )
    except OSError as exc:
        raise UpstreamConfigurationError(
            "KORENET_API_UPSTREAM_DNS_FAILED",
            "KoreNet.API upstream hostname could not be resolved",
        ) from exc

    addresses = {entry[4][0] for entry in resolved if entry[4]}
    if not addresses:
        raise UpstreamConfigurationError(
            "KORENET_API_UPSTREAM_DNS_FAILED",
            "KoreNet.API upstream hostname did not resolve to an address",
        )
    if any(
        _address_is_forbidden(address, kubernetes_service=kubernetes_service)
        for address in addresses
    ):
        raise UpstreamConfigurationError(
            "KORENET_API_UPSTREAM_ADDRESS_FORBIDDEN",
            "KoreNet.API upstream hostname resolved to a forbidden address",
        )


def _validate_upstream(value: str, setting: str) -> str:
    upstream = value.strip().rstrip("/")
    try:
        parsed = urlsplit(upstream)
        _ = parsed.port
    except ValueError as exc:
        raise UpstreamConfigurationError(
            "KORENET_API_UPSTREAM_INVALID",
            f"{setting} must be a valid HTTP(S) base URL",
        ) from exc

    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
    ):
        raise UpstreamConfigurationError(
            "KORENET_API_UPSTREAM_INVALID",
            f"{setting} must be an HTTP(S) base URL without credentials, query, or fragment",
        )
    hostname = _normalize_hostname(parsed.hostname)
    if hostname in METADATA_HOSTNAMES:
        raise UpstreamConfigurationError(
            "KORENET_API_UPSTREAM_ADDRESS_FORBIDDEN",
            "KoreNet.API metadata endpoints are not permitted",
        )
    if hostname not in _allowed_upstream_hosts():
        raise UpstreamConfigurationError(
            "KORENET_API_UPSTREAM_HOST_NOT_ALLOWED",
            "KoreNet.API upstream hostname is not allowlisted",
        )
    _validate_hostname_resolution(
        hostname,
        parsed.port or (443 if parsed.scheme == "https" else 80),
    )
    return upstream


def korenet_api_upstream() -> str:
    explicit = os.getenv("KORENET_API_UPSTREAM")
    if explicit:
        return _validate_upstream(explicit, "KORENET_API_UPSTREAM")
    legacy = os.getenv("KORENET_API_URL", "").strip().rstrip("/")
    if legacy:
        # Strip trailing /api/v1 when operators set public API base URL.
        for suffix in ("/api/v1", "/api"):
            if legacy.endswith(suffix):
                legacy = legacy[: -len(suffix)]
                break
        return _validate_upstream(legacy, "KORENET_API_URL")
    raise UpstreamConfigurationError(
        "KORENET_API_UPSTREAM_NOT_CONFIGURED",
        "KORENET_API_UPSTREAM or KORENET_API_URL must be configured",
    )


def validate_proxy_configuration() -> str:
    """Validate mandatory proxy configuration without running at import time."""
    return korenet_api_upstream()


def report_proxy_configuration_failure(error: UpstreamConfigurationError) -> str:
    """Publish a startup configuration failure and return its correlation ID."""
    correlation_id = str(uuid4())
    detail = {
        "error": error.code,
        "message": str(error),
        "endpoint": "/readyz",
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "eventType": "KORENET_API_PROXY_CONFIGURATION_FAILURE",
    }
    _publish_proxy_failure(
        detail=detail,
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
    )
    return correlation_id


def _proxy_error_detail(
    *,
    code: str,
    message: str,
    endpoint: str,
    request: Request,
) -> dict[str, Any]:
    correlation_id = request.headers.get("x-correlation-id") or str(uuid4())
    causation_id = request.headers.get("x-causation-id") or correlation_id
    return {
        "error": code,
        "message": message,
        "endpoint": endpoint,
        "correlationId": correlation_id,
        "causationId": causation_id,
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "eventType": "KORENET_API_PROXY_FAILURE",
    }


def _publish_proxy_failure(
    *,
    detail: dict[str, Any],
    status_code: int,
) -> None:
    envelope = {
        "correlationId": detail["correlationId"],
        "causationId": detail["causationId"],
        "severity": "ERROR",
        "timestampUtc": detail["timestampUtc"],
        "source": "korenet_api_proxy",
        "error": {
            "code": detail["error"],
            "message": detail["message"],
        },
        "context": {
            "endpoint": detail["endpoint"],
            "httpStatus": status_code,
        },
        "eventType": detail["eventType"],
    }
    logger.error("%s", json.dumps(envelope, sort_keys=True))
    if _event_bus_publish is None:
        raise RuntimeError("Proxy failure routing unavailable: EventBus adapter missing")
    if get_teams_graph_integration is None:
        raise RuntimeError("Proxy failure routing unavailable: Teams adapter missing")
    try:
        _event_bus_publish(INFRASTRUCTURE_ERROR_TOPIC, envelope)
    except Exception as exc:
        raise RuntimeError("Proxy failure EventBus publication failed") from exc
    try:
        teams = get_teams_graph_integration()
        result = teams.route_payment_error_to_teams(
            envelope["error"]["code"],
            envelope["error"]["message"],
            severity=envelope["severity"],
            metadata=envelope,
        )
    except Exception as exc:
        raise RuntimeError("Proxy failure Teams notification failed") from exc
    if result.get("status") != "SENT":
        raise RuntimeError("Proxy failure Teams notification was not delivered")


def _raise_proxy_error(
    *,
    status_code: int,
    code: str,
    message: str,
    endpoint: str,
    request: Request,
) -> None:
    detail = _proxy_error_detail(
        code=code,
        message=message,
        endpoint=endpoint,
        request=request,
    )
    _publish_proxy_failure(detail=detail, status_code=status_code)
    raise HTTPException(status_code=status_code, detail=detail)


def _forward_headers(request: Request) -> dict[str, str]:
    connection_tokens = {
        token.strip().lower()
        for token in request.headers.get("connection", "").split(",")
        if token.strip()
    }
    blocked = (
        HOP_BY_HOP_HEADERS
        | SPOOFABLE_FORWARDING_HEADERS
        | connection_tokens
        | {"host", "content-length"}
    )
    return {
        key: value
        for key, value in request.headers.items()
        if key.lower() not in blocked
    }


async def proxy_to_korenet_api(
    method: str,
    path: str,
    request: Request,
    *,
    json_body: Any | None = None,
    raw_body: bytes | None = None,
    preserve_response: bool = False,
) -> Any:
    """Proxy a request to KoreNet.API, preserving auth headers and query params."""
    if httpx is None:
        _raise_proxy_error(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="KORENET_API_PROXY_HTTPX_UNAVAILABLE",
            message="KoreNet.API proxy HTTP runtime dependency is unavailable",
            endpoint=path,
            request=request,
        )

    try:
        upstream = korenet_api_upstream()
    except UpstreamConfigurationError as exc:
        _raise_proxy_error(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code=exc.code,
            message=str(exc),
            endpoint=path,
            request=request,
        )
    url = f"{upstream}{path if path.startswith('/') else '/' + path}"
    headers = _forward_headers(request)

    request_kwargs: dict[str, Any] = {
        "headers": headers,
        "params": list(request.query_params.multi_items()),
    }
    if raw_body is not None:
        request_kwargs["content"] = raw_body
    elif json_body is not None:
        request_kwargs["json"] = json_body
    elif method.upper() in BODY_CAPABLE_METHODS:
        request_kwargs["content"] = await request.body()

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.request(method, url, **request_kwargs)
    except httpx.RequestError:
        _raise_proxy_error(
            status_code=status.HTTP_502_BAD_GATEWAY,
            code="KORENET_API_UPSTREAM_UNAVAILABLE",
            message="Configured KoreNet.API upstream is unavailable",
            endpoint=path,
            request=request,
        )

    if response.status_code >= 500:
        _raise_proxy_error(
            status_code=status.HTTP_502_BAD_GATEWAY,
            code="KORENET_API_UPSTREAM_FAILURE",
            message="Configured KoreNet.API upstream returned an error",
            endpoint=path,
            request=request,
        )

    if preserve_response:
        response_headers = {
            key: value
            for key, value in response.headers.items()
            if key.lower() in {"content-type", "retry-after", "x-correlation-id"}
        }
        return Response(
            content=response.content,
            status_code=response.status_code,
            headers=response_headers,
        )

    if response.status_code >= 400:
        detail: Any
        try:
            detail = response.json()
        except Exception:
            detail = {"message": response.text}
        raise HTTPException(status_code=response.status_code, detail=detail)

    if not response.content:
        return {}
    try:
        return response.json()
    except Exception:
        return {"result": response.text}
