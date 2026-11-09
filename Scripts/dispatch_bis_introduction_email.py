#!/usr/bin/env python3
"""Dispatch the KoreNation BIS introduction letter via Microsoft Graph sendMail.

Mirrors dispatch_investec_account_closure_ops_email.py: SP creds from
``Azure_Service_Principal`` env JSON (or azure-sp-credentials Key Vault value
injected by the caller), HTML body, PDF attachment, saveToSentItems.
"""

from __future__ import annotations

import base64
import json
import os
import sys
from pathlib import Path

import requests

REPO = Path(__file__).resolve().parent.parent
LETTER = REPO / "deliverables/korenation-correspondence/2026-09-26/KORENATION_BIS_INTRODUCTION_LETTER_26September2026.pdf"

TO = ["sarah.bell@bis.org"]
CC = ["nasim@korenet.cloud"]
SUBJECT = "Introduction via Nasim Siddiqi - KoreNet Omega 777 & BIS engagement (letter attached)"
FROM_PRIMARY = "bryan@korenet.cloud"
FROM_FALLBACK = "acbops@korenet.cloud"

BODY_HTML = """<!DOCTYPE html><html><head><meta charset="UTF-8"></head>
<body style="font-family:'Segoe UI',Arial,sans-serif;line-height:1.6;color:#14243A;max-width:720px;margin:0 auto;padding:20px;">
<p>Dear Ms Bell,</p>
<p>Nasim Siddiqi kindly referred me to you &mdash; please find attached a letter
introducing KoreNet and our Omega&nbsp;777 programme.</p>
<p>In brief, I'm writing to open two conversations: first, how KoreNet &mdash;
treasury to the Africa Central Bank &mdash; and BIS might work hand in hand,
including the 250&nbsp;billion KoreGrant allocation declared to BIS under our
CSRB programme; and second, a request for an introduction to a senior contact
at ABN&nbsp;AMRO, where a significant portion of our assets and funds are held.</p>
<p>I'd welcome a short call at your convenience to discuss KoreNet Omega&nbsp;777
and a closer working relationship. All the detail is in the attached letter.</p>
<p>With kind regards,</p>
<p><strong>Bryan Maiden</strong><br>
KoreNet &mdash; Treasury, Africa Central Bank<br>
bryan@korenet.cloud</p>
</body></html>"""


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


def send(tok: str, mailbox: str) -> requests.Response:
    message = {
        "message": {
            "subject": SUBJECT,
            "body": {"contentType": "HTML", "content": BODY_HTML},
            "toRecipients": [{"emailAddress": {"address": a}} for a in TO],
            "ccRecipients": [{"emailAddress": {"address": a}} for a in CC],
            "from": {"emailAddress": {"address": mailbox}},
            "attachments": [{
                "@odata.type": "#microsoft.graph.fileAttachment",
                "name": LETTER.name,
                "contentType": "application/pdf",
                "contentBytes": base64.b64encode(LETTER.read_bytes()).decode("ascii"),
            }],
        },
        "saveToSentItems": True,
    }
    return requests.post(
        f"https://graph.microsoft.com/v1.0/users/{mailbox}/sendMail",
        json=message,
        headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
        timeout=60,
    )


def main() -> int:
    if not LETTER.exists():
        raise SystemExit(f"letter missing: {LETTER}")
    sp = json.loads(os.environ["Azure_Service_Principal"])
    tok = token(sp)

    resp = send(tok, FROM_PRIMARY)
    mailbox = FROM_PRIMARY
    if resp.status_code in (401, 403):
        print(f"{FROM_PRIMARY} send -> {resp.status_code}; retrying {FROM_FALLBACK}")
        resp = send(tok, FROM_FALLBACK)
        mailbox = FROM_FALLBACK
    print(f"sendMail via {mailbox} -> {resp.status_code}")
    if resp.status_code >= 300:
        print(resp.text[:400])
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
