"""Fail-closed, provenance-visible pages for the Superadmin dashboard."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import re
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable

import requests
from flask import Flask, Response, jsonify, render_template_string, request

log = logging.getLogger("korenet.superadmin.truthful-pages")


@dataclass(frozen=True)
class SourceSpec:
    label: str
    path: str
    openapi_summary: bool = False


PAGE_SOURCES: dict[str, tuple[str, tuple[SourceSpec, ...]]] = {
    "/": (
        "Operational Overview",
        (
            SourceSpec("KoreNet API health", "/health"),
            SourceSpec("Treasury overview", "/api/v1/treasury/overview"),
            SourceSpec("SWIFT status", "/api/v1/swift/status"),
            SourceSpec("Settlement summary", "/api/v1/settlements/summary"),
        ),
    ),
    "/modules": ("Modules", (SourceSpec("KoreNet API health", "/health"),)),
    "/users": ("Users", (SourceSpec("Tenant registry", "/api/v1/tenants"),)),
    "/payments": (
        "Payments",
        (SourceSpec("Payment summary", "/api/v1/payments/summary"),),
    ),
    "/transactions": (
        "Transactions",
        (SourceSpec("Transaction ledger", "/api/v1/transactions?limit=50"),),
    ),
    "/settlements": (
        "Settlements",
        (SourceSpec("Settlement summary", "/api/v1/settlements/summary"),),
    ),
    "/treasury": (
        "Treasury",
        (
            SourceSpec("Treasury overview", "/api/v1/treasury/overview"),
            SourceSpec("Nostro positions", "/api/v1/nostro/positions"),
        ),
    ),
    "/crypto": (
        "Crypto",
        (SourceSpec("Crypto treasury", "/api/v1/crypto/treasury"),),
    ),
    "/cards": (
        "Cards",
        (SourceSpec("Card issuance summary", "/api/v1/cards/issuance/summary"),),
    ),
    "/bonds": ("Bonds", (SourceSpec("Bond registry", "/api/v1/bonds"),)),
    "/ncds": ("NCDs", (SourceSpec("NCD registry", "/api/v1/ncds"),)),
    "/vaults": ("Vaults", (SourceSpec("Vault registry", "/api/v1/vaults"),)),
    "/compliance": (
        "Compliance",
        (SourceSpec("Compliance overview", "/api/superadmin/compliance/overview"),),
    ),
    "/audit": (
        "Audit Log",
        (SourceSpec("Audit events", "/api/v1/audit/events?limit=50"),),
    ),
    "/blockchain": (
        "Blockchain",
        (SourceSpec("Blockchain status", "/api/v1/blockchain/status"),),
    ),
    "/gateways": (
        "Gateways",
        (SourceSpec("Gateway status", "/api/v1/gateways/status"),),
    ),
    "/bridges": (
        "Bridges",
        (SourceSpec("Bridge status", "/api/v1/bridges/status"),),
    ),
    "/mesh": (
        "Global Mesh",
        (SourceSpec("Fleet topology", "/api/v1/fleet/topology"),),
    ),
    "/sentinel": (
        "Sentinel",
        (SourceSpec("Sentinel status", "/api/v1/sentinel/status"),),
    ),
    "/identity": (
        "Identity",
        (SourceSpec("Identity status", "/api/v1/identity/status"),),
    ),
    "/settings": (
        "Settings",
        (SourceSpec("Platform configuration", "/api/superadmin/platform/config"),),
    ),
    "/api-docs": (
        "API Documentation",
        (SourceSpec("OpenAPI document", "/openapi.json", openapi_summary=True),),
    ),
}

REMOVED_WRITE_PATHS = {
    "/api/v1/payments/initiate",
    "/api/v1/cards/issue",
    "/api/v1/crypto/trade",
}

_SENSITIVE_KEY = re.compile(
    r"password|secret|token|private.?key|api.?key|account.?number|iban|wallet.?address",
    re.IGNORECASE,
)

_PAGE_TEMPLATE = """
<div class="page-header">
  <h2>{{ title }}</h2>
  <p class="subtitle">Read-only operational evidence. No fallback values or inferred success.</p>
</div>
<div class="card" style="margin-bottom:20px;border-left:4px solid {{ '#3fb950' if available else '#f85149' }}">
  <h3>Evidence status</h3>
  <div style="font-size:13px;color:{{ '#3fb950' if available else '#f85149' }};font-weight:700">
    {{ 'VERIFIED UPSTREAM RESPONSE AVAILABLE' if available else 'DATA UNAVAILABLE' }}
  </div>
  <div style="font-size:11px;color:#8b949e;margin-top:8px">
    fetchedAtUtc={{ fetched_at }} &middot; correlationId={{ correlation_id }}
  </div>
