"""MT799 format-test specimen — Investec -> BRNRFIM.

Replicates the layout of the Barclays->BNI MT799 pre-advice printer output,
re-originated from INVESTEC BANK LIMITED (IVESZAJJXXX). Transmission
artifacts (MIR/MOR/ACK/CHK/PKI) are fresh test values — never copies of a
real delivery. Document is marked UAT/SPECIMEN, non-operative.
"""
import textwrap
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

OUT_DIR = r"C:\Code\KoreNetFinal\KoreNet\deliverables\mt799-format-test-20261021"
TXT = OUT_DIR + r"\PRE_ADVICE_MT799_IVESXXX_BRNRFIM_JSN_BA48693709024368_TEST.txt"
PDF = OUT_DIR + r"\PRE_ADVICE_MT799_IVESXXX_BRNRFIM_JSN_BA48693709024368_TEST.pdf"

NARRATIVE = textwrap.wrap(
    "WE, INVESTEC BANK LIMITED LOCATED AT 100 GRAYSTON DRIVE, SANDTON 2196, "
    "SOUTH AFRICA, AT THIS MOMENT CONFIRM WITH FULL BANK RESPONSIBILITY, UNDER "
    "THE REQUEST OF AND ON BEHALF OF ALLIANCE GLOBAL BANCO LTD , THAT WE ARE "
    "READY, WILLING AND ABLE TO ISSUE AN UNCONDITIONAL, IRREVOCABLE, "
    "TRANSFERABLE, AND ASSIGNABLE, CALLABLE, CASH BACKED STANDBY LETTER OF "
    "CREDIT (SBLC) OF ICC 600 FORMAT, IN FAVOUR OF PT. JALINAN SAHABAT "
    "NUSANTARA IN THE TOTAL AMOUNT OF EURO TWO HUNDRED AND FIFTY MILLION "
    "(EURO 250,000,000.00) IN THE LAWFUL CURRENCY OF THE EUROPEAN UNION WITH "
    "MATURITY DATE OF ONE YEAR AND ONE DAY FROM ISSUANCE DATE. IT SHALL BE "
    "TRANSMITTED VIA SWIFT MT-760 WITHIN 48 BANK HOURS UPON RECEIVING THE "
    "ELECTRONIC ANSWER ON MT-799 CONFIRMATION OF READINESS ON BEHALF OF YOUR "
    "CLIENT. PLEASE CONFIRM YOU ARE READY WILLING AND ABLE TO RECEIVE VIA "
    "SWIFT OUR MT-760 INTO YOUR CLIENT'S ABOVE- LISTED ACCOUNT AND FUND OUR "
    "CASH-BACKED, ASSIGNABLE, TRANSFERABLE, UNCONDITIONAL AND CALLABLE "
    "STANDBY LETTER OF CREDIT IN FULL ACCORDANCE WITH THE AGREEMENT BEARING "
    "TRANSACTION CODE BA48693709024368. THIS SWIFT MESSAGE IS VERIFIABLE ON "
    "A NORMAL BANK-TO-BANK BASIS WITH FULL BANKING RESPONSIBILITY UPON "
    "RECEIPT OF CLEARANCE FROM OUR CLIENT. THERE WILL BE NO LIENS AND "
    "ENCUMBRANCES ON THIS INSTRUMENT, WHICH SHALL BE DELIVERED AND AVAILED "
    "VIA MT760 AND EXACT STANDBY LETTER OF CREDIT (SBLC).",
    width=110,
)
NARRATIVE2 = textwrap.wrap(
    "THIS PRE-ADVICE IS VALID FOR FOUR (4) INTERNATIONAL BANKING DAYS ONLY "
    "AS AN OPERATIVE INSTRUMENT; NO MAIL CONFIRMATION WILL FOLLOW. ALL "
    "CHARGES ARE FOR THE ACCOUNT OF APPLICANT.",
    width=110,
)

