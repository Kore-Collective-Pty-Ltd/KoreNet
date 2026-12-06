"""Generate USETTL member pairing agreements (draft, for bank countersignature).

Reads the USETTL member registry and any on-disk pairing manifest, and renders one
A4 PDF per member bank plus a zip of the batch. Every document states the
recorded status honestly (bank countersignature not received, channel
credentials outstanding, runtime connectivity unverified) and carries an empty
signature page for both parties.

Deliberately excluded: any clause obliging a bank to pay or release funds, any
acknowledgement of balances, sweep/seizure consequences, and any claim of
treaty or sovereign recognition. Balances are evidenced only by the bank's own
statements.

Usage:
    python Scripts/gen_usettl_pairing_agreements.py --jurisdiction ZA
"""

from __future__ import annotations

import argparse
import hashlib
import json
import zipfile
from datetime import date
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

REPO = Path(__file__).resolve().parents[1]
REGISTRY = REPO / "config" / "usettl" / "member-bank-roots.json"
MANIFESTS = REPO / "config" / "usettl" / "pairing-manifests"
ENVELOPES = REPO / "config" / "usettl" / "envelopes"
PRICING = REPO / "config" / "usettl" / "pricing" / "usettl-nostro-pricing-model.yaml"

OPERATOR = "Kore Collective (Pty) Ltd"

# Central banks get a regulatory engagement letter (plus their pairing manifest),
# never a commercial pairing agreement or order form.
CENTRAL_BANKS = {
    "sarb": {
        "name": "South African Reserve Bank",
        "to": "National Payment System Department and Financial Surveillance Department, South African "
              "Reserve Bank, 370 Helen Joseph Street, Pretoria",
        "market": "South African banks",
        "matters": [
            ("SAMOS participation", "Eligibility and process for settlement through, or sponsored access to, "
                                    "SAMOS under the National Payment System Act."),
            ("Payment system activity", "Designation, authorisation or exemption requirements for KoreNet's role, "
                                        "including PASA and payment clearing house participation."),
            ("Exchange control", "Requirements under the Currency and Exchanges Manual for cross-border flows "
                                 "routed through participating authorised dealers."),
        ],
        "packs": "Draft application packs have been prepared for SAMOS participation and FinSurv authorised-dealer "
                 "matters and will be submitted through the channels the Bank specifies.",
        "enclosures": "SAMOS participation application (draft); FinSurv authorised-dealer application (draft); "
                      "PASA and payment clearing house membership applications (draft); company and ownership "
                      "documents.",
    },
    "federal-reserve": {
        "name": "Federal Reserve Bank of New York",
        "to": "Federal Reserve Bank of New York, 33 Liberty Street, New York, NY 10045, United States",
        "market": "United States banks",
        "matters": [
            ("Account and service access", "Eligibility and process for a master account or Fedwire access "
                                           "under the Federal Reserve's account access guidelines, or the "
                                           "correspondent arrangements that apply instead."),
            ("Oversight", "Any payment-system oversight or reporting expectations relevant to KoreNet's role."),
            ("Sanctions and AML", "The Bank's expectations for OFAC screening and Bank Secrecy Act controls "
                                  "applied by participating banks to KoreNet-originated messages."),
        ],
        "packs": "No US application has been submitted; we will follow the process the Bank specifies.",
        "enclosures": "Company and ownership documents; description of the KoreNet message and settlement flows.",
    },
    "de-nederlandse-bank": {
        "name": "De Nederlandsche Bank N.V.",
        "to": "De Nederlandsche Bank N.V., Spaklerweg 4, 1096 BA Amsterdam, the Netherlands",
        "market": "Dutch banks",
        "matters": [
            ("Licensing", "Whether KoreNet's activity requires a licence or registration under the Financial "
                          "Supervision Act (Wft), including as a payment or electronic money institution."),
            ("Settlement access", "Eligibility and process for TARGET services participation or indirect "
                                  "access through a participating bank."),
            ("AML supervision", "Registration and supervisory expectations under the Wwft."),
        ],
        "packs": "No Dutch application has been submitted; we will follow the process DNB specifies.",
        "enclosures": "Company and ownership documents; description of the KoreNet message and settlement flows.",
    },
    "deutsche-bundesbank": {
        "name": "Deutsche Bundesbank",
        "to": "Deutsche Bundesbank, Wilhelm-Epstein-Straße 14, 60431 Frankfurt am Main, Germany",
        "market": "German banks",
        "matters": [
            ("Licensing", "Whether KoreNet's activity requires authorisation under the KWG or ZAG, and the "
                          "respective roles of the Bundesbank and BaFin."),
            ("Settlement access", "Eligibility and process for TARGET services participation or indirect "
                                  "access through a participating bank."),
            ("Oversight", "Any payment-system oversight or reporting expectations relevant to KoreNet's role."),
        ],
        "packs": "No German application has been submitted; we will follow the process the Bank specifies.",
        "enclosures": "Company and ownership documents; description of the KoreNet message and settlement flows.",
    },
    "ecb": {
        "name": "European Central Bank",
        "to": "Market Infrastructure and Payments, European Central Bank, Sonnemannstraße 20, 60314 Frankfurt "
              "am Main, Germany",
        "market": "euro area banks",
        "matters": [
            ("Oversight framework", "Whether KoreNet falls within the Eurosystem oversight framework for "
                                    "electronic payment instruments, schemes and arrangements (PISA)."),
            ("TARGET access", "Confirmation that TARGET services access is handled through the relevant national "
                              "central bank, and which one applies."),
        ],
        "packs": "No euro area application has been submitted; we will follow the process the ECB specifies.",
        "enclosures": "Company and ownership documents; description of the KoreNet message and settlement flows.",
    },
    "boj": {
        "name": "Bank of Japan",
        "to": "Payment and Settlement Systems Department, Bank of Japan, 2-1-1 Nihonbashi-Hongokucho, Chuo-ku, "
              "Tokyo 103-0021, Japan",
        "market": "Japanese banks",
        "matters": [
            ("Settlement access", "Eligibility for a current account with the Bank and BOJ-NET access, or the "
                                  "correspondent arrangements that apply instead."),
            ("Registration", "Whether KoreNet's activity requires registration with the Financial Services "
                             "Agency, for example as a funds transfer service provider."),
            ("Oversight", "Any payment-system oversight or reporting expectations relevant to KoreNet's role."),
        ],
        "packs": "No Japanese application has been submitted; we will follow the process the Bank specifies.",
        "enclosures": "Company and ownership documents; description of the KoreNet message and settlement flows.",
    },
}
CENTRAL_BANK_NODES = set(CENTRAL_BANKS)

