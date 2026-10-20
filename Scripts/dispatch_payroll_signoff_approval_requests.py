#!/usr/bin/env python3
"""Dispatch payroll dual sign-off approval requests via Teams + email.

Posts an approval-request message to the KoreNet treasury Teams channel and
sends HTML email to the designated Treasury and Legal signers. Notification
only — does NOT sign, approve, or release anything. The sign-off itself is a
separate human action at POST /api/escrow/ops/settlement/sign-off.

Requires the ``Azure_Service_Principal`` env JSON (clientId / clientSecret /
tenantId) — the same SP creds used by dispatch_bis_introduction_email.py.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import requests

REPO = Path(__file__).resolve().parent.parent

TREASURY = {"name": "Zaheer Sheikh", "email": "zaheer@korenet.cloud", "role": "treasury_primary"}
LEGAL = {"name": "Guy Vandal", "email": "guy@korenet.cloud", "role": "legal_primary"}
CC = ["bryan@korenet.cloud"]

FROM_PRIMARY = "bryan@korenet.cloud"
FROM_FALLBACK = "acbops@korenet.cloud"

SUBJECT = "ACTION REQUIRED — Payroll escrow dual sign-off: 312 instructions pending"

QUEUE_SUMMARY = [
    ("September 2026 payroll", "ZAR 185,306,217.40 / USD 4,554,628.43 / GBP 988,011.00 / EUR 372,212.00 / CAD 216,463.07", "295 instructions"),
    ("ACE Global backpay rectification (2026-04-ACE)", "EUR 1,081,456.80 / GBP 51,974.00", "12 instructions"),
    ("June 2026 payroll (EMP-002)", "ZAR 5,350,770.00", "1 instruction"),
    ("Further credit to beneficiary", "ZAR 300,100.00", "4 instructions"),
]

TOTAL_NOTE = "312 escrow instructions, all at INITIATED_AWAITING_BANK_CONFIRMATION, none signed."

BODY_HTML = f"""<!DOCTYPE html><html><head><meta charset="UTF-8"></head>
<body style="font-family:'Segoe UI',Arial,sans-serif;line-height:1.6;color:#14243A;max-width:720px;margin:0 auto;padding:20px;">
<h2 style="color:#14243A;">Payroll Escrow &mdash; Dual Sign-off Required</h2>
<p>The following escrow instructions are dispatched and locked awaiting
<strong>Treasury + Legal dual sign-off</strong>. No funds move until one Treasury
signature and one Legal signature are recorded against each escrow.</p>
<table style="border-collapse:collapse;width:100%;font-size:14px;">
<tr style="background:#14243A;color:#fff;">
<th style="padding:8px;text-align:left;">Batch</th>
<th style="padding:8px;text-align:left;">Amounts</th>
<th style="padding:8px;text-align:left;">Count</th></tr>
{"".join(f'<tr><td style="padding:8px;border-bottom:1px solid #ccc;">{b}</td><td style="padding:8px;border-bottom:1px solid #ccc;">{a}</td><td style="padding:8px;border-bottom:1px solid #ccc;">{c}</td></tr>' for b, a, c in QUEUE_SUMMARY)}
</table>
<p><strong>{TOTAL_NOTE}</strong></p>
<p><strong>To sign:</strong> use the approvals console at
<a href="https://approvals.korenet.cloud">approvals.korenet.cloud</a>, or
<code>POST /api/escrow/ops/settlement/sign-off</code> with your signer
identity (name, email, role). Sign as <strong>yourself only</strong> —
Treasury signs the Treasury leg, Legal signs the Legal leg.</p>
<p><strong>Do NOT sign:</strong></p>
<ul>
<li><code>KORE-AUTH-SMOKE-20260929</code> &mdash; auth smoke test, R1 ZAR. Reject.</li>
<li>Any <code>ACE_OVERLAP_PENDING_VOID</code> / <code>DUPLICATE_PENDING_VOID</code> /
<code>ERRONEOUS_PENDING_VOID</code> rows &mdash; already voided by the overlap guard.</li>
<li>Marcus van Nierop's April leg is &euro;43,076 &mdash; he was over-paid &euro;7,832
against the April invoice. Treasury to decide netting vs acceptance before signing.</li>
</ul>
<p>Evidence packs: <code>deployments/sovereign_evidence/emergency_payroll/</code>
(markers + dispatch packs on the shared PVC).</p>
<p>&mdash; KoreNet Payroll Operations (automated request on behalf of Bryan Maiden)</p>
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
    to = [TREASURY["email"], LEGAL["email"]]
    message = {
        "message": {
            "subject": SUBJECT,
            "body": {"contentType": "HTML", "content": BODY_HTML},
            "toRecipients": [{"emailAddress": {"address": a}} for a in to],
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
    """Post an approval-request message to the treasury Teams channel."""
    rows = "".join(
        f"<tr><td style='padding:6px;border:1px solid #ccc;'>{b}</td>"
        f"<td style='padding:6px;border:1px solid #ccc;'>{a}</td>"
        f"<td style='padding:6px;border:1px solid #ccc;'>{c}</td></tr>"
        for b, a, c in QUEUE_SUMMARY
    )
    html = (
        "<h2>Payroll Escrow — Dual Sign-off Required</h2>"
        "<p>312 escrow instructions are dispatched and locked awaiting "
        "<b>Treasury + Legal dual sign-off</b>. No funds move until both signatures land.</p>"
        f"<table style='border-collapse:collapse;'>"
        "<tr style='background:#14243A;color:#fff;'><th style='padding:6px;'>Batch</th>"
        "<th style='padding:6px;'>Amounts</th><th style='padding:6px;'>Count</th></tr>"
        f"{rows}</table>"
        "<p><b>Action:</b> sign at <a href='https://approvals.korenet.cloud'>approvals.korenet.cloud</a> "
        "or POST /api/escrow/ops/settlement/sign-off — Treasury signs the Treasury leg, "
        "Legal signs the Legal leg.</p>"
        "<p><b>Do NOT sign:</b> KORE-AUTH-SMOKE-20260929 (R1 smoke test), all *_PENDING_VOID rows. "
        "Marcus van Nierop April leg is €43,076 (€7,832 over invoice — Treasury decision before signing).</p>"
        "<p>Signers: Zaheer Sheikh (Treasury) / Guy Vandal (Legal). "
        "Evidence: deployments/sovereign_evidence/emergency_payroll/</p>"
    )
    resp = requests.post(
        f"https://graph.microsoft.com/v1.0/teams/{team_id}/channels/{channel_id}/messages",
        headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
        json={"body": {"contentType": "html", "content": html}},
        timeout=30,
    )
    return resp.status_code


def main() -> int:
    sp_raw = os.environ.get("Azure_Service_Principal", "{}")
    sp = json.loads(sp_raw)
    if not sp.get("clientId"):
        print("Azure_Service_Principal env not set — need SP creds", file=sys.stderr)
        return 1

    team_id = os.environ.get("TEAMS_TEAM_ID", "")
    channel_id = os.environ.get("TEAMS_TREASURY_CHANNEL_ID", "")

    tok = token(sp)
    print("token acquired")

    # Email
    for mailbox in (FROM_PRIMARY, FROM_FALLBACK):
        code = send_email(tok, mailbox)
        print(f"sendMail from {mailbox}: {code}")
        if code in (200, 202):
            break

    # Teams channel post
    if team_id and channel_id:
        code = post_teams_card(tok, team_id, channel_id)
        print(f"teams channel post: {code}")
    else:
        print("TEAMS_TEAM_ID / TEAMS_TREASURY_CHANNEL_ID not set — skipping Teams post")

    return 0


if __name__ == "__main__":
    sys.exit(main())
