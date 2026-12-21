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
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from usettl_global_profiles import (  # noqa: E402
    CENTRAL,
    COUNTRY,
    FOLDER_NAME,
    LAW,
    REGION_OF,
    central_bank_entry,
    jurisdiction_order,
)


def folder_for(juris):
    return Path(REGION_OF.get(juris, "Other")) / FOLDER_NAME.get(juris, juris)

REPO = Path(__file__).resolve().parents[1]
REGISTRY = REPO / "config" / "usettl" / "member-bank-roots.json"
PROSPECTS = REPO / "config" / "usettl" / "prospects" / "global-prospect-institutions.json"
BIC_CORRECTIONS = REPO / "config" / "usettl" / "bic-corrections.json"
MANIFESTS = REPO / "config" / "usettl" / "pairing-manifests"
ENVELOPES = REPO / "config" / "usettl" / "envelopes"
PRICING = REPO / "config" / "usettl" / "pricing" / "usettl-nostro-pricing-model.yaml"
SIGNATURE = REPO / "assets" / "signatures" / "bw_maiden_signature_blue.jpeg"
SIGNATURE_FALLBACK = REPO / "assets" / "signatures" / "bw_maiden_signature.png"
LOGO = REPO / "assets" / "branding" / "derivatives" / "korecollective-gold-logo-512.png"

OPERATOR = "Kore Collective (Pty) Ltd"
OPERATOR_REG = "2020/118214/07"
SIGNATORY = "Bryan Wayne Maiden"
SIGNATORY_TITLE = "Owner and Authorised Signatory, Kore Collective (Pty) Ltd"
NAVY = colors.HexColor("#1B3358")
GOLD = colors.HexColor("#C9A227")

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
for _slug in CENTRAL:
    CENTRAL_BANKS.setdefault(_slug, central_bank_entry(_slug))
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
    # United States
    "bank-of-america": ("Bank of America, N.A.", False),
    "bny-mellon": ("The Bank of New York Mellon", False),
    "citibank": ("Citibank, N.A.", False),
    "goldman-sachs": ("Goldman Sachs Bank USA", False),
    "jpmorgan": ("JPMorgan Chase Bank, N.A.", False),
    "pnc": ("PNC Bank, National Association", False),
    "state-street": ("State Street Bank and Trust Company", False),
    "truist": ("Truist Bank", False),
    "us-bancorp": ("U.S. Bank National Association", False),
    "wells-fargo": ("Wells Fargo Bank, N.A.", False),
    # Netherlands
    "abn-amro": ("ABN AMRO Bank N.V.", False),
    "ing": ("ING Bank N.V.", False),
    "rabobank": ("Coöperatieve Rabobank U.A.", False),
    # United Kingdom
    "barclays": ("Barclays Bank PLC", False),
    "hsbc": ("HSBC Bank plc", False),
    "hsbc-uk": ("HSBC UK Bank plc", False),
    "lloyds-uk": ("Lloyds Bank plc", False),
    # Japan
    "smbc": ("Sumitomo Mitsui Banking Corporation", False),
    # Germany
    "deutsche-bank": ("Deutsche Bank AG", False),
    "deutsche-bank-deutdeff": ("Deutsche Bank AG", False),
    # Confirmed against the ISO 9362 BIC directory in the repository (2026-12-07).
    "grindrod": ("Grindrod Bank Limited", False),
    "zerobank": ("Bank Zero Mutual Bank", False),
    "capital-one": ("Capital One, N.A.", False),
    "clearbank-europe": ("ClearBank Europe N.V.", False),
    "revolut": ("Revolut Bank UAB, Netherlands Branch", False),
    "bank-of-ceylon-london": ("Bank of Ceylon UK Limited", False),
    "adcb": ("Abu Dhabi Commercial Bank", False),
    "emirates-nbd": ("Emirates NBD Bank PJSC", False),
    "global-bank-commerce": ("Global Bank of Commerce, Ltd.", False),
    "macquarie": ("Macquarie Bank Limited", False),
    "modhumoti": ("Modhumoti Bank PLC", False),
    "rbc": ("Royal Bank of Canada", False),
    "zurich-cantonal-bank": ("Zürcher Kantonalbank", False),
    "bochk": ("Bank of China (Hong Kong) Limited", False),
    "bni": ("PT Bank Negara Indonesia", False),
    "idbi": ("IDBI Bank Limited", False),
    "metrobank": ("Metropolitan Bank and Trust Company", False),
    "standard-bank-eswatini": ("Standard Bank Eswatini Limited", False),
    "absa-uganda": ("Absa Bank Uganda Limited", False),
    "stanbic-uganda": ("Stanbic Bank Uganda Limited", False),
    # BIC corrected via config/usettl/bic-corrections.json (ISO 9362 directory evidence).
    "morgan-stanley": ("Morgan Stanley Bank, N.A.", False),
    "td-bank": ("TD Bank, N.A.", False),
    "first-abu-dhabi": ("First Abu Dhabi Bank PJSC", False),
    "hamilton-reserve": ("Hamilton Reserve Bank Ltd.", False),
    "lgt": ("LGT Bank AG", False),
    "sohar-international": ("Sohar International Bank SAOG", False),
    # No matching bank entity in the directory; named as the BIC owner and kept flagged.
    "charles-schwab": ("Charles Schwab & Co., Inc.", True),
}

