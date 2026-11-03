"""M365 / Entra ID authentication for KoreNet signing tools.

Device-code flow via MSAL PublicClientApplication. The signed-in user's
UPN and token claims are bound into every signature envelope so each
signature is provably attributable to an M365 identity, not just a key.

Required env:
    KORENET_ENTRA_TENANT_ID   - Entra tenant GUID
    KORENET_SIGNING_CLIENT_ID - App registration (public client, device code enabled)
"""

from __future__ import annotations

import json
import os
import sys

import msal

SCOPE = ["User.Read"]


def _fail(message: str) -> None:
    print(json.dumps({"status": "FAILED", "error": message}), file=sys.stderr)
    raise SystemExit(2)


def authenticate() -> dict:
    """Device-code M365 sign-in. Returns {upn, oid, claims}."""
    tenant = os.environ.get("KORENET_ENTRA_TENANT_ID", "").strip()
    client_id = os.environ.get("KORENET_SIGNING_CLIENT_ID", "").strip()
    if not tenant or not client_id:
        _fail(
            "KORENET_ENTRA_TENANT_ID and KORENET_SIGNING_CLIENT_ID must be set "
            "for M365 authentication"
        )
    app = msal.PublicClientApplication(
        client_id, authority=f"https://login.microsoftonline.com/{tenant}"
    )
    accounts = app.get_accounts()
    result = (
        app.acquire_token_silent(SCOPE, account=accounts[0]) if accounts else None
    )
    if not result:
        flow = app.initiate_device_flow(scopes=SCOPE)
        if "user_code" not in flow:
            _fail(f"device flow initiation failed: {flow.get('error_description')}")
        print(flow["message"], file=sys.stderr)
        result = app.acquire_token_by_device_flow(flow)
    if "access_token" not in result:
        _fail(f"M365 authentication failed: {result.get('error_description')}")
    claims = result.get("id_token_claims") or {}
    upn = (
        claims.get("preferred_username")
        or claims.get("upn")
        or claims.get("email")
        or ""
    )
    if not upn:
        _fail("M365 token issued but contains no UPN claim")
    return {"upn": upn.lower(), "oid": claims.get("oid", ""), "claims": claims}
