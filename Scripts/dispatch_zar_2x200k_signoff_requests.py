#!/usr/bin/env python3
"""Dispatch dual sign-off approval requests — ZAR 2x200k Investec batch.

Posts an approval-request message to the KoreNet treasury Teams channel and
sends HTML email to the designated Treasury and Legal signers (Zaheer Sheikh,
Guy Vandal), CC Bryan. Notification only — does NOT sign, approve, release,
or transmit anything. The sign-off itself is a separate human action by each
named signer at approvals.korenet.cloud.

Owner directive 2026-10-12 (Bryan Maiden): "resend these for approval" —
the two ZAR 200,000.00 Investec nostro disbursements executed 2026-10-05,
resynced (12/12 steps HTTP 200) and backfilled 2026-10-09/10 under
correlation 98a7a0ee-e598-4413-99f4-e87b6fa837bf, documented via canonical
PayPack777 packs. These payments are already SETTLED — this is sign-off for
the record (post-execution ratification of the executed instructions and
their resync/backfill evidence), not a pre-placement gate.

Approval requests were created via POST /api/v1/approvals/for-payment
(maker bryan@korenet.cloud, 2-of-2 required approvers, 72h expiry):
  TymeBank leg -> ac5de5ad-2ea2-4e77-b864-646fd7cc3809  PENDING_CHECKER
  FNB leg      -> 048eae51-96d7-4a36-9477-003b78e1b23c  PENDING_CHECKER

SP creds resolve from the cluster secret store (MicrosoftGraph__*) via
korenet_cluster_keys; Teams posts via the KoreHQ bot (Bot Framework), same
path as dispatch_zar_batch_signoff_requests.py / dispatch_treasury_signoff_batch2.py.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import requests

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "Scripts"))
import korenet_cluster_keys as kck  # noqa: E402

TREASURY = {"name": "Zaheer Sheikh", "email": "zaheer@korenet.cloud"}
LEGAL = {"name": "Guy Vandal", "email": "guy@korenet.cloud"}
CC = ["bryan@korenet.cloud"]

FROM_PRIMARY = "bryan@korenet.cloud"
FROM_FALLBACK = "acbops@korenet.cloud"

BATCH = "ZAR-2X200K-PAYPACK777-20261012"

SUBJECT = (
    "ACTION REQUIRED — Dual sign-off for the record: 2x ZAR 200,000 Investec "
    "disbursements (TymeBank + FNB) — PayPack777"
)

LEGS = [
    {
        "label": "A1 — KMS Mogomotsi, TymeBank",
        "amount": "ZAR 200,000.00",
        "detail": "TymeBank acct 51025694830, branch 67891 (CBZAZAJJ) — "
        "RTC domestic settlement, T+0 — kore_id KORE-TXN-31D9775A-9DC0",
        "ref": "MX-20261005-MOGOMOTSI200K / STTL-202610051116564828 / "
        "TXN-US-QGM-INVESTEC-KMS-MOGOMOTSI-20261005111303",
        "uetr": "882b07d7-41eb-46b8-ad12-20a5e42c929d",
        "requestId": "ac5de5ad-2ea2-4e77-b864-646fd7cc3809",
        "source": "Investec nostro 50023258486 (IVESZAJJ), vault "
        "INVESTEC-NOSTRO-MARJORIE-20B, funding INFINITY_FUND",
        "note": "Executed 2026-10-05; resynced + backfilled 2026-10-09/10 "
        "(12/12 resync steps HTTP 200; gl_posted, 15+15 sync rows, "
        "PAYMENT + ACK_POSTING_ACCEPTED anchors ACTIVE). "
        "PayPack777 pack: PAY_PACK_v777_MX-20261005-ZAR200K-KMS-MOGOMOTSI.pdf",
    },
    {
        "label": "A2 — LSM Distributors (Pty) Ltd t/a Porsche Centre Johannesburg, FNB",
        "amount": "ZAR 200,000.00",
        "detail": "FNB acct 50610010270, branch 254005 (FIRNZAJJ) — "
        "RTC domestic settlement, T+0 — kore_id KORE-TXN-309AB37D-8D37",
        "ref": "MX-20261005-PORSCHE200K / STTL-202610051122001422 / "
        "TXN-US-QGM-INVESTEC-LSM-PORSCHE-20261005111822 — "
        "bank confirmation ref VODS26X1W5XQ",
        "uetr": "db3b375d-5d33-40c4-85cb-a103d71a63db",
        "requestId": "048eae51-96d7-4a36-9477-003b78e1b23c",
        "source": "Investec nostro 50023258486 (IVESZAJJ), vault "
        "INVESTEC-NOSTRO-MARJORIE-20B, funding INFINITY_FUND",
        "note": "Executed 2026-10-05; resynced + backfilled 2026-10-09/10 "
        "(12/12 resync steps HTTP 200; gl_posted, 15+15 sync rows, "
        "PAYMENT + ACK_POSTING_ACCEPTED anchors ACTIVE). "
        "PayPack777 pack: PAY_PACK_v777_MX-20261005-ZAR200K-LSM-PORSCHE.pdf",
    },
]

NOTE = (
    "Owner directive (Bryan Maiden, 2026-10-12): the two ZAR 200,000.00 "
    "disbursements below were executed 2026-10-05 from the Investec nostro and "
    "are already SETTLED on the canonical ledger. They were resynced through the "
    "governed 12-step flow (12/12 HTTP 200) and backfilled into KoreNetProd on "
    "2026-10-09/10 — ledger mesh sync (UETR + UV), QGM anchors (PAYMENT + "
    "ACK_POSTING_ACCEPTED), RTN/DLT correlation and PayPack777 evidence packs "
    "are complete. PRE-ACK (internal posting acceptance) is recorded; "
    "ACK_BENEFICIARY_CREDITED remains pending bank-side evidence. "
    "Dual sign-off is requested FOR THE RECORD — post-execution ratification "
    "of the executed instructions and their resync/backfill evidence. "
    "Nothing is re-transmitted by this request. "
    "Evidence batch: " + BATCH + " — deliverables/paypack777-zar-2x200k/."
)


def _leg_rows_html() -> str:
    rows = []
    for leg in LEGS:
        rows.append(
            "<tr>"
            f"<td style='padding:8px;border-bottom:1px solid #ccc;'>"
            f"<strong>{leg['label']}</strong><br/><small>"
            f"{leg['detail']}<br/>"
            f"Source: {leg['source']}<br/>"
            f"Ref: <code>{leg['ref']}</code><br/>"
            f"UETR: <code>{leg['uetr']}</code><br/>"
            f"Approval request: <code>{leg['requestId']}</code><br/>"
            f"{leg['note']}</small></td>"
            f"<td style='padding:8px;border-bottom:1px solid #ccc;"
            f"vertical-align:top;'><strong>{leg['amount']}</strong></td></tr>"
        )
    return "".join(rows)


BODY_HTML = f"""<!DOCTYPE html><html><head><meta charset="UTF-8"></head>
<body style="font-family:'Segoe UI',Arial,sans-serif;line-height:1.6;color:#14243A;max-width:800px;margin:0 auto;padding:20px;">
<h2 style="color:#14243A;">Investec ZAR 2x200,000 Disbursements &mdash; Dual Sign-off for the Record</h2>
<p>{NOTE}</p>
<table style="border-collapse:collapse;width:100%;font-size:14px;">
<tr style="background:#14243A;color:#fff;">
<th style="padding:8px;text-align:left;">Instruction</th>
<th style="padding:8px;text-align:left;">Amount</th></tr>
{_leg_rows_html()}
</table>
<p><strong>To sign:</strong> use the approvals console at
<a href="https://approvals.korenet.cloud">approvals.korenet.cloud</a> quoting
the approval request ID or UETR above. Sign as <strong>yourself only</strong>
&mdash; Treasury signs the Treasury leg, Legal signs the Legal leg
(2-of-2 required).</p>
<p>Evidence pack: <code>deliverables/paypack777-zar-2x200k/</code>
(PayPack777 PDFs + MT103 / PACS.008 / MT950 + resync logs + backfill SQL).</p>
<p>&mdash; KoreNet Settlement Operations (automated dispatch on owner directive)</p>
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


