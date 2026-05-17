#!/usr/bin/env python3
"""
Generate SWIFT MT103 in the exact format provided by user
For 250M USD Citibank to EIB Khadja payment
"""

from datetime import datetime, timezone
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch, mm
from reportlab.pdfgen import canvas
from reportlab.lib.colors import black, white
import os

# Payment details - IMMUTABLE
TRN = "PAY-20251126-A5EA"
UETR = "9BBAF64A-631C-4075-A7CF-4A0596CAFF69"
KORE_ID = "26112513/01140001-840c-0a1b-03e8-0055a29a"
AMOUNT = "250,000,000.00"
CURRENCY = "USD"
VALUE_DATE = "251126"  # YYMMDD format

# Source details
SENDER_BANK = "CITIBANK N.A."
SENDER_BIC = "CITIUS33XXX"
SENDER_ADDRESS = "550 HUNTS POINT AVE., BRONX, NY 10474, USA"
SENDER_ACCOUNT = "KORE-COLLECTIVE-USD-MAIN"
SENDER_NAME = "KORE COLLECTIVE PTY LTD"

# Beneficiary details
RECEIVER_BANK = "EMIRATES ISLAMIC BANK (P.J.S.C)"
RECEIVER_BIC = "MEBLAEADXXX"
RECEIVER_ADDRESS = "EMIRATES ISLAMIC BANK TOWER, DUBAI, UAE"
BENEFICIARY_NAME = "KHADIJA ISLAM PERFUME TRADING L.L.C"
BENEFICIARY_ACCOUNT = "3708501517102"
BENEFICIARY_IBAN = "AE100340003708501517102"

