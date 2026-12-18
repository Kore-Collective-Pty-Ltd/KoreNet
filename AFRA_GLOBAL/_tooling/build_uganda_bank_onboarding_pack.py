"""Uganda bank onboarding pack: ledger sync, reconciliation and statements.

Builds the request document for Ugandan bankers (Stanbic Bank Uganda primary,
SBICUGKX; equally applicable to NCBA Uganda CBAFUGKA and any other licensed
Ugandan bank) explaining what the bank must provide and action to enable
KoreNet's read-only ledger sync, reconciliation and statement feeds for
Kore-linked accounts.

Deliverables:
  PDF  - UGANDA_BANK_LEDGER_SYNC_ONBOARDING.pdf  (KoreNation letterhead)
  DOCX - Annexure A: Account Holder Consent & Third-Party Mandate (fill-in)
  DOCX - Annexure B: Statement & Acknowledgement Delivery Mandate (fill-in)
  DOCX - Annexure C: Technical Onboarding Checklist (fill-in)

Grounded in the actual ingest schema (db/migrations/
20260814_inward_statements_and_system_acks.sql):
  - settlement.inward_statements        : MT940 / MT942 / MT950 / camt.053
  - settlement.inward_statement_entries : per-entry refs; UETR only when the
                                          bank states one (never synthesised)
  - settlement.inward_system_acks       : MT012 delivery ack / MT019 abort-NAK

Scope is read-only observability: the request asks for statement and
acknowledgement feeds only. It does not request payment-initiation rights,
and it does not represent that any feed already exists.
"""

from __future__ import annotations

from pathlib import Path

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, RGBColor, Inches
from reportlab.lib.colors import HexColor

import brand
from build_csrb_disbursement_letters import LetterBinder
import build_investec_jv_binder as inv

REPO = inv.REPO
OUT = REPO / "deliverables/uganda-bank-onboarding/2026-09-24"
OUT_GENERAL = REPO / "deliverables/bank-onboarding/2026-09-24"
WIDTH, HEIGHT = inv.WIDTH, inv.HEIGHT
NAVY, GREEN, FOREST, GOLD, INK, WHITE, PAPER = (
    inv.NAVY, inv.GREEN, inv.FOREST, inv.GOLD, inv.INK, inv.WHITE, inv.PAPER
)
DOC_DATE = "24 SEP 2026"
CREST = REPO / "assets/branding/korenation_crest.png"

FOOTER = "CONFIDENTIAL / BANK ONBOARDING REQUEST / NOT BANK-ISSUED"


# ---------------------------------------------------------------------------
# PDF: the explanatory letter document
# ---------------------------------------------------------------------------

PROFILES = {
    "uganda": {
        "filename": "UGANDA_BANK_LEDGER_SYNC_ONBOARDING.pdf",
        "title": "Uganda bank onboarding -\nledger sync, reconciliation & statements",
        "category": "Bank onboarding request / Uganda",
        "addressee": ("Primary addressee: Stanbic Bank Uganda Limited (SBICUGKX) - equally applicable to NCBA Bank "
                      "Uganda Limited (CBAFUGKA) and any other licensed Ugandan bank holding Kore-linked accounts."),
        "jurisdiction": "Ugandan banks, including Stanbic Bank Uganda",
        "rails": "UNISS, EFT, RTGS, EAPS or PAPSS",
        "pep": ("Where accounts sit under an individual name, Uganda's enhanced due-diligence rules for politically "
                "exposed persons may apply - the bank assesses that under the amended AML Act, not this letter."),
        "dataprot": ("Statement data touching Ugandan data subjects falls under the Data Protection and Privacy "
                     "Act, 2019 (PDPO). Where the bank requires it, we will execute its data-processing or "
                     "data-sharing addendum before the feed goes live."),
    },
    "general": {
        "filename": "INTERNATIONAL_BANK_LEDGER_SYNC_ONBOARDING.pdf",
        "title": "Bank onboarding -\nledger sync, reconciliation & statements",
        "category": "Bank onboarding request / International",
        "addressee": ("Applicable to any licensed bank holding or expected to hold Kore-linked accounts - "
                      "including custodian, nostro and settlement banks across our operating footprint."),
        "jurisdiction": "our banking partners",
        "rails": "the local RTGS, ACH, instant-payment or regional clearing schemes the bank participates in",
        "pep": ("Where accounts sit under an individual name, enhanced due-diligence rules for politically "
                "exposed persons under the bank's local AML law may apply - the bank assesses that under its "
                "own regulatory framework, not this letter."),
        "dataprot": ("Statement data may touch data subjects protected under the bank's local data-protection "
                     "law. Where the bank requires it, we will execute its data-processing or data-sharing "
                     "addendum before the feed goes live."),
    },
}


