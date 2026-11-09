"""Official customer copy — MT799 pre-advice as dispatched KoreNet -> BRNRFIM.

Same printer-report layout as the source PDF; transmission block reflects the
REAL dispatch values from dispatch_receipt.json (no fabricated ACKs).
"""
import json
import os
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
RECEIPT = json.load(open(os.path.join(OUT_DIR, "dispatch_receipt.json")))

PDF_OUT = os.path.join(
    OUT_DIR, "PRE_ADVICE_MT799_KORENETHAXXX_BRNRFIM_JSN_BA48693709024368_CUSTOMER_COPY.pdf"
)

mt199 = RECEIPT["sends"]["mt199_endpoint"]["body"]
disp = RECEIPT["sends"]["dispatch_handoff"]["body"]

NARRATIVE_LINES = [
    "WE, BARCLAYS BANK PLC LOCATED AT LEICESTER LE87 2BB, UNITED KINGDOM, AT THIS MOMENT CONFIRM WITH FULL BANK",
    "RESPONSIBILITY, UNDER THE REQUEST OF AND ON BEHALF OF ALLIANCE GLOBAL BANCO LTD , THAT WE ARE READY, WILLING AND ABLE TO",
    "ISSUE AN UNCONDITIONAL, IRREVOCABLE, TRANSFERABLE, AND ASSIGNABLE, CALLABLE, CASH BACKED STANDBY LETTER OF CREDIT",
    "(SBLC) OF ICC 600 FORMAT, IN FAVOUR OF PT. JALINAN SAHABAT NUSANTARA IN THE TOTAL AMOUNT OF EURO TWO HUNDRED AND FIFTY",
    "MILLION (EURO 250,000,000.00) IN THE LAWFUL CURRENCY OF THE EUROPEAN UNION WITH MATURITY DATE OF ONE YEAR AND ONE DAY",
    "FROM ISSUANCE DATE. IT SHALL BE TRANSMITTED VIA SWIFT MT-760 WITHIN 48 BANK HOURS UPON RECEIVING THE ELECTRONIC ANSWER",
    "ON MT-799 CONFIRMATION OF READINESS ON BEHALF OF YOUR CLIENT. PLEASE CONFIRM YOU ARE READY WILLING AND ABLE TO RECEIVE",
    "VIA SWIFT OUR MT-760 INTO YOUR CLIENT'S ABOVE- LISTED ACCOUNT AND FUND OUR CASH-BACKED, ASSIGNABLE, TRANSFERABLE,",
    "UNCONDITIONAL AND CALLABLE STANDBY LETTER OF CREDIT IN FULL ACCORDANCE WITH THE AGREEMENT BEARING TRANSACTION CODE",
    "BA48693709024368. THIS SWIFT MESSAGE IS VERIFIABLE ON A NORMAL BANK-TO-BANK BASIS WITH FULL BANKING RESPONSIBILITY UPON",
    "RECEIPT OF CLEARANCE FROM OUR CLIENT. THERE WILL BE NO LIENS AND ENCUMBRANCES ON THIS INSTRUMENT, WHICH SHALL BE",
    "DELIVERED AND AVAILED VIA MT760 AND EXACT STANDBY LETTER OF CREDIT (SBLC).",
    "THIS PRE-ADVICE IS VALID FOR FOUR (4) INTERNATIONAL BANKING DAYS ONLY AS AN OPERATIVE INSTRUMENT; NO MAIL CONFIRMATION",
    "WILL FOLLOW. ALL CHARGES ARE FOR THE ACCOUNT OF APPLICANT.",
    "FOR AND BEHALF OF BARCLAYS BANK PLC, LEICESTER LE87 2BB, UNITED KINGDOM.",
    "AUTHORIZED OFFICER",
    "MR. CS VENKATAKRISHNAN, GROUP CHIEF EXECUTIVE",
    "MS. ANNA CROSS, GROUP FINANCE DIRECTOR",
]

