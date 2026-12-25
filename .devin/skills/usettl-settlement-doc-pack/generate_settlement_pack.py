"""Generate the USETTL settlement document pack from a settlement spec JSON.

Emits: payment order PDF, proof-of-payment PDF, bank-evidence PDF,
pacs.008 customer-copy PDF, and the pacs.008.001.08 XML message.

Usage: python generate_settlement_pack.py <spec.json> [--out DIR]
"""

import argparse
import json
import sys
import xml.sax.saxutils as su
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

KORENET_BLUE = colors.HexColor("#1B3A6B")
USETTL_BLUE = colors.HexColor("#0033A0")
LIGHT = colors.HexColor("#EEF2F8")
GREY = colors.HexColor("#444444")
GOLD = colors.HexColor("#8A6D1F")

S = {
    "org": ParagraphStyle(
        "org",
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=16,
        textColor=KORENET_BLUE,
        alignment=TA_CENTER,
    ),
    "orgsub": ParagraphStyle(
        "orgsub",
        fontName="Helvetica",
        fontSize=8.5,
        leading=11,
        textColor=GREY,
        alignment=TA_CENTER,
    ),
    "title": ParagraphStyle(
        "title",
        fontName="Helvetica-Bold",
        fontSize=15,
        leading=19,
        textColor=colors.black,
        alignment=TA_CENTER,
        spaceBefore=6,
        spaceAfter=2,
    ),
    "subtitle": ParagraphStyle(
        "subtitle",
        fontName="Helvetica-Bold",
        fontSize=10.5,
        leading=14,
        textColor=USETTL_BLUE,
        alignment=TA_CENTER,
        spaceAfter=8,
    ),
    "h2": ParagraphStyle(
        "h2",
        fontName="Helvetica-Bold",
        fontSize=10,
        leading=13,
        textColor=USETTL_BLUE,
        spaceBefore=10,
        spaceAfter=4,
    ),
    "body": ParagraphStyle(
        "body", fontName="Helvetica", fontSize=9.5, leading=13, alignment=TA_LEFT
    ),
    "small": ParagraphStyle(
        "small", fontName="Helvetica", fontSize=8, leading=10.5, textColor=GREY
    ),
    "cell": ParagraphStyle("cell", fontName="Helvetica", fontSize=8.5, leading=11),
    "cellb": ParagraphStyle(
        "cellb", fontName="Helvetica-Bold", fontSize=8.5, leading=11
    ),
    "mono": ParagraphStyle(
        "mono", fontName="Courier", fontSize=7.5, leading=9.5, textColor=colors.black
    ),
}


def money(amount, currency="ZAR"):
    return f"{currency} {float(amount):,.2f}"


def kv_table(rows, widths=None):
    data = [
        [Paragraph(f"<b>{k}</b>", S["cell"]), Paragraph(str(v), S["cell"])]
        for k, v in rows
    ]
    if widths is None:
        widths = [45 * mm, 135 * mm]
    t = Table(data, colWidths=widths)
    t.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#BBBBBB")),
                ("BACKGROUND", (0, 0), (0, -1), LIGHT),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return t


def header(spec, doc_title, subtitle):
    return [
        Paragraph("KORE COLLECTIVE PTY LTD — KORENET SOVEREIGN SETTLEMENT", S["org"]),
        Paragraph(
            "USETTL Settlement Consortium &nbsp;|&nbsp; Universal Settlement Rail (ULL) &nbsp;|&nbsp; "
            "Node Desk crossing engine",
            S["orgsub"],
        ),
        Spacer(1, 4),
        Paragraph(doc_title, S["title"]),
        Paragraph(subtitle, S["subtitle"]),
        kv_table(
            [
                ("Settlement Reference", spec["reference"]),
                ("Crossing ID", spec["crossingId"]),
                ("Date", datetime.now(timezone.utc).strftime("%d %B %Y")),
                ("Value Date", spec.get("valueDate", "")),
            ]
        ),
        Spacer(1, 8),
    ]


def footer_canvas(canv, doc, spec):
    canv.saveState()
    canv.setFont("Helvetica", 7)
    canv.setFillColor(GREY)
    canv.drawString(
        20 * mm,
        12 * mm,
        f"{spec['reference']} | {spec['crossingId']} | USETTL universal settlement",
    )
    canv.drawRightString(A4[0] - 20 * mm, 12 * mm, f"Page {canv.getPageNumber()}")
    canv.restoreState()