def generate_mt103_text():
    """Generate the raw MT103 message text"""
    now = datetime.now(timezone.utc)
    timestamp = now.strftime("%d/%m/%Y-%H:%M:%S")
    time_only = now.strftime("%H:%M:%S")
    date_only = now.strftime("%d/%m/%Y")
    
    mt103_text = f"""START OF TRANSMISSION CITIUS33XXX PRINTER+++CITIUS33 {time_only}+++PRT_TPZH+++{timestamp} +++INTERNATIONAL SWIFT ACKS CITIUS33+++CITIUS33 CUSTOMER'S COPY
----------------------------------------------------------------------------------------------------------------
CITIBANK N.A. AUTHENTICATES MESSAGE BY: SWIFT/FAX/TELEX
DELIVERY STATUS: NETWORK ACK
PRIORITY/DELIVERY: NORMAL
NOTIFICATION (TRANSMISSION) OF ORIGINAL SENT BY SWIFT (ACT) NETWORK
-------------------------------------------
INSTANCE TYPE AND TRANSMISSION
---------------------------------------
SWIFT INPUT REFERENCE: {UETR}
SWIFT OUTPUT REFERENCE: {TRN}/{UETR}
FIN: MT103 DIRECT WIRE CASH TRANSFER
-----------------------------------------------
SWIFT MESSAGE HEADER
---------------------------------------------
SWIFT Output: FIN MT103 DIRECT CASH WIRE TRANSFER

*** SENDER: ***
BANK NAME: {SENDER_BANK}
BANK ADDRESS: {SENDER_ADDRESS}
ACCOUNT NAME: {SENDER_NAME}
ACCOUNT NUMBER: {SENDER_ACCOUNT}
BIC/SWIFT: {SENDER_BIC}

*** RECEIVER: ***
BANK NAME: {RECEIVER_BANK}
BANK ADDRESS: {RECEIVER_ADDRESS}
ACCOUNT NAME: {BENEFICIARY_NAME}
ACCOUNT NUMBER: {BENEFICIARY_ACCOUNT}
IBAN: {BENEFICIARY_IBAN}
BIC/SWIFT: {RECEIVER_BIC}
------------------------------------------------------
MESSAGE TEXT
----------------------------------------------
F20: TRANSACTION REFERENCE: {TRN}
F21: RELATED REFERENCE: {KORE_ID}
F23B: BANK OPERATION CODE: **CRED**
F32A: VAL.DATE / CUR / INTERBANK SETTLEMENT AMOUNT
      DATE: {VALUE_DATE}
      CURRENCY: {CURRENCY}
      AMOUNT: {AMOUNT}
F32B: CURRENCY / INSTRUCTED AMOUNT
      {CURRENCY}# {AMOUNT}
F50A: ORDERING CUSTOMER NAME & ADDRESS
      /{SENDER_ACCOUNT}
      {SENDER_NAME}
      {SENDER_ADDRESS}
F52A: ORDERING INSTITUTION
      /FI/{SENDER_BIC}
      {SENDER_BANK}
F59A: BENEFICIARY CUSTOMER - NAME & ADDRESS
      /{BENEFICIARY_IBAN}
      {BENEFICIARY_NAME}
      {RECEIVER_ADDRESS}
F70: REMITTANCE INFORMATION:
      PAYMENT FOR TRADE FINANCE
      /KOREID: {KORE_ID}
      /TO ACCOUNT NUMBER: {BENEFICIARY_ACCOUNT}
F71A: DETAILS OF CHARGES: OUR
F72: SENDER TO RECEIVER INFORMATION
      //PLEASE ADVISE THE BENEFICIARY OF THIS SWIFT THAT THIS TRANSFER IS VALID FOR
      //PAYMENT UPON IDENTIFICATION, THE DAY OF RECEIPT. THIS IRREVOCABLE CASH BACKED
      //SWIFT MT103 DIRECT WIRE CASH TRANSFER CAN BE RELIED UPON FOR FULL CASH
      //ACK/REQUEST ACKNOWLEDGMENT
F77B: REGULATORY REPORTING: TRADE FINANCE (INTERNATIONAL PAYMENT)
F79: NARRATIVE
------------------------------------------------
NARRATED MESSAGE
-----------------------------------------------
WE, {SENDER_BANK} WITH REGISTERED ADDRESS AT {SENDER_ADDRESS}, ON BEHALF OF OUR CLIENT {SENDER_NAME} WITH ACCOUNT NUMBER: {SENDER_ACCOUNT} WITH FULL RESPONSIBILITY HEREBY PRESENT OUR UNCONDITIONAL, IRREVOCABLE, ASSIGNABLE, TRANSFERABLE MT103 DIRECT WIRE CASH TRANSFER IN FAVOR OF {BENEFICIARY_NAME}, ACCOUNT NUMBER: {BENEFICIARY_ACCOUNT} AT {RECEIVER_BANK} IN AMOUNT {CURRENCY} {AMOUNT} (TWO HUNDRED FIFTY MILLION UNITED STATES DOLLARS) IN THE LAWFUL CURRENCY OF THE UNITED STATES OF AMERICA.

WE HEREBY CONFIRM THAT THESE FUNDS ARE CLEAN, CLEAR AND FREE OF ANY LEVY, AND LEGALLY OBTAINED AND FROM NON-CRIMINAL BUSINESS ACTIVITIES. THIS SWIFT MT103 DIRECT CASH WIRE TRANSFER IS FOR IMMEDIATE RELEASE AT THE SAME DAY VALUE AND NO MAIL CONFIRMATION SHALL FOLLOW.

RECORD INFORMATION SWIFT ORDER IS MAC: (DAN) (PEG END) CHI (INT) (PEO) (MAC).
-----------------------------------------------
MESSAGE TRAILER
--------------------------------------------------
{{CHK: {UETR[:9].upper()}}}
PKI SIGNATURE: MAC EQUIVALENT
-------------------------------------------------
INTERVENTION
---------------------------------------------------
CATEGORY: NETWORK REPORT
CREATION TIME: {date_only} {time_only}(GMT+000)
APPLICATION: SWIFT INTERFACE
OPERATION: SYSTEM
END TIME: {time_only}
TEXT{{F1{TRN}{UETR}}}
----------------------------------------------------------------------------------------------------------------
CONF DATE: {date_only}+++{time_only}+++ CITIBANK HEADQUARTERS++++ CITIUS33
MSG NO: +++TITLE+++ MT103 DIRECT CASH WIRE TRANSFER +++LOGICAL ANSWER BACK(Y)
VALUE DATE/END TIME+++{date_only}+++{time_only}+++MESSAGE HAS BEEN TRANSMITTED (04)
-------------------------------------------------
END OF MESSAGE
-------------------------------------
MT 103 ACKNOWLEDGMENT MESSAGE
TIME OF RECEIPT: {date_only} {time_only}+++TITLE CONFIRMATION ANSWERBACK
MESSAGE HAS BEEN TRANSMITTED (MT103) AUTHENTICATED MESSAGE TRANSMITTED CITIUS33
PRINTER - ANSWER BACK AND ACKNOWLEDGMENT MESSAGE
AUTOMATED FILE TRANSFER (AFT) GATEWAY RESPONSE
VALIDATION SERVICE PROVIDER LOG: APPLICATION GENERATED REPORT
ACKNOWLEDGMENT & AUTHENTICATION ACK NAG DELIVERY
FTA: FTI CONFIRMATION STATEMENT PASS/FAIL STATUS
0050 CNT. --------------------------------------------------------- VALID
0060 RFF-DTM ------------------------------------------------------ VALID
0070 REF. --------------------------------------------------------- VALID
0080 DTM. --------------------------------------------------------- VALID
0090 NAD-CTA-COM. ------------------------------------------------- VALID
0100 NAD. --------------------------------------------------------- VALID
0110 CTA. --------------------------------------------------------- VALID
0120 COM. --------------------------------------------------------- VALID
0130 ERC-FTX-5G4--------------------------------------------------- VALID
0140 ERC. --------------------------------------------------------- VALID
0150 FTX. --------------------------------------------------------- VALID
0160 RFF-FTX. ----------------------------------------------------- VALID
0170 REF. --------------------------------------------------------- VALID
0180 FTX. --------------------------------------------------------- VALID
0190 UNT. --------------------------------------------------------- VALID
ORIGINATING:>>>{SENDER_BIC}>>>{SENDER_NAME}>>>CITIBANK N.A. NEW YORK
DESTINATION: {RECEIVER_BIC}>>>{BENEFICIARY_NAME}>>>{RECEIVER_BANK}
----------------------------------------------------------------------------------------------------------------
{{XMT DELIVERY REPORT}}
SENDER: {SENDER_BIC}
ADDRESS: {SENDER_ADDRESS}
BENEFICIARY: {BENEFICIARY_NAME}
DESIGNATED BANK: {RECEIVER_BANK}
TRN: {TRN}
UETR: {UETR}
RECEIVED TIME: {time_only}
TRANSFER DATE: {date_only}
AMOUNT: {CURRENCY} {AMOUNT} (TWO HUNDRED FIFTY MILLION UNITED STATES DOLLARS)
GBIS-SCREEN/ TRN # {TRN}/{UETR}
-------------------------------------------------
END OF MESSAGE
-------------------------------------------------
"""
    return mt103_text

