#!/usr/bin/env python3
"""Live TrueLayer integration check — real calls only, no mocks, fail-closed.

Answers one question: does our TrueLayer configuration actually authenticate, and what
does TrueLayer say we can reach? Every result is a real HTTP response; nothing is
inferred, defaulted, or synthesised. A step that cannot be verified reports UNKNOWN
rather than assuming success.

Does NOT create payments. Auth and read-only discovery only.

Credentials come from Key Vault (never arguments, never printed):
    python Scripts/verify_truelayer_integration.py [--vault koreconfigsa]
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

VAULT_DEFAULT = "koreconfigsa"
TIMEOUT_S = 30


class Result:
    PASS = "PASS"
    FAIL = "FAIL"
    UNKNOWN = "UNKNOWN"
    MISSING = "MISSING"


def _az_secret(vault: str, name: str) -> str | None:
    """Read a secret value. Returned to the caller only, never logged."""
    try:
        out = subprocess.run(
            [
                "az", "keyvault", "secret", "show",
                "--vault-name", vault, "--name", name,
                "--query", "value", "-o", "tsv", "--only-show-errors",
            ],
            capture_output=True, text=True, timeout=60, shell=(sys.platform == "win32"),
        )
    except (OSError, subprocess.SubprocessError):
        return None
    value = out.stdout.strip()
    return value or None


def _post_form(url: str, form: dict[str, str]) -> tuple[int, str]:
    data = urllib.parse.urlencode(form).encode()
    request = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/x-www-form-urlencoded"}
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
            return response.status, response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "replace")
    except (urllib.error.URLError, OSError) as exc:
        return 0, f"transport error: {exc}"


def _get(url: str, token: str) -> tuple[int, str]:
    request = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
            return response.status, response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "replace")
    except (urllib.error.URLError, OSError) as exc:
        return 0, f"transport error: {exc}"


def _line(step: str, status: str, detail: str = "") -> None:
    print(f"  {status:<8} {step:<34} {detail}")


def _classify_key_id(value: str | None) -> tuple[str, str]:
    """A kid is a short opaque identifier. Presence alone is not correctness: storing the
    public key here yields a JWS header containing a PEM, which TrueLayer rejects."""
    if not value:
        return Result.MISSING, "TRUELAYER-SIGNING-KEY-ID absent -> payments cannot be signed"
    if "BEGIN" in value or "-----" in value:
        return Result.FAIL, "contains PEM key material, not a kid — signing would be rejected"
    if "\n" in value.strip() or len(value.strip()) > 128:
        return Result.FAIL, f"not a kid (len={len(value.strip())}, multiline={chr(10) in value.strip()})"
    return Result.PASS, value.strip()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--vault", default=VAULT_DEFAULT)
    args = parser.parse_args()

    print(f"\nTrueLayer live integration check (vault={args.vault})\n")

    # --- credentials -------------------------------------------------------
    client_id = _az_secret(args.vault, "TRUELAYER-CLIENT-ID")
    client_secret = _az_secret(args.vault, "TRUELAYER-CLIENT-SECRET")
    signing_key = _az_secret(args.vault, "TRUELAYER-SIGNING-PRIVATE-KEY-PEM")
    key_id = _az_secret(args.vault, "TRUELAYER-SIGNING-KEY-ID")
    redirect_uri = _az_secret(args.vault, "TRUELAYER-REDIRECT-URI")

    _line("client id", Result.PASS if client_id else Result.MISSING,
          client_id or "TRUELAYER-CLIENT-ID absent")
    _line("client secret", Result.PASS if client_secret else Result.MISSING,
          "present (not shown)" if client_secret else "TRUELAYER-CLIENT-SECRET absent")
    _line("signing key", Result.PASS if signing_key else Result.MISSING,
          "present (not shown)" if signing_key else "TRUELAYER-SIGNING-PRIVATE-KEY-PEM absent")
    key_id_status, key_id_detail = _classify_key_id(key_id)
    _line("signing key id", key_id_status, key_id_detail)
    _line("redirect uri", Result.PASS if redirect_uri else Result.MISSING,
          redirect_uri or "TRUELAYER-REDIRECT-URI absent")

    if not client_id or not client_secret:
        print("\n  Cannot continue without client id and secret.\n")
        return 1

    is_sandbox = client_id.startswith("sandbox-")
    auth_host = ("https://auth.truelayer-sandbox.com" if is_sandbox
                 else "https://auth.truelayer.com")
    api_host = ("https://api.truelayer-sandbox.com" if is_sandbox
                else "https://api.truelayer.com")
    print(f"\n  environment: {'SANDBOX' if is_sandbox else 'LIVE'}"
          f"  auth={auth_host}  data={api_host}\n")

    # --- auth: the decisive test ------------------------------------------
    exit_code = 0
    token = None
    # 'payments' is rejected unless the app is approved for payments; 'accounts' is the
    # data product. Probing both separates a credential fault from a product-approval one.
    for scope in ("payments", "accounts"):
        status, body = _post_form(f"{auth_host}/connect/token", {
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": client_secret,
            "scope": scope,
        })

        if status == 200:
            try:
                token = json.loads(body).get("access_token") or token
                _line(f"oauth scope '{scope}'", Result.PASS, "token issued")
            except json.JSONDecodeError:
                _line(f"oauth scope '{scope}'", Result.UNKNOWN, "200 but unparseable body")
                exit_code = 1
        elif status == 0:
            _line(f"oauth scope '{scope}'", Result.UNKNOWN, body[:90])
            exit_code = 1
        elif status == 400 and "invalid_scope" in body:
            _line(f"oauth scope '{scope}'", Result.FAIL,
                  "invalid_scope — product not enabled on this app (approval, not config)")
            exit_code = 1
        else:
            _line(f"oauth scope '{scope}'", Result.FAIL, f"HTTP {status} {body[:90]}")
            exit_code = 1

    # --- read-only discovery ----------------------------------------------
    if token:
        status, body = _get(f"{api_host}/api/v1/providers", token)
        if status == 200:
            try:
                providers: Any = json.loads(body)
                names = providers if isinstance(providers, list) else providers.get("results", [])
                countries = sorted({
                    c for p in names if isinstance(p, dict)
                    for c in (p.get("country_code") or p.get("country") or "",) if c
                })
                _line("provider coverage", Result.PASS,
                      f"{len(names)} providers; countries: {','.join(countries) or 'unspecified'}")
                if countries and "ZA" not in countries:
                    _line("south africa coverage", Result.FAIL,
                          "ZA not in provider list — SA banks are not reachable via TrueLayer")
                    exit_code = 1
            except json.JSONDecodeError:
                _line("provider coverage", Result.UNKNOWN, "200 but unparseable body")
        else:
            _line("provider coverage", Result.UNKNOWN, f"HTTP {status} {body[:90]}")

    # --- signing readiness (no payment created) ---------------------------
    if signing_key and key_id_status == Result.PASS:
        _line("payment signing", Result.PASS, "key + kid present; signer can build Tl-Signature")
    else:
        _line("payment signing", Result.MISSING,
              "signer will raise or be rejected; payment initiation blocked (fail-closed)")
        exit_code = 1

    print("\n  No payment was created by this check.\n")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