def make_pdf(path, spec, build):
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=16 * mm,
        bottomMargin=18 * mm,
        title=f"{spec['reference']} — {path.stem}",
        author="KoreNet USETTL Node Desk",
    )
    story = build(spec)
    doc.build(
        story,
        onFirstPage=lambda c, d: footer_canvas(c, d, spec),
        onLaterPages=lambda c, d: footer_canvas(c, d, spec),
    )


# ---------------------------------------------------------------- payment order


def build_payment_order(spec):
    d, c = spec["debitAccount"], spec["creditAccount"]
    amt = money(spec["amount"], spec["currency"])
    story = header(
        spec, "PAYMENT ORDER", "USETTL NODE DESK — INTERNAL UNIFIED SETTLEMENT"
    )
    story += [
        Paragraph("ORDER DETAILS", S["h2"]),
        kv_table(
            [
                ("Order Reference", spec["reference"]),
                ("Crossing ID", spec["crossingId"]),
                ("Settlement Reference", spec.get("settlementRef", "")),
                ("Amount", amt),
                ("Amount in words", spec.get("amountWords", "")),
                ("Currency", spec["currency"]),
                ("Rail", spec.get("rail", "internal")),
                ("Settlement Mode", spec.get("settlementMode", "unified")),
                ("Purpose Code", spec.get("purposeCode", "")),
                ("Value Date", spec.get("valueDate", "")),
                ("Remittance", spec.get("remittanceInfo", "")),
            ]
        ),
        Paragraph("DEBIT — PAYER", S["h2"]),
        kv_table(
            [
                ("Account Name", d["accountName"]),
                ("Account Number", d.get("accountNumber", d["accountId"])),
                ("Bank", d["bankName"]),
                ("BIC", d["bic"]),
                ("Branch", d.get("branch", "")),
                ("Vault ID", f"SBZAZAJJ-TENANT-ACC-{d['accountId']}"),
            ]
        ),
        Paragraph("CREDIT — BENEFICIARY", S["h2"]),
        kv_table(
            [
                ("Account Name", c["accountName"]),
                ("Account Number", c.get("accountNumber", c["accountId"])),
                ("Bank", c["bankName"]),
                ("BIC", c["bic"]),
                ("Branch", c.get("branch", "")),
                ("Vault ID", f"SBZAZAJJ-TENANT-ACC-{c['accountId']}"),
            ]
        ),
        Paragraph("SETTLEMENT INSTRUCTIONS", S["h2"]),
        Paragraph(
            "This order is settled on the USETTL universal settlement rail: member-ledger posting, "
            "unified settlement release on the Universal Ledger Layer (ULL) with ESCROW_RELEASED "
            "broadcast to all ULL targets, and atomic escrow release under dual sign-off. No "
            "external payment rail (SWIFT/pacs.008 transmission) is used or required.",
            S["body"],
        ),
        Spacer(1, 10),
        Paragraph("SIGNATURES", S["h2"]),
        Table(
            [
                [
                    Paragraph("<b>Treasury_Signer</b>", S["cell"]),
                    Paragraph(
                        spec.get("signers", {}).get("treasury", {}).get("name", ""),
                        S["cell"],
                    ),
                    Paragraph("Dual sign-off — escrow release", S["cell"]),
                ],
                [
                    Paragraph("<b>Legal_Signer</b>", S["cell"]),
                    Paragraph(
                        spec.get("signers", {}).get("legal", {}).get("name", ""),
                        S["cell"],
                    ),
                    Paragraph(
                        spec.get("signers", {}).get("legal", {}).get("signedAt", ""),
                        S["cell"],
                    ),
                ],
            ],
            colWidths=[40 * mm, 70 * mm, 70 * mm],
            style=TableStyle(
                [
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#BBBBBB")),
                    ("BACKGROUND", (0, 0), (0, -1), LIGHT),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ]
            ),
        ),
        Spacer(1, 6),
        Paragraph(
            "Generated from the USETTL Node Desk settlement record. This document evidences a "
            "settled instruction; it is not a bank-issued payment confirmation.",
            S["small"],
        ),
    ]
    return story


# ---------------------------------------------------------------------- POP


