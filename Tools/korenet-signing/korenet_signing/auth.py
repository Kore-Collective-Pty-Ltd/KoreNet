"""M365 / Entra ID authentication for KoreNet signing tools.

Device-code flow via MSAL PublicClientApplication. The signed-in user's
UPN and token claims are bound into every signature envelope so each
signature is provably attributable to an M365 identity, not just a key.

Required env:
    KORENET_ENTRA_TENANT_ID   - Entra tenant GUID
    KORENET_SIGNING_CLIENT_ID - App registration (public client, device code enabled)

Optional env:
    KORENET_MSAL_CACHE        - path of the persistent token cache file.
                                Default %USERPROFILE%\\.korenet-signing\\msal-cache.bin
                                (a completed device sign-in is reused silently
                                until the refresh token expires).
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import msal

SCOPE = ["User.Read"]


def _fail(message: str) -> None:
    print(json.dumps({"status": "FAILED", "error": message}), file=sys.stderr)
    raise SystemExit(2)


def _token_cache() -> msal.SerializableTokenCache:
    """Load (or create) the persistent MSAL token cache.

    Without this every invocation forced a new device-code round-trip; the
    cache file holds the refresh token so acquire_token_silent succeeds on
    later runs. Stored under the signing user's profile, chmod 600.
    """
    cache_path = Path(
        os.environ.get("KORENET_MSAL_CACHE", "").strip()
        or (Path.home() / ".korenet-signing" / "msal-cache.bin")
    )
    cache = msal.SerializableTokenCache()
    if cache_path.is_file():
        try:
            cache.deserialize(cache_path.read_text(encoding="utf-8"))
        except Exception:
            # Corrupt cache -> start clean rather than fail the ceremony.
            cache = msal.SerializableTokenCache()
    return cache, cache_path


def _persist_cache(cache: msal.SerializableTokenCache, cache_path: Path) -> None:
    if not cache.has_state_changed:
        return
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(cache.serialize(), encoding="utf-8")
    try:
        os.chmod(cache_path, 0o600)
    except OSError:
        pass


def authenticate() -> dict:
    """Device-code M365 sign-in. Returns {upn, oid, claims}."""
    tenant = os.environ.get("KORENET_ENTRA_TENANT_ID", "").strip()
    client_id = os.environ.get("KORENET_SIGNING_CLIENT_ID", "").strip()
    if not tenant or not client_id:
        _fail(
            "KORENET_ENTRA_TENANT_ID and KORENET_SIGNING_CLIENT_ID must be set "
            "for M365 authentication"
        )
    cache, cache_path = _token_cache()
    app = msal.PublicClientApplication(
        client_id,
        authority=f"https://login.microsoftonline.com/{tenant}",
        token_cache=cache,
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
    _persist_cache(cache, cache_path)
    claims = result.get("id_token_claims") or {}
    upn = (
        claims.get("preferred_username")
        or claims.get("upn")
        or claims.get("email")
        or ""
    )
    oid = claims.get("oid", "")
    if not upn:
        # Some responses carry only the access token (no id_token claims).
        # Fall back to Graph /me — the UPN must be provable either way.
        try:
            import urllib.request

            req = urllib.request.Request(
                "https://graph.microsoft.com/v1.0/me?$select=userPrincipalName,id",
                headers={"Authorization": f"Bearer {result['access_token']}"},
            )
            me = json.loads(urllib.request.urlopen(req, timeout=15).read())
            upn = me.get("userPrincipalName", "")
            oid = oid or me.get("id", "")
        except Exception as exc:  # noqa: BLE001
            _fail(f"M365 token has no UPN claim and Graph /me lookup failed: {exc}")
    if not upn:
        _fail("M365 token issued but contains no UPN claim")
    return {"upn": upn.lower(), "oid": oid, "claims": claims}
