#!/usr/bin/env python3
"""Read-only, evidence-safe discovery for KoreNet Benjii endpoints.

An HTTP 200, Swagger page, or Agent Card is not proof of external Kore.ai
federation. No response bodies, Kubernetes environment values, or credentials
are collected or output.
"""
from __future__ import annotations

import argparse
import json
import shutil
import socket
import subprocess
import sys
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener

HOSTS = (
    "benjiimirror.korenet.cloud",
    "benji-prime.korenet.cloud",
    "gadget.korenet.cloud",
)
PATHS = (
    "/",
    "/health",
    "/healthz",
    "/api/v1/runtime/health",
    "/swagger/index.html",
    "/openapi.json",
    "/.well-known/agent-card.json",
)
NAME_MARKERS = ("benjii", "benji", "gadget", "koreai", "kore-ai", "mirror")


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def classify_status(status: int) -> str:
    if 200 <= status < 300:
        return "HTTP_REACHABLE"
    if status in (301, 302, 303, 307, 308):
        return "REDIRECT_UNFOLLOWED"
    if status in (401, 403):
        return "AUTH_REQUIRED_OR_DENIED"
    if status == 404:
        return "PATH_NOT_FOUND"
    if status == 429:
        return "RATE_LIMITED"
    if 500 <= status < 600:
        return "UPSTREAM_ERROR"
    return "OTHER_HTTP_RESPONSE"


def probe_dns(host: str) -> dict:
    try:
        addresses = sorted(
            {
                entry[4][0]
                for entry in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
            }
        )
        return {"status": "RESOLVED", "address_count": len(addresses)}
    except OSError as exc:
        return {"status": "UNRESOLVED", "error_kind": type(exc).__name__}


def probe_http(host: str, path: str, timeout: float) -> dict:
    req = Request(
        "https://" + host + path,
        headers={
            "User-Agent": "KoreNet-Benjii-Federation-Diagnostic/1.0",
            "Accept": "application/json, text/html;q=0.8",
        },
    )
    opener = build_opener(HTTPSHandler(), _NoRedirect())
    try:
        with opener.open(req, timeout=timeout) as response:
            status = response.status
            return {
                "path": path,
                "http_status": status,
                "result": classify_status(status),
            }
    except HTTPError as exc:
        return {
            "path": path,
            "http_status": exc.code,
            "result": classify_status(exc.code),
        }
    except (URLError, TimeoutError, OSError) as exc:
        return {
            "path": path,
            "http_status": None,
            "result": "NETWORK_OR_TLS_ERROR",
            "error_kind": type(exc).__name__,
        }


def _interesting(name: str) -> bool:
    return any(marker in name.lower() for marker in NAME_MARKERS)


def inspect_kubernetes(timeout: float = 10.0) -> dict:
    """Read and output metadata only; never log env values or secret refs."""
    if not shutil.which("kubectl"):
        return {"status": "NOT_AVAILABLE", "reason": "kubectl_not_installed"}
    try:
        result = subprocess.run(
            ["kubectl", "get", "ingresses,services,deployments", "-A", "-o", "json"],
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"status": "INCONCLUSIVE", "error_kind": type(exc).__name__}
    if result.returncode:
        return {"status": "INCONCLUSIVE", "reason": "kubectl_failed_or_unauthorized"}
    try:
        items = json.loads(result.stdout).get("items", [])
    except (ValueError, TypeError, AttributeError):
        return {"status": "INCONCLUSIVE", "reason": "kubectl_unparseable"}
    matches = []
    for item in items:
        metadata = item.get("metadata", {})
        name = metadata.get("name", "")
        spec = item.get("spec", {})
        hosts = [
            r.get("host", "") for r in spec.get("rules", []) if isinstance(r, dict)
        ]
        if not (_interesting(name) or any(_interesting(h) for h in hosts)):
            continue
        env_names = []
        for container in spec.get("template", {}).get("spec", {}).get("containers", []):
            env_names.extend(
                row.get("name", "")
                for row in container.get("env", [])
                if isinstance(row, dict)
            )
        matches.append(
            {
                "kind": item.get("kind"),
                "namespace": metadata.get("namespace"),
                "name": name,
                "ingress_hosts": hosts,
                "declared_env_names": sorted(set(filter(None, env_names))),
            }
        )
    return {"status": "INVENTORIED", "matches": matches}


def report(timeout: float, kubernetes: bool) -> dict:
    entries = []
    for host in HOSTS:
        dns = probe_dns(host)
        paths = (
            [probe_http(host, p, timeout) for p in PATHS]
            if dns["status"] == "RESOLVED"
            else []
        )
        entries.append({"host": host, "dns": dns, "paths": paths})
    return {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "read_only_benjii_external_federation_discovery",
        "endpoints": entries,
        "kubernetes": (
            inspect_kubernetes() if kubernetes else {"status": "NOT_REQUESTED"}
        ),
        "original_koreai_general_benjii": {
            "operator_verified": False,
            "authenticated_session_verified": False,
            "external_agent_identity_verified": False,
            "memory_authorization_verified": False,
            "federation_status": "NOT_VERIFIED",
            "reason": "No authenticated owner-provided upstream identity/permission evidence supplied",
        },
        "interpretation": "HTTP success proves only route reachability; internal mirrors and Swagger do not prove external Kore.ai federation",
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=float, default=3.0)
    parser.add_argument("--kubernetes", action="store_true")
    parser.add_argument("--require-reachable", action="store_true")
    parser.add_argument("--output")
    args = parser.parse_args(argv)
    if not 0 < args.timeout <= 30:
        parser.error("--timeout must be between 0 and 30 seconds")
    data = report(args.timeout, args.kubernetes)
    output = json.dumps(data, indent=2, sort_keys=True) + "\n"
    if args.output:
        with open(args.output, "w", encoding="utf-8") as file:
            file.write(output)
    else:
        sys.stdout.write(output)
    any_success = any(
        p["result"] == "HTTP_REACHABLE" for e in data["endpoints"] for p in e["paths"]
    )
    return 2 if args.require_reachable and not any_success else 0


if __name__ == "__main__":
    raise SystemExit(main())