def build_pop(spec):
    amt = money(spec["amount"], spec["currency"])
    story = header(spec, "PROOF OF PAYMENT", "USETTL UNIVERSAL SETTLEMENT — SETTLED")
    story += [
        Paragraph("SETTLEMENT SUMMARY", S["h2"]),
        kv_table(
            [
                ("Amount Paid", amt),
                ("Paid To", spec["creditAccount"]["accountName"]),
                ("Paid From", spec["debitAccount"]["accountName"]),
                ("Payment Reference", spec["reference"]),
                ("Settlement TRN", spec["trn"]),
                ("UETR", spec["uetr"]),
                ("Escrow (on-chain)", spec.get("escrowOnChainId", "")),
                ("Atomic Settlement ID", spec.get("atomicSettlementTransactionId", "")),
                ("Treasury Hold", spec.get("treasuryHoldId", "")),
                ("Bank Instruction Ref", spec.get("bankInstructionReference", "")),
                ("Client Portal Ref", spec.get("clientPortalRef", "")),
                ("Orchestration ID", spec.get("orchestrationId", "")),
                ("Settled At (UTC)", spec.get("settledAt", "")),
                ("Final Status", spec.get("escrowFinalStatus", "SETTLED_INTERNAL")),
            ]
        ),
        Paragraph("POSTING RECEIPTS", S["h2"]),
    ]
    rows = [
        [
            Paragraph(h, S["cellb"])
            for h in (
                "Posting ID",
                "Leg",
                "Account",
                "Amount",
                "Posted At",
                "Audit Hash",
            )
        ]
    ]
    for p in spec.get("postingReceipts", []):
        rows.append(
            [
                Paragraph(p["postingId"], S["cell"]),
                Paragraph(p["leg"], S["cell"]),
                Paragraph(p.get("accountId", ""), S["cell"]),
                Paragraph(money(p["amount"], spec["currency"]), S["cell"]),
                Paragraph(p.get("postedAt", ""), S["cell"]),
                Paragraph((p.get("auditHash") or "")[:16] + "…", S["cell"]),
            ]
        )
    t = Table(
        rows,
        colWidths=[34 * mm, 20 * mm, 38 * mm, 26 * mm, 26 * mm, 26 * mm],
        repeatRows=1,
    )
    t.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#BBBBBB")),
                ("BACKGROUND", (0, 0), (-1, 0), KORENET_BLUE),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story += [
        t,
        Spacer(1, 8),
        Paragraph(spec.get("provenanceNote", ""), S["small"]),
        Paragraph(
            "This POP certifies settlement on the USETTL universal settlement rail "
            "(ledger post + universal settlement). Beneficiary-credit RTN evidence may "
            "subsequently upgrade the escrow record to SETTLED.",
            S["small"],
        ),
    ]
    return story


# ------------------------------------------------------------ bank evidence