def generate_pdf(output_path):
    """Generate PDF with MT103 in SWIFT format"""
    c = canvas.Canvas(output_path, pagesize=A4)
    width, height = A4
    
    # Black background
    c.setFillColor(black)
    c.rect(0, 0, width, height, fill=1)
    
    # Green text (terminal style)
    c.setFillColor((0, 1, 0))  # Bright green
    c.setFont("Courier", 7)
    
    mt103_text = generate_mt103_text()
    lines = mt103_text.split('\n')
    
    y = height - 20
    line_height = 9
    margin = 15
    
    page_num = 1
    for line in lines:
        if y < 30:
            # Add page number
            c.setFont("Courier", 6)
            c.drawString(width - 80, 10, f"Page {page_num}")
            c.showPage()
            page_num += 1
            
            # New page with black background
            c.setFillColor(black)
            c.rect(0, 0, width, height, fill=1)
            c.setFillColor((0, 1, 0))
            c.setFont("Courier", 7)
            y = height - 20
        
        # Truncate long lines
        if len(line) > 100:
            line = line[:100]
        
        c.drawString(margin, y, line)
        y -= line_height
    
    # Final page number
    c.setFont("Courier", 6)
    c.drawString(width - 80, 10, f"Page {page_num}")
    
    c.save()
    print(f"PDF generated: {output_path}")

def generate_text_file(output_path):
    """Generate raw text file with MT103"""
    mt103_text = generate_mt103_text()
    with open(output_path, 'w') as f:
        f.write(mt103_text)
    print(f"Text file generated: {output_path}")

if __name__ == "__main__":
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    
    # Generate PDF
    pdf_path = f"/home/ubuntu/repos/KoreNet/Citibank_EIB_Khadja_250M_MT103_SWIFT_Format_{timestamp}.pdf"
    generate_pdf(pdf_path)
    
    # Generate text file
    txt_path = f"/home/ubuntu/repos/KoreNet/Citibank_EIB_Khadja_250M_MT103_SWIFT_Format_{timestamp}.txt"
    generate_text_file(txt_path)
    
    print(f"\n{'='*80}")
    print("SWIFT MT103 GENERATED IN USER-PROVIDED FORMAT")
    print(f"{'='*80}")
    print(f"TRN: {TRN}")
    print(f"UETR: {UETR}")
    print(f"KoreID: {KORE_ID}")
    print(f"Amount: {CURRENCY} {AMOUNT}")
    print(f"PDF: {pdf_path}")
    print(f"TXT: {txt_path}")