# Reasons shown in the README for names still flagged after the ISO 9362 check.
NAME_FLAG_REASON = {
    "charles-schwab": "BIC CSCHUS6S belongs to Charles Schwab & Co., Inc. (broker-dealer); no Charles Schwab Bank "
                      "entity is in the ISO directory - confirm the counterparty with Schwab",
    "mercantile": "BIC LISAZAJJ not in the ISO directory; confirm Mercantile's current entity and BIC with Capitec",
    "ubank": "BIC UBANZAJJ not in the ISO directory; confirm the bank's current status and BIC",
    "dev-bank-maldives": "BIC DMADMVMV not in the ISO directory; confirm the BIC with the bank",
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
JURISDICTION_LAW.update(LAW)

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


def _signature_image(width_mm=42):
    path = SIGNATURE if SIGNATURE.exists() else SIGNATURE_FALLBACK
    from PIL import Image as _PIL

    w, h = _PIL.open(path).size
    return Image(str(path), width=width_mm * mm, height=width_mm * mm * h / w, hAlign="LEFT")


def _signature_block(party, st, signed_on=None):
    """Signature box. When signed_on is given (Kore Collective's own block only), the owner's
    signature, name, title and date are applied; the counterparty's block is always left blank."""
    line = "_" * 62
    if signed_on is not None:
        rows = [
            [Paragraph(f"<b>For and on behalf of {party}</b>", st["body"])],
            [_signature_image()],
            [Paragraph(f"Signature: {line}", st["body"])],
            [Spacer(1, 2 * mm)],
            [Paragraph(f"Full name: <b>{SIGNATORY}</b>", st["body"])],
            [Spacer(1, 2 * mm)],
            [Paragraph(f"Title / capacity: <b>{SIGNATORY_TITLE}</b>", st["body"])],
            [Spacer(1, 2 * mm)],
            [Paragraph(f"Date: <b>{signed_on:%d %B %Y}</b>&nbsp;&nbsp;&nbsp;&nbsp;Place: ______________________",
                       st["body"])],
            [Spacer(1, 4 * mm)],
            [Paragraph("Duly authorised, who warrants that they are authorised to sign on behalf of the party named above.", st["small"])],
        ]
    else:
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


def all_members():
    """Registry members plus verified prospects. Prospects are not members: they carry status PROSPECT,
    a proposed (not issued) pairing ID, and no manifest or node record. Registry BICs are corrected
    from config/usettl/bic-corrections.json where the ISO 9362 directory shows the registry is wrong."""
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))["members"]
    fixes = {c["bankNodeId"]: c for c in json.loads(BIC_CORRECTIONS.read_text(encoding="utf-8"))["corrections"]} \
        if BIC_CORRECTIONS.exists() else {}
    known = {m["bankNodeId"] for m in registry}
    out = []
    for m in registry:
        m = dict(m, status="MEMBER")
        fix = fixes.get(m["bankNodeId"])
        if fix and m["bic"] == fix["oldBic"]:
            m.update(bic=fix["newBic"], pairingId=m["pairingId"].replace(fix["oldBic"], fix["newBic"]),
                     bicCorrectedFrom=fix["oldBic"])
        out.append(m)
    if PROSPECTS.exists():
        for p in json.loads(PROSPECTS.read_text(encoding="utf-8"))["institutions"]:
            if p["bankNodeId"] in known:
                continue
            out.append({"bankNodeId": p["bankNodeId"], "bic": p["bic"], "bankName": p["legalName"],
                        "jurisdiction": p["jurisdiction"], "routes": p.get("routes", ["SWIFT"]),
                        "pairingId": f"BAP-{p['bic']}-KORE-{p['jurisdiction']}-001", "status": "PROSPECT",
                        "membership": "PROSPECT", "legalName": p["legalName"]})
    return out