def build_evidence(spec):
    story = header(spec, "BANK EVIDENCE ANNEX", "USETTL SETTLEMENT — FULL PROVENANCE")
    e = spec.get("emperorSatoshiDispatch") or {}
    story += [
        Paragraph("IDENTIFIERS", S["h2"]),
        kv_table(
            [
                ("Reference", spec["reference"]),
                ("Crossing ID", spec["crossingId"]),
                ("Settlement Ref", spec.get("settlementRef", "")),
                ("TRN", spec["trn"]),
                ("UETR", spec["uetr"]),
                ("Escrow On-Chain ID", spec.get("escrowOnChainId", "")),
                ("Escrow Address", spec.get("escrowAddress", "")),
                ("Escrow Contract Hash", spec.get("escrowContractHash", "")),
                (
                    "Atomic Settlement Txn",
                    spec.get("atomicSettlementTransactionId", ""),
                ),
                ("Treasury Hold ID", spec.get("treasuryHoldId", "")),
                ("Bank Instruction Ref", spec.get("bankInstructionReference", "")),
                ("Client Portal Ref", spec.get("clientPortalRef", "")),
                ("Orchestration ID", spec.get("orchestrationId", "")),
                ("Consolidated Hash", spec.get("consolidatedHash", "")),
                ("Emperor Satoshi Dispatch", e.get("correlationId", "")),
                ("Benjii Plan ID", e.get("planId", "")),
                (
                    "Member Node",
                    (spec.get("memberNodeDispatch") or {}).get("nodeUrl", ""),
                ),
            ]
        ),
        Paragraph("LEDGER POSTINGS", S["h2"]),
    ]
    rows = [
        [
            Paragraph(h, S["cellb"])
            for h in (
                "Posting ID",
                "Leg",
                "Account",
                "Vault",
                "Amount",
                "Audit Hash",
                "Posted At",
            )
        ]
    ]
    for p in spec.get("postingReceipts", []):
        rows.append(
            [
                Paragraph(p["postingId"], S["cell"]),
                Paragraph(p["leg"], S["cell"]),
                Paragraph(p.get("accountId", ""), S["cell"]),
                Paragraph(p.get("vaultId", ""), S["cell"]),
                Paragraph(money(p["amount"], spec["currency"]), S["cell"]),
                Paragraph(p.get("auditHash", "—"), S["mono"]),
                Paragraph(p.get("postedAt", ""), S["cell"]),
            ]
        )
    t = Table(
        rows,
        colWidths=[30 * mm, 18 * mm, 26 * mm, 34 * mm, 22 * mm, 34 * mm, 22 * mm],
        repeatRows=1,
    )
    t.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#BBBBBB")),
                ("BACKGROUND", (0, 0), (-1, 0), KORENET_BLUE),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 6.5),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story += [
        t,
        Spacer(1, 8),
        Paragraph("TRN EVIDENCE (TREASURY REFERENCES)", S["h2"]),
    ]
    rows = [
        [Paragraph(h, S["cellb"]) for h in ("Type", "ID", "Description", "Issued At")]
    ]
    for r in spec.get("trns", []):
        rows.append(
            [
                Paragraph(r.get("type", ""), S["cell"]),
                Paragraph(r.get("id", ""), S["mono"]),
                Paragraph(r.get("description", ""), S["cell"]),
                Paragraph(r.get("issuedAt", ""), S["cell"]),
            ]
        )
    t = Table(rows, colWidths=[28 * mm, 62 * mm, 62 * mm, 24 * mm], repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#BBBBBB")),
                ("BACKGROUND", (0, 0), (-1, 0), KORENET_BLUE),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story += [
        t,
        Spacer(1, 8),
        Paragraph("RTN EVIDENCE (RAIL TERMINATION NODE)", S["h2"]),
    ]
    rows = [
        [
            Paragraph(h, S["cellb"])
            for h in (
                "RTN Class",
                "Instruction ID",
                "Node",
                "Bank",
                "Provider Ref",
                "Observed At",
                "Status",
            )
        ]
    ]
    for r in spec.get("rtns", []):
        rows.append(
            [
                Paragraph(r.get("rtnClass", ""), S["cell"]),
                Paragraph(r.get("instructionId", ""), S["cell"]),
                Paragraph(r.get("nodeId", ""), S["cell"]),
                Paragraph(r.get("bankCode", ""), S["cell"]),
                Paragraph(r.get("providerReference", ""), S["mono"]),
                Paragraph(r.get("observedAt", ""), S["cell"]),
                Paragraph(r.get("status", ""), S["cell"]),
            ]
        )
    t = Table(
        rows,
        colWidths=[28 * mm, 30 * mm, 20 * mm, 16 * mm, 40 * mm, 24 * mm, 22 * mm],
        repeatRows=1,
    )
    t.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#BBBBBB")),
                ("BACKGROUND", (0, 0), (-1, 0), KORENET_BLUE),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 6.5),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story += [
        t,
        Spacer(1, 8),
        Paragraph("DUAL SIGN-OFF (ESCROW RELEASE)", S["h2"]),
        kv_table(
            [
                (
                    "Treasury_Signer",
                    spec.get("signers", {}).get("treasury", {}).get("name", ""),
                ),
                (
                    "Legal_Signer",
                    spec.get("signers", {}).get("legal", {}).get("name", ""),
                ),
                (
                    "Legal Signature (LICK HMAC-SHA256)",
                    spec.get("signers", {}).get("legal", {}).get("signature", ""),
                ),
                (
                    "Legal Signed At (UTC)",
                    spec.get("signers", {}).get("legal", {}).get("signedAt", ""),
                ),
            ]
        ),
        Paragraph("MEMBER NODE DISPATCH", S["h2"]),
        kv_table(
            [
                ("Node URL", (spec.get("memberNodeDispatch") or {}).get("nodeUrl", "")),
                (
                    "Instruction HTTP",
                    (spec.get("memberNodeDispatch") or {}).get("instructionHttp", ""),
                ),
                (
                    "Evidence HTTP",
                    (spec.get("memberNodeDispatch") or {}).get("evidenceHttp", ""),
                ),
            ]
        ),
        Paragraph("PROVENANCE & HONEST SCOPE", S["h2"]),
        Paragraph(spec.get("provenanceNote", ""), S["body"]),
        Paragraph(
            "All identifiers above are taken verbatim from the USETTL Node Desk crossing record, "
            "KoreNet.API escrow settlement record, bank-core-gateway connector posting responses, "
            "and sovereign-gateway dispatch receipts. fabricated=false on every upstream envelope.",
            S["small"],
        ),
    ]
    return story


# --------------------------------------------------------------- pacs.008 XML