# Legal entity names. Entries marked confirm=True must be verified with the bank
# before dispatch; the PDF prints a visible "to be confirmed" note for them.
LEGAL_NAMES = {
    "absa": ("Absa Bank Limited", False),
    "african-bank": ("African Bank Limited", False),
    "bidvest": ("Bidvest Bank Limited", False),
    "capitec": ("Capitec Bank Limited", False),
    "discovery": ("Discovery Bank Limited", False),
    "fnb": ("FirstRand Bank Limited, acting through its First National Bank division", False),
    "grindrod": ("Grindrod Bank Limited", True),
    "investec": ("Investec Bank Limited", False),
    "ithala": ("Ithala SOC Limited", False),
    "mercantile": ("Mercantile Bank (Capitec Business)", True),
    "nedbank": ("Nedbank Limited", False),
    "postbank": ("South African Postbank SOC Limited", False),
    "rmb": ("FirstRand Bank Limited, acting through its Rand Merchant Bank division", False),
    "sasfin": ("Sasfin Bank Limited", False),
    "standardbank": ("The Standard Bank of South Africa Limited", False),
    "tymebank": ("TymeBank Limited", False),
    "ubank": ("Ubank Limited", True),
    "zerobank": ("Zero Bank", True),
    # United States
    "bank-of-america": ("Bank of America, N.A.", False),
    "bny-mellon": ("The Bank of New York Mellon", False),
    "capital-one": ("Capital One, N.A.", True),
    "charles-schwab": ("Charles Schwab Bank, SSB", True),
    "citibank": ("Citibank, N.A.", False),
    "goldman-sachs": ("Goldman Sachs Bank USA", False),
    "jpmorgan": ("JPMorgan Chase Bank, N.A.", False),
    "morgan-stanley": ("Morgan Stanley Bank, N.A.", True),
    "pnc": ("PNC Bank, National Association", False),
    "state-street": ("State Street Bank and Trust Company", False),
    "td-bank": ("TD Bank, N.A.", True),
    "truist": ("Truist Bank", False),
    "us-bancorp": ("U.S. Bank National Association", False),
    "wells-fargo": ("Wells Fargo Bank, N.A.", False),
    # Netherlands
    "abn-amro": ("ABN AMRO Bank N.V.", False),
    "clearbank-europe": ("ClearBank Europe N.V.", True),
    "ing": ("ING Bank N.V.", False),
    "rabobank": ("Coöperatieve Rabobank U.A.", False),
    "revolut": ("Revolut Bank UAB", True),
    # United Kingdom
    "bank-of-ceylon-london": ("Bank of Ceylon (UK) Limited", True),
    "barclays": ("Barclays Bank PLC", False),
    "hsbc": ("HSBC Bank plc", False),
    "hsbc-uk": ("HSBC UK Bank plc", False),
    "lloyds-uk": ("Lloyds Bank plc", False),
    # Japan
    "smbc": ("Sumitomo Mitsui Banking Corporation", False),
    # Germany
    "deutsche-bank": ("Deutsche Bank AG", False),
    "deutsche-bank-deutdeff": ("Deutsche Bank AG", False),
}

JURISDICTION_LAW = {
    "ZA": {
        "law": "the laws of the Republic of South Africa",
        "forum": "the High Court of South Africa, Gauteng Division, Johannesburg",
        "regimes": "the Financial Intelligence Centre Act 38 of 2001, the Protection of Personal "
        "Information Act 4 of 2013, the National Payment System Act 78 of 1998, the Exchange Control "
        "Regulations and Currency and Exchanges Manual (FinSurv), and applicable sanctions regimes",
        "esign": "the Electronic Communications and Transactions Act 25 of 2002",
    },
    "US": {
        "law": "the laws of the State of New York",
        "forum": "the state and federal courts located in the Borough of Manhattan, New York",
        "regimes": "the Bank Secrecy Act, the USA PATRIOT Act, the sanctions regulations administered by OFAC, "
        "and the Gramm-Leach-Bliley Act",
        "esign": "the Electronic Signatures in Global and National Commerce Act and the New York Electronic "
        "Signatures and Records Act",
    },
    "NL": {
        "law": "the laws of the Netherlands",
        "forum": "the competent court in Amsterdam",
        "regimes": "the Anti-Money Laundering and Anti-Terrorist Financing Act (Wwft), the Sanctions Act 1977, "
        "the Financial Supervision Act (Wft) and the General Data Protection Regulation",
        "esign": "Regulation (EU) No 910/2014 (eIDAS)",
    },
    "DE": {
        "law": "the laws of the Federal Republic of Germany",
        "forum": "the courts of Frankfurt am Main",
        "regimes": "the Money Laundering Act (GwG), the Banking Act (KWG), the Payment Services Supervision Act "
        "(ZAG), EU sanctions regulations and the General Data Protection Regulation",
        "esign": "Regulation (EU) No 910/2014 (eIDAS)",
    },
    "GB": {
        "law": "the laws of England and Wales",
        "forum": "the courts of England and Wales",
        "regimes": "the Money Laundering, Terrorist Financing and Transfer of Funds (Information on the Payer) "
        "Regulations 2017, the Proceeds of Crime Act 2002, UK sanctions regulations, the UK GDPR and the Data "
        "Protection Act 2018",
        "esign": "the Electronic Communications Act 2000",
    },
    "JP": {
        "law": "the laws of Japan",
        "forum": "the Tokyo District Court",
        "regimes": "the Act on Prevention of Transfer of Criminal Proceeds, the Foreign Exchange and Foreign "
        "Trade Act, the Banking Act and the Act on the Protection of Personal Information",
        "esign": "the Act on Electronic Signatures and Certification Business",
    },
}