def load_member(slug):
    member = next(m for m in all_members() if m["bankNodeId"] == slug)
    if member["status"] == "PROSPECT":
        return member, None, None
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


def legal_name_for(slug, member):
    if slug in CENTRAL_BANKS:
        return CENTRAL_BANKS[slug]["name"], False
    if member.get("status") == "PROSPECT":
        return member["legalName"], False
    return LEGAL_NAMES.get(slug, (member["bankName"], True))


def status_lines_for(member, envelope):
    if member.get("status") == "PROSPECT":
        return ["Prospective member: not yet admitted to USETTL. The pairing ID shown is proposed and has not "
                "been issued.", "No channel has been established between the Bank and KoreNet."]
    blocked = (envelope or {}).get("memberNode", {}).get("blockedReasons", [])
    return [STATUS_TEXT.get(b, b) for b in blocked] or [
        "Bank countersignature not yet received.", "Channel connectivity not yet verified."]


def build_agreement(slug, out_dir, issue_date, st):
    member, manifest, envelope = load_member(slug)
    juris = member["jurisdiction"]
    law = JURISDICTION_LAW[juris]
    legal_name, confirm = legal_name_for(slug, member)
    pairing_id = member["pairingId"]
    ref = f"USETTL-PA-{member['bic']}-{issue_date:%Y%m%d}"
    scopes = {k: (manifest or {}).get(k) or v for k, v in DEFAULT_SCOPES.items()}
    scope_source = "pairing manifest on record" if manifest else "proposed by the Operator for the Bank's review"
    status_lines = status_lines_for(member, envelope)
    credential = (manifest or {}).get("credentialStatus", "OUTSTANDING")

    path = out_dir / "01_Pairing_Agreement.pdf"
    doc, footer = _doc(path, f"USETTL Pairing Agreement - {legal_name}", ref, st, draft=True)
    s = []
    s += [Paragraph("USETTL MEMBER PAIRING AGREEMENT", st["title"]),
          Paragraph(f"{legal_name}  |  BIC {member['bic']}  |  {pairing_id}", st["sub"]),
          Paragraph(f"Reference {ref}  |  Issued {issue_date:%d %B %Y}", st["sub"]),
          Spacer(1, 3 * mm),
          Paragraph("SIGNED BY KORE COLLECTIVE (PTY) LTD - FOR COUNTERSIGNATURE BY THE BANK - "
                    "NOT BINDING UNTIL COUNTERSIGNED", st["draft"]),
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
    s.append(Paragraph(f"Signed by the duly authorised representatives of the parties. Reference {ref}. "
                       f"{OPERATOR} has signed; the Agreement takes effect when the Bank countersigns.", st["body"]))
    s.append(Spacer(1, 4 * mm))
    s.append(_signature_block(legal_name, st))
    s.append(_signature_block(OPERATOR, st, signed_on=issue_date))

    doc.build(s, onFirstPage=footer, onLaterPages=footer)
    return path, {"slug": slug, "bic": member["bic"], "legalName": legal_name, "status": member["status"],
                  "bicCorrectedFrom": member.get("bicCorrectedFrom"),
                  "legalNameToConfirm": confirm, "pairingId": pairing_id, "reference": ref,
                  "scopeSource": scope_source, "recordedStatus": status_lines,
                  "firstYearWaiver": (load_pricing().get("exceptions") or {}).get(slug, {}).get("waiver", True)}


def _letterhead(canvas, doc, ref, draft):
    """USETTL letterhead: navy band with the USETTL mark and the Kore Collective logo; footer with
    company registration, document reference and page number."""
    w, h = A4
    canvas.saveState()
    canvas.setFillColor(NAVY)
    canvas.rect(0, h - 24 * mm, w, 24 * mm, stroke=0, fill=1)
    canvas.setFillColor(GOLD)
    canvas.rect(0, h - 25 * mm, w, 1 * mm, stroke=0, fill=1)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 22)
    canvas.drawString(20 * mm, h - 14 * mm, "USETTL")
    canvas.setFont("Helvetica", 8)
    canvas.drawString(20 * mm, h - 19.5 * mm, "Universal Settlement Network  |  usettl.korenet.cloud")
    if LOGO.exists():
        canvas.drawImage(str(LOGO), w - 20 * mm - 46 * mm, h - 22 * mm, width=46 * mm, height=18 * mm,
                         mask="auto", preserveAspectRatio=True, anchor="e")
    canvas.setStrokeColor(GOLD)
    canvas.setLineWidth(0.6)
    canvas.line(20 * mm, 15 * mm, w - 20 * mm, 15 * mm)
    canvas.setFont("Helvetica", 7.2)
    canvas.setFillColor(colors.HexColor("#555555"))
    left = f"{OPERATOR}  |  Registration {OPERATOR_REG}  |  {ref}"
    if draft:
        left += "  |  Not binding until countersigned by the Bank"
    canvas.drawString(20 * mm, 10.5 * mm, left)
    canvas.drawRightString(w - 20 * mm, 10.5 * mm, f"Page {doc.page}")
    canvas.restoreState()


