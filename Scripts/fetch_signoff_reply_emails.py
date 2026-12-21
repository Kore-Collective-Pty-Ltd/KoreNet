#!/usr/bin/env python3
"""Fetch dual sign-off reply emails (read-only Graph query).

Locates replies to the ZAR-batch sign-off dispatch so approvals can be
recorded against each instruction with real email provenance (message id,
sender, timestamp, statement). Prints nothing secret.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import requests

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "Scripts"))
import korenet_cluster_keys as kck  # noqa: E402

MAILBOX = "bryan@korenet.cloud"
SUBJECT_KEY = "Sovereign disbursement dual sign-off"
SIGNERS = {"zaheer@korenet.cloud", "guy@korenet.cloud"}


def token(sp: dict) -> str:
    resp = requests.post(
        f"https://login.microsoftonline.com/{sp['tenantId']}/oauth2/v2.0/token",
        data={
            "client_id": sp["clientId"],
            "client_secret": sp["clientSecret"],
            "scope": "https://graph.microsoft.com/.default",
            "grant_type": "client_credentials",
        },
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


def main() -> int:
    store = kck.cluster_secrets()
    sp = {
        "clientId": store.get("MicrosoftGraph__ClientId") or store.get("AZURE_AD_CLIENT_ID"),
        "clientSecret": store.get("MicrosoftGraph__ClientSecret") or store.get("AZURE_AD_CLIENT_SECRET"),
        "tenantId": store.get("MicrosoftGraph__TenantId") or store.get("AZURE_AD_TENANT_ID"),
    }
    if not sp.get("clientId"):
        print("no SP creds resolvable", file=sys.stderr)
        return 1

    tok = token(sp)
    h = {"Authorization": f"Bearer {tok}", "ConsistencyLevel": "eventual"}

    # Replies land in Inbox; search subject fragment, then filter senders.
    resp = requests.get(
        f"https://graph.microsoft.com/v1.0/users/{MAILBOX}/messages",
        headers=h,
        params={
            "$search": f'"subject:{SUBJECT_KEY}"',
            "$select": "id,subject,from,receivedDateTime,bodyPreview,conversationId",
            "$top": "50",
        },
        timeout=60,
    )
    if resp.status_code != 200:
        print(json.dumps({"error": "search_failed", "status": resp.status_code,
                          "detail": resp.text[:400]}))
        return 2

    items = resp.json().get("value", [])
    hits = []
    for m in items:
        sender = (m.get("from") or {}).get("emailAddress", {}).get("address", "").lower()
        hits.append({
            "id": m["id"],
            "conversationId": m.get("conversationId"),
            "from": sender,
            "isSigner": sender in SIGNERS,
            "receivedDateTime": m.get("receivedDateTime"),
            "subject": m.get("subject"),
            "bodyPreview": (m.get("bodyPreview") or "")[:600],
        })

    hits.sort(key=lambda x: x["receivedDateTime"] or "")
    print(json.dumps({"mailbox": MAILBOX, "count": len(hits), "messages": hits}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