DEFAULT_SCOPES = {
    "allowedOperations": ["PAYMENT_INSTRUCTION", "DELIVERY_STATUS", "GPI_TRACK", "LEDGER_SYNC",
                          "RECONCILIATION", "SETTLEMENT_CONFIRM", "INSTRUCTION_INGEST"],
    "allowedMessageTypes": ["PAYMENT", "SETTLEMENT", "LEDGER", "RECONCILIATION", "TREASURY", "OPS"],
    "allowedLedgerScopes": ["settlement", "reconciliation", "nostro", "vostro"],
    "allowedSettlementScopes": ["swift-mx", "pacs008", "rtn", "gpi"],
    "allowedCommunicationScopes": ["treasury", "ops"],
}

STATUS_TEXT = {
    "PAIRING_MANIFEST_HAS_NO_BANK_SIGNATURE": "Pairing manifest issued; bank countersignature not yet received.",
    "NO_PAIRING_MANIFEST_ON_DISK": "No countersigned pairing manifest on record; this Agreement is the instrument proposed for countersignature.",
    "BANK_RUNTIME_CONNECTIVITY_NOT_VERIFIED": "Channel connectivity between the Bank and KoreNet has not been verified.",
}


def _styles():
    base = getSampleStyleSheet()
    s = {
        "title": ParagraphStyle("t", parent=base["Title"], fontName="Helvetica-Bold", fontSize=15,
                                leading=19, spaceAfter=4, alignment=TA_CENTER),
        "sub": ParagraphStyle("s", parent=base["Normal"], fontName="Helvetica", fontSize=9.5,
                              leading=12, alignment=TA_CENTER, textColor=colors.HexColor("#444444")),
        "draft": ParagraphStyle("d", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=9,
                                leading=12, alignment=TA_CENTER, textColor=colors.HexColor("#B00020")),
        "h": ParagraphStyle("h", parent=base["Heading2"], fontName="Helvetica-Bold", fontSize=11,
                            leading=14, spaceBefore=9, spaceAfter=4),
        "body": ParagraphStyle("b", parent=base["Normal"], fontName="Helvetica", fontSize=9.5,
                               leading=13, spaceAfter=5),
        "cell": ParagraphStyle("c", parent=base["Normal"], fontName="Helvetica", fontSize=8.5, leading=11),
        "cellb": ParagraphStyle("cb", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=8.5, leading=11),
        "small": ParagraphStyle("sm", parent=base["Normal"], fontName="Helvetica", fontSize=8,
                                leading=10.5, textColor=colors.HexColor("#555555")),
    }
    return s


def _kv_table(rows, st, widths=(52 * mm, 118 * mm)):
    data = [[Paragraph(k, st["cellb"]), Paragraph(v, st["cell"])] for k, v in rows]
    t = Table(data, colWidths=widths, hAlign="LEFT")
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#BBBBBB")),
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F2F4F7")),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return t


def _signature_block(party, st):
    line = "_" * 62
    rows = [
        [Paragraph(f"<b>For and on behalf of {party}</b>", st["body"])],
        [Spacer(1, 16 * mm)],
        [Paragraph(f"Signature: {line}", st["body"])],
        [Spacer(1, 4 * mm)],
        [Paragraph(f"Full name: {line}", st["body"])],
        [Spacer(1, 4 * mm)],
        [Paragraph(f"Title / capacity: {line[:-8]}", st["body"])],
        [Spacer(1, 4 * mm)],
        [Paragraph("Date: ______________________&nbsp;&nbsp;&nbsp;&nbsp;Place: ______________________", st["body"])],
        [Spacer(1, 6 * mm)],
        [Paragraph("Duly authorised, who warrants that they are authorised to sign on behalf of the party named above.", st["small"])],
    ]
    t = Table(rows, colWidths=[170 * mm])
    t.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#888888")),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
    ]))
    return KeepTogether([t, Spacer(1, 8 * mm)])


def load_member(slug):
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    member = next(m for m in registry["members"] if m["bankNodeId"] == slug)
    manifest_path = MANIFESTS / f"{slug}.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else None
    env_path = ENVELOPES / f"{slug}.json"
    envelope = json.loads(env_path.read_text(encoding="utf-8")) if env_path.exists() else None
    return member, manifest, envelope


def _money(cur, v):
    return f"{cur} {v:,.2f}" if isinstance(v, float) and not v.is_integer() else f"{cur} {int(v):,}"


def load_pricing():
    import yaml

    return yaml.safe_load(PRICING.read_text(encoding="utf-8"))


def _module_price(mod, cur, tier_label=None):
    f = mod.get("fees", {})
    mid = mod["id"]
    if mid == "MOD-SETTLEMENT-CROSSINGS":
        vd = "; ".join(f"{d['discountPct']}% off from {d['monthlyTransactionsFrom']:,} txns/month"
                       for d in mod.get("volumeDiscounts", []))
        return (f"{f['valueBps']:g} bps of value, min {_money(cur, f['minPerTransaction'][cur])}, "
                f"cap {_money(cur, f['capPerTransaction'][cur])} per transaction. {vd}.")
    if mid == "MOD-MIRRORS-RECON":
        return (f"{_money(cur, f['perMirroredAccountMonthly'][cur])} per mirrored account per month; "
                f"first {f['includedAccounts']} accounts included.")
    if mid == "MOD-LIQUIDITY-POOL":
        return f"{f['committedAmountBpsPerAnnum']} bps per annum on the amount the Bank commits."
    if mid == "MOD-CREDIT-LINE":
        return "Per deal: arrangement fee, commitment fee on undrawn amount, margin over reference rate. See B4."
    if mid == "MOD-GUARANTEE":
        return (f"Issuance {_money(cur, mod['structure']['issuanceFee'][cur])} plus per-deal "
                "bps per annum on face value. See B4.")
    if mid == "MOD-OMEGA777-VAULT":
        return (f"{f['custodyBpsPerAnnum']} bps per annum on assets held; minimum "
                f"{_money(cur, f['minimumMonthly'][cur])} per month.")
    if mid == "MOD-FX":
        return "Spread: " + ", ".join(f"{t} {b} bps" for t, b in f["spreadBps"].items()) + "."
    if mid == "MOD-COMPLIANCE-SCREENING":
        return (f"{_money(cur, f['perScreening'][cur])} per screening; first "
                f"{f['includedMonthly']:,} per month included.")
    return mod.get("basis", "")