def _doc(path, title, ref, st, draft=False):
    def footer(canvas, doc):
        _letterhead(canvas, doc, ref, draft)

    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                            topMargin=32 * mm, bottomMargin=22 * mm, title=title, author=OPERATOR)
    return doc, footer


def _signed_close(issue_date, st):
    """Closing block signed by the owner. Used only on Kore Collective's own outbound letters."""
    parts = [Paragraph("Yours faithfully", st["body"]), Spacer(1, 1 * mm), _signature_image()]
    parts += [Paragraph(f"<b>{SIGNATORY}</b>", st["body"]),
              Paragraph(SIGNATORY_TITLE, st["small"]),
              Paragraph(f"Signed {issue_date:%d %B %Y}", st["small"])]
    return KeepTogether(parts)


def build_manifest(slug, out_dir, issue_date, st):
    """Pairing manifest: the technical pairing record, issued for bank countersignature."""
    member, manifest, envelope = load_member(slug)
    legal_name, confirm = legal_name_for(slug, member)
    pairing_id = member["pairingId"]
    ref = f"USETTL-PM-{member['bic']}-{issue_date:%Y%m%d}"
    m = manifest or {}
    scopes = {k: m.get(k) or v for k, v in DEFAULT_SCOPES.items()}
    status_lines = status_lines_for(member, envelope)
    prospect = member.get("status") == "PROSPECT"

    path = out_dir / "02_Pairing_Manifest.pdf"
    doc, footer = _doc(path, f"USETTL Pairing Manifest - {legal_name}", ref, st, draft=True)
    s = [Paragraph("USETTL PAIRING MANIFEST" + (" (PROPOSED)" if prospect else ""), st["title"]),
         Paragraph(f"{legal_name}  |  BIC {member['bic']}", st["sub"]),
         Paragraph(f"Reference {ref}  |  Issued {issue_date:%d %B %Y}", st["sub"]),
         Spacer(1, 3 * mm),
         Paragraph("SIGNED BY KORE COLLECTIVE (PTY) LTD - INACTIVE UNTIL COUNTERSIGNED BY THE BANK", st["draft"]),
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
    s.append(_signature_block(OPERATOR, st, signed_on=issue_date))
    doc.build(s, onFirstPage=footer, onLaterPages=footer)
    return path


def build_central_bank_letter(slug, out_dir, issue_date, st):
    """Engagement letter. A central bank is a regulator, not a counterparty to a
    commercial pairing agreement; this requests engagement on the formal routes."""
    cb = CENTRAL_BANKS[slug]
    member, manifest, _ = load_member(slug)
    ref = f"USETTL-REG-{member['bic']}-{issue_date:%Y%m%d}"
    path = out_dir / "00_Engagement_Letter.pdf"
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
    record = ("No KoreNet-side record exists for the Bank." if member.get("status") == "PROSPECT" else
              f"The KoreNet-side record {member['pairingId']} is an internal technical identifier only and does not "
              "reflect any agreement with, or approval by, the Bank.")
    s.append(Paragraph(
        f"{OPERATOR} does not hold any authorisation, designation, licence or exemption from the Bank, and does not "
        f"represent that it does. {record} {cb['packs']}", st["body"]))
    s.append(Paragraph("Enclosures available on request", st["h"]))
    s.append(Paragraph(cb["enclosures"], st["body"]))
    s.append(Spacer(1, 4 * mm))
    s.append(_signed_close(issue_date, st))
    doc.build(s, onFirstPage=footer, onLaterPages=footer)
    return path


def build_proposal(slug, out_dir, issue_date, st, enclosures):
    """Signed proposal letter inviting the bank to take up a USETTL nostro pairing."""
    member, manifest, _ = load_member(slug)
    juris = member["jurisdiction"]
    legal_name, _ = legal_name_for(slug, member)
    p = load_pricing()
    cur = p["currencyPolicy"].get(juris, p["currencyPolicy"]["default"])
    waiver = (p.get("exceptions") or {}).get(slug, {}).get("waiver", True)
    ref = f"USETTL-PROP-{member['bic']}-{issue_date:%Y%m%d}"
    c, cb = st["cell"], st["cellb"]
    path = out_dir / "00_Proposal.pdf"
    doc, footer = _doc(path, f"USETTL Nostro Pairing Proposal - {legal_name}", ref, st)
    s = [Paragraph("PROPOSAL - USETTL NOSTRO PAIRING", st["title"]),
         Paragraph(f"Reference {ref}  |  {issue_date:%d %B %Y}  |  Valid for 60 days", st["sub"]),
         Spacer(1, 6 * mm),
         Paragraph(f"To: Head of Correspondent Banking and Financial Institutions, {legal_name} "
                   f"(BIC {member['bic']}), {COUNTRY.get(juris, juris)}", st["body"]),
         Paragraph(f"From: {OPERATOR} (registration {OPERATOR_REG}), operator of the KoreNet USETTL network",
                   st["body"]),
         Spacer(1, 3 * mm),
         Paragraph("Dear Sir or Madam", st["body"]),
         Paragraph(
             f"We invite {legal_name} to establish a nostro pairing with the KoreNet USETTL network. The Bank takes "
             "the core pairing and chooses only the modules it needs. The pairing exchanges payment instructions, "
             "status and gpi-tracking messages, and reconciliation data over channels both parties agree.",
             st["body"])]
    if member.get("status") == "PROSPECT":
        s.append(Paragraph("No pairing or record exists for the Bank today; the pairing ID in the enclosed documents "
                           "is proposed and becomes effective only on countersignature.", st["body"]))
    else:
        s.append(Paragraph(f"KoreNet holds an inactive node record for the Bank ({member['pairingId']}). It remains "
                           "inactive until the enclosed documents are countersigned and the channel is verified.",
                           st["body"]))

    s.append(Paragraph("What the core pairing includes", st["h"]))
    s.append(Paragraph("; ".join(p["core"]["includes"]) + ".", st["body"]))
    core = p["core"]["fees"]
    rows = [[Paragraph(h, cb) for h in ("Tier", "Onboarding (one-off)", "Annual membership")]]
    rows += [[Paragraph(f"{t} - {meta['label']}", c), Paragraph(_money(cur, core["onboarding"][t][cur]), c),
              Paragraph(_money(cur, core["annualMembership"][t][cur]), c)] for t, meta in p["tiers"].items()]
    s.append(_grid(rows, (60 * mm, 55 * mm, 55 * mm), st))
    s.append(Spacer(1, 2 * mm))
    s.append(Paragraph(("First-year membership waiver: the annual membership fee is waived for the first 12 months."
                        if waiver else "The annual membership fee is payable from the start of the term.")
                       + f" Prices in {cur}, exclusive of VAT.", st["small"]))

    s.append(Paragraph("Modules the Bank may choose", st["h"]))
    rows = [[Paragraph("Module", cb), Paragraph("Price", cb)]]
    rows += [[Paragraph(m["name"], c),
              Paragraph(_module_price(m, cur).replace(" See B4.", " Agreed on the order form."), c)]
             for m in p["modules"]]
    s.append(_grid(rows, (55 * mm, 115 * mm), st))
    s.append(Spacer(1, 2 * mm))
    s.append(Paragraph("Bundles: " + "; ".join(f"{b['name']} ({b['discountPct']}% off)" for b in p["bundles"]) + ".",
                       st["small"]))

    s.append(KeepTogether([Paragraph("How activation works", st["h"]), _grid(
        [[Paragraph("Step", cb), Paragraph("Action", cb)]] + [[Paragraph(str(i), c), Paragraph(a, c)] for i, a in enumerate([
            "The Bank countersigns the Pairing Agreement (with its Schedule B order form) and the Pairing Manifest.",
            "Both parties complete customer due diligence, AML and sanctions checks on each other.",
            "Channel credentials and certificate fingerprints are exchanged out of band and verified.",
            "KoreNet provisions the Bank's node desk with only the scopes in the signed manifest.",
            "Mirrors, crossings and USETTL membership go live once the channel is verified end to end.",
        ], 1)], (16 * mm, 154 * mm), st)]))

    s.append(Paragraph("Basis of this proposal", st["h"]))
    s.append(Paragraph(
        "This proposal is an invitation to agree terms. It does not acknowledge any balance, and creates no obligation "
        "on either party to pay or release funds. Credit lines, liquidity commitments and guarantees exist only when "
        "their provider signs the relevant line of the order form. Nothing becomes binding until both parties sign "
        "the Pairing Agreement.", st["body"]))
    s.append(Paragraph("Enclosures: " + "; ".join(enclosures) + ".", st["body"]))
    s.append(Spacer(1, 3 * mm))
    s.append(_signed_close(issue_date, st))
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


def build_jurisdiction(juris, root, issue_date, st):
    members = [m for m in all_members() if m["jurisdiction"] == juris]
    out_dir = root / folder_for(juris)
    out_dir.mkdir(parents=True, exist_ok=True)
    pricing = load_pricing()
    cur = pricing["currencyPolicy"].get(juris, pricing["currencyPolicy"]["default"])
    rate_sheet = build_rate_sheet(cur, out_dir, issue_date, st)
    generated = [rate_sheet]

    index, central = [], []
    for m in members:
        slug = m["bankNodeId"]
        bank_dir = out_dir / slug
        bank_dir.mkdir(exist_ok=True)
        if slug in CENTRAL_BANK_NODES:
            letter = build_central_bank_letter(slug, bank_dir, issue_date, st)
            files = [letter]
            if m["status"] == "MEMBER":
                files.append(build_manifest(slug, bank_dir, issue_date, st))
            generated += files
            central.append({"slug": slug, "name": CENTRAL_BANKS[slug]["name"], "bic": m["bic"],
                            "status": m["status"], "files": {f"{slug}/{f.name}": hashlib.sha256(f.read_bytes()).hexdigest()
                                                             for f in files}})
            continue
        agreement, meta = build_agreement(slug, bank_dir, issue_date, st)
        manifest = build_manifest(slug, bank_dir, issue_date, st)
        proposal = build_proposal(slug, bank_dir, issue_date, st, [
            "Pairing Agreement with Schedule B order form (01)", "Pairing Manifest (02)",
            f"USETTL rate sheet ({cur})"])
        files = [proposal, agreement, manifest]
        generated += files
        meta["files"] = {f"{slug}/{f.name}": hashlib.sha256(f.read_bytes()).hexdigest() for f in files}
        index.append(meta)

    failures = [(f"{p.parent.name}/{p.name}", probs[:5]) for p in generated if (probs := check_no_overlap(p))]
    if failures:
        for name, probs in failures:
            print(f"LAYOUT FAIL {name}: {probs}")
        raise SystemExit(1)

    (out_dir / "index.json").write_text(json.dumps({"jurisdiction": juris, "country": COUNTRY.get(juris, juris),
                                                    "currency": cur, "rateSheet": rate_sheet.name, "banks": index,
                                                    "centralBanks": central}, indent=2, ensure_ascii=False),
                                        encoding="utf-8")
    notes = {
        "ZA": ["  * FirstRand: fnb and rmb share BIC FIRNZAJJ - confirm one agreement per division is wanted."],
        "DE": ["  * Deutsche Bank AG appears twice (DEUTDEDB and DEUTDEFF) - confirm both BICs are wanted."],
        "GB": ["  * HSBC appears twice (HSBC Bank plc and HSBC UK Bank plc) - separate legal entities."],
    }.get(juris, [])
    fx = pricing["fxReference"]
    basis = ("approved list price" if cur in ("USD", "ZAR") else
             f"derived from USD via {'the official USD peg' if cur in fx.get('usdPegs', {}) else 'ECB reference rates'} "
             f"of {fx['date']}")
    readme = [
        f"USETTL - {COUNTRY.get(juris, juris)} ({juris}) - issued {issue_date:%d %B %Y}",
        "",
        "Per bank folder (Kore Collective's blocks signed by Bryan Wayne Maiden; the Bank's blocks blank):",
        "  00_Proposal.pdf          - signed proposal letter",
        "  01_Pairing_Agreement.pdf - with Schedule B order form; awaiting the Bank's countersignature",
        "  02_Pairing_Manifest.pdf  - awaiting the Bank's countersignature",
        "Per central bank folder:",
        "  00_Engagement_Letter.pdf - signed by Bryan Wayne Maiden; plus the pairing manifest where a",
        "                             KoreNet record already exists",
        "",
        "Status: MEMBER = KoreNet holds an inactive node record; PROSPECT = no record, proposed pairing ID only.",
        "Nothing here acknowledges balances or obliges any bank to pay or release funds. Nothing has been sent.",
        "",
        f"Prices in {cur} ({basis}); rate sheet: {rate_sheet.name}.",
        "First-year membership waiver applies to every bank except: "
        + (", ".join(f"{m['legalName']} ({m['slug']})" for m in index if not m["firstYearWaiver"]) or "none") + ".",
        "",
        "Before dispatch:",
        "  * Confirm the legal entity name where the PDF says 'to be confirmed':",
    ] + ([f"      - {m['legalName']} ({m['bic']})" + (f": {NAME_FLAG_REASON[m['slug']]}" if m['slug'] in NAME_FLAG_REASON else
                                                       ": not found in the ISO 9362 directory")
          for m in index if m["legalNameToConfirm"]] or ["      - none"]) + [
        "  * Local counsel review of the terms and the governing-law clause.",
    ] + [f"  * BIC corrected for {m['legalName']}: {m['bicCorrectedFrom']} -> {m['bic']} (ISO 9362 directory; "
         "member registry still holds the old BIC)" for m in index if m.get("bicCorrectedFrom")] + notes + ["", "Institutions:"] + [
        f"  {m['status']:8} {m['bic']}  {m['legalName']}" for m in index] + [
        f"  {c['status']:8} {c['bic']}  {c['name']} (central bank)" for c in central]
    (out_dir / "README.txt").write_text("\n".join(readme) + "\n", encoding="utf-8")
    return {"jurisdiction": juris, "currency": cur, "banks": len(index), "centralBanks": len(central),
            "prospects": sum(m["status"] == "PROSPECT" for m in index), "pdfs": len(generated)}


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
        currencies = sorted(set(load_pricing()["currencyPolicy"].values()))
        paths = [build_rate_sheet(cur, out_dir, issue_date, st) for cur in currencies]
        failures = [(p.name, probs[:5]) for p in paths if (probs := check_no_overlap(p))]
        if failures:
            raise SystemExit(f"LAYOUT FAIL {failures}")
        print(json.dumps({"dir": str(out_dir), "files": [p.name for p in paths]}, indent=2))
        return
    jurisdictions = [j.strip().upper() for j in args.jurisdiction.split(",") if j.strip()]
    if jurisdictions == ["ALL"]:
        jurisdictions = jurisdiction_order({m["jurisdiction"] for m in all_members()})
    unknown = [j for j in jurisdictions if j not in JURISDICTION_LAW and j != "EU"]
    if unknown:
        raise SystemExit(f"No governing-law profile for: {', '.join(unknown)}")
    root = Path(args.out) / f"{issue_date:%Y%m%d}"
    st = _styles()
    summary = []
    for j in jurisdictions:
        summary.append(build_jurisdiction(j, root, issue_date, st))
        print(json.dumps(summary[-1]), flush=True)

    name = args.name or "-".join(jurisdictions)
    zip_path = Path(args.out) / f"USETTL_Pairing_Agreements_{name}_{issue_date:%Y%m%d}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for j in jurisdictions:
            jdir = root / folder_for(j)
            top = [f for f in jdir.iterdir() if f.is_file() and
                   (f.name in ("README.txt", "index.json") or f.name.startswith("USETTL_Rate_Sheet_"))]
            banks = [f for d in jdir.iterdir() if d.is_dir() for f in d.rglob("*") if f.is_file()]
            for f in sorted(top + banks):
                z.write(f, f"{folder_for(j).as_posix()}/{f.relative_to(jdir).as_posix()}")
    print(json.dumps({"zip": str(zip_path), "jurisdictions": len(summary),
                      "banks": sum(s["banks"] for s in summary), "centralBanks": sum(s["centralBanks"] for s in summary),
                      "prospects": sum(s["prospects"] for s in summary),
                      "pdfs": sum(s["pdfs"] for s in summary)}, indent=2))


if __name__ == "__main__":
    main()
