#!/usr/bin/env python3
"""Dispatch dual sign-off approval request — treasury batch 3.

Owner directive 2026-10-12 (Bryan Maiden):
  G1 — USD 600,000,000.00 to Groth Law Firm, Ltd. IOLTA at JPMorgan Chase,
       T+0, via Kinexys (JPM deposit-token / internal book) preferred;
       Fedwire same-day as fallback. Revives the old Citibank->JPM 600M
       instruction, now JPM-to-JPM from the JPM Kore Collective Treasury.
  (A second instruction — 2x ~ZAR 56M to 'Phaoaghs Auto' — is HELD pending
  beneficiary bank details; not yet a beneficiary record on file.)

Notification only — no signing, releasing, or transmitting. Zaheer Sheikh
is placer of record once dual sign-off is on record.
"""
from __future__ import annotations

import sys
from pathlib import Path

import requests

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "Scripts"))
import dispatch_treasury_signoff_batch2 as b2  # noqa: E402

BATCH = "TREASURY-SIGNOFF-BATCH3-20261012"
SUBJECT = (
    "ACTION REQUIRED — Treasury dual sign-off batch 3: USD 600M Groth Law "
    "IOLTA (JPM, T+0 via Kinexys)"
)

LEGS = [
    {
        "label": "G1 — Groth Law Firm, Ltd. IOLTA, JPMorgan Chase",
        "amount": "USD 600,000,000.00",
        "detail": "Beneficiary: Groth Law Firm, Ltd., acct 755201590, "
                  "ABA/routing 021000021, SWIFT CHASUS33, JPMorgan Chase Bank "
                  "N.A. (13380 Grove Drive, Maple Grove, MN). FBO: Urbyasa — "
                  "Mr. Jesus Mercado. Bank officer on file: Larissa A Oliphant.",
        "ref": "execute_jpm_groth_iolta_600m_usd_final_pack_t0.py / "
               "execute_citibank_600m_fedwire_groth_law_escrow.py (prior Fedwire leg)",
        "source": "JPM-KORE-COLLECTIVE-TREASURY-VAULT (JPMorgan Chase, CHASUS33, 021000021)",
        "note": "T+0 same-day. RAIL: Kinexys (JPM deposit-token network) "
                "preferred per owner directive — JPM-to-JPM internal; Fedwire "
                "T+0 as fallback. Escrow attorney settlement — IOLTA handling, "
                "attorney acknowledgment + escrow contract + multisig release "
                "(Treasury + Legal) apply per runbook.",
    },
]

HELD = (
    "HELD — not in this batch: 2x ~ZAR 56,000,000 to 'Phaoaghs Auto' "
    "(refreshing value date). No beneficiary record on file; bank details "
    "required from owner before sign-off can be requested."
)

NOTE = (
    "Owner directive (Bryan Maiden, 2026-10-12), third sign-off batch: the "
    "instruction below is submitted for dual sign-off. KoreNet transmits no "
    "bank instruction; placement remains Zaheer Sheikh's bank-side action "
    "once dual sign-off is on record. Escrow/IOLTA handling requirements "
    "from the prior runbook carry over."
)


def _row(leg: dict) -> str:
    return (
        f"<tr><td style='padding:8px;border-bottom:1px solid #ccc;'>"
        f"<strong>{leg['label']}</strong><br/><small>{leg['detail']}</small><br/>"
        f"<small><em>Ref:</em> {leg['ref']} &nbsp; <em>Source:</em> {leg['source']}</small><br/>"
        f"<small style='color:#B3261E'>{leg['note']}</small></td>"
        f"<td style='padding:8px;border-bottom:1px solid #ccc;vertical-align:top;'>"
        f"<strong>{leg['amount']}</strong></td></tr>"
    )


BODY_HTML = f"""<!DOCTYPE html><html><head><meta charset="UTF-8"></head>
<body style="font-family:'Segoe UI',Arial,sans-serif;line-height:1.6;color:#14243A;max-width:780px;margin:0 auto;padding:20px;">
<h2 style="color:#14243A;">Treasury Disbursements &mdash; Dual Sign-off Required (Batch 3)</h2>
<p>{NOTE}</p>
<table style="border-collapse:collapse;width:100%;font-size:14px;">
<tr style="background:#14243A;color:#fff;">
<th style="padding:8px;text-align:left;">Instruction</th>
<th style="padding:8px;text-align:left;">Amount</th></tr>
{''.join(_row(l) for l in LEGS)}
</table>
<p><strong>{HELD}</strong></p>
<p>Batch: <code>{BATCH}</code>. Sign at
<a href="https://approvals.korenet.cloud">approvals.korenet.cloud</a> quoting
the batch + leg ID.</p>
<p>&mdash; KoreNet Settlement Operations (automated dispatch on owner directive)</p>
</body></html>"""


def _send_mail(tok: str) -> None:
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
            return


def _post_teams() -> None:
    import base64
    import subprocess
    import urllib.parse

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

    facts = [{"title": l["label"], "value": l["amount"]} for l in LEGS]
    facts.append({"title": "Held", "value": "2x ~ZAR 56M Phaoaghs Auto — beneficiary details pending"})
    card = {
        "type": "message",
        "attachments": [{
            "contentType": "application/vnd.microsoft.card.adaptive",
            "content": {
                "type": "AdaptiveCard", "version": "1.4",
                "body": [
                    {"type": "TextBlock",
                     "text": "Dual Sign-off Required — Batch 3",
                     "weight": "Bolder", "size": "Large"},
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


def main() -> int:
    store = b2.kck.cluster_secrets()
    sp = {
        "clientId": store.get("MicrosoftGraph__ClientId") or store.get("AZURE_AD_CLIENT_ID"),
        "clientSecret": store.get("MicrosoftGraph__ClientSecret") or store.get("AZURE_AD_CLIENT_SECRET"),
        "tenantId": store.get("MicrosoftGraph__TenantId") or store.get("AZURE_AD_TENANT_ID"),
    }
    tok = b2.token(sp)
    print("token acquired")
    _send_mail(tok)
    _post_teams()
    return 0


if __name__ == "__main__":
    sys.exit(main())