def send_email(tok: str, mailbox: str) -> int:
    message = {
        "message": {
            "subject": SUBJECT,
            "body": {"contentType": "HTML", "content": BODY_HTML},
            "toRecipients": [
                {"emailAddress": {"address": a}}
                for a in (TREASURY["email"], LEGAL["email"])
            ],
            "ccRecipients": [{"emailAddress": {"address": a}} for a in CC],
            "from": {"emailAddress": {"address": mailbox}},
        },
        "saveToSentItems": True,
    }
    resp = requests.post(
        f"https://graph.microsoft.com/v1.0/users/{mailbox}/sendMail",
        headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
        json=message,
        timeout=30,
    )
    return resp.status_code


def _bot_token(app_id: str, app_secret: str, tenant_id: str) -> str:
    resp = requests.post(
        f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token",
        data={
            "client_id": app_id,
            "client_secret": app_secret,
            "scope": "https://api.botframework.com/.default",
            "grant_type": "client_credentials",
        },
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


def post_teams_card(channel_id: str) -> int:
    """Post the sign-off card via Bot Framework (KoreHQ bot) to the channel."""
    import base64
    import subprocess

    def sec(secret: str, key: str, ns: str = "default") -> str:
        r = subprocess.run(
            [
                "kubectl",
                "--context",
                "akskoreneet",
                "-n",
                ns,
                "get",
                "secret",
                secret,
                "-o",
                f"jsonpath={{.data.{key}}}",
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        return base64.b64decode(r.stdout).decode()

    bot_app_id = os.environ.get(
        "TEAMS_BOT_APP_ID", "2a711324-b907-4c32-a794-05716a312528"
    )  # KoreHQ
    bot_secret = sec(
        "teams-bot-agents", os.environ.get("TEAMS_BOT_SECRET_KEY_NAME", "korehq-secret")
    )
    tenant_id = os.environ.get(
        "TEAMS_BOT_TENANT_ID", "c44685be-fd01-4433-a3b6-c46d3e11b82c"
    )
    service_url = os.environ.get(
        "TEAMS_BOT_SERVICE_URL", "https://smba.trafficmanager.net/amer/"
    )

    tok = _bot_token(bot_app_id, bot_secret, tenant_id)

    facts = [
        {
            "title": leg["label"],
            "value": f"{leg['amount']} — UETR {leg['uetr']} — req {leg['requestId'][:8]}…",
        }
        for leg in LEGS
    ]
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
                            "text": "Investec ZAR 2x200k — Dual Sign-off for the Record",
                            "weight": "Bolder",
                            "size": "Large",
                            "color": "Attention",
                        },
                        {"type": "TextBlock", "text": NOTE, "wrap": True},
                        {"type": "FactSet", "facts": facts},
                        {
                            "type": "TextBlock",
                            "text": (
                                "Sign at approvals.korenet.cloud quoting the "
                                "approval request ID or UETR. Treasury signs the "
                                "Treasury leg, Legal signs the Legal leg "
                                "(Zaheer Sheikh / Guy Vandal)."
                            ),
                            "wrap": True,
                        },
                        {
                            "type": "TextBlock",
                            "text": f"Evidence batch: {BATCH} — deliverables/paypack777-zar-2x200k/",
                            "size": "Small",
                            "isSubtle": True,
                            "wrap": True,
                        },
                    ],
                },
            }
        ],
    }
    import urllib.parse

    resp = requests.post(
        f"{service_url}v3/conversations/{urllib.parse.quote(channel_id, safe='')}/activities",
        headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
        json=card,
        timeout=30,
    )
    return resp.status_code


def main() -> int:
    store = kck.cluster_secrets()
    sp = {
        "clientId": store.get("MicrosoftGraph__ClientId")
        or store.get("AZURE_AD_CLIENT_ID"),
        "clientSecret": store.get("MicrosoftGraph__ClientSecret")
        or store.get("AZURE_AD_CLIENT_SECRET"),
        "tenantId": store.get("MicrosoftGraph__TenantId")
        or store.get("AZURE_AD_TENANT_ID"),
    }
    if not sp.get("clientId"):
        print("no SP creds resolvable", file=sys.stderr)
        return 1

    channel_id = os.environ.get(
        "TEAMS_TREASURY_CHANNEL_ID", "19:fee1d1758efc40909d6d5fede9d9ec3b@thread.tacv2"
    )

    tok = token(sp)
    print("token acquired")

    for mailbox in (FROM_PRIMARY, FROM_FALLBACK):
        code = send_email(tok, mailbox)
        print(f"sendMail from {mailbox}: {code}")
        if code in (200, 202):
            break

    code = post_teams_card(channel_id)
    print(f"teams channel post: {code}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
