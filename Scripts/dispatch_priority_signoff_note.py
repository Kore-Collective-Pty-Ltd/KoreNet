#!/usr/bin/env python3
"""Dispatch PRIORITY note — flag the most important sign-off legs.

Owner directive 2026-10-12 (Bryan Maiden): of the dispatched batches, the
priority legs are Ibutho, the BW Maiden legs, the MLG IOLTA (Lara Lavi)
legs, and the two Eswatini (SZL) payments. Sends a short priority email to
Treasury + Legal (CC Bryan) and posts to the treasury Teams channel.

Notification only — no signing, releasing, or transmitting.
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "Scripts"))
import dispatch_treasury_signoff_batch2 as b2  # noqa: E402

SUBJECT = (
    "PRIORITY — sign these first: Ibutho ~1.1T, BW Maiden legs, "
    "MLG IOLTA (Lara Lavi), Eswatini x2"
)

PRIORITY = [
    {
        "label": "1 — Ibutho Defence (batch 2, leg B1)",
        "amount": "ZAR ~1,101,000,000,000 (2x500B + 100B + 1B)",
        "detail": "Standard Bank 420929371 br 008105 — ALLOC-193 via Investec "
                  "nostro 50023258486, SAMOS RTGS — RB-ALLOC193-IBUTHO-SAMOS-001. "
                  "Gated on trusted link PAIR-STA-97051892 KYC/AML/sanctions "
                  "PENDING->PASS",
    },
    {
        "label": "2 — BW Maiden legs",
        "amount": "ZAR 7,777,777.77 + USDT 15,000,000",
        "detail": "SBSA Signature 10277185279 (Master Vault leg 1 — ALREADY "
                  "SIGNED 14:01/14:06Z) + 5M USDT (batch2 C1) + 10M USDT "
                  "(batch2 C4) to Binance 0x189e...15d0",
    },
    {
        "label": "3 — Media Law Group IOLTA (Lara Lavi), Wells Fargo",
        "amount": "USD 7,777,777.77 + 777,777.77 + 7,777,777.77",
        "detail": "Trust acct ...8850 (WFBIUS6S) — Master Vault leg 3 "
                  "(ALREADY SIGNED) + batch2 D1 WF on-us ACH $777,777.77 + "
                  "batch2 E5 JPM Fedwire $7,777,777.77. Attorney ack required "
                  "before release",
    },
    {
        "label": "4 — Eswatini (SZL) x2",
        "amount": "SZL 2,500,000 + SZL 4,500,000",
        "detail": "A1 Dlamini — Swazi Bank 77402433728 (SDSBSZMB) + A2 Sibuko "
                  "Acres — Eswatini Bank 77402012822 — batch2 legs A1/A2",
    },
]

NOTE = (
    "Owner directive (Bryan Maiden, 2026-10-12): of the instructions already "
    "dispatched for dual sign-off, the FOUR priority items below are the most "
    "important — please sign these first. Everything else in the batches "
    "follows after. Placement remains Zaheer Sheikh's bank-side action once "
    "dual sign-off is on record; KoreNet transmits nothing."
)


def _rows() -> str:
    return "".join(
        f"<tr><td style='padding:8px;border-bottom:1px solid #ccc;'>"
        f"<strong>{p['label']}</strong><br/><small>{p['detail']}</small></td>"
        f"<td style='padding:8px;border-bottom:1px solid #ccc;vertical-align:top;'>"
        f"<strong>{p['amount']}</strong></td></tr>"
        for p in PRIORITY)


BODY_HTML = f"""<!DOCTYPE html><html><head><meta charset="UTF-8"></head>
<body style="font-family:'Segoe UI',Arial,sans-serif;line-height:1.6;color:#14243A;max-width:780px;margin:0 auto;padding:20px;">
<h2 style="color:#B3261E;">PRIORITY &mdash; Sign These First</h2>
<p>{NOTE}</p>
<table style="border-collapse:collapse;width:100%;font-size:14px;">
<tr style="background:#B3261E;color:#fff;">
<th style="padding:8px;text-align:left;">Priority instruction</th>
<th style="padding:8px;text-align:left;">Amount</th></tr>
{_rows()}
</table>
<p>Batches referenced: <code>MASTER-VAULT-DISBURSE-20261012</code> and
<code>TREASURY-SIGNOFF-BATCH2-20261012</code>. Sign at
<a href="https://approvals.korenet.cloud">approvals.korenet.cloud</a> quoting
the batch + leg ID.</p>
<p>&mdash; KoreNet Settlement Operations (automated dispatch on owner directive)</p>
</body></html>"""


def main() -> int:
    store = b2.kck.cluster_secrets()
    sp = {
        "clientId": store.get("MicrosoftGraph__ClientId") or store.get("AZURE_AD_CLIENT_ID"),
        "clientSecret": store.get("MicrosoftGraph__ClientSecret") or store.get("AZURE_AD_CLIENT_SECRET"),
        "tenantId": store.get("MicrosoftGraph__TenantId") or store.get("AZURE_AD_TENANT_ID"),
    }
    if not sp.get("clientId"):
        print("no SP creds resolvable", file=sys.stderr)
        return 1

    tok = b2.token(sp)
    print("token acquired")

    # priority-specific body — send via the shared sender with local subject/body
    import requests
    for mailbox in (b2.FROM_PRIMARY, b2.FROM_FALLBACK):
        message = {
            "message": {
                "subject": SUBJECT,
                "body": {"contentType": "HTML", "content": BODY_HTML},
                "toRecipients": [{"emailAddress": {"address": a}}
                                 for a in (b2.TREASURY["email"], b2.LEGAL["email"])],
                "ccRecipients": [{"emailAddress": {"address": a}} for a in b2.CC],
                "from": {"emailAddress": {"address": mailbox}},
            },
            "saveToSentItems": True,
        }
        code = requests.post(
            f"https://graph.microsoft.com/v1.0/users/{mailbox}/sendMail",
            headers={"Authorization": f"Bearer {tok}",
                     "Content-Type": "application/json"},
            json=message, timeout=30).status_code
        print(f"sendMail from {mailbox}: {code}")
        if code in (200, 202):
            break

    # Teams card via KoreHQ bot — reuse the batch2 poster by overriding NOTE/facts
    import base64, subprocess, urllib.parse

    def sec(secret: str, key: str, ns: str = "default") -> str:
        r = subprocess.run(
            ["kubectl", "--context", "akskoreneet", "-n", ns,
             "get", "secret", secret, "-o", f"jsonpath={{.data.{key}}}"],
            capture_output=True, text=True, timeout=30)
        return base64.b64decode(r.stdout).decode()

    import os
    bot_app_id = os.environ.get(
        "TEAMS_BOT_APP_ID", "2a711324-b907-4c32-a794-05716a312528")
    bot_secret = sec("teams-bot-agents",
                     os.environ.get("TEAMS_BOT_SECRET_KEY_NAME", "korehq-secret"))
    tenant_id = os.environ.get(
        "TEAMS_BOT_TENANT_ID", "c44685be-fd01-4433-a3b6-c46d3e11b82c")
    service_url = os.environ.get(
        "TEAMS_BOT_SERVICE_URL", "https://smba.trafficmanager.net/amer/")
    btok = b2._bot_token(bot_app_id, bot_secret, tenant_id)

    facts = [{"title": p["label"], "value": p["amount"]} for p in PRIORITY]
    card = {
        "type": "message",
        "attachments": [{
            "contentType": "application/vnd.microsoft.card.adaptive",
            "content": {
                "type": "AdaptiveCard", "version": "1.4",
                "body": [
                    {"type": "TextBlock",
                     "text": "PRIORITY — Sign These First",
                     "weight": "Bolder", "size": "Large", "color": "Attention"},
                    {"type": "TextBlock", "text": NOTE, "wrap": True},
                    {"type": "FactSet", "facts": facts},
                ],
            },
        }],
    }
    channel_id = os.environ.get(
        "TEAMS_TREASURY_CHANNEL_ID", "19:fee1d1758efc40909d6d5fede9d9ec3b@thread.tacv2")
    code = requests.post(
        f"{service_url}v3/conversations/{urllib.parse.quote(channel_id, safe='')}/activities",
        headers={"Authorization": f"Bearer {btok}",
                 "Content-Type": "application/json"},
        json=card, timeout=30).status_code
    print(f"teams channel post: {code}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
