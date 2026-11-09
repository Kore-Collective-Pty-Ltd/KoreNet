#!/usr/bin/env python3
"""Dispatch dual sign-off approval requests — treasury batch 2.

Posts an approval-request message to the KoreNet treasury Teams channel and
sends HTML email to the designated Treasury and Legal signers (Zaheer Sheikh,
Guy Vandal), CC Bryan. Notification only — does NOT sign, approve, release,
or transmit anything. Sign-off is a separate human action by each named
signer; placement is Zaheer's bank-side action once dual approval is on
record.

Owner directive 2026-10-12 (Bryan Maiden), second batch covering:
  A. Two Swazi (SZL) payments — Eswatini instructions already issued
     (INSTR-ESW-113D8D247FA6 / INSTR-ESW-797A94675BF9).
  B. Ibutho Defence settlement — ZAR legs 2x500B + 1x100B + 1x1B
     (~1.101T against ALLOC-193; owner-stated ~1.191T).
  C. Crypto legs — RB-EMERGENCY-DISBURSE-50M-001 B3/B4/C1 (USDT).
  D. USD 777,777.77 — WF on-us ACH to MLG IOLTA.
  E. Remaining 7-amount instructions — GLOBALPI-LSI-20261007-001 JPM legs
     (5x USD 7,777,777.77 + 2x USD 477,777,777.77), SBSA BW Maiden
     alternate rails, and the Investec->Hawman ZAR 1,007,777,777.77
     combined instruction.
  No pending EUR-denominated 7,777,777.77 instructions were located.

SP creds resolve from the cluster secret store (MicrosoftGraph__*) via
korenet_cluster_keys; Teams posts via the KoreHQ bot (Bot Framework).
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
    "ACTION REQUIRED — Treasury dual sign-off batch 2: Swazi x2, Ibutho ~1.1T ZAR, "
    "crypto legs, USD 777,777.77 + remaining 7-series instructions"
)

BATCH = "TREASURY-SIGNOFF-BATCH2-20261012"

SECTIONS = [
    ("A — Eswatini (SZL) payments", [
        {
            "label": "A1 — Mrs. Ndafudha F. Dlamini, Swazi Bank",
            "amount": "SZL 2,500,000.00",
            "detail": "Swazi Bank acct 77402433728, branch 770000 (SDSBSZMB), "
                      "Eswatini — kore_id DLAMINI-NF",
            "ref": "INSTR-ESW-113D8D247FA6 / PAY-20261002-113D8D247FA6",
            "uetr": "de97ae67-8fd8-55a3-9344-978fbb8e0776",
            "source": "KORE-TREASURY-SZL",
            "note": "Beneficiary details per owner instruction; no bank "
                    "confirmation letter on file for this account",
        },
        {
            "label": "A2 — SIBUKO ACRES (PTY) LTD, Eswatini Bank",
            "amount": "SZL 4,500,000.00",
            "detail": "Eswatini Bank acct 77402012822, Mbabane branch 770001 "
                      "(SDSBSZMB, correspondent ABSAZAJJ) — kore_id SIBUKO-ACRES",
            "ref": "INSTR-ESW-797A94675BF9 / PAY-20261002-797A94675BF9",
            "uetr": "1ec87c6e-bb98-55ff-a71d-e79dca389fa3",
            "source": "KORE-TREASURY-SZL",
            "note": "Verified against Eswatini Bank confirmation letter "
                    "2026-10-01 (L. Mnisi, Branch Manager)",
        },
    ]),
    ("B — Ibutho Defence settlement (ZAR)", [
        {
            "label": "B1 — Ibutho Defence Technology Pty Ltd, Standard Bank",
            "amount": "ZAR ~1,101,000,000,000 (legs 500B x2 + 100B + 1B)",
            "detail": "Standard Bank acct 420929371, branch 008105 (SBZAZAJJ) — "
                      "CSRB ALLOC-193, reg 2025/482395/07",
            "ref": "RB-ALLOC193-IBUTHO-SAMOS-001",
            "uetr": "",
            "source": "CSRB-ZAR-ALLOC-193 via Investec nostro 50023258486 "
                      "(INVESTEC-NOSTRO-MARJORIE-20B), SAMOS RTGS",
            "note": "Canonical register total ZAR 1.1T (ALLOC-193) + 1B leg = "
                    "1.101T; owner-stated ~1.191T — confirm leg schedule before "
                    "placement. Gated on trusted link PAIR-STA-97051892 "
                    "KYC/AML/sanctions PENDING->PASS "
                    "(RB-IBUTHO-DEFENCE-STDBANK-TRUSTED-LINK-V1)",
        },
    ]),
    ("C — Crypto legs (RB-EMERGENCY-DISBURSE-50M-001)", [
        {
            "label": "C1 — BW Maiden, Binance ERC20",
            "amount": "USDT 5,000,000",
            "detail": "ERC20 0x189e68461cde198755291c35933a2191ac7915d0 "
                      "(owner-verified address) — leg B3",
            "ref": "RB-EMERGENCY-DISBURSE-50M-001 / B3-BWM-BINANCE",
            "uetr": "",
            "source": "Deutsche Bank custodian -> Kraken institutional rail",
            "note": "Destination verified",
        },
        {
            "label": "C2 — KoreSafe wallet (sealed)",
            "amount": "USDT 10,000,000",
            "detail": "ERC20 0x85DE8b1885eE9C2D3e8096dA9A861102A14d13A1 "
                      "(keygen-bound, Key Vault sealed 2026-10-11) — leg B4",
            "ref": "RB-EMERGENCY-DISBURSE-50M-001 / B4-KORESAFE-NEW",
            "uetr": "",
            "source": "Deutsche Bank custodian -> Kraken institutional rail",
            "note": "Destination verified",
        },
        {
            "label": "C3 — Manny Portes, ERC20",
            "amount": "USDT 25,000,000",
            "detail": "Manny-held ERC20 address — beneficiary provisions own "
                      "address — leg C1 'for the funds'",
            "ref": "RB-EMERGENCY-DISBURSE-50M-001 / C1-MANNY",
            "uetr": "",
            "source": "Deutsche Bank custodian -> Kraken institutional rail",
            "note": "BLOCKED: wallet address + KYC/screening pending "
                    "(passport received 2026-10-11) — approval sought for the "
                    "record; placement only after blockers clear",
        },
        {
            "label": "C4 — Owner Binance wallet (BNI leg)",
            "amount": "USDT 10,000,000",
            "detail": "ERC20 to owner Binance wallet "
                      "0x189e68461cde198755291c35933a2191ac7915d0 from KCSA "
                      "KoreSafe vault KORESAFE-KC-USDT-VAULT-001 (ALLOC-170 "
                      "ERC20 leg)",
            "ref": "RB-KCSA-USDT-ERC20-WITHDRAW-BINANCE-001",
            "uetr": "",
            "source": "KCSA KoreSafe vault (on-chain, ALLOC-170)",
            "note": "STAGED/fail-closed: vault ERC20 address pending keygen->"
                    "Key Vault binding and verified on-chain USDT balance — "
                    "approval sought for the record; withdrawal only after "
                    "preflight clears",
        },
    ]),
    ("D — USD 777,777.77", [
        {
            "label": "D1 — Media Law Group IOLTA, Wells Fargo (on-us ACH)",
            "amount": "USD 777,777.77",
            "detail": "MLG IOLTA trust acct ...8850 (WFBIUS6S), on-us from "
                      "SOV-WFBIUS6S-4942680135",
            "ref": "RB-MLG-IOLTA-WF-ONUS-ACH-USD777777-001",
            "uetr": "",
            "source": "Wells Fargo treasury corridor (on-us)",
            "note": "IOLTA is CLIENT_TRUST_SEGREGATED — attorney sign-off "
                    "required before release",
        },
    ]),
    ("E — Remaining 7-series instructions", [
        {
            "label": "E1 — William S Bozeman III at JPMorgan (book)",
            "amount": "USD 7,777,777.77",
            "detail": "Same-bank JPMorgan book transfer — GLOBALPI-OUT-20261007-001",
            "ref": "RB-GLOBALPI-JPM-BOZEMAN-BOOK-USD7777777-001",
            "uetr": "c2fa8b4f-614d-554b-9789-5f80ceaedb7b",
            "source": "JPMorgan treasury (TREASURY-AMERICAS-USD-001)",
            "note": "manifest GLOBALPI-LSI-20261007-001",
        },
        {
            "label": "E2 — Delta Energis LLC at Bank of America (Fedwire)",
            "amount": "USD 7,777,777.77",
            "detail": "JPM Fedwire to BofA — GLOBALPI-OUT-20261007-002",
            "ref": "RB-GLOBALPI-JPM-BOFA-FEDWIRE-USD7777777-001",
            "uetr": "4cd765ad-4108-5baa-874f-cebc359f31b0",
            "source": "JPMorgan treasury (TREASURY-AMERICAS-USD-001)",
            "note": "manifest GLOBALPI-LSI-20261007-001",
        },
        {
            "label": "E3 — Guy R Vandal at CFSB / Wise USD (Fedwire)",
            "amount": "USD 7,777,777.77",
            "detail": "JPM Fedwire to Community Federal Savings Bank (Wise USD "
                      "receive details) — GLOBALPI-OUT-20261007-003",
            "ref": "RB-GLOBALPI-JPM-CFSB-FEDWIRE-USD7777777-001",
            "uetr": "ed111e29-59b0-53c7-9174-17492c82f980",
            "source": "JPMorgan treasury (TREASURY-AMERICAS-USD-001)",
            "note": "manifest GLOBALPI-LSI-20261007-001",
        },
        {
            "label": "E4 — Guy R Vandal at Royal Bank of Canada (SWIFT)",
            "amount": "USD 7,777,777.77",
            "detail": "JPM SWIFT to RBC (transit 08577, inst 003; JPM is RBC's "
                      "USD intermediary) — GLOBALPI-OUT-20261007-004",
            "ref": "RB-GLOBALPI-JPM-RBC-SWIFT-USD7777777-001",
            "uetr": "d4119b9c-289c-5576-b130-03aeebb0f6d5",
            "source": "JPMorgan treasury (TREASURY-AMERICAS-USD-001)",
            "note": "manifest GLOBALPI-LSI-20261007-001",
        },
        {
            "label": "E5 — Media Law Group IOLTA at Wells Fargo (JPM Fedwire)",
            "amount": "USD 7,777,777.77",
            "detail": "JPM Fedwire to MLG IOLTA trust acct ...8850 (WFBIUS6S) — "
                      "GLOBALPI-OUT-20261007-005; ref KORE COLLECTIVE LEGAL "
                      "FEES AND PROPERTY",
            "ref": "RB-GLOBALPI-JPM-WF-FEDWIRE-USD7777777-001",
            "uetr": "a3ceae4c-2523-550f-9324-0047311b4eea",
            "source": "JPMorgan treasury (TREASURY-AMERICAS-USD-001)",
            "note": "Distinct JPM-source leg — separate from today's "
                    "Master-Vault MLG leg; IOLTA attorney sign-off required",
        },
        {
            "label": "E6 — Khadija Islam Perfume Trading L.L.C at Emirates Islamic (SWIFT)",
            "amount": "USD 477,777,777.77",
            "detail": "JPM SWIFT to Emirates Islamic Bank — GLOBALPI-OUT-20261007-006",
            "ref": "RB-GLOBALPI-JPM-EIB-SWIFT-USD477777777-001",
            "uetr": "b00e2331-7e98-5204-9198-1c6808059116",
            "source": "JPMorgan treasury (TREASURY-AMERICAS-USD-001)",
            "note": "manifest GLOBALPI-LSI-20261007-001; CIS name-confirmation "
                    "caveat resolved by bank-issued sheet 2026-10-09",
        },
        {
            "label": "E7 — Delta Resorts (Pvt) Ltd at Bank of Ceylon Male (SWIFT)",
            "amount": "USD 477,777,777.77",
            "detail": "JPM SWIFT to BCEY Male — GLOBALPI-OUT-20261007-007",
            "ref": "RB-GLOBALPI-JPM-BCEY-SWIFT-USD477777777-001",
            "uetr": "ffe7feac-7838-501e-a3f2-d17836f47fca",
            "source": "JPMorgan treasury (TREASURY-AMERICAS-USD-001)",
            "note": "Screening OWNER_WAIVED with five open risk flags — "
                    "approval parameters must enumerate all five in "
                    "riskAttestations",
        },
        {
            "label": "E8 — BW Maiden, Standard Bank (alternate rails — same leg)",
            "amount": "ZAR 7,777,777.77",
            "detail": "SBSA treasury 421058796 -> BW Maiden Signature "
                      "10277185279 (SBZAZAJJ) — alternate rails for the leg "
                      "already in today's Master Vault batch, NOT a second "
                      "payment",
            "ref": "RB-STDBANK-BW-MAIDEN-ZAR7777777-001 (manual) / "
                   "RB-STANDARD-BANK-INTRABANK-BW-MAIDEN-ZAR7777777-001 "
                   "(H2H pain.001 — supersedes manual)",
            "uetr": "",
            "source": "STANDBANK_ZAR_CORRIDOR",
            "note": "Approve once — rail selection at placement; H2H "
                    "intrabank supersedes the 2026-10-10 manual instruction",
        },
        {
            "label": "E9 — Frederick Hawman, Investec (combined instruction)",
            "amount": "ZAR 1,007,777,777.77",
            "detail": "Investec nostro 50023258486 -> Fred Hawman Investec "
                      "10012696544, branch 580105 — same-bank book transfer; "
                      "ALLOC-049 R1B + R7,777,777.77 distribution combined",
            "ref": "RB-INVESTEC-HAWMAN-ZAR1007777777-001",
            "uetr": "",
            "source": "Investec nostro 50023258486 (IVESZAJJ)",
            "note": "Beneficiary evidence: Investec confirmation letter "
                    "2026-08-10",
        },
    ]),
]

NOTE = (
    "Owner directive (Bryan Maiden, 2026-10-12), second sign-off batch: the "
    "instructions below are submitted for dual sign-off. KoreNet transmits no "
    "bank or chain instruction — placement is a manual operator action by the "
    "treasury placer of record (Zaheer Sheikh), gated on Treasury + Legal "
    "sign-off for each leg. Leg-specific blockers (trusted-link KYC, attorney "
    "ack, wallet address + screening, funding verification, riskAttestations) "
    "are noted per leg and must clear before placement. No EUR-denominated "
    "7,777,777.77 instructions were located in the runbook registry. "
    "Evidence batch: " + BATCH + "."
)


def _sections_html() -> str:
    out = []
    for title, legs in SECTIONS:
        out.append(
            f"<tr><td colspan='2' style='padding:10px 8px 4px;background:#E8EDF5;"
            f"color:#14243A;'><strong>{title}</strong></td></tr>")
        for i in legs:
            uetr = (f"UETR: <code>{i['uetr']}</code><br/>") if i.get("uetr") else ""
            out.append(
                "<tr>"
                f"<td style='padding:8px;border-bottom:1px solid #ccc;'>"
                f"<strong>{i['label']}</strong><br/><small>"
                f"{i['detail']}<br/>"
                f"Source: {i['source']}<br/>"
                f"Ref: <code>{i['ref']}</code><br/>"
                f"{uetr}{i['note']}</small></td>"
                f"<td style='padding:8px;border-bottom:1px solid #ccc;"
                f"vertical-align:top;'><strong>{i['amount']}</strong></td></tr>")
    return "".join(out)


BODY_HTML = f"""<!DOCTYPE html><html><head><meta charset="UTF-8"></head>
<body style="font-family:'Segoe UI',Arial,sans-serif;line-height:1.6;color:#14243A;max-width:800px;margin:0 auto;padding:20px;">
<h2 style="color:#14243A;">Treasury Disbursements &mdash; Dual Sign-off Required (Batch 2)</h2>
<p>{NOTE}</p>
<table style="border-collapse:collapse;width:100%;font-size:14px;">
<tr style="background:#14243A;color:#fff;">
<th style="padding:8px;text-align:left;">Instruction</th>
<th style="padding:8px;text-align:left;">Amount</th></tr>
{_sections_html()}
</table>
<p><strong>To sign:</strong> use the approvals console at
<a href="https://approvals.korenet.cloud">approvals.korenet.cloud</a> quoting
batch <code>{BATCH}</code> and the leg ID (e.g. A2, B1, C3, E5). Sign as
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

    facts = [{"title": leg["label"], "value": leg["amount"]}
             for _, legs in SECTIONS for leg in legs]
    card = {
        "type": "message",
        "attachments": [{
            "contentType": "application/vnd.microsoft.card.adaptive",
            "content": {
                "type": "AdaptiveCard", "version": "1.4",
                "body": [
                    {"type": "TextBlock",
                     "text": "Treasury Disbursements — Dual Sign-off Required (Batch 2)",
                     "weight": "Bolder", "size": "Large", "color": "Attention"},
                    {"type": "TextBlock", "text": NOTE, "wrap": True},
                    {"type": "FactSet", "facts": facts},
                    {"type": "TextBlock",
                     "text": ("Sign at approvals.korenet.cloud quoting batch "
                              f"{BATCH} and the leg ID. Treasury signs the "
                              "Treasury leg, Legal signs the Legal leg. "
                              "Zaheer Sheikh (Treasury) is the placer of "
                              "record once dual approval is on file."),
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