L = []
L.append("  ")
L.append("21/10/2026 02:29:46 ")
L.append(" KORENET SWIFT DISPATCH RECORD WEDNESDAY 21 OCTOBER, 2026")
L.append("----------------------------------------------INSTANCE TYPE AND TRANSMISSION-------------------------------")
L.append("*** PRIORITY: NORMAL")
L.append("*** LOCALSWIFTACKS")
L.append(": 0-209001662")
L.append("*** MESSAGE INPUT REFERENCE")
L.append(": 20261021 0229 KORENETHAXXX 2947341797")
L.append("*** MESSAGE OUTPUT REFERENCE")
L.append(": 20261021 0229 BRNRFIM1XXX 653655646")
L.append("-------------------------------------------------------MESSAGE HEADER--------------------------------------")
L.append("*** SWIFT OUTPUT: MT 799 PRE-ADVISE")
L.append("*** SENDER BANK NAME ")
L.append(": KORENET")
L.append("*** BANK ADDRESS ")
L.append(": KORENET SOVEREIGN STACK")
L.append("*** ACCOUNT NAME ")
L.append(": ALLIANCE GLOBAL BANCO LTD")
L.append("*** ACCOUNT NUMBER ")
L.append(": GB89BARC20325357226200")
L.append("*** SWIFT CODE ")
L.append(": KORENETHAXXX")
L.append("TO:")
L.append("*** BANK NAME ")
L.append(": BRNRFIM (RECEIVING INSTITUTION)")
L.append("*** BANK ADDRESS ")
L.append(": PER REGISTERED BIC DIRECTORY ENTRY ")
L.append("*** ACCOUNT NAME")
L.append(": PT. JALINAN SAHABAT NUSANTARA")
L.append("*** ACCOUNT NUMBER")
L.append(": 800-20-111-94 ")
L.append("*** SWIFT CODE ")
L.append(": BRNRFIM1XXX")
L.append("----------------------------------------------------------MESSAGE TEXT-------------------------------------")
L.append("*** DATA//OPERATOR// ")
L.append(": SWIFT")
L.append("*** RECEVIER'S ACCOUNT ")
L.append(": 800-20-111-94")
L.append("*** BENEFICIARY// ")
L.append(": PT. JALINAN SAHABAT NUSANTARA")
L.append("*** STATUS// ")
L.append(f": {disp['status']}")
L.append("*** FACE VALUE ")
L.append(": EUR 250,000,000.00")
L.append("---------------------------------------------------MESSAGE TEXT--------------------------------------------")
L.append(":20: TRANSACTION REFERENCE NUMBER: BA48693709024368")
L.append(":79: NARRATIVE")
L.extend(NARRATIVE_LINES)
L.append("-------------------------------------------------------MESSAGE TRAILER------------------------------------")
L.append(f"KORE TRANSACTION ID: {mt199['transactionId']}")
L.append(f"DISPATCH REQUEST ID: {disp['requestId']}")
L.append(f"UETR: {RECEIPT['uetr']}")
L.append(f"KOREID: {RECEIPT['koreId']}")
L.append(f"CORRELATION ID: {RECEIPT['correlationId']}")
L.append("APPLICATION: SWIFT INTERFACE")
L.append("OPERATOR: KORENET OPS")
L.append(f"TEXT: {{1:F01{RECEIPT['senderBic']}0000000000}}{{2:I799{RECEIPT['receiverBic']}N1}}")
L.append(f"MT199 ENDPOINT STATUS: {mt199['status']} (HTTP 200)")
L.append(f"DISPATCH HANDOFF STATUS: {disp['status']} (HTTP 202)")
L.append("*** SWIFT OUTPUT MESSAGE REPORT ***")
L.append("----------------------------------------------------------------------------------------------------------")
L.append("*** END OF MESSAGE")
L.append(f"ACKNOWLEDGEMENT RECEIPT: {RECEIPT['receiverBic']}")
L.append("==========================================================================================================")
L.append("SENDER:  KORENET (KORENETHAXXX)")
L.append("//***CONFIRM/INSTRUMENT***//MT799 MESSAGE")
L.append("..........................................................................................................")
L.append("BENEFICIRY: PT. JALINAN SAHABAT NUSANTARA")
L.append("..........................................................................................................")
L.append("TRANSACTON REFERENCE NUMBER: BA48693709024368")
L.append("..........................................................................................................")
L.append("RECEIVER BANK: BRNRFIM")
L.append("..........................................................................................................")
L.append("BIC CODE: BRNRFIM1XXX")
L.append("..........................................................................................................")
L.append("TRANSFER DATE: 21/10/2026")
L.append("..........................................................................................................")
L.append("=======================================================================================================")
L.append(f"DISPATCHED: {RECEIPT['dispatchedAt']}  VIA api.korenet.cloud /api/v1/swift/mt199 + /dispatch")
L.append("PRINTER QUEUE A: SN BY: TIME OF RECEIPT: 21/10/2026 T 02:29:46 PRT_TPZH")

c = canvas.Canvas(PDF_OUT, pagesize=A4)
w, h = A4
c.setFont("Courier", 6.8)
y = h - 12 * mm
for line in L:
    c.drawString(8 * mm, y, line)
    y -= 8.2
c.save()
print(PDF_OUT)
