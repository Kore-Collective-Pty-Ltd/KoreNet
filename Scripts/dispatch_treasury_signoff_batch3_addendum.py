#!/usr/bin/env python3
"""Dispatch dual sign-off approval request — batch 3 ADDENDUM.

Owner directive 2026-10-12 (Bryan Maiden): the held 'Phaoaghs Auto' legs
resolved to PHAROAH AUTO INVESTMENTS — the two prior ~ZAR 59M payments now
reissued with a refreshed value date:

  P1 — ZAR 59,100,552.00  (Dec-2025 / Jan-2026 instruction, T+0 SARB RTGS,
       ref PAY-20260121-0F37, UETR Ub2ab9827-b633-4afd-a992-0f64fa6c10adR)
  P2 — ZAR 59,675,999.00  (Dec-2025 instruction, final pack generated)

Beneficiary per prior instructions: Pharoah Auto Investments, ABSA Bank
acct 4066977251, branch 632005, ABSAZAJJ. Reissue = refreshed value date
(T+0 on placement) — previously attempted via SBZA SWIFT GPI MT103 reissue
and pain.001 MX.

Notification only — no signing, releasing, or transmitting.
"""
from __future__ import annotations

import sys
from pathlib import Path

import requests

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "Scripts"))
import dispatch_treasury_signoff_batch2 as b2  # noqa: E402

BATCH = "TREASURY-SIGNOFF-BATCH3-20261012-ADDENDUM"
SUBJECT = (
    "ACTION REQUIRED — Batch 3 addendum: 2x ~ZAR 59M Pharoah Auto Investments "
    "(ABSA) — reissue with refreshed value date"
)

LEGS = [
    {
        "label": "P1 — Pharoah Auto Investments, ABSA Bank",
        "amount": "ZAR 59,100,552.00",
        "detail": "Acct 4066977251, branch 632005 (ABSAZAJJ). Source: Kore "
                  "Collective FNB 62792142095 (FIRNZAJJ) per prior instruction; "
                  "Master Vault funding per owner directive. T+0 SARB RTGS.",
        "ref": "PAY-20260121-0F37 / PAIN001-20260121120246-2A2ED4 / UETR "
               "Ub2ab9827-b633-4afd-a992-0f64fa6c10adR — REISSUE, refreshed "
               "value date = placement date T+0",
        "note": "Owner-stated '~56M' resolved to recorded instruction "
                "ZAR 59,100,552.00 — sign on exact amount.",
    },
    {
        "label": "P2 — Pharoah Auto Investments, ABSA Bank",
        "amount": "ZAR 59,675,999.00",
        "detail": "Same beneficiary: acct 4066977251, ABSAZAJJ. December 2025 "
                  "instruction — reissue with refreshed value date.",
        "ref": "generate_pharaohs_auto_59675999_final_pack.py / "
               "execute_pharoah_auto_reissue_sbza_swift_gpi_mt103.py",
        "note": "Prior SBZA SWIFT GPI MT103 reissue + pain.001 MX evidence "
                "on file; refresh value date to placement T+0.",
    },
]

NOTE = (
    "Owner directive (Bryan Maiden, 2026-10-12), addendum to batch 3: the "
    "held 'Phaoaghs Auto' instruction resolved to PHAROAH AUTO INVESTMENTS "
    "(ABSA acct 4066977251). The two prior ~ZAR 59M payments are submitted "
    "for dual sign-off for REISSUE with refreshed value date. KoreNet "
    "transmits no bank instruction; Zaheer places after dual sign-off."
)


def _row(leg: dict) -> str:
    return (
        f"<tr><td style='padding:8px;border-bottom:1px solid #ccc;'>"
        f"<strong>{leg['label']}</strong><br/><small>{leg['detail']}</small><br/>"
        f"<small><em>Ref:</em> {leg['ref']}</small><br/>"
        f"<small style='color:#B3261E'>{leg['note']}</small></td>"
        f"<td style='padding:8px;border-bottom:1px solid #ccc;vertical-align:top;'>"
        f"<strong>{leg['amount']}</strong></td></tr>"
    )


BODY_HTML = f"""<!DOCTYPE html><html><head><meta charset="UTF-8"></head>
<body style="font-family:'Segoe UI',Arial,sans-serif;line-height:1.6;color:#14243A;max-width:780px;margin:0 auto;padding:20px;">
<h2 style="color:#14243A;">Batch 3 Addendum &mdash; Pharoah Auto Investments Reissue</h2>
<p>{NOTE}</p>
<table style="border-collapse:collapse;width:100%;font-size:14px;">
<tr style="background:#14243A;color:#fff;">
<th style="padding:8px;text-align:left;">Instruction</th>
<th style="padding:8px;text-align:left;">Amount</th></tr>
{''.join(_row(l) for l in LEGS)}
</table>
<p>Batch: <code>{BATCH}</code> (pairs with
<code>TREASURY-SIGNOFF-BATCH3-20261012</code> Groth USD 600M leg). Sign at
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
    tok = b2.token(sp)
    print("token acquired")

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

    # Teams card via KoreHQ bot
    import base64, os, subprocess, urllib.parse

    def sec(secret: str, key: str, ns: str = "default") -> str:
        r = subprocess.run(
            ["kubectl", "--context", "akskoreneet", "-n", ns,
             "get", "secret", secret, "-o", f"jsonpath={{.data.{key}}}"],
            capture_output=True, text=True, timeout=30)
        return base64.b64decode(r.stdout).decode()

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
    card = {
        "type": "message",
        "attachments": [{
            "contentType": "application/vnd.microsoft.card.adaptive",
            "content": {
                "type": "AdaptiveCard", "version": "1.4",
                "body": [
                    {"type": "TextBlock",
                     "text": "Batch 3 Addendum — Pharoah Auto Reissue (refreshed value date)",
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
    return 0


if __name__ == "__main__":
    sys.exit(main())
