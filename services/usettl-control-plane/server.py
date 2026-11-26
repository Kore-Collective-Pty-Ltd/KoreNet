#!/usr/bin/env python3
"""Internal authenticated USETTL institutional coverage and policy API.

All KSSCP USETTL members are discovered from a scoped registry export mounted
in Kubernetes, not from the general bank catalogue. Financial authority
always belongs to the existing bank-verified KSSCP connector.
"""
from __future__ import annotations

import argparse
import hmac
import json
import os
import signal
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable
from urllib.parse import urlsplit

from control_plane import USETTLControlPlane, ControlPlaneConfigError

ROOT = Path(__file__).resolve().parents[2]
PAIRINGS = ROOT / "config/onboarding/usettl-five-institution-prepared-pairings.v1.json"
TERMS = ROOT / "config/onboarding/usettl-control-plane-bank-terms.v1.json"
MAX_BODY = 16 * 1024


def make_handler(plane: USETTLControlPlane | Callable[[], USETTLControlPlane], api_token: str):
    """Construct a handler; a supplier reloads the canonical member export.

    The callable resolves the CURRENT KSSCP export per authenticated request,
    so signed registry changes appear without restarting this deployment.
    Validation failures return 503 and NEVER authorize payments.
    """
    def current_plane() -> USETTLControlPlane:
        return plane() if callable(plane) else plane
    class Handler(BaseHTTPRequestHandler):
        server_version = "USETTLControlPlane/1.0"
        sys_version = ""
        def log_message(self, format, *args):
            # Do not record Authorization, query strings, or submitted data.
            pass

        def _send(self, code: int, data: dict):
            body = json.dumps(data, sort_keys=True).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _authorised(self) -> bool:
            header = self.headers.get("Authorization", "")
            prefix = "Bearer "
            if not header.startswith(prefix):
                return False
            supplied = header[len(prefix):]
            return bool(supplied) and hmac.compare_digest(supplied, api_token)

        def do_GET(self):
            path = urlsplit(self.path).path
            if path == "/healthz":
                return self._send(200, {"alive": True, "bankConnected": False})
            if path == "/readyz":
                try:
                    connected = current_plane().list_institutions()["memberRegistryConnected"]
                except (OSError, ValueError, ControlPlaneConfigError):
                    return self._send(503, {"ready": False, "bankConnected": False,
                                             "memberRegistryConnected": False})
                return self._send(200, {"ready": True, "bankConnected": False,
                                        "bankExecutionSupportedByThisService": False,
                                        "memberRegistryConnected": connected})
            if not self._authorised():
                return self._send(401, {"error": "AUTHENTICATION_REQUIRED"})
            if path == "/v1/institutions":
                try:
                    snapshot = current_plane().list_institutions()
                except (OSError, ValueError, ControlPlaneConfigError):
                    return self._send(503, {"error": "MEMBERSHIP_REGISTRY_UNAVAILABLE"})
                return self._send(200, snapshot)
            return self._send(404, {"error": "NOT_FOUND"})

        def do_POST(self):
            if not self._authorised():
                return self._send(401, {"error": "AUTHENTICATION_REQUIRED"})
            if urlsplit(self.path).path != "/v1/evaluate":
                return self._send(404, {"error": "NOT_FOUND"})
            length = self.headers.get("Content-Length", "")
            if not length.isdecimal() or not (0 < int(length) <= MAX_BODY):
                return self._send(413, {"error": "INVALID_BODY_LENGTH"})
            if self.headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json":
                return self._send(415, {"error": "JSON_REQUIRED"})
            try:
                payload = json.loads(self.rfile.read(int(length)))
            except (ValueError, TypeError, json.JSONDecodeError):
                return self._send(400, {"error": "INVALID_REQUEST"})
            try:
                current = current_plane()
            except (OSError, ValueError, ControlPlaneConfigError):
                return self._send(503, {"error": "MEMBERSHIP_REGISTRY_UNAVAILABLE"})
            try:
                result = current.evaluate(payload)
            except (ValueError, TypeError, json.JSONDecodeError):
                return self._send(400, {"error": "INVALID_REQUEST"})
            # 200 represents a successful policy evaluation, NOT bank acceptance.
            return self._send(200, result.as_dict())

    return Handler


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Validate policies offline; no listener")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--pairings", type=Path, default=PAIRINGS)
    parser.add_argument("--terms", type=Path, default=TERMS)
    parser.add_argument("--member-registry", type=Path,
                        default=os.environ.get("USETTL_MEMBER_REGISTRY_PATH") or None,
                        help="Bank-trust KSSCP member export, read-only mounted Secret")
    args = parser.parse_args()
    if not args.check and not args.member_registry:
        print("Cannot serve institution-wide USETTL without KSSCP member export", file=sys.stderr)
        return 4
    try:
        plane = USETTLControlPlane.from_files(args.pairings, args.terms,
                                             args.member_registry)
    except (OSError, ValueError, ControlPlaneConfigError) as exc:
        print(f"USETTL configuration invalid: {exc}", file=sys.stderr)
        return 2
    if args.check:
        snapshot = plane.list_institutions()
        print(json.dumps({"status": "CONFIG_VALID", "preparedPairingCount": snapshot["preparedPairingCount"],
                          "memberRegistryConnected": snapshot["memberRegistryConnected"],
                          "memberCountFromKsscpExport": snapshot["memberCountFromKsscpExport"],
                          "policyDigest": snapshot["policyDigest"], "bankConnected": False}))
        return 0

    token = os.environ.get("USETTL_CONTROL_PLANE_TOKEN", "")
    if len(token) < 32:
        print("USETTL_CONTROL_PLANE_TOKEN must be provisioned securely (>=32 chars)", file=sys.stderr)
        return 3
    # Kubernetes Secret projected volumes rotate via atomic file replacement.
    # Re-open the registry for every request so the all-member view follows
    # new/revoked signed membership, instead of retaining a stale boot snapshot.
    supplier = lambda: USETTLControlPlane.from_files(
        args.pairings, args.terms, args.member_registry,
    )
    server = ThreadingHTTPServer((args.host, args.port), make_handler(supplier, token))
    server.daemon_threads = True
    def shutdown(*_):
        import threading
        threading.Thread(target=server.shutdown, daemon=True).start()
    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)
    try:
        server.serve_forever(poll_interval=0.3)
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
