#!/usr/bin/env python3
"""Dispatch dual sign-off approval requests — Master Vault disbursement batch.

Posts an approval-request message to the KoreNet treasury Teams channel and
sends HTML email to the designated Treasury and Legal signers (Zaheer Sheikh,
Guy Vandal), CC Bryan. Notification only — does NOT sign, approve, release,
or transmit anything. The sign-off itself is a separate human action by each
named signer; placement is Zaheer's bank-side action once dual approval is
on record.

Owner directive 2026-10-12 (Bryan Maiden):
  1. ZAR 7,777,777.77  -> BW Maiden, Standard Bank Signature acct 10277185279
  2. ZAR 7,777,777.77  -> Kore Collective, Capitec acct ...7150
  3. USD 7,777,777.77  -> Media Law Group IOLTA, Wells Fargo acct ...8850
     (KoreCollective property USD 3.5M + Dreaming In Colour remainder)
  4. 17 BTC request    -> Dragon Vault -> Kraken -> ETH -> Binance leg
  All from Master Vault; USD leg funded via the Investec nostro remainder
  for Kore Collective. Zaheer places after dual sign-off.

SP creds resolve from the cluster secret store (MicrosoftGraph__*) via
korenet_cluster_keys; Teams IDs from env or the defaults below.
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

SUBJECT = (
    "ACTION REQUIRED — Master Vault disbursement dual sign-off: "
    "4 instructions (ZAR 7.78M x2, USD 7.78M MLG IOLTA, 17 BTC)"
)

BATCH = "MASTER-VAULT-DISBURSE-20261012"

INSTRUCTIONS = [
    {
        "label": "LEG 1 — BW Maiden, Standard Bank Signature Account",
        "amount": "ZAR 7,777,777.77",
        "source": "Master Vault (KORENET-MASTER-VAULT-001)",
        "beneficiary": "Bryan Wayne Maiden — Standard Bank Signature acct "
                       "10277185279, branch 051001 (SBZAZAJJ)",
        "reference": "KORE COLLECTIVE DIRECTOR PAYMENT",
        "rail": "Intra-bank book transfer / SA rail at placer's direction",
        "runbook": "RB-INVESTEC-SBSA-BW-MAIDEN-ZAR7777777-001",
        "note": "Source amended to Master Vault per owner directive 2026-10-12",
    },
    {
        "label": "LEG 2 — Kore Collective, Capitec Business",
        "amount": "ZAR 7,777,777.77",
        "source": "Master Vault (KORENET-MASTER-VAULT-001)",
        "beneficiary": "Kore Collective Pty Ltd — Capitec Business acct "
                       "1053597150 (ends 7150), branch 470010 (CABLZAJJ) — "
                       "BEN-KORE-COLLECTIVE-20251222-001",
        "reference": "KORE COLLECTIVE ENTERPRISE DISBURSEMENT",
        "rail": "SA rail at placer's direction",
        "runbook": "RB-INVESTEC-CAPITEC-KORE-COLLECTIVE-ZAR7777777-001",
        "note": "Source amended to Master Vault per owner directive 2026-10-12",
    },
    {
        "label": "LEG 3 — Media Law Group IOLTA, Wells Fargo",
        "amount": "USD 7,777,777.77",
        "source": "Master Vault — funded via Investec treasury nostro "
                  "acct 50023258486 (remainder for Kore Collective)",
        "beneficiary": "Media Law Group IOLTA Account — Wells Fargo Bank N.A. "
                       "acct 2861998850, wire routing 121000248 (WFBIUS6S) — "
                       "responsible attorney Laura Ann Lavi, Esq.",
        "reference": "Purpose split: USD 3,500,000.00 KoreCollective property "
                     "+ USD 4,277,777.77 Dreaming In Colour (remainder)",
        "rail": "USD wire / Fedwire to WFBIUS6S",
        "runbook": "RB-EMERGENCY-DISBURSE-50M-001 (legs A1/A2) — "
                   "attorney ack instrument "
                   "config/beneficiaries/mlg-iolta-inbound-instruction-20261011.md",
        "note": "IOLTA is CLIENT_TRUST_SEGREGATED — attorney sign-off "
                "required before release",
    },
    {
        "label": "LEG 4 — 17 BTC request (Dragon Vault -> Kraken -> ETH -> Binance)",
        "amount": "BTC 17",
        "source": "Dragon Vault sovereign BTC reserve",
        "beneficiary": "Kraken institutional deposit "
                       "36Ujr5rLGDGFxbohh5sc9MAs7HuVzmMsXS; full proceeds sold "
                       "to USD, converted to ETH, delivered to Binance "
                       "0x189e68461cde198755291c35933a2191ac7915d0",
        "reference": "17 BTC full-position conversion request",
        "rail": "Bitcoin mainnet -> Kraken -> Ethereum mainnet",
        "runbook": "RB-DV-BTC-KRAKEN-ETH-001 (DRAFT)",
        "note": "Irreversible once broadcast — quote + fee confirmation "
                "required before any order",
    },
]

NOTE = (
    "Owner directive (Bryan Maiden, 2026-10-12): four disbursement "
    "instructions from Master Vault are submitted for dual sign-off. KoreNet "
    "transmits no bank or chain instruction — placement is a manual operator "
    "action by the treasury placer of record (Zaheer Sheikh), gated on "
    "Treasury + Legal sign-off being on record for each leg. Please sign for "
    "the record so placement may proceed. Leg 3 additionally requires the "
    "MLG IOLTA attorney acknowledgment on file before release. Leg 4 "
    "requires the signed 2-of-3 approval envelope and the owner-confirmed "
    "quote before any order. Evidence batch: " + BATCH + "."
)


def _rows_html() -> str:
    rows = []
    for i in INSTRUCTIONS:
        rows.append(
            "<tr>"
            f"<td style='padding:8px;border-bottom:1px solid #ccc;'>"
            f"<strong>{i['label']}</strong><br/><small>"
            f"Source: {i['source']}<br/>"
            f"Beneficiary: {i['beneficiary']}<br/>"
            f"Reference: <code>{i['reference']}</code><br/>"
            f"Rail: {i['rail']}<br/>"
            f"Runbook: <code>{i['runbook']}</code><br/>"
            f"{i['note']}</small></td>"
            f"<td style='padding:8px;border-bottom:1px solid #ccc;vertical-align:top;'>"
            f"<strong>{i['amount']}</strong></td></tr>"
        )
    return "".join(rows)


BODY_HTML = f"""<!DOCTYPE html><html><head><meta charset="UTF-8"></head>
<body style="font-family:'Segoe UI',Arial,sans-serif;line-height:1.6;color:#14243A;max-width:780px;margin:0 auto;padding:20px;">
<h2 style="color:#14243A;">Master Vault Disbursement &mdash; Dual Sign-off Required</h2>
<p>{NOTE}</p>
<table style="border-collapse:collapse;width:100%;font-size:14px;">
<tr style="background:#14243A;color:#fff;">
<th style="padding:8px;text-align:left;">Instruction</th>
<th style="padding:8px;text-align:left;">Amount</th></tr>
{_rows_html()}
</table>
<p><strong>To sign:</strong> use the approvals console at
<a href="https://approvals.korenet.cloud">approvals.korenet.cloud</a> quoting
batch <code>{BATCH}</code> and the leg number. Sign as
<strong>yourself only</strong> — Treasury signs the Treasury leg, Legal signs
the Legal leg. Placement after dual sign-off is by the treasury placer
of record (Zaheer Sheikh).</p>
<p>Ambiguous outcome = UNKNOWN &mdash; do not re-instruct; return debit/credit
advice so the pacs.002 inbound can close each loop.</p>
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
            "toRecipients": [{"emailAddress": {"address": a}}
                             for a in (TREASURY["email"], LEGAL["email"])],
            "ccRecipients": [{"emailAddress": {"address": a}} for a in CC],
            "from": {"emailAddress": {"address": mailbox}},
        },
        "saveToSentItems": True,
    }
    resp = requests.post(
        f"https://graph.microsoft.com/v1.0/users/{mailbox}/sendMail",
        headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
        json=message, timeout=30,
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
            ["kubectl", "--context", "akskoreneet", "-n", ns,
             "get", "secret", secret, "-o", f"jsonpath={{.data.{key}}}"],
            capture_output=True, text=True, timeout=30)
        return base64.b64decode(r.stdout).decode()

    bot_app_id = os.environ.get(
        "TEAMS_BOT_APP_ID", "2a711324-b907-4c32-a794-05716a312528")  # KoreHQ
    bot_secret = sec("teams-bot-agents",
                     os.environ.get("TEAMS_BOT_SECRET_KEY_NAME", "korehq-secret"))
    tenant_id = os.environ.get(
        "TEAMS_BOT_TENANT_ID", "c44685be-fd01-4433-a3b6-c46d3e11b82c")
    service_url = os.environ.get(
        "TEAMS_BOT_SERVICE_URL", "https://smba.trafficmanager.net/amer/")

    tok = _bot_token(bot_app_id, bot_secret, tenant_id)

    facts = [{"title": i["label"], "value": i["amount"]}
             for i in INSTRUCTIONS]
    card = {
        "type": "message",
        "attachments": [{
            "contentType": "application/vnd.microsoft.card.adaptive",
            "content": {
                "type": "AdaptiveCard", "version": "1.4",
                "body": [
                    {"type": "TextBlock",
                     "text": "Master Vault Disbursement — Dual Sign-off Required",
                     "weight": "Bolder", "size": "Large", "color": "Attention"},
                    {"type": "TextBlock", "text": NOTE, "wrap": True},
                    {"type": "FactSet", "facts": facts},
                    {"type": "TextBlock",
                     "text": ("Sign at approvals.korenet.cloud quoting batch "
                              f"{BATCH} — Treasury signs the Treasury leg, "
                              "Legal signs the Legal leg. Zaheer Sheikh "
                              "(Treasury) is the placer of record once dual "
                              "approval is on file. Leg 3 needs MLG attorney "
                              "ack; Leg 4 needs the 2-of-3 envelope + "
                              "confirmed quote."),
                     "wrap": True},
                    {"type": "TextBlock",
                     "text": f"Evidence batch: {BATCH}",
                     "size": "Small", "isSubtle": True, "wrap": True},
                ],
            },
        }],
    }
    import urllib.parse
    resp = requests.post(
        f"{service_url}v3/conversations/{urllib.parse.quote(channel_id, safe='')}/activities",
        headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
        json=card, timeout=30,
    )
    return resp.status_code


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

    channel_id = os.environ.get(
        "TEAMS_TREASURY_CHANNEL_ID", "19:fee1d1758efc40909d6d5fede9d9ec3b@thread.tacv2")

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
