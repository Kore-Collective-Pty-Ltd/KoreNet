#!/usr/bin/env python3
"""Post per-bank USETTL RMA / channel-credential request cards to Teams.

Posts one adaptive card per bank to the bank's escalation channel when it
exists (fnb, capitec, absa, standardbank, nedbank) or to the general
bank-escalations channel otherwise, via the KoreHQ Bot Framework identity —
same posting path as dispatch_master_vault_signoff_requests.py.

Channels are internal KoreNet ops channels: these posts are the ops-side
record of the request that went to each bank (mail carries the letter + PDFs
to the bank contacts themselves).

Owner directive 2026-11-27 (Bryan Maiden): RMA requests to all banks via
Teams as well as mail.

Usage:
    python scripts/post_usettl_rma_teams.py --dry-run
    python scripts/post_usettl_rma_teams.py
"""
from __future__ import annotations

import argparse
import base64
import json
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

BANKS_ROOT = Path(
    r"C:\Users\BryanMaiden\Kore Collective Pty Ltd\KoreNet Docs - Documents\00 - Banks"
)

CHANNELS = {
    "fnb": "19:eeec33b619764a81820b8b7da9af736f@thread.tacv2",
    "capitec": "19:893b84a846d74f98bff5104faa41fea4@thread.tacv2",
    "absa": "19:47d6742054aa4bdea5b96a04fe843ada@thread.tacv2",
    "standardbank": "19:ebfb568497cc460e8d40a8d8ba437826@thread.tacv2",
    "nedbank": "19:5929de85fddc4f7c9200e7940b1aed7f@thread.tacv2",
}
GENERAL = "19:5af2329c078345b08b8bad6451af7b1f@thread.tacv2"  # bank-escalations

# bank folder leaf -> channel key (None = general channel)
CHANNEL_FOR = {
    "FNB (FIRNZAJJ)": "fnb",
    "RMB (FIRNZAJJ)": "fnb",
    "Capitec (CABLZAJJ)": "capitec",
    "Capitec Business (CABLZAJJ)": "capitec",
    "ABSA (ABSAZAJJ)": "absa",
    "Standard Bank (SBZAZAJJ)": "standardbank",
    "Nedbank (NEDSZAJJ)": "nedbank",
}


def sec(secret: str, key: str, ns: str = "default") -> str:
    r = subprocess.run(
        ["kubectl", "--context", "akskoreneet", "-n", ns,
         "get", "secret", secret, "-o", f"jsonpath={{.data.{key}}}"],
        capture_output=True, text=True, timeout=30)
    return base64.b64decode(r.stdout).decode()


def bot_token(app_id: str, app_secret: str, tenant_id: str) -> str:
    body = urllib.parse.urlencode({
        "client_id": app_id,
        "client_secret": app_secret,
        "scope": "https://api.botframework.com/.default",
        "grant_type": "client_credentials",
    })
    req = urllib.request.Request(
        f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token",
        data=body.encode())
    for attempt in range(5):
        try:
            return json.loads(urllib.request.urlopen(req, timeout=30).read())["access_token"]
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 4:
                time.sleep(10)
                continue
            raise


def post_card(tok: str, service_url: str, channel_id: str, card: dict) -> int:
    url = (f"{service_url}v3/conversations/"
           f"{urllib.parse.quote(channel_id, safe='')}/activities")
    req = urllib.request.Request(
        url, data=json.dumps(card).encode(),
        headers={"Authorization": f"Bearer {tok}",
                 "Content-Type": "application/json"}, method="POST")
    try:
        urllib.request.urlopen(req, timeout=30)
        return 201
    except urllib.error.HTTPError as e:
        return e.code


def discover() -> list[tuple[str, Path]]:
    out = []
    for pdf in sorted(BANKS_ROOT.rglob("00_REQUEST_LETTER.pdf")):
        rel = str(pdf.parent.relative_to(BANKS_ROOT))
        if rel.upper().startswith("ZA\\KORENET"):
            continue
        out.append((rel, pdf.parent))
    return out


def pairing_id(bank_dir: Path) -> str:
    p = bank_dir / "04_PAIRING_MANIFEST.json"
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8")).get("pairingId", "?")
        except Exception:
            pass
    return "?"


def make_card(bank: str, pairing: str, mailed: bool) -> dict:
    mail_line = (
        "Request letter + pairing manifest emailed from acbops@korenet.cloud."
        if mailed else
        "No verified bank contact on file — email pending contact verification.")
    return {
        "type": "message",
        "attachments": [{
            "contentType": "application/vnd.microsoft.card.adaptive",
            "content": {
                "type": "AdaptiveCard", "version": "1.4",
                "body": [
                    {"type": "TextBlock",
                     "text": f"USETTL RMA Request — {bank}",
                     "weight": "Bolder", "size": "Medium", "color": "Accent"},
                    {"type": "FactSet", "facts": [
                        {"title": "Pairing", "value": pairing},
                        {"title": "Requested", "value":
                            "countersigned pairing manifest · machine-channel "
                            "credentials (H2H SFTP/FTPS/EBICS, SWIFT RMA or "
                            "Open Banking API) · issued BIC + nostro "
                            "coordinates · named technical contact"},
                        {"title": "Mail", "value": mail_line},
                        {"title": "Ref", "value": "USETTL-REQ-20261127"},
                    ]},
                ],
            },
        }],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    mailed = {  # banks already emailed by dispatch_usettl_rma_requests.py
        "Barclays UK", "HSBC", "HSBC UK", "Citibank", "FNB", "Investec",
        "RMB", "Standard Bank", "Nedbank", "US Bancorp",
    }

    banks = discover()
    results = []

    if not args.dry_run:
        bot_app_id = "2a711324-b907-4c32-a794-05716a312528"  # KoreHQ
        bot_secret = sec("teams-bot-agents", "korehq-secret")
        tenant_id = "c44685be-fd01-4433-a3b6-c46d3e11b82c"
        service_url = "https://smba.trafficmanager.net/amer/"
        tok = bot_token(bot_app_id, bot_secret, tenant_id)
        print("bot token acquired")

    for rel, d in banks:
        leaf = rel.split("\\")[-1]
        bank = leaf.split(" (")[0].strip()
        pairing = pairing_id(d)
        key = CHANNEL_FOR.get(leaf)
        channel = CHANNELS.get(key, GENERAL)
        card = make_card(bank, pairing, bank in mailed)
        if args.dry_run:
            print(f"DRY  {bank:24s} {pairing:44s} -> {'bank-escalations-' + key if key else 'bank-escalations'}")
            results.append({"bank": bank, "status": "DRY_RUN"})
            continue
        code = post_card(tok, service_url, channel, card)
        print(f"{'POSTED' if code in (200, 201) else 'FAIL'}  {bank:24s} -> {code}")
        results.append({"bank": bank, "channel": key or "general",
                        "pairing": pairing, "status": f"HTTP {code}"})

    from datetime import datetime, timezone
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out = REPO_OUT / "deployments" / "sovereign_evidence" / f"usettl_rma_teams_{stamp}"
    out.mkdir(parents=True, exist_ok=True)
    (out / "teams_report.json").write_text(
        json.dumps({"at": stamp, "results": results}, indent=2), encoding="utf-8")
    print(f"\n{len(results)} banks · report: {out}")
    return 0


REPO_OUT = Path(__file__).resolve().parent.parent

if __name__ == "__main__":
    sys.exit(main())
