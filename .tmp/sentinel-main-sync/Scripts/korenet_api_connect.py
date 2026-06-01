"""KoreNet API connectivity helpers for sovereign repair/activation scripts.

Production ingress (api.korenet.cloud) enforces nginx mTLS (auth-tls-verify-client: on)
via zeroTrustMtlsAnnotations, so CI runners without a fleet client cert receive
nginx 403 before requests reach the API pod. Use kubectl port-forward to hit the
service directly, or helm-upgrade ingress after zeroTrust.enabled is aligned.

Environment:
  KORENET_API_BASE   default http://127.0.0.1:18081 (port-forward)
  KORENET_VERIFY_SSL default 1 (set 0 to disable; uses GoDaddy fullchain CA bundle)
  KORENET_CA_BUNDLE optional override path to PEM trust store
  KORENET_TLS_INSECURE=1 disables verification (not for production)
"""
from __future__ import annotations

import argparse
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import requests

DEFAULT_API_BASE = "http://127.0.0.1:18081"
DEFAULT_PORT_FORWARD_LOCAL = 18081
DEFAULT_PORT_FORWARD_REMOTE = 8080
DEFAULT_K8S_NAMESPACE = "default"
DEFAULT_K8S_SERVICE = "korenet-api"
PROBE_PATH = "/api/v1/orchestrator/global/sovereign-override/status"

_PORT_FORWARD_PROC: Optional[subprocess.Popen] = None


def verify_ssl() -> bool | str:
    """Return False, True, or path to GoDaddy fullchain verify PEM."""
    script_dir = Path(__file__).resolve().parent
    if str(script_dir) not in sys.path:
        sys.path.insert(0, str(script_dir))
    try:
        from resolve_godaddy_korenetcloud_mtls import tls_verify as _tls_verify

        return _tls_verify()
    except Exception:
        return os.getenv("KORENET_VERIFY_SSL", "1").strip().lower() not in ("0", "false", "no")


def resolve_api_base(cli_base: Optional[str] = None) -> str:
    return (cli_base or os.getenv("KORENET_API_BASE") or DEFAULT_API_BASE).rstrip("/")


def port_forward_reachable(
    host: str = "127.0.0.1",
    port: int = DEFAULT_PORT_FORWARD_LOCAL,
    timeout: float = 0.5,
) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def start_port_forward(
    namespace: str = DEFAULT_K8S_NAMESPACE,
    service: str = DEFAULT_K8S_SERVICE,
    local_port: int = DEFAULT_PORT_FORWARD_LOCAL,
    remote_port: int = DEFAULT_PORT_FORWARD_REMOTE,
    wait_seconds: float = 8.0,
) -> subprocess.Popen:
    """Start kubectl port-forward in background; caller should stop_port_forward() when done."""
    global _PORT_FORWARD_PROC
    if port_forward_reachable(port=local_port):
        return _PORT_FORWARD_PROC  # type: ignore[return-value]

    cmd = [
        "kubectl",
        "port-forward",
        "-n",
        namespace,
        f"svc/{service}",
        f"{local_port}:{remote_port}",
    ]
    _PORT_FORWARD_PROC = subprocess.Popen(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )
    deadline = time.time() + wait_seconds
    while time.time() < deadline:
        if _PORT_FORWARD_PROC.poll() is not None:
            err = (_PORT_FORWARD_PROC.stderr.read() if _PORT_FORWARD_PROC.stderr else "") or ""
            raise RuntimeError(f"kubectl port-forward exited: {err.strip()}")
        if port_forward_reachable(port=local_port):
            return _PORT_FORWARD_PROC
        time.sleep(0.25)
    raise RuntimeError(
        f"port-forward not ready on 127.0.0.1:{local_port} after {wait_seconds}s; "
        f"run: kubectl port-forward -n {namespace} svc/{service} {local_port}:{remote_port}"
    )


def stop_port_forward() -> None:
    global _PORT_FORWARD_PROC
    if _PORT_FORWARD_PROC and _PORT_FORWARD_PROC.poll() is None:
        _PORT_FORWARD_PROC.terminate()
        try:
            _PORT_FORWARD_PROC.wait(timeout=5)
        except subprocess.TimeoutExpired:
            _PORT_FORWARD_PROC.kill()
    _PORT_FORWARD_PROC = None


def probe_api(
    api_base: str,
    headers: Dict[str, str],
    verify: Optional[bool] = None,
    timeout: float = 15.0,
) -> Dict[str, Any]:
    url = f"{api_base.rstrip('/')}{PROBE_PATH}"
    try:
        resp = requests.get(url, headers=headers, timeout=timeout, verify=verify if verify is not None else verify_ssl())
        body: Any = {}
        try:
            body = resp.json() if resp.text.strip() else {}
        except Exception:
            body = {"raw": resp.text[:500]}
        return {
            "ok": resp.ok,
            "status_code": resp.status_code,
            "body": body,
            "server": resp.headers.get("Server", ""),
        }
    except Exception as exc:
        return {"ok": False, "status_code": 0, "error": str(exc)}


def ensure_api_reachable(
    api_base: str,
    headers: Dict[str, str],
    *,
    auto_port_forward: bool = False,
    namespace: str = DEFAULT_K8S_NAMESPACE,
    service: str = DEFAULT_K8S_SERVICE,
    local_port: int = DEFAULT_PORT_FORWARD_LOCAL,
) -> Tuple[str, Dict[str, Any]]:
    """Return (api_base, probe_result). Optionally start port-forward if probe fails."""
    probe = probe_api(api_base, headers)
    if probe.get("ok") or probe.get("status_code") not in (0, 403, 502):
        return api_base, probe

    if auto_port_forward and api_base.startswith("http://127.0.0.1"):
        start_port_forward(namespace=namespace, service=service, local_port=local_port)
        api_base = f"http://127.0.0.1:{local_port}"
        probe = probe_api(api_base, headers)
        if probe.get("ok") or probe.get("status_code") not in (0, 403, 502):
            return api_base, probe

    return api_base, probe


def add_connect_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--api-base",
        default=None,
        help=f"API base URL (default env KORENET_API_BASE or {DEFAULT_API_BASE})",
    )
    parser.add_argument(
        "--port-forward",
        action="store_true",
        help="Auto-start kubectl port-forward to svc/korenet-api if local probe fails",
    )
    parser.add_argument("--k8s-namespace", default=DEFAULT_K8S_NAMESPACE)
    parser.add_argument("--k8s-service", default=DEFAULT_K8S_SERVICE)
    parser.add_argument("--local-port", type=int, default=DEFAULT_PORT_FORWARD_LOCAL)


OPERATOR_EPILOG = """
Operator runbook (bypass nginx 403 / TLS SAN mismatch):
  1. VPN + kubectl context to prod cluster
  2. kubectl port-forward -n default svc/korenet-api 18081:8080
  3. set KORENET_API_BASE=http://127.0.0.1:18081
  4. set KORENET_VERIFY_SSL=0
  5. Ensure LICK key + JWT (generate_superadmin_jwt_token / Key Vault)
  6. python Scripts/<this_script>.py [--port-forward]

Prod edge (api.korenet.cloud) returns nginx 403 without fleet mTLS client cert.
Ingress fix: zeroTrust.enabled=false uses optional clientAuth (helm upgrade required).
"""


def format_probe_failure(api_base: str, probe: Dict[str, Any]) -> str:
    return (
        f"API unreachable at {api_base} (status={probe.get('status_code')}, "
        f"server={probe.get('server', '')!r}). "
        "Use port-forward: kubectl port-forward -n default svc/korenet-api 18081:8080"
    )