def build_pdf(profile: dict, out_dir: Path) -> Path:
    path = out_dir / profile["filename"]
    doc = LetterBinder(path)
    doc.canvas.setTitle(f"KoreNation | {profile['title'].splitlines()[0]} - Ledger Sync, Reconciliation & Statements")
    doc.canvas.setAuthor("KoreNation / Kore Collective - bank onboarding request")

    # --- Page 1: what we are asking for ------------------------------------
    doc.start(profile["title"], category=profile["category"], footer=FOOTER)
    top = doc.text("To the Corporate Banking and Cash Management teams,", 48, 195, 15, NAVY, "Georgia") + 10
    top = doc.text(profile["addressee"], 48, top + 4, 10, FOREST, "Arial-Bold") + 18
    intro = [
        f"KoreNation / Kore Collective holds and intends to operate accounts with {profile['jurisdiction']}. "
        "To run clean treasury operations we are asking each bank to enable three things "
        "for the Kore-linked accounts it holds: full ledger sync, daily reconciliation, and statement delivery. "
        "This letter explains in plain terms what the bank needs to provide, what it needs to action, and which "
        "forms and permission letters are required - fill-in templates are attached as Annexures A, B and C.",
        "Scope is deliberately read-only. We are requesting account statements, transaction-level statement "
        "entries and network acknowledgements - the messages the bank already produces. We are not asking the "
        "bank to initiate payments on our behalf, and nothing in this request moves funds.",
        "What we will do with the data: our platform ingests end-of-day and intraday statements verbatim "
        "(SWIFT MT940, MT942, MT950 or ISO 20022 camt.053), SWIFT delivery and abort acknowledgements "
        "(MT012 and MT019), and per-entry references exactly as the bank prints them - a UETR is recorded "
        "only where the bank itself states one. That feed drives our internal ledger copy and reconciliation; "
        "the bank's own statement remains the sole record of truth.",
    ]
    for paragraph in intro:
        top = doc.text(paragraph, 48, top, 12.5) + 14

    # --- Page 2: what the bank provides ------------------------------------
    doc.start("What we ask the bank to provide", category="Bank onboarding request / Uganda", footer=FOOTER)
    top = 165
    sections = [
        ("1. Account statements - end of day", [
            "Daily final statement for every Kore-linked account, as SWIFT MT940 or ISO 20022 camt.053 "
            "(MT950 interim statements accepted where that is the bank's standard).",
            "Each statement must carry the bank's own references: statement number/sequence, opening and "
            "closing balances with dates, account identifier, currency (UGX or the account's currency), "
            "and the bank's BIC.",
        ]),
        ("2. Intraday statements - where offered", [
            "MT942 intraday/interim transaction reports or camt.052 account reports, at whatever frequency "
            "the bank's corporate channel supports (hourly, per-event, or end of each value-date window).",
        ]),
        ("3. Network acknowledgements", [
            "SWIFT system-level acknowledgements for messages exchanged on the relationship: MT012 delivery "
            "confirmations and, critically, MT019 abort/negative-acknowledgement notifications, so failed "
            "deliveries are visible rather than silent.",
            "For any payment-status traffic the bank sends or receives on these accounts: pacs.002 / pain.002 "
            "status reports where the bank supports ISO 20022 reporting.",
        ]),
        ("4. Account identifiers and routing", [
            "Full account numbers (and IBAN-format identifiers where the bank issues them), the servicing "
            "BIC and branch code, currency per account, and the account-holding entity name as registered.",
            "The bank's local clearing participation details where relevant to these accounts (" +
            profile["rails"] + " - membership and the account's settlement rail).",
        ]),
        ("5. Operations contacts", [
            "A named cash-management / electronic-banking contact and an operations escalation contact for "
            "feed issues, format changes and test windows.",
        ]),
    ]
    for heading, bullets in sections:
        top = doc.text(heading, 48, top + 4, 13, FOREST, "Arial-Bold") + 8
        for bullet in bullets:
            top = doc.text(f"-  {bullet}", 60, top, 11.2) + 7

    # --- Page 3: what the bank actions -------------------------------------
    doc.start("What we ask the bank to action", category="Bank onboarding request / Uganda", footer=FOOTER)
    top = 165
    actions = [
        ("1. Choose and stand up the delivery channel", [
            "SWIFT FIN store-and-forward to our BIC once an RMA relationship is in place, or",
            "Secure file delivery (SFTP or the bank's host-to-host channel) of statement files in SWIFT or "
            "camt format, or",
            "The bank's corporate API / open-banking channel where it exposes account-statement endpoints. "
            "We will conform to whichever of these the bank already operates - we do not ask the bank to "
            "build a new channel.",
        ]),
        ("2. Set the delivery schedule", [
            "End-of-day statement for every account, every business day; intraday feed at the frequency the "
            "bank's channel supports.",
        ]),
        ("3. Reference discipline", [
            "Ask the bank to retain and print the ordering customer's reference and its own servicer "
            "reference on every statement entry - these two references are what our reconciliation keys on.",
            "Where the underlying payment carries a UETR, ask the bank to state it on the statement entry "
            "or the associated confirmation.",
        ]),
        ("4. Test window", [
            "A short UAT period: the bank sends statements for a test or live account over 3-5 business "
            "days; we confirm parse, balance continuity and reference matching before the feed is declared "
            "live.",
        ]),
        ("5. Change notification", [
            "Notice of format, channel or schedule changes ahead of cutover so the ingest mapping stays "
            "correct.",
        ]),
    ]
    for heading, bullets in actions:
        top = doc.text(heading, 48, top + 4, 13, FOREST, "Arial-Bold") + 8
        for bullet in bullets:
            top = doc.text(f"-  {bullet}", 60, top, 11.2) + 7

    # --- Page 4: forms and permissions -------------------------------------
    doc.start("Forms and permissions required", category="Bank onboarding request / Uganda", footer=FOOTER)
    top = 165
    perms = [
        ("Annexure A - Account Holder Consent & Third-Party Mandate (attached, fill-in)", [
            "Signed by the registered account holder, naming KoreNation / Kore Collective as the party "
            "authorised to receive statement and acknowledgement data for the listed accounts.",
            "For corporate accounts this normally sits alongside the bank's own third-party mandate form "
            "and a board resolution or power of attorney - the bank should confirm which of its own forms "
            "apply.",
        ]),
        ("Annexure B - Statement & Acknowledgement Delivery Mandate (attached, fill-in)", [
            "The instruction that tells the bank what to send, for which accounts, in which formats, over "
            "which channel, and on what schedule.",
        ]),
        ("Annexure C - Technical Onboarding Checklist (attached, fill-in)", [
            "The bank's ops team completes the connectivity, contact and test-plan fields so both sides "
            "hold the same setup record.",
        ]),
        ("KYC on the requesting party", [
            "We will supply Kore's KYC pack (incorporation, beneficial ownership, authorised signatories) "
            "through the bank's standard channel on request. " + profile["pep"],
        ]),
        ("Data protection", [
            profile["dataprot"],
        ]),
    ]
    for heading, bullets in perms:
        top = doc.text(heading, 48, top + 4, 13, FOREST, "Arial-Bold") + 8
        for bullet in bullets:
            top = doc.text(f"-  {bullet}", 60, top, 11.2) + 7

    top += 8
    doc.text("We ask the bank to confirm which of its own standard forms supplement or replace the attached "
             "templates, and to nominate the team that will run the test window.\n\nRespectfully,\n"
             "KoreNation Sovereign Banking / Kore Collective\n"
             "For authorised signatory review; no signature is represented here.",
             48, top, 12, FOREST)
    doc.canvas.save()
    return path