def _grid(data, widths, st, header=True):
    t = Table(data, colWidths=widths, hAlign="LEFT", repeatRows=1 if header else 0)
    style = [("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#BBBBBB")),
             ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F2F4F7")))
    t.setStyle(TableStyle(style))
    return t


def build_order_form(slug, juris, legal_name, ref, st):
    p = load_pricing()
    cur = p["currencyPolicy"].get(juris, p["currencyPolicy"]["default"])
    exc = (p.get("exceptions") or {}).get(slug, {})
    waiver = exc.get("waiver", True)
    box = "[&nbsp;&nbsp;&nbsp;]"
    c, cb = st["cell"], st["cellb"]
    out = [PageBreak(),
           Paragraph("SCHEDULE B - ORDER FORM", st["h"]),
           Paragraph(f"{legal_name}  |  {ref}  |  Prices in {cur}, exclusive of VAT. Price list "
                     f"v{p['version']} approved {p['approvedOn']}.", st["small"]),
           Spacer(1, 2 * mm),
           Paragraph("B1. Tier and core nostro pairing (mandatory)", st["h"]),
           Paragraph("Tier is assigned at onboarding from the Bank's published total assets. Tick the assigned tier.",
                     st["body"])]
    core = p["core"]["fees"]
    rows = [[Paragraph("Tier", cb), Paragraph("Assigned", cb), Paragraph("Onboarding (one-off)", cb),
             Paragraph("Annual membership", cb)]]
    for t, meta in p["tiers"].items():
        rows.append([Paragraph(f"{t} - {meta['label']}", c), Paragraph(box, c),
                     Paragraph(_money(cur, core["onboarding"][t][cur]), c),
                     Paragraph(_money(cur, core["annualMembership"][t][cur]), c)])
    out.append(_grid(rows, (50 * mm, 22 * mm, 49 * mm, 49 * mm), st))
    waiver_text = ("APPLIES - the annual membership fee is waived for the first 12 months. Onboarding and usage "
                   "fees still apply." if waiver else
                   "NOT APPLICABLE - the annual membership fee is payable from the start of the term.")
    out += [Spacer(1, 2 * mm), _kv_table([("First-year membership waiver", waiver_text)], st)]

    out.append(Paragraph("B2. Optional modules", st["h"]))
    out.append(Paragraph("Tick each module the Bank selects. Unticked modules are not provided.", st["body"]))
    rows = [[Paragraph("Select", cb), Paragraph("Module", cb), Paragraph("Price", cb)]]
    for m in p["modules"]:
        rows.append([Paragraph(box, c), Paragraph(m["name"], c), Paragraph(_module_price(m, cur), c)])
    out.append(_grid(rows, (16 * mm, 50 * mm, 104 * mm), st))

    out.append(Paragraph("B3. Bundles (optional, replaces the individual module discount)", st["h"]))
    names = {m["id"]: m["name"] for m in p["modules"]}
    rows = [[Paragraph("Select", cb), Paragraph("Bundle", cb), Paragraph("Includes", cb), Paragraph("Discount", cb)]]
    for b in p["bundles"]:
        rows.append([Paragraph(box, c), Paragraph(b["name"], c),
                     Paragraph(", ".join(names[x] for x in b["modules"]), c), Paragraph(f"{b['discountPct']}%", c)])
    out.append(_grid(rows, (16 * mm, 48 * mm, 84 * mm, 22 * mm), st))

    out.append(KeepTogether([
        Paragraph("B4. Credit lines, liquidity commitments and guarantees", st["h"]),
        Paragraph("Each line is effective only when its provider signs it. Leave blank if not taken.", st["body"]),
        _grid([[Paragraph(h, cb) for h in ("Facility", "Provider", "Amount / currency", "Expiry", "Provider signature")]]
              + [[Paragraph(f, c), "", "", "", Spacer(1, 9 * mm)] for f in ("Credit line", "Liquidity commitment", "Guarantee / SBLC")],
              (34 * mm, 34 * mm, 34 * mm, 22 * mm, 46 * mm), st)]))

    t = p["terms"]
    out.append(KeepTogether([
        Paragraph("B5. Commercial terms", st["h"]),
        _kv_table([("Invoicing", t["invoicing"]), ("Payment terms", f"{t['paymentTermsDays']} days from invoice"),
                   ("Tax", t["tax"]), ("Price review", t["priceReview"])], st)]))
    return out


