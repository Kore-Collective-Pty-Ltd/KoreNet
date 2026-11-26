#!/usr/bin/env python3
"""External authentication provider backed by a pinned HTTPS or mTLS gateway."""

from __future__ import annotations

import argparse
import json
import os
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request


class HttpAuthenticatorError(RuntimeError):
    pass


def authenticate(
    url: str,
    provider_id: str,
    challenge: str,
    device_id: str,
    audience: str,
    assertion_format: str,
    ca_file: str | None,
    client_cert: str | None,
    client_key: str | None,
    bearer_token_env: str | None,
    timeout_seconds: int,
) -> dict[str, object]:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme.lower() != "https" or not parsed.hostname:
        raise HttpAuthenticatorError("authentication gateway URL must use HTTPS")
    if bool(client_cert) != bool(client_key):
        raise HttpAuthenticatorError("client certificate and key must be configured together")
    if not client_cert and not bearer_token_env:
        raise HttpAuthenticatorError("mTLS or a bearer token environment variable is required")
    if timeout_seconds < 1 or timeout_seconds > 300:
        raise HttpAuthenticatorError("timeout must be between 1 and 300 seconds")

    context = ssl.create_default_context(cafile=ca_file)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    if client_cert and client_key:
        context.load_cert_chain(client_cert, client_key)

    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if bearer_token_env:
        token = os.environ.get(bearer_token_env, "").strip()
        if not token:
            raise HttpAuthenticatorError(f"{bearer_token_env} is not set")
        headers["Authorization"] = f"Bearer {token}"
    body = json.dumps(
        {
            "schemaVersion": "korenet-ledger-auth-challenge/v1",
            "providerId": provider_id,
            "challenge": challenge,
            "deviceId": device_id,
            "audience": audience,
            "responseFormat": assertion_format,
        },
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, context=context, timeout=timeout_seconds) as response:
            if response.status != 200:
                raise HttpAuthenticatorError(f"authentication gateway returned HTTP {response.status}")
            value = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise HttpAuthenticatorError(f"authentication gateway rejected the challenge: HTTP {exc.code}") from exc
    except (urllib.error.URLError, TimeoutError, ssl.SSLError, json.JSONDecodeError) as exc:
        raise HttpAuthenticatorError(f"authentication gateway failed: {exc}") from exc
    if not isinstance(value, dict):
        raise HttpAuthenticatorError("authentication gateway response must be a JSON object")
    return value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="KoreNet HTTPS/mTLS external authentication provider")
    parser.add_argument("--url", required=True)
    parser.add_argument("--provider-id", required=True)
    parser.add_argument("--ca-file")
    parser.add_argument("--client-cert")
    parser.add_argument("--client-key")
    parser.add_argument("--bearer-token-env")
    parser.add_argument("--timeout-seconds", type=int, default=120)
    subparsers = parser.add_subparsers(dest="operation", required=True)
    auth = subparsers.add_parser("authenticate")
    auth.add_argument("--challenge", required=True)
    auth.add_argument("--device-id", required=True)
    auth.add_argument("--audience", required=True)
    auth.add_argument("--format", required=True, dest="assertion_format")
    args = parser.parse_args(argv)
    try:
        value = authenticate(
            args.url,
            args.provider_id,
            args.challenge,
            args.device_id,
            args.audience,
            args.assertion_format,
            args.ca_file,
            args.client_cert,
            args.client_key,
            args.bearer_token_env,
            args.timeout_seconds,
        )
        print(json.dumps(value, separators=(",", ":"), sort_keys=True))
        return 0
    except HttpAuthenticatorError as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())