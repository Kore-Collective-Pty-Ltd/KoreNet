#!/usr/bin/env python3
"""Dispatch the two Hawman R3,000 bank-placement instructions to Treasury.

Sends the sealed BANK-INSTRUCTION packs (PayShap leg + nostro T+0 top-up)
to the treasury placer (Zaheer Sheikh) + legal (Guy Vandal), CC Bryan,
and posts to the KoreNet treasury Teams channel. Notification only — the
placement itself is the bank-side human action, same model as every prior
payout (rb-payshap-stdbank-bwmaiden-50-001 etc.).

Runbook refs:
  RB-PAYSHAP-INVESTEC-HAWMAN-BWMAIDEN-001   (20261012T105540Z)
  RB-INVESTEC-HAWMAN-NOSTRO-TOPUP-3000-001  (20261012T105548Z)

SP creds resolve from the cluster secret store via korenet_cluster_keys.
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

SUBJECT = "ACTION REQUIRED — Investec placement: R3,000 PayShap Hawman->BWM + nostro T+0 top-up"

INSTRUCTIONS = [
    {
        "label": "LEG 1 — PayShap instant EFT (debit Fred Hawman)",
        "bank": "Investec Bank Limited (IVESZAJJ)",
        "debit": "Frederick Daniel Hawman — Investec acct 10012696544, branch 580105",
        "credit": "Bryan Wayne Maiden — Std Bank Signature acct 10277185279 (SBZAZAJJ)",
        "amount": "ZAR 3,000.00",
        "reference": "KORENET-PAYSHAP-3000-HAWMAN-BWM",
        "rail": "PayShap (24/7 instant — reaches Std Bank in seconds once placed)",
        "runbook": "RB-PAYSHAP-INVESTEC-HAWMAN-BWMAIDEN-001",
        "run_id": "rb-payshap-investec-hawman-bwmaiden-001-20261012T105540Z",
    },
    {
        "label": "LEG 2 — Nostro substitution T+0 top-up (restore Fred)",
        "bank": "Investec Bank Limited (IVESZAJJ) — intra-bank book transfer",
        "debit": "KoreNet treasury nostro held at Investec — acct 50023258486",
        "credit": "Frederick Daniel Hawman — Investec acct 10012696544, branch 580105",
        "amount": "ZAR 3,000.00",
        "reference": "KORENET-NOSTRO-TOPUP-3000-HAWMAN-T0",
        "rail": "INTRA_BANK_BOOK_TRANSFER (settles instantly on placement — do NOT route via SAMOS)",
        "runbook": "RB-INVESTEC-HAWMAN-NOSTRO-TOPUP-3000-001",
        "run_id": "rb-investec-hawman-nostro-topup-3000-001-20261012T105548Z",
    },
]

NOTE = (
    "Owner directive (Bryan Maiden, 2026-10-12): pay ZAR 3,000 via PayShap from Fred "
    "Hawman's Investec account to BW Maiden Std Bank, with nostro substitution so Fred's "
    "account is topped back up T+0. Both governed runbook instructions are sealed in "
    "sovereign evidence; KoreNet transmits nothing — these require bank-side placement "
    "at Investec, the same placement model used for every prior payout. Please action "
    "BOTH legs at Investec now, then return debit/credit advice so the pacs.002 "
    "inbound can close the loop."
)


def _rows_html() -> str:
    rows = []
    for i in INSTRUCTIONS:
        rows.append(
            "<tr>"
            f"<td style='padding:8px;border-bottom:1px solid #ccc;'>"
            f"<strong>{i['label']}</strong><br/><small>"
            f"Place at: {i['bank']}<br/>"
            f"Debit: {i['debit']}<br/>"
            f"Credit: {i['credit']}<br/>"
            f"Reference: <code>{i['reference']}</code><br/>"
            f"Rail: {i['rail']}<br/>"
            f"Runbook: <code>{i['runbook']}</code><br/>"
            f"runId: <code>{i['run_id']}</code></small></td>"
            f"<td style='padding:8px;border-bottom:1px solid #ccc;vertical-align:top;'>"
            f"<strong>{i['amount']}</strong></td></tr>"
        )
    return "".join(rows)


BODY_HTML = f"""<!DOCTYPE html><html><head><meta charset="UTF-8"></head>
<body style="font-family:'Segoe UI',Arial,sans-serif;line-height:1.6;color:#14243A;max-width:780px;margin:0 auto;padding:20px;">
<h2 style="color:#14243A;">Bank Placement Required &mdash; Investec &mdash; R3,000 x 2 legs</h2>
<p>{NOTE}</p>
<table style="border-collapse:collapse;width:100%;font-size:14px;">
<tr style="background:#14243A;color:#fff;">
<th style="padding:8px;text-align:left;">Instruction</th>
<th style="padding:8px;text-align:left;">Amount</th></tr>
{_rows_html()}
</table>
<p><strong>Evidence back:</strong> debit advice on 10012696544 + Std Bank credit advice on
10277185279 + nostro book-transfer confirmation, with stable bank references, to
<code>POST /api/v1/investec/iso20022/inbound/pacs002</code>.
Ambiguous outcome = UNKNOWN &mdash; do not re-instruct.</p>
<p>Sealed packs: <code>deployments/sovereign_evidence/{INSTRUCTIONS[0]['run_id']}/</code> and
<code>deployments/sovereign_evidence/{INSTRUCTIONS[1]['run_id']}/</code></p>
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


def post_teams_card(tok: str, team_id: str, channel_id: str) -> int:
    rows = "".join(
        f"<tr><td style='padding:6px;border:1px solid #ccc;'><b>{i['label']}</b><br/>"
        f"<small>Debit: {i['debit']}<br/>Credit: {i['credit']}<br/>"
        f"Ref <code>{i['reference']}</code> · <code>{i['runbook']}</code></small></td>"
        f"<td style='padding:6px;border:1px solid #ccc;vertical-align:top;'><b>{i['amount']}</b></td></tr>"
        for i in INSTRUCTIONS
    )
    html = (
        "<h2>Bank Placement Required — Investec — R3,000 x 2 legs</h2>"
        f"<p>{NOTE}</p>"
        "<table style='border-collapse:collapse;'>"
        "<tr style='background:#14243A;color:#fff;'><th style='padding:6px;'>Instruction</th>"
        "<th style='padding:6px;'>Amount</th></tr>"
        f"{rows}</table>"
        "<p><b>Action:</b> place BOTH legs at Investec, return debit/credit advice "
        "for pacs.002 inbound. Zaheer Sheikh (Treasury) is the placer of record.</p>"
    )
    resp = requests.post(
        f"https://graph.microsoft.com/v1.0/teams/{team_id}/channels/{channel_id}/messages",
        headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
        json={"body": {"contentType": "html", "content": html}},
        timeout=30,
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

    team_id = os.environ.get("TEAMS_TEAM_ID", "fd2498ac-c240-4ec7-b2a6-c553fc2ab7a4")
    channel_id = os.environ.get(
        "TEAMS_TREASURY_CHANNEL_ID", "19:fee1d1758efc40909d6d5fede9d9ec3b@thread.tacv2")

    tok = token(sp)
    print("token acquired")

    for mailbox in (FROM_PRIMARY, FROM_FALLBACK):
        code = send_email(tok, mailbox)
        print(f"sendMail from {mailbox}: {code}")
        if code in (200, 202):
            break

    code = post_teams_card(tok, team_id, channel_id)
    print(f"teams channel post: {code}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
