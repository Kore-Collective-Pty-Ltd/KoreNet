from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
import urllib.request
import uuid
from typing import Any, Dict, Optional

from core.eventbus.bus import EventBus

# --- Secured wiring (estate gap: missing-secured) ----------------------------
# Uniform agent posture (AGENTS.md): secrets resolve from env -> Azure Key
# Vault (AZURE_VAULT_NAME, default koreconfigsa) via DefaultAzureCredential /
# Workload Identity — never inline. Every outbound call carries a LICK
# HMAC-SHA256 signature (x-lick-ts/x-lick-sig dual-stamped with the fleet
# X-Kore-LICK-* header names), keyed on the LICK secret resolved from
# KORE_LICK_HMAC_KEY env or Key Vault — same scheme as
# Scripts/korenet_lick_client.compute_hex_hmac and kore_lick_key_shim.py.
# JWT is not applicable here: a Teams incoming webhook authenticates via the
# webhook URL itself, not a bearer token.
_KV_VAULT = os.environ.get("AZURE_VAULT_NAME", "koreconfigsa")


def _kv_secret(name: str) -> Optional[str]:
    """Best-effort Key Vault lookup; returns None when KV is unreachable."""
    try:
        from azure.identity import DefaultAzureCredential
        from azure.keyvault.secrets import SecretClient

        client = SecretClient(
            vault_url=f"https://{_KV_VAULT}.vault.azure.net",
            credential=DefaultAzureCredential(),
        )
        return client.get_secret(name).value
    except Exception:
        return None


def _resolve_webhook_url() -> Optional[str]:
    """Teams webhook URL: explicit arg wins, then operator-injected env, then
    Key Vault (teams-webhook-url / TEAMS-WEBHOOK-URL). Never hardcoded."""
    for env_name in ("TEAMS_WEBHOOK_URL", "TEAMS_WEBHOOK"):
        value = os.environ.get(env_name)
        if value:
            return value
    for kv_name in ("teams-webhook-url", "TEAMS-WEBHOOK-URL"):
        value = _kv_secret(kv_name)
        if value:
            return value
    return None


def _lick_key() -> Optional[bytes]:
    """LICK HMAC key bytes: env first, then Key Vault via kore_lick_key_shim
    (fail-closed shim is wrapped — unsigned send is permitted for an external
    webhook, but flagged on the event-bus record)."""
    raw = os.environ.get("KORE_LICK_HMAC_KEY") or os.environ.get("LICK_HMAC_KEY")
    if not raw:
        try:
            from kore_lick_key_shim import fetch_lick_hmac_key_from_azure

            return fetch_lick_hmac_key_from_azure()
        except Exception:
            return None
    try:
        return base64.b64decode(raw, validate=True)
    except Exception:
        return raw.encode("utf-8")


def _lick_headers(body: bytes, key: Optional[bytes]) -> Dict[str, str]:
    """Fleet LICK signature headers: sig = HMAC-SHA256(key, body + "\\n" + ts)
    hex — the Scripts/korenet_lick_client.compute_hex_hmac contract —
    dual-stamped as x-lick-ts/x-lick-sig and X-Kore-LICK-*."""
    if not key:
        return {}
    ts = str(int(time.time()))
    nonce = str(uuid.uuid4())
    sig = hmac.new(key, body + b"\n" + ts.encode(), hashlib.sha256).hexdigest()
    return {
        "x-lick-ts": ts,
        "x-lick-sig": sig,
        "X-Kore-LICK-Signature": sig,
        "X-Kore-LICK-Timestamp": ts,
        "X-Kore-LICK-Nonce": nonce,
    }


class TeamsNotifier:
    def __init__(
        self, webhook_url: Optional[str] = None, event_bus: Optional[EventBus] = None
    ) -> None:
        webhook_url = webhook_url or _resolve_webhook_url()
        if not webhook_url:
            raise ValueError(
                "Teams webhook URL unresolved — pass webhook_url, set "
                "TEAMS_WEBHOOK_URL, or store teams-webhook-url in Azure Key "
                "Vault (AZURE_VAULT_NAME, default koreconfigsa). Fail-closed."
            )
        if not webhook_url.startswith("https://"):
            raise ValueError(
                "Teams webhook URL must be HTTPS — a plaintext endpoint would "
                "expose card payloads on the wire."
            )
        self._webhook_url = webhook_url
        self._event_bus = event_bus
        self._lick_key = _lick_key()

    def build_adaptive_card(
        self,
        *,
        title: str,
        correlation_id: str,
        severity: str,
        facts: Dict[str, Any],
    ) -> Dict[str, Any]:
        return {
            "type": "message",
            "attachments": [
                {
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "content": {
                        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                        "type": "AdaptiveCard",
                        "version": "1.5",
                        "body": [
                            {
                                "type": "TextBlock",
                                "size": "Large",
                                "weight": "Bolder",
                                "text": title,
                            },
                            {
                                "type": "FactSet",
                                "facts": [
                                    {"title": "Severity", "value": severity},
                                    {"title": "Correlation", "value": correlation_id},
                                ]
                                + [
                                    {"title": str(k), "value": str(v)}
                                    for k, v in facts.items()
                                ],
                            },
                        ],
                    },
                }
            ],
        }

    def send_card(
        self, card_payload: Dict[str, Any], correlation_id: str
    ) -> Dict[str, Any]:
        data = json.dumps(card_payload).encode("utf-8")
        lick_headers = _lick_headers(data, self._lick_key)
        req = urllib.request.Request(
            self._webhook_url,
            data=data,
            headers={"Content-Type": "application/json", **lick_headers},
            method="POST",
        )

        with urllib.request.urlopen(req, timeout=10) as response:
            status_code = response.getcode()

        if self._event_bus is not None:
            self._event_bus.publish(
                "korenet-ops-events",
                {
                    "correlationId": correlation_id,
                    "runbookId": "RB-MASTER-SOVEREIGN-FULL-STACK-V1",
                    "stage": "teams.notify",
                    "status": "DELIVERED" if 200 <= status_code < 300 else "FAILED",
                    "timestampUtc": _utc(),
                    "payload": {
                        "httpStatus": status_code,
                        "lickSigned": bool(lick_headers),
                    },
                },
            )

        return {"accepted": 200 <= status_code < 300, "statusCode": status_code}


def _utc() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
