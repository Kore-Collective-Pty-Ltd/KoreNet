"""Redispatch PCH participation applications to PayInc/SARB channels.

PASA's mailbox (pasa@pasa.org.za) is closed following the transition of PASA
functions to the South African Reserve Bank (SARB) and PayInc. This resends the
three applications originally dispatched 2026-12-22 via Outlook COM:
  - EFT PCH (credit)  -> LVCreditPCHPF@PayInc.co.za
  - RTC PCH           -> LVCreditPCHPF@PayInc.co.za (per notice: EFT Credit and RTC)
  - PayShap           -> PayShapPCHPF@PayInc.co.za
CC: memberadmin@payinc.co.za (member administration) on all three.
"""
import json
import sys
from pathlib import Path

import win32com.client

REPO = Path(__file__).resolve().parent.parent
PACK = REPO / "deliverables" / "pasa-submissions-2026-12-18"
FIC_EVIDENCE = REPO / "config" / "certification" / "regulatory" / "fic-registration-evidence"

CIPC_DOCS = [
    "cipc-cor14.1.pdf",
    "cipc-cor14.1a.pdf",
    "cipc-cor14.3.pdf",
    "cipc-cor15.1a.pdf",
]

APPLICATIONS = [
    {
        "key": "eft",
        "pch": "EFT PCH (credit)",
        "letter": "pasa-application-letter-eft-pch-credit-2026-12-18.pdf",
        "to": "LVCreditPCHPF@PayInc.co.za",
    },
    {
        "key": "rtc",
        "pch": "RTC PCH",
        "letter": "pasa-application-letter-rtc-pch-2026-12-18.pdf",
        "to": "LVCreditPCHPF@PayInc.co.za",
    },
    {
        "key": "payshap",
        "pch": "PayShap / Rapid Payments PCH",
        "letter": "pasa-application-letter-payshap-rapid-payments-pch-2026-12-18.pdf",
        "to": "PayShapPCHPF@PayInc.co.za",
    },
]

CC = "memberadmin@payinc.co.za"

BODY = """Dear Sir/Madam,

Application for participation in the {pch} - Kore Collective Pty Ltd (trading as KoreNet)

This application is directed to your office following the notification that the
PASA mailbox is closed and that the functions of the Payments Association of
South Africa have transitioned to the South African Reserve Bank and PayInc.

Kore Collective Pty Ltd (registration 2020/118214/07), trading as KoreNet,
hereby applies for participation in the {pch} as a Designated Clearing System
Participant (Non-Bank) in terms of the National Payment System Act 78 of 1998.

Please find attached:
  1. The signed application letter setting out the particulars of the application
  2. CIPC company registration documents (CoR14.1, CoR14.1a, CoR14.3, CoR15.1a)

Should any part of this application more properly fall within the remit of the
SARB authorisation functions (PCHSO@resbank.co.za or SO@resbank.co.za), we would
be grateful for redirection or guidance on the correct channel.

The primary contact for this application is:
  Bryan Wayne Maiden, Chief Executive Officer
  bryan@korecollective.co.za | +27 73 855 5959

Yours faithfully,

Bryan Wayne Maiden
Chief Executive Officer
Kore Collective Pty Ltd (KoreNet)
"""


def main() -> int:
    outlook = win32com.client.Dispatch("Outlook.Application")
    results = {}
    for app in APPLICATIONS:
        letter_path = PACK / app["letter"]
        if not letter_path.exists():
            results[app["key"]] = {"sent": False, "error": f"letter missing: {letter_path}"}
            continue

        mail = outlook.CreateItem(0)
        mail.To = app["to"]
        mail.CC = CC + "; bryan@korecollective.co.za"
        mail.Subject = f"Application for participation in the {app['pch']} - Kore Collective Pty Ltd (KoreNet)"
        mail.Body = BODY.format(pch=app["pch"])
        mail.Attachments.Add(str(letter_path))
        for doc in CIPC_DOCS:
            p = FIC_EVIDENCE / doc
            if p.exists():
                mail.Attachments.Add(str(p))
        mail.Send()
        results[app["key"]] = {"sent": True, "to": app["to"], "cc": CC, "subject": mail.Subject}
        print(f"SENT: {app['pch']} -> {app['to']}")

    out = PACK / "redispatch-results-payinc-2026-12-22.json"
    out.write_text(json.dumps(results, indent=2))
    print(f"results written: {out}")
    return 0 if all(r.get("sent") for r in results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
