"""Azure auth helpers — mint short-lived Entra tokens for Azure OpenAI /
Cognitive Services via ``DefaultAzureCredential``.

Auth precedence mirrors the desktop client exactly:
    1. AZURE_OPENAI_API_KEY   (static key header ``api-key``)
    2. AZURE_OPENAI_AD_TOKEN  (pre-minted bearer)
    3. Entra token via DefaultAzureCredential (az login / Managed / Workload
       Identity) — the sovereign default. Nothing hardcoded.

The Entra token is cached in-process and refreshed ~60s before expiry.
"""
from __future__ import annotations

import threading
import time

from azure.core.credentials import AccessToken
from azure.identity import DefaultAzureCredential

from .config import COGNITIVE_SERVICES_SCOPE, Settings

_lock = threading.Lock()
_credential: DefaultAzureCredential | None = None
_cached: AccessToken | None = None


def _get_credential() -> DefaultAzureCredential:
    global _credential
    if _credential is None:
        _credential = DefaultAzureCredential(exclude_interactive_browser_credential=True)
    return _credential


def _entra_token() -> str:
    global _cached
    now = time.time()
    with _lock:
        if _cached is not None and _cached.expires_on - now > 60:
            return _cached.token
        token = _get_credential().get_token(COGNITIVE_SERVICES_SCOPE)
        if not token or not token.token:
            raise RuntimeError(
                "Could not obtain an Entra token for Azure OpenAI. Sign in with "
                "`az login`, run under a Managed/Workload Identity, or set "
                "AZURE_OPENAI_API_KEY."
            )
        _cached = token
        return token.token


def azure_openai_headers(settings: Settings) -> dict[str, str]:
    """Return the auth header for an Azure OpenAI / Cognitive Services request."""
    if settings.azure_openai_api_key:
        return {"api-key": settings.azure_openai_api_key}
    if settings.azure_openai_ad_token:
        return {"Authorization": f"Bearer {settings.azure_openai_ad_token}"}
    return {"Authorization": f"Bearer {_entra_token()}"}


def azure_auth_mode(settings: Settings) -> str:
    if settings.azure_openai_api_key:
        return "api-key"
    if settings.azure_openai_ad_token:
        return "static-token"
    return "entra"
