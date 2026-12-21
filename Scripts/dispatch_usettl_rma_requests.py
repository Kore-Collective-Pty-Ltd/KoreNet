#!/usr/bin/env python3
"""Dispatch USETTL RMA / channel-credential requests to member banks.

Sends each bank's ``00_REQUEST_LETTER.pdf`` + ``01_PAIRING_MANIFEST.pdf``
(from the KoreNet Docs bank packs) via Microsoft Graph ``sendMail`` from
``acbops@korenet.cloud``, CC internal ops. Notification only — the bank's
signed manifest and channel credentials are returned by the bank; nothing
here signs, admits, or settles anything.

Owner directive 2026-11-27 (Bryan Maiden): send RMA requests from acbops to
all banks — responses carry the credentials needed for USETTL.

Recipients are limited to bank addresses verified from prior correspondence
(bryan@korenet.cloud sent items) and repo contact profiles. Banks without a
verified address are reported as ``NO_VERIFIED_CONTACT`` — never guessed.

Usage:
    python scripts/dispatch_usettl_rma_requests.py --dry-run
    python scripts/dispatch_usettl_rma_requests.py
"""
from __future__ import annotations

import argparse
import base64
import json
import subprocess
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BANKS_ROOT = Path(
    r"C:\Users\BryanMaiden\Kore Collective Pty Ltd\KoreNet Docs - Documents\00 - Banks"
)

FROM_MAILBOX = "acbops@korenet.cloud"
# Verified-existing tenant mailboxes (treasury@/ops@/compliance@ do not exist
# in the korenet.cloud tenant and generated NDRs on the 2026-11-27 wave).
CC = [
    "zaheer@korenet.cloud",      # treasury sign-off chain
    "millicent@korenet.cloud",   # approvals
    "kore-ops-01@korenet.cloud", # ops observability
    "bryan@korenet.cloud",
]

SUBJECT_TMPL = (
    "USETTL consortium — channel credentials & pairing countersignature "
    "request ({bank}) [{pairing}]"
)

BODY_HTML_TMPL = """<!DOCTYPE html><html><head><meta charset="UTF-8"></head>
<body style="font-family:'Segoe UI',Arial,sans-serif;line-height:1.6;color:#14243A;max-width:720px;margin:0 auto;padding:20px;">
<p>Dear Sir or Madam,</p>
<p>Kore Collective (Pty) Ltd, operating the KoreNet sovereign settlement
estate under the <strong>USETTL consortium</strong>, requests the following
from {bank} to activate pairing <code>{pairing}</code>:</p>
<ol>
<li>Countersigned pairing manifest (document 01 attached) — activates the
pairing mandate, delegation and pairing certificate.</li>
<li>Machine-channel credentials for the agreed transport — host-to-host
(SFTP/FTPS/EBICS), SWIFT RMA relationship details, or Open Banking API
client credentials (client_id / client_secret / API key / token endpoint),
plus the agreed base URL.</li>
<li>Confirmation of your institution's issued BIC for settlement messaging
and the settlement / nostro account coordinates for paired flows.</li>
<li>A named technical contact for conformance testing of pain.001 / pacs.008
initiation and pain.002 / pacs.002 status flows.</li>
</ol>
<p>The formal request letter and pairing manifest are attached. KoreNet-side
readiness is complete; this request is the only external dependency for
{bank}'s USETTL node-desk activation.</p>
<p>Yours faithfully,<br/>
<strong>Bryan Wayne Maiden</strong><br/>
Owner &amp; Signatory, Kore Collective (Pty) Ltd — KoreNet Sovereign Treasury<br/>
acbops@korenet.cloud</p>
<p style="font-size:12px;color:#666;">Ref: USETTL-REQ-20261127 ·
Kore Collective (Pty) Ltd — South Africa — CONFIDENTIAL</p>
</body></html>"""

# Bank folder (relative to BANKS_ROOT) -> verified recipient addresses.
# Sources: bryan@korenet.cloud sent items + Scripts/request_bank_welcome_oauth_credentials.py
RECIPIENTS = {
    r"ZA\Standard Bank (SBZAZAJJ)": [
        "Phumzile.Marokane@standardbank.co.za",
        "NOMPUMELELO.SIBANYONI@standardbank.co.za",
        "nqobile.radebe@standardbank.co.za",
    ],
    r"ZA\FNB (FIRNZAJJ)": [
        "mramaifo@fnb.co.za",
        "Natalie.Rodrigues@fnb.co.za",
        "Shahnaaz.Sallie@fnb.co.za",
        "Caiphus.Nyuswa@fnb.co.za",
    ],
    r"ZA\RMB (FIRNZAJJ)": [
        "mramaifo@fnb.co.za",
        "Natalie.Rodrigues@fnb.co.za",
        "Shahnaaz.Sallie@fnb.co.za",
        "Caiphus.Nyuswa@fnb.co.za",
    ],
    r"ZA\Investec (IVESZAJJ)": [
        "treasury@investec.co.za",
        "privatebanking@investec.co.za",
        "compliance@investec.co.za",
        "jarrett.geldenhuys@investec.com",
        "samkele.peterson@investec.com",
        "david.sobel@investec.co.za",
        "scaveney@investec.co.za",
    ],
    r"EMEA\Barclays UK (BARCGB22)": [
        "integration@barclays.com",
        "operations@barclays.com",
    ],
    r"US\Citibank (CITIUS33)": [
        "michael.n.berkowitz@citigroup.com",
        "kin.c.yip@citi.com",
    ],
    r"EMEA\HSBC UK (HBUKGB4B)": [
        "celia.k.l.cheng@hsbc.com.hk",
    ],
    r"EMEA\HSBC (MIDLGB22)": [
        "celia.k.l.cheng@hsbc.com.hk",
    ],
    r"ZA\Nedbank (NEDSZAJJ)": [
        "sharifal@nedbank.co.za",
    ],
    r"US\US Bancorp (USBKUS44)": [
        "dhiren.patei@usbank.com",
    ],
}


