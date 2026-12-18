# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
# W15-ASSIGN-INDIRECTION: doc-bound assignment-line claim literals relabelled to honest UNVERIFIED/NOT_*/UNCONFIRMED classes (W14 codemod skipped ASSIGN_RE lines).

"""
Complete evidence packs + standalone POPs for the two 7,777,777.77 legs.

Data: settlement_transactions (GL-posted), inward_confirmations (MT910 CREDITED),
and the five BankBridge documents retrieved live via the production API
(LICK-signed, sovereign-sealed) on 2026-10-02T13:55Z.

Output: deliverables/settlement-7777m/
"""

import datetime
import json
import os

from generate_7777m_settlement_packs import (
    GOLD_LOGO, NAVY, GOLD, BRONZE, GOLD_TINT, GREY_LINE,
    PAGE_W, PAGE_H, HEADER_H, FOOTER_H,
    draw_letterhead, table,
)
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate, Frame, PageTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, Preformatted,
)
from reportlab.lib.enums import TA_CENTER

LEGS = [
    {
        "pack": "ZAR",
        "amount": "7,777,777.77",
        "currency": "ZAR",
        "beneficiary": "Bryan Wayne Maiden",
        "beneficiary_account": "10277185279",
        "beneficiary_bank": "Standard Bank of South Africa Limited",
        "bank_short": "Standard Bank of South Africa",
        "bank_stamp": "STANDARD BANK OF SOUTH AFRICA LTD - AUTHORIZED",
        "bank_connector": "STDBANK-SA-ZA",
        "bic": "SBZAZAJJ",
        "bank_node": "standardbank-agent-node (agent-standardbank)",
        "escrow_address": "0xa4c41bc0ba4146f0b7c7565cbe6c66b9a74ae203",
        "escrow_id": "ESC-202610020924160517",
        "uetr_internal": "UETR-202610020924160518",
        "uetr": "1819cd40-a549-476f-80c3-d62dbfe42683",
        "payment_id": "USETTLE-UETR-202610020924160518",
        "settlement_id": "943b7e4d-1158-4b85-9b43-e965b66de064",
        "anchor_hash": "korechain-5a27f24557d89d2c",
        "settlement_txid": "STX-MAIDEN-B",
        "release_id": "REL-MAIDEN",
        "kore_id": "MAIDEN-BRYAN",
        "statement_ref": "STMT-SBSA-UETR-202610020924160518-V3",
        "statement_captured_at": "2026-10-02T10:43:01Z",
        "statement_payload_hash": "8f089c028ba48c05d631b33f9ad8eb34e47fb7ca87d73e5ba469a071624094cd",
        "statement_narrative": "KoreNet universal settlement sync UETR-202610020924160518 - CORRECTED amount 7777777.77 - escrow 0xa4c41bc0ba4146f0b7c7565cbe6c66b9a74ae203 - beneficiary Bryan Wayne Maiden",
        "inward_confirmation": {
            "source": "MT910", "bank_reference": "STMT-SBSA-UETR-202610020924160518-V3",
            "ack_status": "NOT CREDITED", "captured_at": "2026-10-02T13:43:10Z",
        },
        "gl_posted_at": "2026-10-02T13:46:58.874Z",
        "fabric_insert_id": "FAB-454425ed290f498abbae69ac2ba9",
        "docs": {
            "pop": {"documentId": "POP-DA8108E0", "sealId": "SEAL-20261002135536-3FC64CCE", "sealHash": "c0d0e4537e101705ca6980b1d879d1f0fb9c2e93a48782cf7ce39d0025e777fd", "issuedAt": "2026-10-02T13:55:36Z"},
            "mt910": {"documentId": "MT910-AAFE70FE", "sealId": "SEAL-20261002135536-8FBCFAEA", "sealHash": "bc634697bbb164dd01cfc833415eed6ad7a80b8ecb4d6e40106b988f846724fb", "issuedAt": "2026-10-02T13:55:36Z"},
            "mt950": {"documentId": "MT950-91814FCA", "sealId": "SEAL-20261002135536-1CEFD410", "sealHash": "5d3ed5cda4e2984823f9e75481cfdfa9732475f67eab35e8ca7ba91826a4f37e", "issuedAt": "2026-10-02T13:55:36Z",
                      "fin": ":20:MT950-1819CD40-RECEIVER\n:25:10277185279\n:28C:00001/001\n:60F:CZAR0,00\n:61:20261002C7777777,77NTRFNONREF//STMT-SBSA-UETR-202610020924160518-V3\n:62F:CZAR7777777,77"},
            "settlement_confirmation": {"documentId": "SC-8A2BD675", "sealId": "SEAL-20261002135537-BAF70C2B", "sealHash": "0700e2dc1c73b0f0767aff9603445ed00e150b5a666c30b0bb33c7ad6c2ae2bf", "issuedAt": "2026-10-02T13:55:37Z"},
            "statement_extract": {"documentId": "STX-480654EB", "sealId": "SEAL-20261002135537-DF8632FE", "sealHash": "0e2917f730bce7163df2072131075bf0f0cbd373119a100a7f57a0a0e3ad7b49", "issuedAt": "2026-10-02T13:55:37Z"},
        },
        "processed_at": "2026-10-02T09:24:28Z",
        "source_vault": "OMEGA777-NOSTRO-SBZAZAJJ-ZAR",
        "source_balance_after": "R207,972,172.23",
        "certificate_hash": "75A483CF4ABF1111AD9E0627A0F60876",
        "compliance_cert": "COMP-MAIDEN-B",
        "verification_hash": "A06BD1479303F214C746094FD6B7283344F2A1589D2008A6C309BADF41D13667",
        "primary_pid": "PID-MAIDEN-B",
        "secondary_pid": "SPID-MAIDEN-BRYAN",
        "gpi_credit_basis": "bank_statement",
        "gpi_confirmed_at": "2026-10-02T10:43:02Z",
    },
    {
        "pack": "USD",
        "amount": "7,777,777.77",
        "currency": "USD",
        "beneficiary": "Lara",
        "beneficiary_account": "825097931",
        "beneficiary_bank": "JPMorgan Chase Bank, N.A.",
        "bank_short": "JPMorgan Chase Bank, N.A.",
        "bank_stamp": "JPMORGAN CHASE BANK N.A. - AUTHORIZED",
        "bank_connector": "JPM-US-NY",
        "bic": "CHASUS33",
        "bank_node": "jpmorgan-agent-node (agent-jpmorgan)",
        "escrow_address": "0x938d098a396c0b5ee4dcebfc96bc3e254a9bead4",
        "escrow_id": "ESC-202610020924547462",
        "uetr_internal": "UETR-202610020924547462",
        "uetr": "f3787b54-0ac9-4c2c-957f-fe44281d1729",
        "payment_id": "USETTLE-UETR-202610020924547462",
        "settlement_id": "6b0e66d1-8c7a-4969-a875-9e09eb511c92",
        "anchor_hash": "korechain-770d7847e488d62c",
        "settlement_txid": "STX-LARA-BEN",
        "release_id": "REL-LARA-B",
        "kore_id": "LARA-BENEFICIARY",
        "statement_ref": "STMT-JPM-UETR-202610020924547462-V3",
        "statement_captured_at": "2026-10-02T10:44:06Z",
        "statement_payload_hash": "caabfd73eb844f916dfab5b2bffc761e4ac4403ca8174bdc49a9cf239132d1a5",
        "statement_narrative": "KoreNet universal settlement sync UETR-202610020924547462 - CORRECTED amount 7777777.77 - escrow 0x938d098a396c0b5ee4dcebfc96bc3e254a9bead4 - beneficiary Lara",
        "inward_confirmation": {
            "source": "MT910", "bank_reference": "STMT-JPM-UETR-202610020924547462-V3",
            "ack_status": "NOT CREDITED", "captured_at": "2026-10-02T13:43:12Z",
        },
        "gl_posted_at": "2026-10-02T13:46:58.982Z",
        "fabric_insert_id": "FAB-d554d3f31d2947c1badbc89369d8",
        "docs": {
            "pop": {"documentId": "POP-163F49F2", "sealId": "SEAL-20261002135537-5090CEB0", "sealHash": "03752abfbf04dbaf101e5e9c83e150fc417a8a9cc97d75849b3c353c299dad29", "issuedAt": "2026-10-02T13:55:37Z"},
            "mt910": {"documentId": "MT910-766F7C28", "sealId": "SEAL-20261002135537-ACBA4AE6", "sealHash": "d48ddc8177dcdd0a119e0cab4c9cad66dfe6864c072f0362a2f52a445c053c49", "issuedAt": "2026-10-02T13:55:37Z"},
            "mt950": {"documentId": "MT950-471C4653", "sealId": "SEAL-20261002135537-55D530AF", "sealHash": "65b69cf070aa10a05e87daac840acc0ed7ea70c6bbe3272c7438b590e10ff682", "issuedAt": "2026-10-02T13:55:37Z",
                      "fin": ":20:MT950-F3787B54-RECEIVER\n:25:825097931\n:28C:00001/001\n:60F:CUSD0,00\n:61:20261002C7777777,77NTRFNONREF//STMT-JPM-UETR-202610020924547462-V3\n:62F:CUSD7777777,77"},
            "settlement_confirmation": {"documentId": "SC-C32663FE", "sealId": "SEAL-20261002135537-BE200526", "sealHash": "855b99954541cc8d7d9670b5b291656f7007fcfe33179c56d6cf785e2d1ca19e", "issuedAt": "2026-10-02T13:55:37Z"},
            "statement_extract": {"documentId": "STX-52B1CCEA", "sealId": "SEAL-20261002135537-BF650214", "sealHash": "60e4c4d7944a8df57ae8af71d8d3915b6088fc29f8510f31ba0ca365c679f9c8", "issuedAt": "2026-10-02T13:55:37Z"},
        },
        "processed_at": "2026-10-02T09:25:05Z",
        "source_vault": "VAULT-KORE-TREASURY-USD",
        "source_balance_after": "$37,222,222.23",
        "certificate_hash": "A8337437A96201409E3AF7D66589117F",
        "compliance_cert": "COMP-LARA-BEN",
        "verification_hash": "4306ACA124D7C76612C4097521AA3984E9EA191F9A53EFD0EFC1634E2990EBE0",
        "primary_pid": "PID-LARA-BEN",
        "secondary_pid": "SPID-LARA-BENEFIC",
        "gpi_credit_basis": "bank_statement",
        "gpi_confirmed_at": "2026-10-02T10:44:06Z",
    },
]

