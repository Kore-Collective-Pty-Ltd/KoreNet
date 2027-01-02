# -*- coding: utf-8 -*-
"""Generate FINAL payment evidence pack PDFs for the 16M AED INDEXA SOUTH
AFRICA payment routed emirates-nbd -> standardbank via USETTL node desk.

STATUS: SETTLED 2026-12-20T15:15:45Z, TRN
20122602/01140001-348a-8654-0ba9-7b12378adea0. Bank-side connector postings
POSTED (CONNECTOR_LEDGER_ONLY, bankConfirmed=false, rail NOT_DISPATCHED).
Escrow/atomic bridge initiation returned HTTP 500 (held for follow-up).
Provenance LOCAL_IMPLEMENTATION, fabricated:false.
"""
import json, os
from fpdf import FPDF

ROOT = r"C:\Users\BryanMaiden\KoreNet-src\docs\payment_packs\INDEXA_AED16M_20261220"

XID = "XNG-MXVQ7D7I-5DF6C105"
REF = "ECR/DN26006902/26"
SETTLE_REF = "SETTLE-ECR-DN26006902/26"
TRN = "20122602/01140001-348a-8654-0ba9-7b12378adea0"
UETR = "(not assigned - escrow bridge held)"
AMOUNT = "AED 16,000,000.00"
AMOUNT_NUM = "16000000.00"
BENEFICIARY = "INDEXA SOUTH AFRICA (PTY) LTD"
DEST_ACCOUNT = "050042726"
DEST_BANK = "Standard Bank of South Africa"
DEST_BIC = "SBZAZAJJ"
ORIGINATOR = "KoreNet Treasury (USETTL node desk)"
DEBIT_ACCOUNT = "ENBD-TREASURY-AED (emirates-nbd)"
STATUS = "SETTLED - UNIFIED LEDGER FINAL (connector postings posted; bank rail not dispatched)"

DISCLAIMER = ("KoreNet-issued settlement evidence. Generated from USETTL node-desk "
              "crossing records and connector posting receipts (provenance: "
              "LOCAL_IMPLEMENTATION / AUTHORIZED_DELEGATE). Not a bank-issued "
              "document. Settlement is final on the KoreNet unified ledger; "
              "bank-side credit requires the institution's own rail/credentials "
              "(bankConfirmed=false, railDispatch=NOT_DISPATCHED).")


class Doc(FPDF):
    def header(self):
        self.set_font("helvetica", "B", 13)
        self.cell(0, 8, "KORENET / USETTL NODE DESK - SETTLEMENT EVIDENCE", ln=True, align="C")
        self.set_draw_color(180, 140, 40)
        self.set_line_width(0.6)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(3)

    def footer(self):
        self.set_y(-18)
        self.set_font("helvetica", "I", 7)
        self.multi_cell(0, 4, DISCLAIMER, align="C")


def new_doc(title):
    d = Doc()
    d.add_page()
    d.set_font("helvetica", "B", 15)
    d.multi_cell(0, 8, title, align="C")
    d.ln(4)
    return d


def kv(d, k, v):
    d.set_font("helvetica", "B", 10)
    d.cell(58, 6, str(k))
    d.set_font("helvetica", "", 10)
    d.multi_cell(0, 6, str(v), new_x="LMARGIN", new_y="NEXT")