def build_agreement(slug, out_dir, issue_date, st):
    member, manifest, envelope = load_member(slug)
    juris = member["jurisdiction"]
    law = JURISDICTION_LAW[juris]
    legal_name, confirm = LEGAL_NAMES.get(slug, (member["bankName"], True))
    pairing_id = member["pairingId"]
    ref = f"USETTL-PA-{member['bic']}-{issue_date:%Y%m%d}"
    scopes = {k: (manifest or {}).get(k) or v for k, v in DEFAULT_SCOPES.items()}
    scope_source = "pairing manifest on record" if manifest else "proposed by the Operator for the Bank's review"
    blocked = (envelope or {}).get("memberNode", {}).get("blockedReasons", [])
    status_lines = [STATUS_TEXT.get(b, b) for b in blocked] or [
        "Bank countersignature not yet received.", "Channel connectivity not yet verified."]
    credential = (manifest or {}).get("credentialStatus", "OUTSTANDING")

    path = out_dir / f"USETTL_Pairing_Agreement_{slug}_{member['bic']}.pdf"

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(colors.HexColor("#666666"))
        canvas.drawString(20 * mm, 10 * mm, f"{ref}  |  {OPERATOR}  |  DRAFT - not binding until signed by both parties")
        canvas.drawRightString(190 * mm, 10 * mm, f"Page {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                            topMargin=18 * mm, bottomMargin=20 * mm,
                            title=f"USETTL Pairing Agreement - {legal_name}", author=OPERATOR,
                            subject=f"{pairing_id} draft for countersignature")
    s = []
    s += [Paragraph("USETTL MEMBER PAIRING AGREEMENT", st["title"]),
          Paragraph(f"{legal_name}  |  BIC {member['bic']}  |  {pairing_id}", st["sub"]),
          Paragraph(f"Reference {ref}  |  Issued {issue_date:%d %B %Y}", st["sub"]),
          Spacer(1, 3 * mm),
          Paragraph("DRAFT FOR REVIEW AND COUNTERSIGNATURE - NOT BINDING UNTIL SIGNED BY BOTH PARTIES", st["draft"]),
          Spacer(1, 4 * mm)]

    s.append(Paragraph("1. Parties", st["h"]))
    bank_line = f"{legal_name} (BIC {member['bic']}) (the <b>Bank</b>)"
    if confirm:
        bank_line += " <font color='#B00020'>[legal entity name to be confirmed by the Bank]</font>"
    s.append(Paragraph(bank_line + "; and", st["body"]))
    s.append(Paragraph(f"{OPERATOR}, the operator of the KoreNet USETTL settlement network (the <b>Operator</b>).", st["body"]))

    s.append(Paragraph("2. Purpose", st["h"]))
    s.append(Paragraph(
        "This Agreement establishes a technical and operational pairing between the Bank and the KoreNet USETTL "
        "network so that payment instructions, delivery and status messages, and reconciliation data can be "
        "exchanged over channels agreed by the parties. It governs message exchange and connectivity only.", st["body"]))

    s.append(Paragraph("3. Pairing particulars", st["h"]))
    rows = [
        ("Pairing ID", pairing_id),
        ("Bank BIC / node", f"{member['bic']} / {slug}"),
        ("Operator tenant", "KORE-COLLECTIVE-PTY-LTD"),
        ("Edge node", (manifest or {}).get("edgeNodeId", f"agent-{slug}")),
        ("Trust anchor", (manifest or {}).get("trustAnchorId", f"TA-{pairing_id}")),
        ("Mandate / delegation", f"{(manifest or {}).get('mandateId', 'MANDATE-' + pairing_id)} / "
                                 f"{(manifest or {}).get('delegationId', 'DEL-' + pairing_id)}"),
        ("Pairing certificate", (manifest or {}).get("pairingCertificate", f"KSSCP-CERT-{pairing_id}")),
        ("Routes", ", ".join(member.get("routes", []))),
        ("Jurisdiction", juris),
        ("Term", "12 months from the date of the last signature, renewable by written agreement"),
    ]
    s.append(_kv_table(rows, st))

    s.append(Paragraph("4. Scopes", st["h"]))
    s.append(Paragraph(f"Scopes below are {scope_source}. The Bank may narrow any scope before signing.", st["body"]))
    s.append(_kv_table([
        ("Operations", ", ".join(scopes["allowedOperations"])),
        ("Message types", ", ".join(scopes["allowedMessageTypes"])),
        ("Ledger scopes", ", ".join(scopes["allowedLedgerScopes"])),
        ("Settlement scopes", ", ".join(scopes["allowedSettlementScopes"])),
        ("Communication scopes", ", ".join(scopes["allowedCommunicationScopes"])),
    ], st))

    s.append(Paragraph("5. Status as recorded at issue", st["h"]))
    s.append(_kv_table([("Recorded status", "<br/>".join(status_lines)),
                        ("Channel credentials", credential.replace("_", " ").capitalize()),
                        ("Activation", "The pairing becomes active only after both parties sign and channel "
                                       "credentials are exchanged and verified.")], st))

    s.append(Paragraph("6. Payment instructions and balances", st["h"]))
    s.append(Paragraph(
        "The Operator may transmit payment instructions relating to accounts it holds with the Bank. The Bank "
        "processes each instruction under its account mandate, terms and conditions, and its legal and regulatory "
        "obligations, including customer due diligence, anti-money-laundering and sanctions screening. This "
        "Agreement does not acknowledge any balance, create any obligation to pay or release funds, or confer any "
        "right to debit, sweep or redirect funds. Balances are evidenced only by the Bank's own statements.", st["body"]))

    s.append(Paragraph("7. Security and credentials", st["h"]))
    s.append(Paragraph(
        "Channels use mutually authenticated TLS (version 1.3 or later). Certificates, host keys and fingerprints are "
        "exchanged out of band and verified by both parties; private keys and passwords are never transmitted by "
        "email or embedded in documents. Each party protects its own credentials and notifies the other without "
        "delay of any suspected compromise.", st["body"]))

    s.append(Paragraph("8. Compliance", st["h"]))
    s.append(Paragraph(f"Each party complies with all laws applicable to it, including {law['regimes']}. "
                       "Nothing in this Agreement requires either party to act contrary to law or to a direction "
                       "of a regulator.", st["body"]))

    s.append(Paragraph("9. Confidentiality and data", st["h"]))
    s.append(Paragraph("Each party keeps the other's confidential information confidential, uses it only for this "
                       "Agreement, and processes personal information lawfully and only as needed for this Agreement.",
                       st["body"]))

    s.append(Paragraph("10. Indemnity and liability", st["h"]))
    s.append(Paragraph(
        "Each party indemnifies the other against direct loss caused by its own breach of this Agreement, negligence "
        "or wilful misconduct. Neither party is liable for indirect or consequential loss. Nothing limits liability "
        "for fraud or for any liability that cannot lawfully be limited.", st["body"]))

    s.append(Paragraph("11. Term and termination", st["h"]))
    s.append(Paragraph("Either party may terminate on 30 days' written notice, or immediately on material breach, "
                       "a regulatory direction, or a suspected security compromise.", st["body"]))

    s.append(Paragraph("12. Governing law", st["h"]))
    s.append(Paragraph(f"This Agreement is governed by {law['law']}. The parties submit to {law['forum']}.", st["body"]))

    s.append(Paragraph("13. General", st["h"]))
    s.append(Paragraph("This Agreement is the entire agreement on its subject matter and may be amended only in "
                       "writing signed by both parties. It may be signed in counterparts and by electronic signature "
                       f"in accordance with {law['esign']}.", st["body"]))

    s.append(Paragraph("14. Fees", st["h"]))
    s.append(Paragraph("The Bank takes the core nostro pairing and selects optional modules in Schedule B. Fees are "
                       "payable as set out in Schedule B. Credit lines, liquidity commitments and guarantees exist only "
                       "when their provider signs the relevant line of Schedule B, section B4.", st["body"]))

    s += build_order_form(slug, juris, legal_name, ref, st)

    s.append(PageBreak())
    s.append(Paragraph("SIGNATURES", st["h"]))
    s.append(Paragraph(f"Signed by the duly authorised representatives of the parties. Reference {ref}.", st["body"]))
    s.append(Spacer(1, 4 * mm))
    s.append(_signature_block(legal_name, st))
    s.append(_signature_block(OPERATOR, st))

    doc.build(s, onFirstPage=footer, onLaterPages=footer)
    return path, {"slug": slug, "bic": member["bic"], "legalName": legal_name,
                  "legalNameToConfirm": confirm, "pairingId": pairing_id, "reference": ref,
                  "scopeSource": scope_source, "recordedStatus": status_lines,
                  "firstYearWaiver": (load_pricing().get("exceptions") or {}).get(slug, {}).get("waiver", True)}