# ---------------------------------------------------------------------------
# DOCX templates (fill-in)
# ---------------------------------------------------------------------------

NAVY_RGB = RGBColor(0x06, 0x29, 0x57)
FOREST_RGB = RGBColor(0x08, 0x4C, 0x91)
GOLD_RGB = RGBColor(0xD4, 0xAF, 0x37)


def _brand_doc(doc: docx.Document, title: str, ref: str) -> None:
    """Apply KoreNation header/footer to a DOCX."""
    section = doc.sections[0]
    header = section.header.paragraphs[0]
    run = header.add_run()
    if CREST.exists():
        run.add_picture(str(CREST), width=Inches(0.55))
    header.add_run("   KoreNation  |  KORE COLLECTIVE").bold = True
    header.alignment = WD_ALIGN_PARAGRAPH.LEFT
    for r in header.runs:
        r.font.color.rgb = NAVY_RGB
        r.font.size = Pt(14)
    footer = section.footer.paragraphs[0]
    footer.text = f"{ref}  |  CONFIDENTIAL / BANK ONBOARDING  |  {DOC_DATE}"
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for r in footer.runs:
        r.font.size = Pt(8)
        r.font.color.rgb = FOREST_RGB
    h = doc.add_heading(title, level=1)
    for r in h.runs:
        r.font.color.rgb = NAVY_RGB