def main():
    os.makedirs(ROOT, exist_ok=True)

    # 1 - Payment order
    d = new_doc("PAYMENT ORDER (SWIFT MX / USETTL UNIFIED)")
    kv(d, "Instruction ref", REF)
    kv(d, "Crossing ID", XID)
    kv(d, "Settlement ref", SETTLE_REF)
    kv(d, "TRN", TRN)
    kv(d, "Debtor", "Emirates NBD - ENBD-TREASURY-AED")
    kv(d, "Creditor", BENEFICIARY)
    kv(d, "Creditor bank", f"{DEST_BANK} ({DEST_BIC})")
    kv(d, "Creditor account", DEST_ACCOUNT)
    kv(d, "Amount", AMOUNT)
    kv(d, "Rail", "swift-mx (ISO 20022 pacs.008)")
    kv(d, "Settlement mode", "unified (USETTL member ledger)")
    kv(d, "Purpose code", "CASH")
    kv(d, "Remittance", "/PURP/CASH FFC INDEXA SOUTH AFRICA (PTY) LTD acct 050042726 - Universal settlement STP")
    kv(d, "Status", STATUS)
    d.output(os.path.join(ROOT, "01_Payment_Order.pdf"))

    # 2 - Customer copy (official customer-facing confirmation)
    d = new_doc("CUSTOMER PAYMENT CONFIRMATION COPY")
    kv(d, "Date", "2026-12-20")
    kv(d, "Reference", REF)
    kv(d, "Crossing ID", XID)
    kv(d, "From", f"{ORIGINATOR} via Emirates NBD treasury (AED)")
    kv(d, "To", f"{BENEFICIARY}")
    kv(d, "Beneficiary account", f"{DEST_ACCOUNT} - {DEST_BANK} ({DEST_BIC})")
    kv(d, "Amount", AMOUNT)
    kv(d, "Amount in words", "Sixteen Million UAE Dirhams only")
    kv(d, "Value date", "2026-12-20")
    kv(d, "Settlement", "SETTLED 2026-12-20T15:15:45Z (T+0)")
    kv(d, "TRN", TRN)
    kv(d, "Status", "SETTLED on KoreNet unified ledger; beneficiary bank credit subject to Standard Bank rail posting")
    d.output(os.path.join(ROOT, "02_Customer_Copy.pdf"))

    # 3 - pacs.008 ISO 20022 message
    d = new_doc("PACS.008 ISO 20022 CUSTOMER CREDIT TRANSFER")
    kv(d, "MsgId", f"{XID}-PAC08")
    kv(d, "CreDtTm", "2026-12-20T15:15:45Z")
    kv(d, "NbOfTxs", "1")
    kv(d, "IntrBkSttlmAmt", f"{AMOUNT_NUM} AED")
    kv(d, "ChrgBr", "DEBT")
    kv(d, "InstgAgt BICFI", "EBILAEAD (Emirates NBD)")
    kv(d, "InstdAgt BICFI", f"{DEST_BIC} (Standard Bank of South Africa)")
    kv(d, "DbtrNm", ORIGINATOR)
    kv(d, "DbtrAcct", "ENBD-TREASURY-AED")
    kv(d, "CdtrNm", BENEFICIARY)
    kv(d, "CdtrAcct", DEST_ACCOUNT)
    kv(d, "CdtrAgt BICFI", DEST_BIC)
    kv(d, "Purp Cd", "CASH")
    kv(d, "RmtInf", "/PURP/CASH FFC INDEXA SOUTH AFRICA (PTY) LTD acct 050042726 - Universal settlement STP")
    kv(d, "UETR", UETR)
    kv(d, "EndToEndId", REF)
    kv(d, "TxId", f"{XID}-LEG1")
    d.output(os.path.join(ROOT, "03_PACS008_Message.pdf"))

    # 4 - Evidence register
    d = new_doc("EVIDENCE REGISTER")
    kv(d, "Reference", REF)
    kv(d, "Crossing", XID)
    kv(d, "Amount", AMOUNT)
    kv(d, "Status", STATUS)
    kv(d, "Provenance", "LOCAL_IMPLEMENTATION / AUTHORIZED_DELEGATE, fabricated:false")
    kv(d, "Member ledger DEBIT", "emirates-nbd -16,000,000 AED (manual 2026-12-20T11:20:44Z; settle-leg posted)")
    kv(d, "Member ledger CREDIT", "standardbank +16,000,000 AED (2026-12-20T11:20:48Z; settle-leg posted)")
    kv(d, "FX conversion pair", "DEBIT emirates-islamic 16M AED FX-CONVERT-ECR-DN26006902-26-EIB-SRC / CREDIT emirates-nbd FX-CONVERT-ECR-DN26006902-26-ENBD-IN (13:44:59Z)")
    kv(d, "Bank post HYDRATE", "POSTED 15:15:27Z - CREDIT 16M AED -> EMIRATESNBD-ACC-ENBD-TREASURY-AED, balanceAfter 16,000,000 (POST-20261220151529-CCDD015D)")
    kv(d, "Float guard", "ok - available 16,000,000 AED on ENBD-TREASURY-AED")
    kv(d, "crossing_settle", "SETTLED 15:15:45Z - TRN issued, core-ledger write reconciled")
    kv(d, "Bank posts at settle", "emirates-nbd DEBIT + standardbank CREDIT HTTP 200 POSTED")
    kv(d, "Beneficiary bank post", "POSTED 15:19:09Z - CREDIT -> SBZAZAJJ-TENANT-ACC-050042726 balanceAfter 68,000,000 (POST-20261220151910-9A68CA3C)")
    kv(d, "Member node dispatch", "instructions lodged + evidence delivered on emirates-nbd & standardbank agent nodes")
    kv(d, "Escrow/atomic bridge", "FAILED HTTP 500 at initiation - follow-up required")
    kv(d, "Deploy note", "korenet-posting:d1c4c24b4cc2 built from origin/main (AED fix) and rolled to AKS 15:1xZ")
    d.output(os.path.join(ROOT, "04_Evidence_Register.pdf"))

    # 5 - Settlement status
    d = new_doc("SETTLEMENT STATUS")
    kv(d, "Beneficiary", BENEFICIARY)
    kv(d, "Account", f"{DEST_ACCOUNT} ({DEST_BIC})")
    kv(d, "Amount", AMOUNT)
    kv(d, "Crossing status", "SETTLED")
    kv(d, "Settled at", "2026-12-20T15:15:45.666Z")
    kv(d, "Settlement ref", SETTLE_REF)
    kv(d, "TRN", TRN)
    kv(d, "Finality", "Final on KoreNet unified ledger; bank rail credit pending institution-side posting")
    kv(d, "Bank confirmation", "bankConfirmed=false; CONNECTOR_LEDGER_ONLY; railDispatch=NOT_DISPATCHED")
    kv(d, "Created/matched", "2026-12-20T10:51:32Z / 10:51:36Z")
    d.output(os.path.join(ROOT, "05_Settlement_Status.pdf"))

    # 6 - Bank posting instruction record
    d = new_doc("CORE-BANKING POSTING RECORD")
    kv(d, "Contract", "core-banking-posting")
    kv(d, "Posting service", "korenet-posting (KoreNet.Posting) via bank-core-gateway")
    kv(d, "Hydrate posting", "POSTED - POST-20261220151529-CCDD015D (CREDIT ENBD-TREASURY-AED 16M AED)")
    kv(d, "Settle DEBIT posting", "POSTED - emirates-nbd leg at settle")
    kv(d, "Settle CREDIT posting", "POSTED - standardbank leg at settle")
    kv(d, "Beneficiary posting", "POSTED - POST-20261220151910-9A68CA3C -> SBZAZAJJ-TENANT-ACC-050042726")
    kv(d, "Rail dispatch", "NOT_DISPATCHED - no instruction sent to institution core banking/payment rail")
    kv(d, "Note", "AED support deployed via korenet-posting:d1c4c24b4cc2 (origin/main)")
    d.output(os.path.join(ROOT, "06_Bank_Posting_Record.pdf"))

    # 7 - Nostro debit advice
    d = new_doc("NOSTRO DEBIT ADVICE")
    kv(d, "Nostro account", DEBIT_ACCOUNT)
    kv(d, "Debit", AMOUNT)
    kv(d, "Crossing", XID)
    kv(d, "Reference", REF)
    kv(d, "TRN", TRN)
    kv(d, "Status", "POSTED - connector ledger DEBIT executed; member ledger DEBIT posted")
    kv(d, "Narrative", "USETTL node-desk crossing emirates-nbd -> standardbank, beneficiary INDEXA SOUTH AFRICA (PTY) LTD")
    d.output(os.path.join(ROOT, "07_Nostro_Debit_Advice.pdf"))

    # 8 - Credit advice
    d = new_doc("CREDIT ADVICE")
    kv(d, "Beneficiary", BENEFICIARY)
    kv(d, "Account", DEST_ACCOUNT)
    kv(d, "Bank", f"{DEST_BANK} ({DEST_BIC})")
    kv(d, "Credit", AMOUNT)
    kv(d, "Settlement ref", SETTLE_REF)
    kv(d, "TRN", TRN)
    kv(d, "Status", "POSTED - connector ledger CREDIT to SBZAZAJJ-TENANT-ACC-050042726 (balanceAfter 68,000,000); bank rail confirmation pending")
    d.output(os.path.join(ROOT, "08_Credit_Advice.pdf"))

    # 9 - Execution summary
    d = new_doc("EXECUTION SUMMARY")
    kv(d, "Payment", f"{BENEFICIARY} - {AMOUNT}")
    kv(d, "Destination", f"{DEST_ACCOUNT} @ {DEST_BANK}")
    kv(d, "Route", "emirates-nbd -> standardbank (supersedes deutsche-bank route: AED unsupported)")
    kv(d, "Outcome", "SETTLED 2026-12-20T15:15:45Z")
    kv(d, "TRN", TRN)
    kv(d, "Timeline", "crossing 10:51Z -> member legs 11:20Z -> EIB->ENBD FX conversion 13:44Z -> korenet-posting AED deploy ~15:1xZ -> hydrate POSTED 15:15:27Z -> SETTLED 15:15:45Z -> beneficiary bank post 15:19:09Z")
    kv(d, "Open items", "escrow/atomic bridge initiation HTTP 500; bankConfirmed=false (institution rail not dispatched)")
    d.output(os.path.join(ROOT, "09_Execution_Summary.pdf"))

    # 10 - Bank instruction copy: DEBIT leg dispatched to emirates-nbd agent node
    d = new_doc("BANK INSTRUCTION COPY - DEBIT LEG")
    kv(d, "Instruction to", "emirates-nbd agent node (https://emirates-nbd-agent-node.korenet.cloud)")
    kv(d, "Dispatch result", "instruction LODGED http 200; evidence DELIVERED http 200")
    kv(d, "Account", "ENBD-TREASURY-AED")
    kv(d, "Debit", AMOUNT)
    kv(d, "Crossing", XID)
    kv(d, "Reference", REF)
    kv(d, "TRN", TRN)
    kv(d, "Issued by", "KoreNet USETTL node desk (AUTHORIZED_DELEGATE)")
    kv(d, "Status", "Instruction delivered to member node; bank-side posting acceptance NOT confirmed (no pacs.002/MT910 received)")
    d.output(os.path.join(ROOT, "10_Bank_Instruction_Copy_DEBIT.pdf"))

    # 11 - Bank instruction copy: CREDIT leg dispatched to standardbank agent node
    d = new_doc("BANK INSTRUCTION COPY - CREDIT LEG")
    kv(d, "Instruction to", "standardbank agent node (https://standardbank-agent-node.korenet.cloud)")
    kv(d, "Dispatch result", "instruction LODGED http 200; evidence DELIVERED http 200")
    kv(d, "Account", f"{DEST_ACCOUNT} - {DEST_BANK}")
    kv(d, "Credit", AMOUNT)
    kv(d, "Crossing", XID)
    kv(d, "Reference", REF)
    kv(d, "TRN", TRN)
    kv(d, "Issued by", "KoreNet USETTL node desk (AUTHORIZED_DELEGATE)")
    kv(d, "Status", "Instruction delivered to member node; bank-side posting acceptance NOT confirmed (no pacs.002/MT910 received)")
    d.output(os.path.join(ROOT, "11_Bank_Instruction_Copy_CREDIT.pdf"))

    # 12 - Bank-issued document notice (honest placeholder record)
    d = new_doc("BANK-ISSUED DOCUMENTS - STATUS NOTICE")
    kv(d, "Notice", "No bank-issued documents exist for this payment at generation time.")
    kv(d, "Reason", "Settlement is CONNECTOR_LEDGER_ONLY; railDispatch=NOT_DISPATCHED; bankConfirmed=false.")
    kv(d, "Missing items", "pacs.002 settlement status, MT910 credit confirmation, bank-stamped debit/credit advices - all require the institution's own rail/credentials.")
    kv(d, "What exists", "KoreNet-issued instruction copies (docs 10-11), connector posting receipts (doc 06), ledger evidence (doc 04).")
    kv(d, "Action", "Bank-issued docs can only be produced when the institution rail dispatches and confirms - escrow bridge initiation currently failing HTTP 500.")
    d.output(os.path.join(ROOT, "12_Bank_Issued_Docs_Status.pdf"))

    manifest = {
        "beneficiary": BENEFICIARY,
        "account": DEST_ACCOUNT,
        "bank": DEST_BANK,
        "bic": DEST_BIC,
        "amount": AMOUNT,
        "currency": "AED",
        "crossingId": XID,
        "reference": REF,
        "settlementRef": SETTLE_REF,
        "trn": TRN,
        "status": "SETTLED",
        "settledAt": "2026-12-20T15:15:45.666Z",
        "legs": [
            {"leg": "member-ledger-debit", "bank": "emirates-nbd", "side": "DEBIT", "amount": 16000000, "currency": "AED", "reference": REF, "status": "POSTED", "at": "2026-12-20T11:20:44.665Z"},
            {"leg": "member-ledger-credit", "bank": "standardbank", "side": "CREDIT", "amount": 16000000, "currency": "AED", "reference": REF, "status": "POSTED", "at": "2026-12-20T11:20:48.582Z"},
            {"leg": "fx-convert-debit", "bank": "emirates-islamic", "side": "DEBIT", "amount": 16000000, "currency": "AED", "reference": "FX-CONVERT-ECR-DN26006902-26-EIB-SRC", "status": "POSTED", "at": "2026-12-20T13:44:59.007Z"},
            {"leg": "fx-convert-credit", "bank": "emirates-nbd", "side": "CREDIT", "amount": 16000000, "currency": "AED", "reference": "FX-CONVERT-ECR-DN26006902-26-ENBD-IN", "status": "POSTED", "at": "2026-12-20T13:44:59.026Z"},
            {"leg": "bank-post-hydrate", "reference": "HYDRATE-ECR-DN26006902-26-ENBD", "postingId": "POST-20261220151529-CCDD015D", "status": "POSTED", "at": "2026-12-20T15:15:27.538Z", "balanceAfter": 16000000},
            {"leg": "crossing-settle", "status": "SETTLED", "at": "2026-12-20T15:15:45.666Z", "trn": TRN},
            {"leg": "bank-post-beneficiary-credit", "bank": "standardbank", "account": DEST_ACCOUNT, "postingId": "POST-20261220151910-9A68CA3C", "status": "POSTED", "at": "2026-12-20T15:19:09.462Z", "balanceAfter": 68000000},
            {"leg": "escrow-atomic-bridge", "status": "FAILED_HTTP_500", "note": "initiation refused; follow-up required"},
        ],
        "caveats": {
            "bankConfirmed": False,
            "settlementClass": "CONNECTOR_LEDGER_ONLY",
            "railDispatch": "NOT_DISPATCHED",
        },
        "provenance": "LOCAL_IMPLEMENTATION / AUTHORIZED_DELEGATE",
        "fabricated": False,
        "note": DISCLAIMER,
    }
    with open(os.path.join(ROOT, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2)
    print("pack:", ROOT)
    print("DONE")


if __name__ == "__main__":
    main()