def _secret(key: str) -> str:
    r = subprocess.run(
        ["kubectl", "--context", "akskoreneet", "-n", "korenet", "get",
         "secret", "korenet-secrets", "-o", f"jsonpath={{.data.{key}}}"],
        capture_output=True, text=True, timeout=30)
    return base64.b64decode(r.stdout).decode() if r.stdout else ""


def graph_token() -> str:
    tid, cid, cs = (_secret("MicrosoftGraph__TenantId"),
                    _secret("MicrosoftGraph__ClientId"),
                    _secret("MicrosoftGraph__ClientSecret"))
    body = (f"client_id={cid}&client_secret={urllib.parse.quote(cs)}"
            "&scope=https://graph.microsoft.com/.default"
            "&grant_type=client_credentials")
    return json.loads(urllib.request.urlopen(urllib.request.Request(
        f"https://login.microsoftonline.com/{tid}/oauth2/v2.0/token",
        data=body.encode()), timeout=30).read())["access_token"]


def send_mail(tok: str, *, subject: str, html: str, to: list[str],
              attachments: list[tuple[str, bytes]]) -> int:
    msg = {
        "message": {
            "subject": subject,
            "body": {"contentType": "HTML", "content": html},
            "toRecipients": [{"emailAddress": {"address": a}} for a in to],
            "ccRecipients": [{"emailAddress": {"address": a}} for a in CC],
            "from": {"emailAddress": {"address": FROM_MAILBOX}},
            "attachments": [
                {
                    "@odata.type": "#microsoft.graph.fileAttachment",
                    "name": name,
                    "contentType": "application/pdf",
                    "contentBytes": base64.b64encode(data).decode("ascii"),
                }
                for name, data in attachments
            ],
        },
        "saveToSentItems": True,
    }
    req = urllib.request.Request(
        f"https://graph.microsoft.com/v1.0/users/{FROM_MAILBOX}/sendMail",
        data=json.dumps(msg).encode(),
        headers={"Authorization": f"Bearer {tok}",
                 "Content-Type": "application/json"},
        method="POST")
    try:
        urllib.request.urlopen(req, timeout=60)
        return 202
    except urllib.error.HTTPError as e:
        return e.code


def bank_display(folder_name: str) -> str:
    # "US\\Citibank (CITIUS33)" -> "Citibank"
    leaf = folder_name.split("\\")[-1]
    return leaf.split(" (")[0].strip()


def pairing_id(bank_dir: Path) -> str:
    p = bank_dir / "04_PAIRING_MANIFEST.json"
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8")).get("pairingId", "?")
        except Exception:
            pass
    return "?"


def discover() -> list[tuple[str, Path]]:
    out = []
    for pdf in sorted(BANKS_ROOT.rglob("00_REQUEST_LETTER.pdf")):
        rel = str(pdf.parent.relative_to(BANKS_ROOT))
        if rel.upper().startswith("ZA\\KORENET"):
            continue  # internal entity, not a bank
        out.append((rel, pdf.parent))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--only", default="",
                    help="comma-separated folder names to send (retry subset)")
    args = ap.parse_args()

    banks = discover()
    if args.only:
        wanted = {s.strip().lower() for s in args.only.split(",") if s.strip()}
        banks = [b for b in banks if b[0].lower() in wanted]
    results = []
    tok = None
    for rel, d in banks:
        recipients = RECIPIENTS.get(rel, [])
        pairing = pairing_id(d)
        bank = bank_display(rel)
        record = {"bank": bank, "folder": rel, "pairing": pairing,
                  "recipients": recipients}
        if not recipients:
            record["status"] = "NO_VERIFIED_CONTACT"
            results.append(record)
            print(f"SKIP  {bank:28s} {pairing:42s} no verified contact")
            continue
        if args.dry_run:
            record["status"] = "DRY_RUN"
            results.append(record)
            print(f"DRY   {bank:28s} {pairing:42s} -> {len(recipients)} recipient(s)")
            continue

        attachments = []
        for fname in ("00_REQUEST_LETTER.pdf", "01_PAIRING_MANIFEST.pdf",
                      "02_INSTRUCTIONS.pdf"):
            f = d / fname
            if f.exists():
                attachments.append((fname, f.read_bytes()))
        subject = SUBJECT_TMPL.format(bank=bank, pairing=pairing)
        html = BODY_HTML_TMPL.format(bank=bank, pairing=pairing)
        nonlocal_tok = tok
        if nonlocal_tok is None:
            try:
                nonlocal_tok = graph_token()
                tok = nonlocal_tok
            except Exception as e:
                record["status"] = f"TOKEN_ERROR: {e}"
                results.append(record)
                print(f"FAIL  {bank:28s} token: {e}")
                continue
        code = send_mail(nonlocal_tok, subject=subject, html=html, to=recipients,
                         attachments=attachments)
        record["status"] = f"HTTP {code}"
        results.append(record)
        print(f"{'SENT' if code == 202 else 'FAIL'}  {bank:28s} {pairing:42s} -> {code}")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out = REPO / "deployments" / "sovereign_evidence" / f"usettl_rma_dispatch_{stamp}"
    out.mkdir(parents=True, exist_ok=True)
    (out / "dispatch_report.json").write_text(
        json.dumps({"at": stamp, "from": FROM_MAILBOX, "results": results},
                   indent=2), encoding="utf-8")
    sent = sum(1 for r in results if r["status"] in ("HTTP 202", "DRY_RUN"))
    print(f"\n{sent}/{len(results)} dispatched · report: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