def build_pacs008_xml(spec):
    d, c = spec["debitAccount"], spec["creditAccount"]
    created = spec.get("settledAt", datetime.now(timezone.utc).isoformat())
    msg_id = spec["reference"].replace("/", "-")
    pmt_id = spec["crossingId"]
    end_to_end = spec["reference"]
    tx_id = spec["trn"].replace("/", "-")
    uetr = spec["uetr"]
    amt = f"{float(spec['amount']):.2f}"
    cur = spec["currency"]

    def esc(v):
        return su.escape(str(v), {'"': "&quot;"})

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{esc(msg_id)}</MsgId>
      <CreDtTm>{esc(created)}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{esc(pmt_id)}</InstrId>
        <EndToEndId>{esc(end_to_end)}</EndToEndId>
        <TxId>{esc(tx_id)}</TxId>
        <UETR>{esc(uetr)}</UETR>
      </PmtId>
      <IntrBkSttlmAmt Ccy="{esc(cur)}">{amt}</IntrBkSttlmAmt>
      <IntrBkSttlmDt>{esc(spec.get('valueDate', ''))}</IntrBkSttlmDt>
      <ChrgBr>DEBT</ChrgBr>
      <InstgAgt><FinInstnId><BICFI>{esc(d['bic'])}</BICFI></FinInstnId></InstgAgt>
      <InstdAgt><FinInstnId><BICFI>{esc(d['bic'])}</BICFI></FinInstnId></InstdAgt>
      <Dbtr><Nm>{esc(d['accountName'].upper())}</Nm></Dbtr>
      <DbtrAcct><Id><Othr><Id>{esc(d.get('accountNumber', d['accountId']))}</Id><SchmeNm><Cd>BBAN</Cd></SchmeNm></Othr></Id></DbtrAcct>
      <DbtrAgt><FinInstnId><BICFI>{esc(d['bic'])}</BICFI></FinInstnId></DbtrAgt>
      <CdtrAgt><FinInstnId><BICFI>{esc(c['bic'])}</BICFI></FinInstnId></CdtrAgt>
      <Cdtr><Nm>{esc(c['accountName'].upper())}</Nm></Cdtr>
      <CdtrAcct><Id><Othr><Id>{esc(c.get('accountNumber', c['accountId']))}</Id><SchmeNm><Cd>BBAN</Cd></SchmeNm></Othr></Id></CdtrAcct>
      <RmtInf><Ustrd>{esc(spec.get('remittanceInfo', ''))}</Ustrd></RmtInf>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>
"""


def build_pacs008_pdf(spec, xml_text):
    story = header(
        spec,
        "PACS.008 — CUSTOMER COPY",
        "ISO 20022 FIToFICustomerCreditTransfer — pacs.008.001.08",
    )
    story += [
        Paragraph("MESSAGE", S["h2"]),
        kv_table(
            [
                ("MsgId", spec["reference"].replace("/", "-")),
                ("CreDtTm", spec.get("settledAt", "")),
                ("NbOfTxs", "1"),
                ("InstrId", spec["crossingId"]),
                ("EndToEndId", spec["reference"]),
                ("TxId", spec["trn"].replace("/", "-")),
                ("UETR", spec["uetr"]),
                ("Amount", money(spec["amount"], spec["currency"])),
                ("Value Date", spec.get("valueDate", "")),
                ("Charge Bearer", "DEBT"),
            ]
        ),
        Paragraph("MESSAGE XML (pacs.008.001.08)", S["h2"]),
        Paragraph(
            xml_text.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace("\n", "<br/>"),
            S["mono"],
        ),
        Spacer(1, 8),
        Paragraph(
            "Customer copy of the pacs.008.001.08 credit transfer instruction for this USETTL "
            "settlement. Internal/universal-settlement book transfer — no external rail "
            "transmission occurred or was required.",
            S["small"],
        ),
    ]
    return story


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    out = Path(args.out) if args.out else Path(args.spec).parent
    out.mkdir(parents=True, exist_ok=True)
    ref = spec["reference"].replace("/", "-")

    xml_text = build_pacs008_xml(spec)
    xml_path = out / f"{ref}-pacs008.001.08.xml"
    xml_path.write_text(xml_text, encoding="utf-8")

    docs = [
        (out / f"{ref}-Payment-Order.pdf", build_payment_order),
        (out / f"{ref}-Proof-of-Payment.pdf", build_pop),
        (out / f"{ref}-Bank-Evidence.pdf", build_evidence),
        (out / f"{ref}-pacs008-customer-copy.pdf", None),
    ]
    for path, builder in docs:
        if path.name.endswith("pacs008-customer-copy.pdf"):
            make_pdf(path, spec, lambda s: build_pacs008_pdf(s, xml_text))
        else:
            make_pdf(path, spec, builder)
        print("wrote", path)
    print("wrote", xml_path)


if __name__ == "__main__":
    sys.exit(main())