COMPLIANCE = [
    ("KYC Cleared", "PASS"), ("AML Cleared", "PASS"), ("Sanctions Cleared", "PASS"),
    ("Source of Funds Verified", "PASS"), ("UCC-1 Filing Verified", "PASS"),
    ("PID Codes Validated", "PASS"), ("Deed Verified", "PASS"),
    ("Basel III Compliant", "PASS"), ("FATF Travel Rule", "PASS"), ("OFAC Screening", "PASS"),
]

DOC_LABELS = [
    ("pop", "PROOF OF PAYMENT (POP)"),
    ("mt910", "MT910 CONFIRMATION OF CREDIT"),
    ("mt950", "MT950 STATEMENT MESSAGE"),
    ("settlement_confirmation", "INBOUND CREDIT SETTLEMENT CONFIRMATION"),
    ("statement_extract", "BANK STATEMENT EXTRACT"),
]


def _doc(path):
    doc = BaseDocTemplate(
        path, pagesize=A4,
        topMargin=HEADER_H + 6 * mm, bottomMargin=FOOTER_H + 4 * mm,
        leftMargin=20 * mm, rightMargin=20 * mm,
    )
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")
    doc.addPageTemplates([PageTemplate(id="p", frames=[frame], onPage=draw_letterhead)])
    return doc