L = []
L.append("  ")
L.append("*** UAT FORMAT SPECIMEN - NOT A SWIFT TRANSMISSION - NON-OPERATIVE ***")
L.append("21/10/2026 09:47:59 ")
L.append(" INVESTEC BANK LIMITED PRINTER WEDNESDAY 21 OCTOBER, 2026")
L.append("----------------------------------------------INSTANCE TYPE AND TRANSMISSION-------------------------------")
L.append("*** PRIORITY: NORMAL")
L.append("*** LOCALSWIFTACKS")
L.append(": 0-209001661")
L.append("*** MESSAGE INPUT REFERENCE")
L.append(": 20261021 0947 IVESZAJJXXX 2947341796")
L.append("*** MESSAGE OUTPUT REFERENCE")
L.append(": 20261021 0947 BRNRFIM1XXX 653655645")
L.append("-------------------------------------------------------MESSAGE HEADER--------------------------------------")
L.append("*** SWIFT OUTPUT: MT 799 PRE-ADVISE")
L.append("*** SENDER BANK NAME ")
L.append(": INVESTEC BANK LIMITED")
L.append("*** BANK ADDRESS ")
L.append(": 100 GRAYSTON DRIVE, SANDTON 2196, SOUTH AFRICA")
L.append("*** ACCOUNT NAME ")
L.append(": ALLIANCE GLOBAL BANCO LTD")
L.append("*** ACCOUNT NUMBER ")
L.append(": ZA00IVES50023258486000")
L.append("*** SWIFT CODE ")
L.append(": IVESZAJJXXX")
L.append("TO:")
L.append("*** BANK NAME ")
L.append(": <RECEIVER BANK NAME - BRNRFIM - TO CONFIRM>")
L.append("*** BANK ADDRESS ")
L.append(": <RECEIVER BANK ADDRESS - TO CONFIRM> ")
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
L.append(": UAT FORMAT TEST - NOT TRANSMITTED")
L.append("*** FACE VALUE ")
L.append(": EUR 250,000,000.00")
L.append("---------------------------------------------------MESSAGE TEXT--------------------------------------------")
L.append(":20: TRANSACTION REFERENCE NUMBER: BA48693709024368")
L.append(":79: NARRATIVE")
L.extend(NARRATIVE)
L.extend(NARRATIVE2)
L.append("FOR AND BEHALF OF INVESTEC BANK LIMITED, 100 GRAYSTON DRIVE, SANDTON 2196, SOUTH AFRICA.")
L.append("AUTHORIZED OFFICER")
L.append("MR. FANI TITI, GROUP CHIEF EXECUTIVE")
L.append("MR. NISHLAN SAMUJH, GROUP FINANCE DIRECTOR")
L.append("-------------------------------------------------------MESSAGE TRAILER------------------------------------")
L.append("CHK: 463647940")
L.append("PKI-SIGNATURE: 1098718312")
L.append("TRACKING CODE: 9A9811CDF0")
L.append("APPLICATION: SWIFT INTERFACE")
L.append("OPERATOR: OPERATOR")
L.append("TEXT: {1:F01IVESZAJJXXX1322846554}{2:I799BRNRFIM1XXXN1}")
L.append("ACK DELIVERY REPORT NO.: 1548567755")
L.append("CONFIRMED ACK: 2486937091")
L.append("HTML GENERATED [OK]")
L.append("*** SWIFT OUTPUT MESSAGE REPORT ***")
L.append("----------------------------------------------------------------------------------------------------------")
L.append("*** END OF MESSAGE")
L.append("ACKNOWLEDGEMENT RECEIPT: BRNRFIM1XXX")
L.append("==========================================================================================================")
L.append("SENDER:  INVESTEC BANK LIMITED, 100 GRAYSTON DRIVE, SANDTON 2196, SOUTH AFRICA")
L.append("//***CONFIRM/INSTRUMENT***//MT799 MESSAGE")
L.append("..........................................................................................................")
L.append("BENEFICIRY: PT. JALINAN SAHABAT NUSANTARA")
L.append("..........................................................................................................")
L.append("TRANSACTON REFERENCE NUMBER: BA48693709024368")
L.append("..........................................................................................................")
L.append("RECEIVER BANK: PT. JALINAN SAHABAT NUSANTARA")
L.append("..........................................................................................................")
L.append("BIC CODE: BRNRFIM1XXX")
L.append("..........................................................................................................")
L.append("TRANSFER DATE: 21/10/2026")
L.append("..........................................................................................................")
L.append("=======================================================================================================")
L.append("*** UAT FORMAT SPECIMEN - NOT A SWIFT TRANSMISSION - NON-OPERATIVE ***")
L.append("PRINTER QUEUE A: SN BY: TIME OF RECEIPT: 21/10/2026 T 09:47:59 PRT_TPZH")

with open(TXT, "w", encoding="utf-8") as f:
    f.write("\n".join(L) + "\n")

c = canvas.Canvas(PDF, pagesize=A4)
w, h = A4
c.setFont("Courier", 6.8)
y = h - 12 * mm
for line in L:
    c.drawString(8 * mm, y, line)
    y -= 8.2
c.save()
print("wrote:", TXT)
print("wrote:", PDF)
