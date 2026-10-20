#!/usr/bin/env python3
"""Dispatch dual sign-off approval requests for production-rail settlements.

Posts an approval-request message to the KoreNet treasury Teams channel and
sends HTML email to the designated Treasury and Legal signers. Notification
only — does NOT sign, approve, or release anything. The sign-off itself is a
separate human action at POST /api/escrow/ops/settlement/sign-off.

These three instructions were dispatched 2026-09-29 on owner directive via
POST /api/v1/payments/settle, which does not route through the
runbook-executor approval-envelope gate — so no Teams/email sign-off items
were generated at dispatch. This script emits the approval requests for the
record and so the signers can record dual approval against each instruction.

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

TREASURY = {"name": "Zaheer Sheikh", "email": "zaheer@korenet.cloud", "role": "treasury_primary"}
LEGAL = {"name": "Guy Vandal", "email": "guy@korenet.cloud", "role": "legal_primary"}
CC = ["bryan@korenet.cloud"]

FROM_PRIMARY = "bryan@korenet.cloud"
FROM_FALLBACK = "acbops@korenet.cloud"

SUBJECT = "ACTION REQUIRED — Production-rail settlement dual sign-off: 3 instructions pending"

LEGS = [
    {
        "label": "Wise pay-in funding (Vale bridge)",
        "amount": "USD 10,000,000.00",
        "beneficiary": "Wise US Inc — JPMorgan Chase ABA 021000021, acct 205756130 (ref P2398890377)",
        "rail": "Fedwire / US domestic wire",
        "uetr": "57d2d423-4836-4f45-b3f4-c3a8f579a0ff",
        "kore_id": "29092602/…5e8a0",
        "request_id": "c76f30b9-49bc-476e-9f1a-45f95aef89d3",
        "dispatched_at": "2026-09-29 19:03 UTC",
    },
    {
        "label": "Media Law Group IOLTA — Wells Fargo",
        "amount": "USD 7,777,777.77",
        "beneficiary": "MLG IOLTA Trust, Wells Fargo acct 2861998850, routing 121000248",
        "rail": "Fedwire — Citi treasury 1095827401",
        "uetr": "c182c68a-44dc-40b9-b18c-1b7fd1b04dbb",
        "kore_id": "29092602/01140001-840c-0a1b-03e8-00010daa5e8a0",
        "request_id": "1d256e0e-ec50-47fe-bf52-ad380cf06c07",
        "dispatched_at": "2026-09-29 19:51 UTC",
    },
    {
        "label": "FNB Kore Collective ZAR transfer",
        "amount": "ZAR 7,777,777.77",
        "beneficiary": "Kore Collective Pty Ltd — FNB acct 63193789155 (FIRNZAJJ)",
        "rail": "SAMOS RTGS — vale->fnb-kore-collective",
        "uetr": "dae88efa-af08-4ff6-934a-7943e4108a6d",
        "kore_id": "29092602/01140001-840c-0a1b-03e8-00010daa6eb3c",
        "request_id": "f5536b92-7ea9-40e9-ba01-83ac130ce0b8",
        "dispatched_at": "2026-09-29 19:51 UTC",
    },
]

NOTE = (
    "3 instructions dispatched on the production rail 2026-09-29 on owner directive "
    "(Bryan Maiden). They were submitted via POST /api/v1/payments/settle, which does "
    "not generate the runbook-executor approval envelope — no sign-off items were "
    "created at dispatch time. Treasury + Legal dual sign-off is required for the "
    "record before these can be treated as fully governed."
)


def _leg_rows_html() -> str:
    rows = []
    for leg in LEGS:
        rows.append(
            f"<tr>"
            f"<td style='padding:8px;border-bottom:1px solid #ccc;'><strong>{leg['label']}</strong><br/>"
            f"<small>{leg['beneficiary']}<br/>Rail: {leg['rail']}<br/>"
            f"UETR: <code>{leg['uetr']}</code><br/>KoreID: <code>{leg['kore_id']}</code><br/>"
            f"Dispatch requestId: <code>{leg['request_id']}</code> · {leg['dispatched_at']}</small></td>"
            f"<td style='padding:8px;border-bottom:1px solid #ccc;vertical-align:top;'><strong>{leg['amount']}</strong></td>"
            f"</tr>"
        )
    return "".join(rows)


BODY_HTML = f"""<!DOCTYPE html><html><head><meta charset="UTF-8"></head>
<body style="font-family:'Segoe UI',Arial,sans-serif;line-height:1.6;color:#14243A;max-width:760px;margin:0 auto;padding:20px;">
<h2 style="color:#14243A;">Production-Rail Settlements &mdash; Dual Sign-off Required</h2>
<p>{NOTE}</p>
<table style="border-collapse:collapse;width:100%;font-size:14px;">
<tr style="background:#14243A;color:#fff;">
<th style="padding:8px;text-align:left;">Instruction</th>
<th style="padding:8px;text-align:left;">Amount</th></tr>
{_leg_rows_html()}
</table>
<p><strong>To sign:</strong> use the approvals console at
<a href="https://approvals.korenet.cloud">approvals.korenet.cloud</a>, or
<code>POST /api/escrow/ops/settlement/sign-off</code> with your signer
identity (name, email, role) and the instruction UETR. Sign as
<strong>yourself only</strong> — Treasury signs the Treasury leg, Legal signs
the Legal leg.</p>
<p>Evidence: <code>vale_bridge_10m_usd_wise_ips_gfo_t0_workflow_results_20260929_073832.json</code>,
<code>payin_dispatch_results_mlg_zar.json</code>,
<code>gfo_t0_mlg_iolta_zar_fnb_dispatch_20260929.txt</code></p>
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
        f"<tr><td style='padding:6px;border:1px solid #ccc;'><b>{l['label']}</b><br/>"
        f"<small>{l['beneficiary']}<br/>UETR <code>{l['uetr']}</code> · req <code>{l['request_id']}</code></small></td>"
        f"<td style='padding:6px;border:1px solid #ccc;vertical-align:top;'><b>{l['amount']}</b></td></tr>"
        for l in LEGS
    )
    html = (
        "<h2>Production-Rail Settlements — Dual Sign-off Required</h2>"
        f"<p>{NOTE}</p>"
        "<table style='border-collapse:collapse;'>"
        "<tr style='background:#14243A;color:#fff;'><th style='padding:6px;'>Instruction</th>"
        "<th style='padding:6px;'>Amount</th></tr>"
        f"{rows}</table>"
        "<p><b>Action:</b> sign at <a href='https://approvals.korenet.cloud'>approvals.korenet.cloud</a> "
        "or POST /api/escrow/ops/settlement/sign-off — Treasury signs the Treasury leg, "
        "Legal signs the Legal leg.</p>"
        "<p>Signers: Zaheer Sheikh (Treasury) / Guy Vandal (Legal).</p>"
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