def _field(doc, label: str) -> None:
    p = doc.add_paragraph()
    p.add_run(f"{label}: ").bold = True
    p.add_run("_" * 60)


def build_annexure_a(out_dir: Path) -> Path:
    """Account holder consent + third-party mandate - signed by the account holder."""
    path = out_dir / "ANNEXURE_A_Account_Holder_Consent_and_Mandate.docx"
    doc = docx.Document()
    _brand_doc(doc, "Annexure A - Account Holder Consent & Third-Party Mandate", "ANNEXURE A")

    doc.add_paragraph(
        "To: The Manager, Corporate & Investment Banking / Cash Management\n"
        "[BANK NAME AND BRANCH]"
    )
    doc.add_paragraph(
        "I/We, the undersigned, being the registered holder(s) of the account(s) listed below, hereby "
        "authorise and instruct the Bank to make available to KoreNation / Kore Collective (the "
        "\"Authorised Party\") the following account data, on an ongoing basis until revoked in writing:"
    )
    for line in [
        "End-of-day account statements (SWIFT MT940 / MT950 or ISO 20022 camt.053)",
        "Intraday statement or transaction reports (MT942 / camt.052) where offered",
        "SWIFT system acknowledgements relating to these accounts (MT012 delivery, MT019 abort)",
        "Payment status reports relating to these accounts (pain.002 / pacs.002) where offered",
    ]:
        doc.add_paragraph(line, style="List Bullet")

    doc.add_paragraph(
        "This authority is limited to the receipt of account data described above. It does not authorise "
        "the Authorised Party to initiate, direct or execute any payment, debit or other transaction on "
        "the account(s), and it does not transfer signing authority."
    )

    doc.add_heading("Account(s) covered", level=2)
    for label in [
        "Account name (as registered)", "Account number", "Currency", "Branch / branch code",
        "Account number (2)", "Account number (3)",
    ]:
        _field(doc, label)

    doc.add_heading("Authorised delivery", level=2)
    doc.add_paragraph(
        "Statements and acknowledgements may be delivered to the Authorised Party via: "
        "SWIFT FIN to BIC __________________ / secure file transfer to __________________ / "
        "bank API channel __________________ (tick or complete as applicable)."
    )

    doc.add_heading("Declaration", level=2)
    doc.add_paragraph(
        "I/We confirm that I/we are authorised to grant this consent for the account(s) listed, that the "
        "information provided is correct, and that this authority remains in force until revoked by "
        "written notice to the Bank."
    )
    for label in ["Account holder full name(s)", "ID / registration number", "Signature(s)",
                  "Capacity (individual / director / trustee)", "Date", "Place"]:
        _field(doc, label)
    doc.add_paragraph("Witness name / signature: ______________________________")
    doc.save(path)
    return path