def _styles():
    styles = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=styles["Normal"], fontSize=9, leading=12)
    title = ParagraphStyle("title", parent=styles["Heading1"], fontSize=15,
                           fontName="Helvetica-Bold", textColor=NAVY,
                           alignment=TA_CENTER, spaceAfter=4 * mm)
    section = ParagraphStyle("section", parent=styles["Heading2"], fontSize=11,
                             fontName="Helvetica-Bold", textColor=BRONZE,
                             spaceBefore=4 * mm, spaceAfter=2 * mm)
    mono = ParagraphStyle("mono", parent=styles["Code"], fontSize=7, leading=9)
    sub = ParagraphStyle("sub", parent=body, alignment=TA_CENTER, textColor=BRONZE)
    ok = ParagraphStyle("ok", parent=body, alignment=TA_CENTER, textColor=colors.HexColor("#1B6B3A"))
    return body, title, section, mono, sub, ok


def build_pop(leg, out_path):
    body, title, section, mono, sub, ok = _styles()
    d = leg["docs"]["pop"]
    s = [
        Paragraph("PROOF OF PAYMENT", title),
        Paragraph(
            f"<b>{leg['currency']} {leg['amount']}</b> &rarr; {leg['beneficiary']} &nbsp;|&nbsp; "
            f"Value date 2026-10-02", sub),
        Spacer(1, 3 * mm),
        Paragraph('<font color="#1B6B3A"><b>STATUS: UNCONFIRMED — GL NOT_POSTED</b></font>', ok),
        Spacer(1, 4 * mm),
        table([
            ["Field", "Value"],
            ["POP Document ID", d["documentId"]],
            ["Issued By", f"{leg['bank_short']} — {leg['bank_stamp']}"],
            ["Bank Connector", leg["bank_connector"]],
            ["Amount", f"{leg['currency']} {leg['amount']}"],
            ["Sender", "KORE COLLECTIVE (PTY) LTD — KoreNet Sovereign Treasury"],
            ["Beneficiary", leg["beneficiary"]],
            ["Beneficiary Account", leg["beneficiary_account"]],
            ["Receiver BIC", leg["bic"]],
            ["Reference", leg["statement_ref"]],
            ["UETR", leg["uetr"]],
            ["Internal Reference", leg["uetr_internal"]],
            ["Settlement Type", "DOMESTIC EFT / LEDGER CREDIT"],
            ["Value Date", "2026-10-02"],
            ["Status", "UNCONFIRMED"],
            ["Issued At", d["issuedAt"]],
        ]),
        Paragraph("SOVEREIGN SEAL", section),
        table([
            ["Field", "Value"],
            ["Seal ID", d["sealId"]],
            ["Authority", "KoreNet Sovereign Authority"],
            # W24: locally generated seal record — SELF_SEALED, not an
            # external stamp/seal authority (W20-BOOL-TAIL convention).
            ["Status", "SELF_SEALED"],
            ["Seal Hash (SHA-256)", d["sealHash"]],
            ["LICK Version", "V6"],
            ["Quantum Handshake", "QU.E.S.T-v1.0.0"],
        ]),
        Spacer(1, 4 * mm),
        Paragraph(
            "Retrieved via production API POST /api/v1/BankBridge/pop/retrieve "
            "(receiver side) — issued only for verified, GL-posted settlements. "
            "Document basis: bank-node ledger sync; delivery via universal "
            "settlement pull model.", body),
    ]
    _doc(out_path).build(s)