def _doc(path, title, ref, st):
    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(colors.HexColor("#666666"))
        canvas.drawString(20 * mm, 10 * mm, f"{ref}  |  {OPERATOR}")
        canvas.drawRightString(190 * mm, 10 * mm, f"Page {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                            topMargin=18 * mm, bottomMargin=20 * mm, title=title, author=OPERATOR)
    return doc, footer


def build_manifest(slug, out_dir, issue_date, st):
    """Pairing manifest: the technical pairing record, issued for bank countersignature."""
    member, manifest, envelope = load_member(slug)
    legal_name, confirm = LEGAL_NAMES.get(slug, (member["bankName"], True))
    if slug in CENTRAL_BANKS:
        legal_name, confirm = CENTRAL_BANKS[slug]["name"], False
    pairing_id = member["pairingId"]
    ref = f"USETTL-PM-{member['bic']}-{issue_date:%Y%m%d}"
    m = manifest or {}
    scopes = {k: m.get(k) or v for k, v in DEFAULT_SCOPES.items()}
    blocked = (envelope or {}).get("memberNode", {}).get("blockedReasons", [])
    status_lines = [STATUS_TEXT.get(b, b) for b in blocked] or ["Bank countersignature not yet received."]

    path = out_dir / f"USETTL_Pairing_Manifest_{slug}_{member['bic']}.pdf"
    doc, footer = _doc(path, f"USETTL Pairing Manifest - {legal_name}", ref, st)
    s = [Paragraph("USETTL PAIRING MANIFEST", st["title"]),
         Paragraph(f"{legal_name}  |  BIC {member['bic']}", st["sub"]),
         Paragraph(f"Reference {ref}  |  Issued {issue_date:%d %B %Y}", st["sub"]),
         Spacer(1, 3 * mm),
         Paragraph("ISSUED FOR COUNTERSIGNATURE - INACTIVE UNTIL SIGNED BY BOTH PARTIES", st["draft"]),
         Spacer(1, 4 * mm)]
    if confirm:
        s.append(Paragraph("<font color='#B00020'>Legal entity name to be confirmed by the Bank.</font>", st["body"]))

    s.append(Paragraph("Pairing record", st["h"]))
    s.append(_kv_table([
        ("Pairing ID", pairing_id),
        ("Bank node / BIC", f"{slug} / {member['bic']}"),
        ("Bank tenant", m.get("bankTenantId", f"{member['bic']}-TENANT")),
        ("Operator tenant", m.get("koreTenantId", "KORE-COLLECTIVE-PTY-LTD")),
        ("Edge node", m.get("edgeNodeId", f"agent-{slug}")),
        ("Trust anchor", m.get("trustAnchorId", f"TA-{pairing_id}")),
        ("Mandate", m.get("mandateId", f"MANDATE-{pairing_id}")),
        ("Delegation", m.get("delegationId", f"DEL-{pairing_id}")),
        ("Pairing certificate", m.get("pairingCertificate", f"KSSCP-CERT-{pairing_id}")),
        ("Routes", ", ".join(member.get("routes", []))),
        ("Jurisdiction", member["jurisdiction"]),
        ("Validity", "12 months from the date of the last countersignature"),
    ], st))

    s.append(Paragraph("Scopes", st["h"]))
    s.append(Paragraph("From the pairing manifest on record." if manifest else
                       "Proposed by the Operator; the Bank may narrow any scope before countersigning.", st["body"]))
    s.append(_kv_table([
        ("Operations", ", ".join(scopes["allowedOperations"])),
        ("Message types", ", ".join(scopes["allowedMessageTypes"])),
        ("Ledger scopes", ", ".join(scopes["allowedLedgerScopes"])),
        ("Settlement scopes", ", ".join(scopes["allowedSettlementScopes"])),
        ("Communication scopes", ", ".join(scopes["allowedCommunicationScopes"])),
    ], st))

    s.append(Paragraph("Status at issue", st["h"]))
    s.append(_kv_table([
        ("Recorded status", "<br/>".join(status_lines)),
        ("Channel credentials", m.get("credentialStatus", "OUTSTANDING").replace("_", " ").capitalize()),
        ("Bank runtime connectivity", "Verified" if m.get("bankRuntimeConnectivityVerified") else "Not verified"),
    ], st))
    s.append(Paragraph("This manifest records message-exchange scopes only. It does not acknowledge any balance or "
                       "create any obligation to pay or release funds.", st["small"]))

    s.append(PageBreak())
    s.append(Paragraph("COUNTERSIGNATURE", st["h"]))
    s.append(Spacer(1, 4 * mm))
    s.append(_signature_block(legal_name, st))
    s.append(_signature_block(OPERATOR, st))
    doc.build(s, onFirstPage=footer, onLaterPages=footer)
    return path


def build_central_bank_letter(slug, out_dir, issue_date, st):
    """Engagement letter. A central bank is a regulator, not a counterparty to a
    commercial pairing agreement; this requests engagement on the formal routes."""
    cb = CENTRAL_BANKS[slug]
    member, manifest, _ = load_member(slug)
    ref = f"USETTL-REG-{member['bic']}-{issue_date:%Y%m%d}"
    path = out_dir / f"Engagement_Letter_{slug}_{member['bic']}.pdf"
    doc, footer = _doc(path, f"Request for regulatory engagement - {cb['name']}", ref, st)
    s = [Paragraph("REQUEST FOR REGULATORY ENGAGEMENT", st["title"]),
         Paragraph(f"{cb['name']}  |  BIC {member['bic']}", st["sub"]),
         Paragraph(f"Reference {ref}  |  {issue_date:%d %B %Y}", st["sub"]),
         Spacer(1, 6 * mm),
         Paragraph(f"To: {cb['to']}", st["body"]),
         Paragraph("From: " + OPERATOR, st["body"]),
         Spacer(1, 3 * mm),
         Paragraph("Dear Sir or Madam", st["body"]),
         Paragraph(
             f"{OPERATOR} operates KoreNet, a payment messaging and settlement network (USETTL) that connects to "
             f"{cb['market']} over agreed channels. We request engagement with the Bank on the regulatory "
             "routes that apply to this activity, and guidance on the correct sequence of applications.", st["body"]),
         Paragraph("Matters on which we seek engagement", st["h"])]
    items = cb["matters"] + [
        ("Supervisory contact", "A named contact for ongoing engagement and the information the Bank requires.")]
    s.append(_kv_table(items, st))
    s.append(Paragraph("Current position", st["h"]))
    s.append(Paragraph(
        f"{OPERATOR} does not hold any authorisation, designation, licence or exemption from the Bank, and does not "
        "represent that it does. The KoreNet-side record "
        f"{member['pairingId']} is an internal technical identifier only and does not reflect any agreement with, "
        f"or approval by, the Bank. {cb['packs']}", st["body"]))
    s.append(Paragraph("Enclosures available on request", st["h"]))
    s.append(Paragraph(cb["enclosures"], st["body"]))
    s.append(Spacer(1, 4 * mm))
    s.append(KeepTogether([Paragraph("Yours faithfully", st["body"]), Spacer(1, 2 * mm),
                           _signature_block(OPERATOR, st)]))
    doc.build(s, onFirstPage=footer, onLaterPages=footer)
    return path


def build_rate_sheet(cur, out_dir, issue_date, st):
    """Standalone published rate sheet for one currency, from the approved price list."""
    p = load_pricing()
    c, cb = st["cell"], st["cellb"]
    path = out_dir / f"USETTL_Rate_Sheet_{cur}_{issue_date:%Y%m%d}.pdf"
    ref = f"USETTL-RATES-{cur}-v{p['version']}"
    doc, footer = _doc(path, f"USETTL Rate Sheet - {cur}", ref, st)
    s = [Paragraph("USETTL NOSTRO PAIRING - RATE SHEET", st["title"]),
         Paragraph(f"Prices in {cur}, exclusive of VAT  |  Price list v{p['version']} approved {p['approvedOn']}",
                   st["sub"]),
         Paragraph(f"Issued {issue_date:%d %B %Y}", st["sub"]), Spacer(1, 5 * mm),
         Paragraph("Core nostro pairing (mandatory)", st["h"]),
         Paragraph("Includes: " + "; ".join(p["core"]["includes"]) + ".", st["body"])]
    core = p["core"]["fees"]
    rows = [[Paragraph(h, cb) for h in ("Tier", "Onboarding (one-off)", "Annual membership")]]
    for t, meta in p["tiers"].items():
        rows.append([Paragraph(f"{t} - {meta['label']}", c), Paragraph(_money(cur, core["onboarding"][t][cur]), c),
                     Paragraph(_money(cur, core["annualMembership"][t][cur]), c)])
    s.append(_grid(rows, (60 * mm, 55 * mm, 55 * mm), st))
    s.append(Spacer(1, 2 * mm))
    s.append(Paragraph("Tier is assigned at onboarding from the bank's published total assets. The annual membership "
                       "fee is waived for the first 12 months unless the bank's order form states otherwise.",
                       st["small"]))

    s.append(Paragraph("Optional modules", st["h"]))
    rows = [[Paragraph("Module", cb), Paragraph("Price", cb)]]
    rows += [[Paragraph(m["name"], c), Paragraph(_module_price(m, cur).replace(" See B4.", " Agreed on the bank's order form."), c)]
             for m in p["modules"]]
    s.append(_grid(rows, (55 * mm, 115 * mm), st))

    s.append(Paragraph("Bundles", st["h"]))
    names = {m["id"]: m["name"] for m in p["modules"]}
    rows = [[Paragraph(h, cb) for h in ("Bundle", "Includes", "Discount")]]
    rows += [[Paragraph(b["name"], c), Paragraph(", ".join(names[x] for x in b["modules"]), c),
              Paragraph(f"{b['discountPct']}%", c)] for b in p["bundles"]]
    s.append(_grid(rows, (50 * mm, 98 * mm, 22 * mm), st))

    t = p["terms"]
    s.append(KeepTogether([Paragraph("Commercial terms", st["h"]), _kv_table([
        ("Invoicing", t["invoicing"]), ("Payment terms", f"{t['paymentTermsDays']} days from invoice"),
        ("Tax", t["tax"]), ("Price review", t["priceReview"]),
        ("Credit lines and guarantees", "Priced per deal; effective only when the provider signs the bank's order "
                                        "form.")], st)]))
    if cur not in ("USD", "ZAR"):
        fx = p["fxReference"]
        s.append(Spacer(1, 3 * mm))
        s.append(Paragraph(f"{cur} prices are derived from the USD list price at the {fx['source']} of "
                           f"{fx['date']}, rounded to two significant figures.", st["small"]))
    doc.build(s, onFirstPage=footer, onLaterPages=footer)
    return path


def check_no_overlap(pdf_path):
    import pdfplumber

    problems = []
    with pdfplumber.open(str(pdf_path)) as pdf:
        for n, page in enumerate(pdf.pages, 1):
            words = page.extract_words()
            for i, a in enumerate(words):
                for b in words[i + 1:]:
                    ox = min(a["x1"], b["x1"]) - max(a["x0"], b["x0"])
                    oy = min(a["bottom"], b["bottom"]) - max(a["top"], b["top"])
                    if ox > 1.0 and oy > 1.0:
                        problems.append(f"p{n}: '{a['text']}' overlaps '{b['text']}'")
            if any(w["x1"] > page.width - 5 or w["x0"] < 5 for w in words):
                problems.append(f"p{n}: text outside page margins")
    return problems


def build_jurisdiction(juris, root, issue_date, st, registry):
    members = [m for m in registry["members"] if m["jurisdiction"] == juris]
    slugs = [m["bankNodeId"] for m in members if m["bankNodeId"] not in CENTRAL_BANK_NODES]
    cb_slugs = [m["bankNodeId"] for m in members if m["bankNodeId"] in CENTRAL_BANK_NODES]
    out_dir = root / juris
    out_dir.mkdir(parents=True, exist_ok=True)

    index, generated = [], []
    for slug in slugs:
        path, meta = build_agreement(slug, out_dir, issue_date, st)
        manifest_path = build_manifest(slug, out_dir, issue_date, st)
        generated += [path, manifest_path]
        meta["file"] = path.name
        meta["manifestFile"] = manifest_path.name
        meta["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        meta["manifestSha256"] = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
        index.append(meta)

    central = []
    for slug in cb_slugs:
        letter = build_central_bank_letter(slug, out_dir, issue_date, st)
        cb_manifest = build_manifest(slug, out_dir, issue_date, st)
        generated += [letter, cb_manifest]
        central.append({"slug": slug, "name": CENTRAL_BANKS[slug]["name"], "file": letter.name,
                        "manifestFile": cb_manifest.name,
                        "sha256": hashlib.sha256(letter.read_bytes()).hexdigest(),
                        "manifestSha256": hashlib.sha256(cb_manifest.read_bytes()).hexdigest()})

    failures = [(p.name, probs[:5]) for p in generated if (probs := check_no_overlap(p))]
    if failures:
        for name, probs in failures:
            print(f"LAYOUT FAIL {name}: {probs}")
        raise SystemExit(1)

    pricing = load_pricing()
    cur = pricing["currencyPolicy"].get(juris, pricing["currencyPolicy"]["default"])
    (out_dir / "index.json").write_text(json.dumps({"jurisdiction": juris, "currency": cur, "banks": index,
                                                    "centralBanks": central}, indent=2), encoding="utf-8")
    notes = {
        "ZA": ["  * FirstRand: fnb and rmb share BIC FIRNZAJJ - confirm one agreement per division is wanted."],
        "DE": ["  * Deutsche Bank AG appears twice (DEUTDEDB and DEUTDEFF) - confirm both BICs are wanted."],
        "GB": ["  * HSBC appears twice (HSBC Bank plc and HSBC UK Bank plc) - separate legal entities."],
    }.get(juris, [])
    readme = [
        f"USETTL Member Pairing Agreements - {juris} - issued {issue_date:%d %B %Y}",
        "",
        "Drafts for each bank's review and countersignature. Not binding until signed by both parties.",
        "Per bank: a Pairing Agreement (with Schedule B order form) and a Pairing Manifest, each with an",
        "empty signature page for the Bank and for Kore Collective (Pty) Ltd.",
    ] + ([f"Central bank: {', '.join(c['name'] for c in central)} - a request for regulatory engagement plus",
          "the pairing manifest. The engagement letter is signed by Kore Collective only."] if central else []) + [
        "",
        "These documents do not acknowledge balances or oblige any bank to pay or release funds.",
        "",
        f"Schedule B prices are in {cur}, from config/usettl/pricing/usettl-nostro-pricing-model.yaml"
        + (f" (derived from USD at ECB reference rates of {pricing['fxReference']['date']})."
           if cur not in ("USD", "ZAR") else "."),
        "First-year membership waiver applies to every bank except: "
        + (", ".join(f"{m['legalName']} ({m['slug']})" for m in index if not m["firstYearWaiver"]) or "none") + ".",
        "",
        "Before dispatch:",
        "  * Confirm the legal entity name where the PDF says 'to be confirmed':",
    ] + ([f"      - {m['legalName']} ({m['bic']})" for m in index if m["legalNameToConfirm"]] or ["      - none"]) + [
        "  * Counsel review of the terms (sections 6-14) and the governing-law clause.",
    ] + notes + [
        "",
        "Files (sha256 in index.json):",
    ] + [f"  {m['file']}\n  {m['manifestFile']}" for m in index] + [
        f"  {c['file']}\n  {c['manifestFile']}" for c in central]
    (out_dir / "README.txt").write_text("\n".join(readme) + "\n", encoding="utf-8")
    return {"jurisdiction": juris, "currency": cur, "banks": len(index), "centralBanks": len(central),
            "pdfs": len(generated)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jurisdiction", default="ZA", help="Comma-separated, e.g. US,NL,GB,JP,DE,EU")
    ap.add_argument("--name", help="Zip name suffix; defaults to the jurisdictions joined by '-'")
    ap.add_argument("--out", default=str(REPO / "artifacts" / "usettl" / "agreements"))
    ap.add_argument("--date", default=date.today().isoformat())
    ap.add_argument("--rate-sheets", action="store_true", help="Only build one rate sheet PDF per currency")
    args = ap.parse_args()

    issue_date = date.fromisoformat(args.date)
    if args.rate_sheets:
        out_dir = REPO / "artifacts" / "usettl" / "rate-sheets" / f"{issue_date:%Y%m%d}"
        out_dir.mkdir(parents=True, exist_ok=True)
        st = _styles()
        currencies = ["ZAR", "USD", "EUR", "GBP", "JPY"]
        paths = [build_rate_sheet(cur, out_dir, issue_date, st) for cur in currencies]
        failures = [(p.name, probs[:5]) for p in paths if (probs := check_no_overlap(p))]
        if failures:
            raise SystemExit(f"LAYOUT FAIL {failures}")
        print(json.dumps({"dir": str(out_dir), "files": [p.name for p in paths]}, indent=2))
        return
    jurisdictions = [j.strip().upper() for j in args.jurisdiction.split(",") if j.strip()]
    unknown = [j for j in jurisdictions if j not in JURISDICTION_LAW and j != "EU"]
    if unknown:
        raise SystemExit(f"No governing-law profile for: {', '.join(unknown)}")
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    root = Path(args.out) / f"{issue_date:%Y%m%d}"
    st = _styles()
    summary = [build_jurisdiction(j, root, issue_date, st, registry) for j in jurisdictions]

    name = args.name or "-".join(jurisdictions)
    zip_path = Path(args.out) / f"USETTL_Pairing_Agreements_{name}_{issue_date:%Y%m%d}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for j in jurisdictions:
            for f in sorted((root / j).iterdir()):
                z.write(f, f"{j}/{f.name}")
    print(json.dumps({"zip": str(zip_path), "jurisdictions": summary,
                      "pdfs": sum(s["pdfs"] for s in summary)}, indent=2))


if __name__ == "__main__":
    main()