</div>
{% for source in sources %}
<div class="card" style="margin-bottom:20px">
  <h3>{{ source.label }}
    <span class="badge {{ 'badge-active' if source.ok else 'badge-error' }}">
      {{ 'HTTP ' ~ source.http_status if source.ok else 'UNAVAILABLE' }}
    </span>
  </h3>
  <div style="font-size:11px;color:#8b949e;margin-bottom:12px">
    source=KoreNet.API{{ source.path }} &middot; fetchedAtUtc={{ source.fetched_at }}
    &middot; correlationId={{ source.correlation_id }}
    {% if source.upstream_source %}&middot; upstreamSource={{ source.upstream_source }}{% endif %}
    {% if source.upstream_timestamp %}&middot; upstreamTimestamp={{ source.upstream_timestamp }}{% endif %}
  </div>
  {% if source.ok %}
  <pre style="white-space:pre-wrap;overflow-wrap:anywhere;background:#050810;border:1px solid #21262d;border-radius:6px;padding:14px;font-size:12px;color:#c9d1d9">{{ source.payload_json }}</pre>
  {% else %}
  <div style="color:#f85149;font-weight:700">DATA UNAVAILABLE</div>
  <div style="color:#8b949e;font-size:12px;margin-top:8px">{{ source.error }}</div>
  {% endif %}
