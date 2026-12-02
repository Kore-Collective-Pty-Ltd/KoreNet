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

OPERATOR = "Kore Collective (Pty) Ltd"
CENTRAL_BANK_NODES = {"sarb"}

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

    s.append(PageBreak())
    s.append(Paragraph("SIGNATURES", st["h"]))
    s.append(Paragraph(f"Signed by the duly authorised representatives of the parties. Reference {ref}.", st["body"]))
    s.append(Spacer(1, 4 * mm))
    s.append(_signature_block(legal_name, st))
    s.append(_signature_block(OPERATOR, st))

    doc.build(s, onFirstPage=footer, onLaterPages=footer)
    return path, {"slug": slug, "bic": member["bic"], "legalName": legal_name,
                  "legalNameToConfirm": confirm, "pairingId": pairing_id, "reference": ref,
                  "scopeSource": scope_source, "recordedStatus": status_lines}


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
    if slug == "sarb":
        legal_name, confirm = "South African Reserve Bank", False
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


def build_sarb_letter(out_dir, issue_date, st):
    """SARB engagement letter. A central bank is a regulator, not a counterparty to a
    commercial pairing agreement; this requests engagement on the formal routes."""
    member, manifest, _ = load_member("sarb")
    ref = f"USETTL-REG-{member['bic']}-{issue_date:%Y%m%d}"
    path = out_dir / f"SARB_Engagement_Letter_{member['bic']}.pdf"
    doc, footer = _doc(path, "Request for regulatory engagement - South African Reserve Bank", ref, st)
    s = [Paragraph("REQUEST FOR REGULATORY ENGAGEMENT", st["title"]),
         Paragraph("South African Reserve Bank  |  BIC SARBZAJP", st["sub"]),
         Paragraph(f"Reference {ref}  |  {issue_date:%d %B %Y}", st["sub"]),
         Spacer(1, 6 * mm),
         Paragraph("To: National Payment System Department and Financial Surveillance Department, "
                   "South African Reserve Bank, 370 Helen Joseph Street, Pretoria", st["body"]),
         Paragraph("From: " + OPERATOR, st["body"]),
         Spacer(1, 3 * mm),
         Paragraph("Dear Sir or Madam", st["body"]),
         Paragraph(
             f"{OPERATOR} operates KoreNet, a payment messaging and settlement network (USETTL) that connects to "
             "South African banks over agreed channels. We request engagement with the Bank on the regulatory "
             "routes that apply to this activity, and guidance on the correct sequence of applications.", st["body"]),
         Paragraph("Matters on which we seek engagement", st["h"])]
    items = [
        ("SAMOS participation", "Eligibility and process for settlement through, or sponsored access to, SAMOS "
                                "under the National Payment System Act."),
        ("Payment system activity", "Designation, authorisation or exemption requirements for KoreNet's role, "
                                    "including PASA and payment clearing house participation."),
        ("Exchange control", "Requirements under the Currency and Exchanges Manual for cross-border flows "
                             "routed through participating authorised dealers."),
        ("Supervisory contact", "A named contact for ongoing engagement and the information the Bank requires."),
    ]
    s.append(_kv_table(items, st))
    s.append(Paragraph("Current position", st["h"]))
    s.append(Paragraph(
        f"{OPERATOR} does not hold any authorisation, designation, licence or exemption from the Bank, and does not "
        "represent that it does. The KoreNet-side record "
        f"{member['pairingId']} is an internal technical identifier only and does not reflect any agreement with, "
        "or approval by, the Bank. Draft application packs have been prepared for SAMOS participation and FinSurv "
        "authorised-dealer matters and will be submitted through the channels the Bank specifies.", st["body"]))
    s.append(Paragraph("Enclosures available on request", st["h"]))
    s.append(Paragraph("SAMOS participation application (draft); FinSurv authorised-dealer application (draft); "
                       "PASA and payment clearing house membership applications (draft); company and ownership "
                       "documents.", st["body"]))
    s.append(Spacer(1, 4 * mm))
    s.append(KeepTogether([Paragraph("Yours faithfully", st["body"]), Spacer(1, 2 * mm),
                           _signature_block(OPERATOR, st)]))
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jurisdiction", default="ZA")
    ap.add_argument("--out", default=str(REPO / "artifacts" / "usettl" / "agreements"))
    ap.add_argument("--date", default=date.today().isoformat())
    args = ap.parse_args()

    issue_date = date.fromisoformat(args.date)
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    slugs = [m["bankNodeId"] for m in registry["members"]
             if m["jurisdiction"] == args.jurisdiction and m["bankNodeId"] not in CENTRAL_BANK_NODES]
    out_dir = Path(args.out) / f"{issue_date:%Y%m%d}" / args.jurisdiction
    out_dir.mkdir(parents=True, exist_ok=True)

    st = _styles()
    index, failures = [], []
    generated = []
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
    if args.jurisdiction == "ZA":
        sarb_letter = build_sarb_letter(out_dir, issue_date, st)
        sarb_manifest = build_manifest("sarb", out_dir, issue_date, st)
        generated += [sarb_letter, sarb_manifest]
        central.append({"slug": "sarb", "bic": "SARBZAJP", "file": sarb_letter.name,
                        "manifestFile": sarb_manifest.name,
                        "sha256": hashlib.sha256(sarb_letter.read_bytes()).hexdigest(),
                        "manifestSha256": hashlib.sha256(sarb_manifest.read_bytes()).hexdigest()})

    for p in generated:
        problems = check_no_overlap(p)
        if problems:
            failures.append((p.name, problems[:5]))

    if failures:
        for name, probs in failures:
            print(f"LAYOUT FAIL {name}: {probs}")
        raise SystemExit(1)

    (out_dir / "index.json").write_text(json.dumps({"banks": index, "centralBanks": central}, indent=2),
                                        encoding="utf-8")
    readme = [
        f"USETTL Member Pairing Agreements - {args.jurisdiction} - issued {issue_date:%d %B %Y}",
        "",
        "Drafts for each bank's review and countersignature. Not binding until signed by both parties.",
        "Per bank: a Pairing Agreement and a Pairing Manifest, each with an empty signature page for",
        "the Bank and for Kore Collective (Pty) Ltd.",
        "SARB: a request for regulatory engagement (SAMOS / NPS / FinSurv) plus its pairing manifest.",
        "The engagement letter is signed by Kore Collective only.",
        "",
        "These documents do not acknowledge balances or oblige any bank to pay or release funds.",
        "",
        "Before dispatch:",
        "  * Confirm the legal entity name where the PDF says 'to be confirmed':",
    ] + [f"      - {m['legalName']} ({m['bic']})" for m in index if m["legalNameToConfirm"]] + [
        "  * Counsel review of the terms (sections 6-13).",
        "  * FirstRand: fnb and rmb share BIC FIRNZAJJ - confirm one agreement per division is wanted.",
        "",
        "Files (sha256 in index.json):",
    ] + [f"  {m['file']}\n  {m['manifestFile']}" for m in index] + [
        f"  {c['file']}\n  {c['manifestFile']}" for c in central]
    (out_dir / "README.txt").write_text("\n".join(readme) + "\n", encoding="utf-8")

    zip_path = Path(args.out) / f"USETTL_Pairing_Agreements_{args.jurisdiction}_{issue_date:%Y%m%d}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out_dir.iterdir()):
            z.write(f, f"{args.jurisdiction}/{f.name}")
    print(json.dumps({"zip": str(zip_path), "banks": len(index), "centralBanks": len(central),
                      "pdfs": len(generated), "dir": str(out_dir)}, indent=2))


if __name__ == "__main__":
    main()
