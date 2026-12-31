# -*- coding: utf-8 -*-
#!/usr/bin/env python3

"""

Dispatch the three PASA PCH participation application emails (EFT credit,

RTC, PayShap/Rapid Payments) via Microsoft Graph, following the established

``dispatch_investec_account_closure_ops_email.py`` pattern:

client-credentials token -> Graph /users/{mailbox}/sendMail from

acbops@korenet.cloud, with the signed application letter PDF + CIPC company

registration documents attached.



Owner instruction 2026-12-22: submit all FIC and PASA applications

electronically; e-signature authorisation applies to the application letters

(typed signature block already embedded in each letter).

"""



from __future__ import annotations



import argparse

import base64

import json

import logging

import sys

from pathlib import Path

from typing import Any, Dict, List



import requests



logger = logging.getLogger("pasa-pch-dispatch")

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")



GRAPH_TOKEN_URL = "https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token"

GRAPH_SEND_URL = "https://graph.microsoft.com/v1.0/users/{mailbox}/sendMail"

MAILBOX = "bryan@korenet.cloud"



REPO = Path(__file__).resolve().parent.parent

PACK = REPO / "deliverables" / "pasa-submissions-2026-12-18"

FIC_EVIDENCE = REPO / "config" / "certification" / "regulatory" / "fic-registration-evidence"

SECRETS_BACKUP = Path.home() / ".korenet" / "korenet-secrets-backup-20261008-221044.json"



APPLICATIONS = [

    {

        "key": "eft",

        "pch": "EFT PCH (credit)",

        "letter": "pasa-application-letter-eft-pch-credit-2026-12-18.pdf",

        "email_txt": "dispatch-email-pasa-eft-pch.txt",

    },

    {

        "key": "rtc",

        "pch": "RTC PCH",

        "letter": "pasa-application-letter-rtc-pch-2026-12-18.pdf",

        "email_txt": "dispatch-email-pasa-rtc-pch.txt",

    },

    {

        "key": "payshap",

        "pch": "PayShap / Rapid Payments PCH",

        "letter": "pasa-application-letter-payshap-rapid-payments-pch-2026-12-18.pdf",

        "email_txt": "dispatch-email-pasa-payshap-pch.txt",

    },

]



CIPC_DOCS = [

    "cipc-cor14.1.pdf",

    "cipc-cor14.1a.pdf",

    "cipc-cor14.3.pdf",

    "cipc-cor15.1a.pdf",

]





def load_graph_creds() -> Dict[str, str]:

    data = json.loads(SECRETS_BACKUP.read_text())

    store = data.get("default", {})

    out = {}

    for key in ("MicrosoftGraph__TenantId", "MicrosoftGraph__ClientId", "MicrosoftGraph__ClientSecret"):

        raw = store.get(key, "")

        try:

            out[key] = base64.b64decode(raw).decode()

        except Exception:

            out[key] = raw

    return out





def get_token() -> str:
    import os
    t = os.environ.get("GRAPH_DELEGATED_TOKEN", "").strip()
    if not t:
        raise RuntimeError("GRAPH_DELEGATED_TOKEN env var required (acquire via az account get-access-token --resource https://graph.microsoft.com)")
    return t


def file_attachment(path: Path) -> Dict[str, Any]:

    return {

        "@odata.type": "#microsoft.graph.fileAttachment",

        "name": path.name,

        "contentType": "application/pdf",

        "contentBytes": base64.b64encode(path.read_bytes()).decode("ascii"),

    }





def parse_dispatch_email(path: Path) -> Dict[str, str]:

    lines = path.read_text(encoding="utf-8").splitlines()

    to = subject = None

    body_start = None

    for idx, line in enumerate(lines):

        s = line.strip()

        if not s:

            body_start = idx + 1

            break

        if s.lower().startswith("to:"):

            to = s[3:].strip()

        elif s.lower().startswith("subject:"):

            subject = s[8:].strip()

    if body_start is None or not to or not subject:

        raise ValueError(f"malformed dispatch email file: {path}")

    body = "\n".join(lines[body_start:]).strip()

    # strip the trailing status marker line â€" internal tracking, not for PASA

    body = "\n".join(l for l in body.splitlines() if not l.startswith("[STATUS:"))

    return {"to": to, "subject": subject, "body": body.strip()}





def build_and_send(app: Dict[str, str], token: str, dry_run: bool) -> Dict[str, Any]:

    spec = parse_dispatch_email(PACK / app["email_txt"])

    attachments = [file_attachment(PACK / app["letter"])]

    for doc in CIPC_DOCS:

        p = FIC_EVIDENCE / doc

        if p.exists():

            attachments.append(file_attachment(p))

        else:

            logger.warning("missing CIPC doc: %s", p)



    message = {

        "message": {

            "subject": spec["subject"],

            "body": {"contentType": "Text", "content": spec["body"]},

            "toRecipients": [{"emailAddress": {"address": spec["to"]}}],

            "ccRecipients": [

                {"emailAddress": {"address": "bryan@korecollective.co.za"}},

                {"emailAddress": {"address": "bryan@korenet.cloud"}},

            ],

            "attachments": attachments,

        },

        "saveToSentItems": True,

    }

    if dry_run:

        logger.info("[dry-run] %s -> %s (%d attachments)", spec["subject"], spec["to"], len(attachments))

        return {"dry_run": True, "attachments": len(attachments)}



    resp = requests.post(

        GRAPH_SEND_URL.format(mailbox=MAILBOX),

        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},

        json=message,

        timeout=60,

    )

    if resp.status_code not in (200, 202):

        logger.error("send failed for %s: %s %s", app["key"], resp.status_code, resp.text[:400])

        return {"sent": False, "status": resp.status_code, "error": resp.text[:300]}

    logger.info("SENT: %s", spec["subject"])

    return {"sent": True, "subject": spec["subject"], "to": spec["to"], "attachments": len(attachments)}





def main() -> int:

    ap = argparse.ArgumentParser()

    ap.add_argument("--dry-run", action="store_true")

    args = ap.parse_args()



    token = None if args.dry_run else get_token()

    results = {}

    for app in APPLICATIONS:

        results[app["key"]] = build_and_send(app, token or "", args.dry_run)



    out = PACK / "dispatch-results-2026-12-22.json"

    out.write_text(json.dumps(results, indent=2))

    logger.info("results written: %s", out)

    return 0 if all(r.get("sent") or r.get("dry_run") for r in results.values()) else 1





if __name__ == "__main__":

    sys.exit(main())