</div>
{% endfor %}
"""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _correlation_id() -> str:
    return (
        request.headers.get("X-Correlation-ID")
        or request.headers.get("X-Correlation-Id")
        or str(uuid.uuid4())
    )


def _api_root() -> str:
    base = os.getenv(
        "KORENET_API_URL", "http://korenet-api.default.svc.cluster.local:8080"
    ).rstrip("/")
    for suffix in ("/api/v1", "/api"):
        if base.endswith(suffix):
            return base[: -len(suffix)]
    return base


def _service_jwt() -> str | None:
    """Mint a short-lived service token for upstream KoreNet.API reads.

    KoreNet.API validates HS256 tokens with iss=korenet.cloud and
    aud=korenet-sovereign / api.korenet.cloud, signed with the shared
    KORENET_JWT_SECRET. Browser sessions carry no Bearer token, so without
    this every upstream fetch returns 401 and pages render empty.
    """
    secret = (
        os.getenv("KORENET_JWT_SECRET")
        or os.getenv("KORENET_SIGNING_KEY")
        or os.getenv("JWT_SECRET")
        or ""
    ).strip()
    if not secret:
        return None
    now = int(time.time())
    header = base64.urlsafe_b64encode(
        json.dumps({"alg": "HS256", "typ": "JWT"}).encode()
    ).rstrip(b"=")
    payload = base64.urlsafe_b64encode(
        json.dumps(
            {
                "iss": "korenet.cloud",
                "aud": "korenet-sovereign",
                "sub": "superadmin-dashboard",
                "iat": now,
                "exp": now + 300,
                "role": "service",
            }
        ).encode()
    ).rstrip(b"=")
    signature = base64.urlsafe_b64encode(
        hmac.new(secret.encode(), header + b"." + payload, hashlib.sha256).digest()
    ).rstrip(b"=")
    return (header + b"." + payload + b"." + signature).decode()


def _headers(correlation_id: str) -> dict[str, str]:
    headers = {
        "Accept": "application/json",
        "X-Correlation-ID": correlation_id,
        "X-Source": "superadmin-dashboard",
    }
    incoming = request.headers.get("Authorization", "").strip()
    if incoming.startswith("Bearer "):
        headers["Authorization"] = incoming
    else:
        service_token = _service_jwt()
        if service_token:
            headers["Authorization"] = f"Bearer {service_token}"
    service_key = os.getenv("KORENET_SERVICE_SECRET", "").strip()
    if service_key:
        headers["X-KoreNet-Service-Key"] = service_key
    try:
        from korenet_api_proxy import lick_headers  # noqa: PLC0415
        headers.update(lick_headers())
    except Exception:  # signing is additive; never break the fetch path
        pass
    return headers


def _redact(value: Any, depth: int = 0) -> Any:
    if depth > 8:
        return "[DEPTH LIMIT]"
    if isinstance(value, dict):
        return {
            str(key): (
                "[REDACTED]"
                if _SENSITIVE_KEY.search(str(key))
                else _redact(item, depth + 1)
            )
            for key, item in value.items()
        }
    if isinstance(value, list):
        if len(value) > 100:
            return [*_redact(value[:100], depth + 1), "[TRUNCATED: 100 ITEMS]"]
        return [_redact(item, depth + 1) for item in value]
    return value


def _summarize_openapi(payload: Any) -> Any:
    if not isinstance(payload, dict):
        return payload
    paths = payload.get("paths")
    info = payload.get("info")
    return {
        "openapi": payload.get("openapi"),
        "info": info if isinstance(info, dict) else None,
        "endpointCount": len(paths) if isinstance(paths, dict) else None,
        "endpointPaths": sorted(paths) if isinstance(paths, dict) else None,
    }


def _report_error(
    reporter: Callable[..., None] | None,
    message: str,
    correlation_id: str,
    path: str,
    error: Exception | None = None,
) -> None:
    record = {
        "eventType": "superadmin.dashboard.source.failed",
        "timestampUtc": _utc_now(),
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "severity": "HIGH",
        "topic": "korenet-infrastructure-errors",
        "source": "superadmin-dashboard",
        "path": path,
        "message": message,
    }
    log.error(json.dumps(record, sort_keys=True))
    if reporter is not None:
        reporter(
            message,
            operation="truthful_page_source",
            exc=error,
            category="infrastructure",
            correlationId=correlation_id,
            path=path,
        )


def _fetch_source(
    spec: SourceSpec,
    correlation_id: str,
    reporter: Callable[..., None] | None,
) -> dict[str, Any]:
    fetched_at = _utc_now()
    url = f"{_api_root()}{spec.path}"
    try:
        response = requests.get(
            url,
            headers=_headers(correlation_id),
            timeout=float(os.getenv("SUPERADMIN_SOURCE_TIMEOUT_SECONDS", "8")),
        )
        if not response.ok:
            message = f"KoreNet.API returned HTTP {response.status_code}"
            _report_error(reporter, message, correlation_id, spec.path)
            return {
                "label": spec.label,
                "path": spec.path,
                "ok": False,
                "http_status": response.status_code,
                "fetched_at": fetched_at,
                "correlation_id": correlation_id,
                "error": message,
            }
        content_type = response.headers.get("Content-Type", "").lower()
        if "json" not in content_type:
            message = f"KoreNet.API returned non-JSON content type {content_type or 'unknown'}"
            _report_error(reporter, message, correlation_id, spec.path)
            return {
                "label": spec.label,
                "path": spec.path,
                "ok": False,
                "http_status": response.status_code,
                "fetched_at": fetched_at,
                "correlation_id": correlation_id,
                "error": message,
            }
        payload = response.json()
        if not isinstance(payload, (dict, list)):
            raise ValueError("JSON body must be an object or array")
        display_payload = (
            _summarize_openapi(payload) if spec.openapi_summary else payload
        )
        redacted = _redact(display_payload)
        upstream_source = payload.get("source") if isinstance(payload, dict) else None
        upstream_timestamp = (
            payload.get("timestamp") or payload.get("timestampUtc")
            if isinstance(payload, dict)
            else None
        )
        return {
            "label": spec.label,
            "path": spec.path,
            "ok": True,
            "http_status": response.status_code,
            "fetched_at": fetched_at,
            "correlation_id": correlation_id,
            "upstream_source": upstream_source,
            "upstream_timestamp": upstream_timestamp,
            "payload_json": json.dumps(redacted, indent=2, sort_keys=True, default=str),
        }
    except (requests.RequestException, ValueError, TypeError) as error:
        message = f"KoreNet.API source unavailable: {type(error).__name__}"
        _report_error(reporter, message, correlation_id, spec.path, error)
        return {
            "label": spec.label,
            "path": spec.path,
            "ok": False,
            "http_status": None,
            "fetched_at": fetched_at,
            "correlation_id": correlation_id,
            "error": message,
        }


def register_truthful_pages(
    app: Flask,
    render_page: Callable[[str, str, str], str],
    error_reporter: Callable[..., None] | None = None,
) -> None:
    @app.before_request
    def serve_truthful_page() -> Response | str | tuple[Response, int] | None:
        if request.method == "GET" and request.path in PAGE_SOURCES:
            title, specs = PAGE_SOURCES[request.path]
            correlation_id = _correlation_id()
            sources = [
                _fetch_source(spec, correlation_id, error_reporter) for spec in specs
            ]
            content = render_template_string(
                _PAGE_TEMPLATE,
                title=title,
                available=any(source["ok"] for source in sources),
                fetched_at=_utc_now(),
                correlation_id=correlation_id,
                sources=sources,
            )
            active_page = "dashboard" if request.path == "/" else request.path[1:]
            return render_page(title, active_page, content)

        if request.method == "POST" and request.path in REMOVED_WRITE_PATHS:
            correlation_id = _correlation_id()
            message = "Local execution surface removed because it did not perform provider I/O"
            _report_error(error_reporter, message, correlation_id, request.path)
            return (
                jsonify(
                    {
                        "error": "LOCAL_EXECUTION_SURFACE_REMOVED",
                        "detail": message,
                        "correlationId": correlation_id,
                        "timestampUtc": _utc_now(),
                        "movesMoney": False,
                        "executed": False,
                    }
                ),
                410,
            )
        return None


__all__ = ["PAGE_SOURCES", "REMOVED_WRITE_PATHS", "register_truthful_pages"]
