"""Operational Teams alert delivery for PCR errors."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any, Dict, Tuple

from .config import Settings


def send_teams_alert(settings: Settings, envelope: Dict[str, Any]) -> Tuple[bool, str]:
    """Post an error envelope to Teams without exposing webhook credentials."""
    if not settings.teams_webhook_url:
        return False, "TEAMS_WEBHOOK_URL not configured"

    error = envelope.get("error") or {}
    card = {
        "type": "message",
        "attachments": [
            {
                "contentType": "application/vnd.microsoft.card.adaptive",
                "content": {
                    "type": "AdaptiveCard",
                    "version": "1.4",
                    "body": [
                        {
                            "type": "TextBlock",
                            "text": "Payment Confirmation Reconciler error",
                            "weight": "bolder",
                            "size": "medium",
                        },
                        {
                            "type": "TextBlock",
                            "text": f"severity: {envelope['severity']}",
                            "wrap": True,
                        },
                        {
                            "type": "TextBlock",
                            "text": f"errorCode: {envelope['errorCode']}",
                            "wrap": True,
                        },
                        {
                            "type": "TextBlock",
                            "text": f"message: {error.get('message', '')}",
                            "wrap": True,
                        },
                        {
                            "type": "TextBlock",
                            "text": f"correlationId: {envelope['correlationId']}",
                            "isSubtle": True,
                            "wrap": True,
                        },
                    ],
                },
            }
        ],
    }
    request = urllib.request.Request(
        settings.teams_webhook_url,
        data=json.dumps(card).encode("utf-8"),
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(
            request, timeout=settings.teams_timeout_s
        ) as response:  # nosec B310 - URL is trusted Key Vault configuration
            if 200 <= response.status < 300:
                return True, ""
            return False, f"Teams returned HTTP {response.status}"
    except urllib.error.HTTPError as exc:
        return False, f"Teams returned HTTP {exc.code}"
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        return False, str(exc)
