#!/usr/bin/env python3
"""Check Graph sent-items for Welcome + OAuth credential request emails."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

import requests

REPO = Path(__file__).resolve().parents[1]
VAULT = os.getenv("KORENET_KEYVAULT_NAME", "koreconfigsa")
SENDER = os.getenv("KORENET_GRAPH_SENDER_UPN", "bryan@korenet.cloud")


def _kv(name: str) -> str:
    proc = subprocess.run(
        ["az", "keyvault", "secret", "show", "--vault-name", VAULT, "--name", name, "--query", "value", "-o", "tsv"],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Key Vault secret missing: {name}")
    return (proc.stdout or "").strip()


def main() -> int:
    try:
        import msal  # type: ignore
    except ImportError:
        print(json.dumps({"error": "msal_not_installed"}))
        return 1

    tenant = os.getenv("AZURE_TENANT_ID") or _kv("AZURE-TENANT-ID")
    client_id = os.getenv("AZURE_CLIENT_ID") or _kv("AZURE-CLIENT-ID")
    client_secret = os.getenv("AZURE_CLIENT_SECRET") or _kv("AZURE-CLIENT-SECRET")

    app = msal.ConfidentialClientApplication(
        client_id,
        authority=f"https://login.microsoftonline.com/{tenant}",
        client_credential=client_secret,
    )
    result = app.acquire_token_for_client(scopes=["https://graph.microsoft.com/.default"])
    if not result or "access_token" not in result:
        print(json.dumps({"error": "graph_token_failed", "detail": result}))
        return 1

    token = result["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    url = (
        f"https://graph.microsoft.com/v1.0/users/{SENDER}/mailFolders/sentitems/messages"
        "?$top=50&$orderby=sentDateTime desc"
        "&$select=subject,sentDateTime,toRecipients,internetMessageId,hasAttachments"
    )
    resp = requests.get(url, headers=headers, timeout=60)
    if not resp.ok:
        print(json.dumps({"error": "sentitems_query_failed", "status": resp.status_code, "body": resp.text[:1500]}))
        return 1

    messages = []
    for m in resp.json().get("value", []):
        subject = str(m.get("subject") or "")
        if "Welcome + OAuth" not in subject:
            continue
        to_addrs = [
            (x.get("emailAddress") or {}).get("address")
            for x in (m.get("toRecipients") or [])
        ]
        messages.append(
            {
                "subject": subject,
                "sentDateTime": m.get("sentDateTime"),
                "to": to_addrs,
                "internetMessageId": m.get("internetMessageId"),
            }
        )

    expected_ms = {
        "bryan@korenet.cloud",
        "wealth.management@morganstanley.com",
        "abbas.baqueri@morganstanley.com",
        "alexandra.sterling@morganstanley.com",
    }
    expected_barc = {
        "bryan@korenet.cloud",
        "integration@barclays.com",
        "operations@barclays.com",
        "onboarding@korenet.cloud",
    }

    ms_found = set()
    barc_found = set()
    for msg in messages:
        for addr in msg.get("to") or []:
            if not addr:
                continue
            low = addr.lower()
            if "morganstanley" in low or low == "bryan@korenet.cloud":
                if "MSNYUS33" in msg.get("subject", ""):
                    ms_found.add(low)
            if "barclays" in low or low in ("bryan@korenet.cloud", "onboarding@korenet.cloud"):
                if "BARCGB22" in msg.get("subject", ""):
                    barc_found.add(low)

    report = {
        "checkedAtUtc": datetime.now(timezone.utc).isoformat(),
        "sender": SENDER,
        "graphSentItemsAccepted": True,
        "welcomeOAuthMessagesInSentItems": messages,
        "deliveryInterpretation": {
            "note": "Graph 202 + presence in Sent Items means Microsoft accepted and queued the message. "
            "It does NOT prove external delivery (MS/Barclays inboxes) or that messages were not bounced.",
            "morganStanleyRecipientsExpected": sorted(expected_ms),
            "morganStanleyRecipientsFoundInSentItems": sorted(ms_found),
            "barclaysRecipientsExpected": sorted(expected_barc),
            "barclaysRecipientsFoundInSentItems": sorted(barc_found),
        },
    }
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