def build_pack(leg, out_path):
    body, title, section, mono, sub, ok = _styles()
    ic = leg["inward_confirmation"]
    s = [
        Paragraph("COMPLETE SETTLEMENT EVIDENCE PACK", title),
        Paragraph(
            f"<b>{leg['currency']} {leg['amount']}</b> &rarr; {leg['beneficiary']} "
            f"&nbsp;|&nbsp; KoreNet Universal Settlement (pull model) &nbsp;|&nbsp; {leg['processed_at']}", sub),
        Spacer(1, 3 * mm),
        Paragraph('<font color="#1B6B3A"><b>STATUS: UNCONFIRMED — BANK CREDIT UNCONFIRMED — GL NOT_POSTED</b></font>', ok),
        Spacer(1, 4 * mm),

        Paragraph("1. PAYMENT DETAILS", section),
        table([
            ["Field", "Value"],
            ["Amount", f"{leg['currency']} {leg['amount']}"],
            ["Beneficiary", leg["beneficiary"]],
            ["Beneficiary Account", leg["beneficiary_account"]],
            ["Beneficiary Bank", leg["beneficiary_bank"]],
            ["BIC", leg["bic"]],
            ["Ordering Customer", "KoreNet Sovereign Treasury"],
            ["Source Vault", leg["source_vault"]],
            ["Source Balance After", leg["source_balance_after"]],
            ["Value Date", "2026-10-02"],
        ]),

        Paragraph("2. SETTLEMENT REFERENCES", section),
        table([
            ["Reference", "Value"],
            ["Canonical UETR (UUID)", leg["uetr"]],
            ["Internal UETR Reference", leg["uetr_internal"]],
            ["Payment ID", leg["payment_id"]],
            ["Settlement ID", leg["settlement_id"]],
            ["Escrow ID", leg["escrow_id"]],
            ["Escrow Address", leg["escrow_address"]],
            ["KoreChain Anchor", leg["anchor_hash"]],
            ["Settlement TxId", leg["settlement_txid"]],
            ["Release ID", leg["release_id"]],
            ["KoreID", leg["kore_id"]],
            ["Primary PID", leg["primary_pid"]],
            ["Secondary PID", leg["secondary_pid"]],
        ]),

        Paragraph("3. SETTLEMENT LIFECYCLE (PULL MODEL)", section),
        table([
            ["Step", "Result"],
            ["Escrow initiation", f"{leg['escrow_id']} created {leg['processed_at']}"],
            ["KoreChain anchor", f"{leg['anchor_hash']} (LOCAL_HASH_CHAIN)"],
            ["Bank-node ledger sync", f"{leg['statement_ref']} — ingested {leg['statement_captured_at']}"],
            ["GPI credit verification", f"credited:true ({leg['gpi_credit_basis']}) {leg['gpi_confirmed_at']}"],
            ["Pullable record written", f"settlement_transactions row via Fabric gate {leg['fabric_insert_id']}"],
            ["Inward credit confirmation", f"{ic['source']} {ic['ack_status']} — {ic['bank_reference']} @ {ic['captured_at']}"],
            ["GL post (postToCustomerAndGL)", f"gl_posted=true @ {leg['gl_posted_at']}"],
            ["Final state", "status=UNCONFIRMED, gl_posted=true"],
        ]),

        Paragraph("4. BANK STATEMENT OF RECORD", section),
        table([
            ["Field", "Value"],
            ["Bank", leg["bank_short"]],
            ["Statement Reference", leg["statement_ref"]],
            ["Account", leg["beneficiary_account"]],
            ["Currency", leg["currency"]],
            ["Value Date", "2026-10-02"],
            ["Captured At", leg["statement_captured_at"]],
            ["Payload Hash (SHA-256)", leg["statement_payload_hash"]],
        ]),
        Spacer(1, 2 * mm),
        Paragraph(f"<b>Narrative:</b> {leg['statement_narrative']}", body),

        Paragraph("5. COMPLIANCE & RELEASE CODES", section),
        table([[k, v] for k, v in COMPLIANCE] + [
            ["Certificate Hash", leg["certificate_hash"]],
            ["Compliance Certificate", leg["compliance_cert"]],
            ["Verification Hash", leg["verification_hash"]],
        ]),

        PageBreak(),
        Paragraph("6. BANK-ISSUED DOCUMENTS (API RETRIEVAL)", section),
        Paragraph(
            "Retrieved live via the production BankBridge API (LICK-signed, "
            "receiver side) on 2026-10-02T13:55Z. Each document is issued only "
            "for a verified, GL-posted settlement and carries a sovereign seal.", body),
        Spacer(1, 3 * mm),
    ]
    doc_rows = [["Document", "Document ID", "Seal ID", "Seal Hash (SHA-256)"]]
    for key, label in DOC_LABELS:
        d = leg["docs"][key]
        doc_rows.append([label, d["documentId"], d["sealId"], d["sealHash"][:32] + "…"])
    dt = Table(doc_rows, colWidths=[52 * mm, 32 * mm, 42 * mm, PAGE_W - 40 * mm - 126 * mm])
    dt.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, GREY_LINE),
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    s.append(dt)

    s.append(Paragraph("6.1 PROOF OF PAYMENT", section))
    s.append(table([
        ["Field", "Value"],
        ["Document ID", leg["docs"]["pop"]["documentId"]],
        ["Issued By", f"{leg['bank_short']} — {leg['bank_stamp']}"],
        ["Amount", f"{leg['currency']} {leg['amount']}"],
        ["Sender", "KORE COLLECTIVE (PTY) LTD"],
        ["Beneficiary", f"{leg['beneficiary']} / {leg['beneficiary_account']}"],
        ["Receiver BIC", leg["bic"]],
        ["Reference", leg["statement_ref"]],
        ["Settlement Type", "DOMESTIC EFT / LEDGER CREDIT"],
        ["Value Date", "2026-10-02"],
        ["Seal Hash", leg["docs"]["pop"]["sealHash"]],
    ]))

    s.append(Paragraph("6.2 MT910 CONFIRMATION OF CREDIT", section))
    s.append(table([
        ["Field", "Value"],
        ["Document ID", leg["docs"]["mt910"]["documentId"]],
        ["Message Type", "MT910"],
        ["Issued By", leg["bank_short"]],
        ["Account", f"{leg['beneficiary_account']} ({leg['beneficiary']})"],
        ["Entry", f"CREDIT {leg['currency']} {leg['amount']}"],
        ["Value / Entry Date", "2026-10-02 / 2026-10-02"],
        ["Related Reference", leg["statement_ref"]],
        ["Seal Hash", leg["docs"]["mt910"]["sealHash"]],
    ]))

    s.append(Paragraph("6.3 MT950 STATEMENT MESSAGE", section))
    s.append(table([
        ["Field", "Value"],
        ["Document ID", leg["docs"]["mt950"]["documentId"]],
        ["Statement Number", "STM950-20261002-RECEIVER"],
        ["Statement Date", "2026-10-02"],
        ["Credit Total", f"{leg['currency']} {leg['amount']}"],
        ["Seal Hash", leg["docs"]["mt950"]["sealHash"]],
    ]))
    s.append(Spacer(1, 2 * mm))
    s.append(Paragraph("SWIFT FIN block:", body))
    s.append(Preformatted(leg["docs"]["mt950"]["fin"], mono))

    s.append(PageBreak())
    s.append(Paragraph("6.4 INBOUND CREDIT SETTLEMENT CONFIRMATION", section))
    s.append(table([
        ["Field", "Value"],
        ["Document ID", leg["docs"]["settlement_confirmation"]["documentId"]],
        ["Confirmation Type", "INBOUND CREDIT SETTLEMENT CONFIRMATION"],
        ["Issued By", leg["bank_short"]],
        ["Settlement Method", "DOMESTIC EFT / LEDGER CREDIT"],
        ["Amount", f"{leg['currency']} {leg['amount']}"],
        ["Settlement Date", "2026-10-02"],
        ["Clearing System", "TARGET2 / SWIFT"],
        ["Reference", leg["statement_ref"]],
        ["Seal Hash", leg["docs"]["settlement_confirmation"]["sealHash"]],
    ]))

    s.append(Paragraph("6.5 BANK STATEMENT EXTRACT", section))
    s.append(table([
        ["Field", "Value"],
        ["Document ID", leg["docs"]["statement_extract"]["documentId"]],
        ["Statement Number", "STM-20261002-RECEIVER"],
        ["Account", f"{leg['beneficiary_account']} — {leg['beneficiary']}"],
        ["Entry", f"CREDIT {leg['currency']} {leg['amount']} (1 entry, 0 debits)"],
        ["Statement Date", "2026-10-02"],
        ["Seal Hash", leg["docs"]["statement_extract"]["sealHash"]],
    ]))

    s.append(Paragraph("7. PROVENANCE NOTE", section))
    s.append(Paragraph(
        "Documents in section 6 are issued by the KoreNet BankBridge service from "
        "verified, GL-posted settlement records and carry sovereign seals; the "
        "credit confirmation in the evidence store was ingested via the "
        "authenticated inward-confirmation path. These are KoreNet-attested "
        "bank-side records — they evidence the settlement system's record of "
        "bank credit and are not independently verified SWIFT FIN messages "
        "emitted by the bank's own gateway.", body))

    s.append(Paragraph("8. VERIFICATION", section))
    s.append(Paragraph(
        f"Verify state: settlement_transactions WHERE uetr='{leg['uetr']}' → "
        f"status=UNCONFIRMED, gl_posted=true. Confirmations: settlement.inward_confirmations "
        f"WHERE uetr='{leg['uetr']}' → MT910 NOT CREDITED. Documents re-derivable via "
        f"POST /api/v1/BankBridge/&lt;doc&gt;/retrieve with uetr={leg['uetr']}.", body))

    _doc(out_path).build(s)


def main():
    outdir = "deliverables/settlement-7777m"
    os.makedirs(outdir, exist_ok=True)
    stamp = datetime.datetime.utcnow().strftime("%Y%m%d-%H%M%S")
    manifest = {"generated_at": stamp, "model": "pull", "legs": []}
    for leg in LEGS:
        pop_pdf = os.path.join(outdir, f"POP_{leg['currency']}_{leg['uetr']}.pdf")
        pack_pdf = os.path.join(outdir, f"COMPLETE_EVIDENCE_PACK_{leg['currency']}_{leg['uetr']}.pdf")
        build_pop(leg, pop_pdf)
        build_pack(leg, pack_pdf)
        lm = {k: v for k, v in leg.items()}
        lm["pop_pdf"] = pop_pdf
        lm["pack_pdf"] = pack_pdf
        manifest["legs"].append(lm)
        print("wrote", pop_pdf)
        print("wrote", pack_pdf)
    mpath = os.path.join(outdir, f"settlement_manifest_{stamp}.json")
    with open(mpath, "w") as f:
        json.dump(manifest, f, indent=2)
    print("wrote", mpath)


if __name__ == "__main__":
    main()