def build_annexure_b(out_dir: Path) -> Path:
    """Statement & ack delivery mandate - what to send, where, how often."""
    path = out_dir / "ANNEXURE_B_Statement_Delivery_Mandate.docx"
    doc = docx.Document()
    _brand_doc(doc, "Annexure B - Statement & Acknowledgement Delivery Mandate", "ANNEXURE B")

    doc.add_paragraph(
        "To be completed jointly by the account holder and the Bank's cash-management team. This mandate "
        "defines exactly which messages the Bank will deliver for each account, over which channel, and "
        "on what schedule."
    )

    doc.add_heading("1. Bank and accounts", level=2)
    for label in ["Bank name", "Servicing BIC", "Branch code", "Relationship manager / ops contact",
                  "Ops escalation contact"]:
        _field(doc, label)
    doc.add_paragraph("Accounts in scope (attach schedule if more than three):")
    for label in ["Account number 1 / currency", "Account number 2 / currency", "Account number 3 / currency"]:
        _field(doc, label)

    doc.add_heading("2. Messages to be delivered", level=2)
    doc.add_paragraph("Tick all that apply:")
    for line in [
        "[  ] MT940 / camt.053 end-of-day statement - every business day",
        "[  ] MT942 / camt.052 intraday report - frequency: __________________",
        "[  ] MT950 interim statement (where this is the bank's standard)",
        "[  ] MT012 delivery acknowledgements",
        "[  ] MT019 abort / negative acknowledgements",
        "[  ] pain.002 / pacs.002 payment status reports",
    ]:
        doc.add_paragraph(line)

    doc.add_heading("3. Delivery channel", level=2)
    for line in [
        "[  ] SWIFT FIN store-and-forward - receiving BIC: __________________ (RMA required: Y / N)",
        "[  ] SFTP / host-to-host - host: __________________ directory: __________________",
        "[  ] Bank corporate API / open banking - endpoint/contact: __________________",
    ]:
        doc.add_paragraph(line)

    doc.add_heading("4. Schedule and start date", level=2)
    for label in ["First delivery date", "Cut-off / delivery time (EAT)", "UAT window (3-5 business days)"]:
        _field(doc, label)

    doc.add_heading("5. Reference discipline (confirmed by the Bank)", level=2)
    for line in [
        "[  ] Ordering-customer reference printed on every statement entry",
        "[  ] Bank servicer reference printed on every statement entry",
        "[  ] UETR stated on entry/confirmation where the payment carries one",
    ]:
        doc.add_paragraph(line)

    doc.add_heading("6. Signatures", level=2)
    for label in ["For the account holder (name / signature / date)",
                  "For the Bank (name / signature / date)"]:
        _field(doc, label)
    doc.save(path)
    return path


def build_annexure_c(out_dir: Path) -> Path:
    """Technical onboarding checklist for the bank's ops team."""
    path = out_dir / "ANNEXURE_C_Technical_Onboarding_Checklist.docx"
    doc = docx.Document()
    _brand_doc(doc, "Annexure C - Technical Onboarding Checklist", "ANNEXURE C")

    doc.add_paragraph(
        "Completed by the Bank's electronic-banking / operations team during onboarding. One line per "
        "item; mark N/A where not applicable."
    )
    items = [
        ("Connectivity", [
            "Delivery channel confirmed (SWIFT / SFTP / API)",
            "RMA in place between bank BIC and receiving BIC (if SWIFT)",
            "SFTP credentials / SSH keys exchanged (if file channel)",
            "API credentials and scopes issued (if API channel)",
            "IP allowlisting completed both sides",
        ]),
        ("Message formats", [
            "MT940 / camt.053 sample file provided and parsed OK",
            "MT942 / camt.052 sample provided (if intraday in scope)",
            "Field-:86:- narrative format documented",
            "Statement number/sequence continuity rule confirmed",
            "Opening/closing balance tags confirmed (:60F:/:62F: or camt equivalents)",
        ]),
        ("References", [
            "Customer reference population rule confirmed (tag :61: subfield)",
            "Servicer reference population rule confirmed",
            "UETR behaviour confirmed (printed when present, absent otherwise)",
        ]),
        ("Operations", [
            "Named cash-management contact: name / email / phone",
            "Escalation contact: name / email / phone",
            "Change-notification process for format/schedule changes agreed",
            "UAT window booked: dates",
            "UAT sign-off received",
            "Go-live date agreed",
        ]),
    ]
    for heading, lines in items:
        doc.add_heading(heading, level=2)
        for line in lines:
            doc.add_paragraph(f"[  ] {line}: ______________________________________")
    doc.save(path)
    return path


def build():
    brand.register_fonts()
    for key, profile in PROFILES.items():
        out_dir = OUT if key == "uganda" else OUT_GENERAL
        out_dir.mkdir(parents=True, exist_ok=True)
        pdf = build_pdf(profile, out_dir)
        docs = [build_annexure_a(out_dir), build_annexure_b(out_dir), build_annexure_c(out_dir)]
        md = out_dir / f"{key.upper()}_BANK_ONBOARDING.md"
        md.write_text(
            f"# {profile['category']} - bank onboarding pack\n\n"
            f"Date: {DOC_DATE}\n\n"
            "Request document covering ledger sync, reconciliation and statement feeds "
            "for Kore-linked accounts. Read-only scope - statement/acknowledgement data only; no payment "
            "initiation requested.\n\n"
            "Generated documents:\n\n"
            + "\n".join(f"- `{p.name}`" for p in [pdf] + docs) + "\n",
            encoding="utf-8",
        )
        print(f"[{key}] pdf: {pdf}")
        for d in docs:
            print(f"[{key}] docx: {d}")


if __name__ == "__main__":
    build()
