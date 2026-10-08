#!/usr/bin/env python3
"""Dispatch dual sign-off approval requests — ZAR-7777777-77 batch + related legs.

Posts an approval-request message to the KoreNet treasury Teams channel and
sends HTML email to the designated Treasury and Legal signers. Notification
only — does NOT sign, approve, release, or transmit anything. The sign-off
itself is a separate human action by each named signer.

These instructions were recorded 2026-10-06 via the governed runbook-executor
(ledger state INSTRUCTION_RECORDED / PENDING_EVIDENCE, nostro/gl unposted).
The canonical payments carry risk flag DUAL_APPROVAL_REQUIRED but no approval
envelope was generated — placement at the bank remains a manual operator
action. This script emits the approval requests for the record so the signers
can record dual approval against each instruction before placement proceeds.

SP creds resolve from the cluster secret store (MicrosoftGraph__*) via
korenet_cluster_keys; Teams IDs from env or the teams-eventbus-channels
configmap values passed in.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import requests

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "Scripts"))
import korenet_cluster_keys as kck  # noqa: E402

TREASURY = {
    "name": "Zaheer Sheikh",
    "email": "zaheer@korenet.cloud",
    "role": "treasury_primary",
}
LEGAL = {"name": "Guy Vandal", "email": "guy@korenet.cloud", "role": "legal_primary"}
CC = ["bryan@korenet.cloud"]

FROM_PRIMARY = "bryan@korenet.cloud"
FROM_FALLBACK = "acbops@korenet.cloud"

SUBJECT = "ACTION REQUIRED — Sovereign disbursement dual sign-off: 6 instructions pending (ZAR batch + MLG IOLTA)"

LEGS = [
    {
        "label": "Bryan Wayne Maiden — FNB SAMOS",
        "amount": "ZAR 7,777,777.77",
        "beneficiary": "Bryan Wayne Maiden — FNB acct 63143136273 (FIRNZAJJ)",
        "rail": "SAMOS RTGS via FNB settlement at SARB (SARBZAJP)",
        "uetr": "6f382472-a59b-4f0a-8f7d-7a51fced4620",
        "payment_id": "a18be9e7-8d07-4fc3-8776-0b4b6d6c6542",
        "runbook": "RB-INVESTEC-FNB-BW-MAIDEN-ZAR7777777-001",
        "recorded_at": "2026-10-06",
    },
    {
        "label": "Kore Chain (Pty) Ltd — FNB SAMOS",
        "amount": "ZAR 7,777,777.77",
        "beneficiary": "Kore Chain (Pty) Ltd — FNB acct 63193784006 (FIRNZAJJ)",
        "rail": "SAMOS RTGS via FNB settlement at SARB (SARBZAJP) — bank evidence e-stamp VODS2ZBR731Q",
        "uetr": "b2c4d6e8-1a3b-4c5d-9e7f-0a1b2c3d4e5f",
        "payment_id": "0bd6dc27-03b4-45f0-8236-e55757a8a5f8",
        "runbook": "RB-INVESTEC-FNB-KORE-CHAIN-ZAR7777777-001",
        "recorded_at": "2026-10-06",
    },
    {
        "label": "Delta Resorts (Pvt) Ltd — Bank of Ceylon SWIFT",
        "amount": "ZAR 7,777,777.77",
        "beneficiary": "DELTA RESORTS (PVT) LTD — Bank of Ceylon Male acct 6320339633 (BCEYMVMV)",
        "rail": "SWIFT MT103 + MT202COV (USD credit, bank-side ZAR→USD FX; correspondents BKTRUS33/HANYUS33)",
        "uetr": "9f1e7c3a-2b4d-4e5f-8a6b-0c1d2e3f4a5b",
        "payment_id": "20fcca0b-3b4a-4c8f-925a-0252586febb9",
        "runbook": "RB-INVESTEC-BCEY-DELTA-RESORTS-ZAR7777777-001",
        "recorded_at": "2026-10-06",
    },
    {
        "label": "Bhavir Rana — RMB SAMOS",
        "amount": "ZAR 7,777,777.77",
        "beneficiary": "Bhavir Rana — RMB Private Bank acct 62517810546 (FIRNZAJJ)",
        "rail": "SAMOS RTGS via FNB settlement at SARB (SARBZAJP) — bank evidence e-stamp VODSB3VGVQZQ",
        "uetr": "c5d7e9f1-2a4b-4c6d-8e0f-1b2c3d4e5f6a",
        "payment_id": "204a1716-673e-4c64-aaa8-41053560e4f8",
        "runbook": "RB-INVESTEC-FNB-BHAVIR-RANA-ZAR7777777-001",
        "recorded_at": "2026-10-06",
    },
    {
        "label": "Kore Collective Pty Ltd — FNB SAMOS",
        "amount": "ZAR 7,777,777.77",
        "beneficiary": "Kore Collective Pty Ltd — FNB acct 63193789155 (FIRNZAJJ)",
        "rail": "SAMOS RTGS — enterprise disbursement",
        "uetr": "efa7b375-6df1-4940-a131-68883872fb75",
        "payment_id": "c59e1e47-05a6-4ae9-b241-e92ae222ecd7",
        "runbook": "RB-INVESTEC-KORE-COLLECTIVE-ZAR7777777-001",
        "recorded_at": "2026-09-26",
    },
    {
        "label": "Media Law Group IOLTA — Wells Fargo Fedwire",
        "amount": "USD 7,777,777.77",
        "beneficiary": "Media Law Group Inc IOLTA Attorney Trust — acct 138135116634",
        "rail": "Fedwire — Citi treasury (RB-CITI-BOFA-MLG-IOLTA-FEDWIRE-USD7777777-001)",
        "uetr": "0837c361-fed7-40bb-b62a-a073765979ac",
        "payment_id": "f60f7314-6a15-4b00-9d5c-769b43a9f718",
        "runbook": "RB-CITI-BOFA-MLG-IOLTA-FEDWIRE-USD7777777-001",
        "recorded_at": "2026-10-06",
    },
]

NOTE = (
    "6 disbursement instructions are recorded on the canonical ledger "
    "(railsync.canonical_payment) as INSTRUCTION_RECORDED / PENDING_EVIDENCE with "
    "risk flag DUAL_APPROVAL_REQUIRED. KoreNet transmits no bank instruction — "
    "placement is a manual operator action at the instructing bank, gated on "
    "Treasury + Legal dual sign-off being on record. No approval envelopes exist "
    "for these instructions yet; please sign for the record so placement may "
    "proceed. Evidence pack: ZAR-7777777-77-BATCH-20261006."
)


def _leg_rows_html() -> str:
    rows = []
    for leg in LEGS:
        rows.append(
            f"<tr>"
            f"<td style='padding:8px;border-bottom:1px solid #ccc;'><strong>{leg['label']}</strong><br/>"
            f"<small>{leg['beneficiary']}<br/>Rail: {leg['rail']}<br/>"
            f"UETR: <code>{leg['uetr']}</code><br/>Runbook: <code>{leg['runbook']}</code><br/>"
            f"Canonical payment: <code>{leg['payment_id']}</code> · recorded {leg['recorded_at']}</small></td>"
            f"<td style='padding:8px;border-bottom:1px solid #ccc;vertical-align:top;'><strong>{leg['amount']}</strong></td>"
            f"</tr>"
        )
    return "".join(rows)


BODY_HTML = f"""<!DOCTYPE html><html><head><meta charset="UTF-8"></head>
<body style="font-family:'Segoe UI',Arial,sans-serif;line-height:1.6;color:#14243A;max-width:760px;margin:0 auto;padding:20px;">
<h2 style="color:#14243A;">Sovereign Disbursement Instructions &mdash; Dual Sign-off Required</h2>
<p>{NOTE}</p>
<table style="border-collapse:collapse;width:100%;font-size:14px;">
<tr style="background:#14243A;color:#fff;">
<th style="padding:8px;text-align:left;">Instruction</th>
<th style="padding:8px;text-align:left;">Amount</th></tr>
{_leg_rows_html()}
</table>
<p><strong>To sign:</strong> use the approvals console at
<a href="https://approvals.korenet.cloud">approvals.korenet.cloud</a>, quoting
the instruction UETR or canonical payment ID. Sign as
<strong>yourself only</strong> — Treasury signs the Treasury leg, Legal signs
the Legal leg.</p>
<p>Evidence: <code>deployments/sovereign_evidence/paypacks/ZAR-7777777-77-BATCH-20261006/</code></p>
<p>&mdash; KoreNet Settlement Operations (automated request on behalf of Bryan Maiden)</p>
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
    """Bot Framework connector token (proactive channel posts).

    Graph app-only cannot post channel messages without RSC consent — the
    platform posts via the Teams bots (Bot Framework) instead, same path the
    msteams-notification service uses.
    """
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
    """Post the sign-off card via Bot Framework (KoreHQ bot) to the channel.

    Bot identity + secret resolve from the teams-bot-agents secret; service URL
    is the AME SMBA endpoint used by the msteams-notification deployment.
    """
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
        {"title": l["label"], "value": f"{l['amount']} — UETR {l['uetr']}"}
        for l in LEGS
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
                            "text": "Sovereign Disbursement — Dual Sign-off Required",
                            "weight": "Bolder",
                            "size": "Large",
                            "color": "Attention",
                        },
                        {"type": "TextBlock", "text": NOTE, "wrap": True},
                        {"type": "FactSet", "facts": facts},
                        {
                            "type": "TextBlock",
                            "text": (
                                "Sign at approvals.korenet.cloud quoting the UETR — "
                                "Treasury signs the Treasury leg, Legal signs the "
                                "Legal leg. Signers: Zaheer Sheikh / Guy Vandal."
                            ),
                            "wrap": True,
                        },
                        {
                            "type": "TextBlock",
                            "text": (
                                "Evidence pack: deployments/sovereign_evidence/"
                                "paypacks/ZAR-7777777-77-BATCH-20261006/"
                            ),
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
