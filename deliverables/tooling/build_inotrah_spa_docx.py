"""Word version of the INOTRAH <-> Kore Collective gold SPA (contract
INOTRAH2017/1820/26) re-valued to ZAR 846,568,968.85 for signature by
INOTRAH (Innovators and Trailblazers Holdings (Pty) Ltd).

Mirrors DOC-20260714-WA0011..pdf structure: parties, scope, commodity
specs, execution modality, banking coordinates, delivery docs, payment,
law, confidentiality, covenants, misc, force majeure, signatories, IMFPA,
signature blocks, annexures, EDT.
"""

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, Cm
from pathlib import Path

OUT = Path(r"C:\Users\BryanMaiden\KoreNet-main\deliverables\inotrah")
OUT.mkdir(parents=True, exist_ok=True)
DEST = OUT / "SPA_INOTRAH2017-1820-26_KORE_ZAR846568968-85.docx"

doc = Document()
st = doc.styles["Normal"]
st.font.name = "Calibri"
st.font.size = Pt(10.5)
for s in doc.sections:
    s.left_margin = s.right_margin = Cm(2.2)


def h(text, size=13):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(size)
    return p


def p(text="", bold=False, italic=False):
    par = doc.add_paragraph()
    r = par.add_run(text)
    r.bold = bold
    r.italic = italic
    return par


def initials():
    par = doc.add_paragraph()
    par.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r = par.add_run("Seller Initial ________   Buyer Initial ________")
    r.font.size = Pt(8)


def kv_table(rows):
    t = doc.add_table(rows=len(rows), cols=2)
    t.style = "Table Grid"
    for i, (k, v) in enumerate(rows):
        c0, c1 = t.rows[i].cells
        c0.paragraphs[0].add_run(k).bold = True
        c1.paragraphs[0].add_run(v)
    doc.add_paragraph()


initials()
p("Contract Number: INOTRAH2017/1820/26-B", bold=True)
p("Seller Code: 09140726-001   |   Buyer Code: 14-28/07/2026-001")

h("SALES AND PURCHASE AGREEMENT", 15)
p("MADE AND ENTERED INTO BY AND BETWEEN", bold=True)

kv_table([
    ("COMPANY NAME", "INNOVATORS AND TRAILBLAZERS' HOLDINGS (PTY) LIMITED"),
    ("IDENTIFICATION No.", "2017/334074/07"),
    ("REGISTERED ADDRESS", "08 WEST HERTFORD ROAD, BRYANSTON, SANDTON, GAUTENG, SOUTH AFRICA 2021"),
    ("REPRESENTED BY", "KEKETSO MOHALE"),
    ("PASSPORT #", "MO0456455"),
    ("EXPIRY DATE", "01 JULY 2034"),
    ("TELEPHONE #", ""),
    ("MOBILE #", ""),
    ("EMAIL", "keketsomohale89@gmail.com"),
])
p('Herein after referred to as "SELLER"', bold=True)
p("AND", bold=True)

kv_table([
    ("COMPANY NAME", "KORE COLLECTIVE (PTY) LTD"),
    ("CO. REGISTRATION", "2020/118214/07"),
    ("REGISTERED ADDRESS", "70 Kruger Street, President Park AH, Midrand, Gauteng, 1685, South Africa"),
    ("REPRESENTED BY", "Bryan Wayne Maiden"),
    ("PASSPORT #", "A10475783"),
    ("EXPIRY DATE", "20 APRIL 2033"),
    ("TELEPHONE #", ""),
    ("MOBILE #", ""),
    ("EMAIL", ""),
])
p('Herein after referred to as "BUYER"', bold=True)
p('And SELLER and BUYER collectively referred to as the "PARTIES"')

p('WHEREAS, the Seller wishes to sell and deliver Semi-refined gold (Au) bars and/or '
  'Nuggets, (hereinafter referred as "Gold") and the Buyer wishes to purchase the Gold, and')
p("WHEREAS Seller and Buyer are fully informed with the applicable government regulations "
  "and appreciate that the transaction will be executed in full compliance of the Kenya "
  "Government, Department of Mines' procedure and will work to comply with the terms and "
  "conditions as laid down by the Government.")

h("SCOPE OF AGREEMENT")
p("The SELLER states and confirms that it has the full personal and company "
  "responsibility, and legal Authority to sell and deliver complete, clean, clear, and "
  "legal Raw Gold in accordance with the provisions of this agreement under the penalty "
  "of perjury, and warrants that the product does not violate any of the following laws:")
for i, law in enumerate([
    "Drug Trafficking Act 1986", "Crimes Act 1988",
    "Prevention of Terrorism Act 1989 (Provisional, Article)",
    "Criminal Justice (International Cooperation) Act 1990",
    "Criminal Justice Act 1993", "Trade Secrets Act 1979",
    "Electronic Spy Act 1993 (18 USC 1839-3)",
    "Anti-Terrorism Act and Patriot Acts I and II (2003 and latest amendments)",
    "The Syrian Accountability, and", "Lebanon Sovereignty Recovery Act 2003;",
    "or any other illegal or criminal activity",
], 1):
    p(f"{i}. {law}")

initials()
h("1. COMMODITY SPECIFICATIONS & TRANSACTION PARAMETERS")
kv_table([
    ("COMMODITY", "Raw, Non-refined Au Metal, referred to as GOLD."),
    ("Format", "Dore Bar and or Nuggets"),
    ("Purity", "97.8% plus Au Metal content"),
    ("Quantity", "Tranche quantity as determined by the final ASSAY Report against the "
                 "contract value herein; price per KG fixed at R2 720 007.00 ZAR. Mining "
                 "production fluctuates due to the seasonal impact on mining operations; "
                 "shipments may be adjusted in accordance with quantities available."),
    ("Term", "12 Months, subject to mutual agreement and satisfactory execution."),
    ("Origin", "EAST AFRICA COMMUNITY (EAC)"),
    ("Price - CIF", "Based on the LBMA PM Fix as published on the day preceding the day of collection."),
    ("Purchase Price", "R2 720 007.00 ZAR per KG discounted at LBMA already."),
    ("Commission / Customs Duty & Tax / Insurance & Freight",
     "10% (current) government royalties, export costs, agency fee, handling and smelting "
     "calculated at LME Price Fixing to be paid by the buyer."),
    ("Delivery/Collection", "Will be advised and coordinated by Seller with Buyer, and can be "
                            "weekly or bi-weekly or as the parties may agree."),
    ("TOTAL VALUE", "ZAR 846 568 968.85 (EIGHT HUNDRED AND FORTY-SIX MILLION FIVE HUNDRED AND "
                    "SIXTY-EIGHT THOUSAND NINE HUNDRED AND SIXTY-EIGHT RAND AND EIGHTY-FIVE CENTS)"),
    ("Delivery destination", "CIF DUBAI AIRPORT."),
    ("Packaging", "Standard Steel Boxes"),
    ("ASSAY", "To be coordinated by Seller & Buyer's representative, and Government Agencies "
              "required to be present."),
    ("Payment", "TT or MT103 or USDT within 24 hours of the release of the ASSAY Report and "
                "prior to the release and transfer of Ownership to the Buyer."),
])

h("2. EXECUTION / TRANSACTION MODALITY")
for n, t in enumerate([
    "After signing of this contract, the Seller will confirm its readiness for the sale "
    "of the first tranche of Gold, with further tranches as the parties may agree. The "
    "seller will invite the Buyer and his representatives to meet with seller at the "
    "Clearing Agent's Offices in Nairobi Kenya and arrange for the physical "
    "viewing/inspection of the Goods, Testing and further Custom Clearance for "
    "exportation of AU Gold to Dubai or to a port of choice of the Buyer.",
    "The Seller, Buyer and Buyer's representative if any will conduct the physical "
    "sampling and testing of the tranche of Gold. It is important that the Seller "
    "coordinate with the Government Agencies that the sampling and testing by the "
    "Department of Mines is done at the same time. Government, Seller and Buyer may "
    "apply the results of the ASSAY Report for the purposes of calculating the Purchase "
    "Price as well as the Export/Customs taxes due.",
    "Upon acceptance of ASSAY Report by all the parties; Government, Seller and Buyer, "
    "the Buyer shall arrange and pay for 10% export documentation fee for the tranche "
    "that shall take care of government taxes, custom stamp duties and the insurance. "
    "The parties 'Buyer and Seller' shall sign the agreed upon Collateral Deposit "
    "Acknowledgement Form.",
    "Payment shall be remitted Directly to Freight Company's Attorneys, in order for the "
    "freight company to complete the payment of Logistics Cost and prepare legal export "
    "documents in accordance to Kenyan customs law.",
    "All Export Documents will bear the Seller and Buyer's/importer's name, apart from "
    "the ownership certificate. Once the Export documentation is available, the Seller "
    "will hand or forward copies to the buyer or Buyer's representative/customs services "
    "for Due Diligence/verification and upon satisfactory DD, notify the Seller and "
    "Buyer accordingly.",
    "Ownership and possession of the Gold Bars shall be passed to buyer upon the payment "
    "received and cleared in Seller account, whereafter, full documentation will be "
    "released to the Buyer and his legal team as well as the TRANSFER OF OWNERSHIP to "
    "the Buyer.",
    "All charges following Collection and Transportation of the Gold for export by the "
    "Buyer Logistics Team shall be for the Buyer Account.",
    "Buyer pays all costs which arise after delivery to the point of delivery specified "
    "under (VAT, insurance, import customs duty, Security transport airport to Refinery, "
    "assaying, processing, external Lab & internal Lab, bank charges etc at the final "
    "destination.",
    "Each subsequent shipment shall follow the same procedure, subject to the "
    "satisfactory execution of the previous shipment as well as the satisfactory payment "
    "to the Seller of the previous shipment.",
], 1):
    p(f"2.{n}. {t}")

initials()
h("3. BANKING COORDINATES")
p("3.1. SELLER BANK/ATTORNEY TRUST ACCOUNT", bold=True)
kv_table([
    ("BANK NAME", "STANDARD BANK LIMITED"),
    ("BANK ADDRESS", "2017/334074/07"),
    ("ACCOUNT NAME", "INNOVATORS AND TRAILBLAZERS' HOLDINGS (PTY) LTD"),
    ("ACCOUNT SIGNATORY", "INNOVATORS AND TRAILBLAZERS' HOLDINGS"),
    ("ACCOUNT NUMBER (USD)", "020739273"),
    ("SWIFT / IBAN", "SBZAZAJJ"),
    ("BANK CODE", "051001"),
    ("BRANCH CODE", "86"),
    ("BANK OFFICER TELEPHONE", ""),
    ("BANK OFFICER EMAIL", ""),
])
p("3.2. BUYER BANKING COORDINATES (CORPORATE ACCOUNT)", bold=True)
kv_table([
    ("BANK NAME", "STANDARD BANK LIMITED - Rosebank"),
    ("ACCOUNT NAME", "Kore Collective Pty Ltd"),
    ("ACCOUNT NUMBER (USD)", "05100727463"),
    ("ACCOUNT SIGNATORY", "Bryan Wayne Maiden"),
    ("SWIFT/IBAN", "SBZAZAJJ"),
    ("BRANCH CODE", "05100"),
    ("BANK OFFICER NAME", ""),
    ("BANK OFFICER TELEPHONE", ""),
    ("BANK OFFICER EMAIL", ""),
])

h("4. DELIVERY & EXPORT DOCUMENTATION")
p("All Delivery Documents must be maintained and transmitted in accordance with the "
  "procedures set forth herein and identified with the Transaction Code, Seller's Code:")
docs = ["Purity/ASSAY Certificate", "PRO FORMA Invoice", "Proof of Ownership",
        "Packing List", "Certificate of Origin", "Export License Documents",
        "Certificate of Insurance (Buyer Logistics Company)",
        "Tax clearance, including a statement that the product has no Lien or Encumbrance",
        "Warehouse Receipt of Payment and release to Buyer Logistics Company (If Applicable)",
        "UN Embargo Certificate and ICGLR Mineral Certificate",
        "Invoice from the transport company (If Applicable)",
        "Certificate confirming the Raw Gold offered herein for sale does not have any "
        "impurities, or contain material, which are hazardous to persons and environment."]
for i, d in enumerate(docs, 1):
    p(f"4.1.{i}. {d}")
p("SELLER shall provide full sets of documentation to the BUYER and custom service agent, "
  "no later than One (1) day before shipping the goods, copies of the foregoing documents "
  "for verification and distribution to the BUYER's appointed Customs Security Clearance "
  "Agent in buyer's Country at the good's Port of Entry.")
p("The Buyer or Personnel shall arrange Security Van or Car to pick the seller and buyer's "
  "representative from the Buyer's Destination Airport to his Refinery and every other "
  "necessary formality for the importation of such Commodity into his chosen Refinery "
  "destination at the account of the Buyer including Customs Bond taxes and all other "
  "expenses.")
p("The Buyer and the Seller shall comply strictly with the Delivery terms and Schedule as "
  "shall be agreed upon mutually.")
p("After the goods arriving at Buyer's Destination Airport in DUBAI, the cost of received "
  "Gold Dore bars for handling, homogenization, sampling and analysis by the Refinery "
  "shall be for the Account of the Buyer.")

initials()
h("5. PAYMENT TERMS")
p("Payment in full for the value of the delivered tranche is due upon availability of "
  "Final Assay Report and Yield and agreement in price by the Parties according to this "
  "Agreement by law of local/International wire transfer to the designated banks Account "
  "for each respective Parties as set forth in Section 3.")
p("PAYMENT: All payments for clear, clean money of non-criminal origin SWIFT / WIRE "
  "TRANSFER MT103 in a maximum of two (2-3) business days.", bold=True)

h("6. APPLICABLE LAW AND JURISDICTION")
p("6.1. This Agreement shall be governed by the English law.")
p("6.2. Any disputes arising out of, or in context with this Agreement or related to any "
  "agreement concluded as a result of this Agreement shall be settled by Arbitration. The "
  "seat of the arbitration tribunal shall be under the rule of conciliation and "
  "arbitration of the International Chamber of Commerce Court of Arbitration, and the "
  "English language shall be the language of the contract and proceedings. Jurisdiction "
  "and venue of arbitration shall be in USA and Kenyan laws.")

h("7. FACSIMILE COPIES AND COMMUNICATIONS")
p("This Agreement shall be accepted to be legal and binding by both parties if executed "
  "and sent by fax and/or email and/or registered mail or courier, and at the same time, "
  "send by courier and submitting the courier company name and air waybill tracking "
  "number, direct to the parties concerned at the contact details contained within this "
  "Agreement.")
p("Any communication for the purposes of this Agreement shall be affected through e-mail "
  "and/or fax and/or registered mail or courier at the contact details contained within "
  "this Agreement.")

h("9. CONFIDENTIALITY")
p("9.1. Each Party shall keep in confidence and not disclose to any third party or use "
  "for any purpose other than as authorized by this Agreement, the content and existence "
  "of this Agreement (or any discussions and negotiations pertaining thereto), as well "
  'as all "Confidential Information" which was provided to it by the other Party or any '
  "other Party's representatives, in respect of such Party and such Party's officers, "
  "shareholders, client's and business without the written authorization of the "
  "disclosing Party.")
p("9.2. Any Party may disclose the existence and/or content of this Agreement to any of "
  "its legal or financial advisors, bankers, employees or consultants, provided that "
  "this is necessary for the purposes of this Agreement.")
p("9.3. Both Buyer and Seller acknowledge that the harm to the other party would be "
  "substantial and therefore the Seller and Buyer agree to abide by the Customary "
  "International rules of non-circumvention and non-disclosure as established by the "
  "International Chamber of Commerce in Paris, France for a period of five (5) years "
  "from the date hereof.")

h("10. COVENANTS AND ACKNOWLEDGMENTS")
p("10.1. Each Party covenants to use its best efforts in the full spirit of co-operation "
  "to promptly achieve the purpose set forth herein.")
p("10.2. The Parties hereby acknowledge that the Seller has undertook and promised, after "
  "having made any diligent inquiry itself and through its specialized advisors that the "
  "Gold Bars to be shipped pursuant to this Agreement can be imported to the Buyer's "
  "nominated airport in the Import Country and shall procure that any legal action "
  "required to this end shall be promptly taken.")
p("10.3. Each party on behalf of itself acknowledges and agrees with the other Party that;")
p("10.3.1. By entering into this Agreement neither party has relied on any representation "
  "or statement made prior to entry into this Agreement; and")
p("10.3.2. The only remedy available to either party for breach of this Agreement shall "
  "be for breach of contract under the terms of this Agreement and it shall have no "
  "right of action against any other party in respect of any representation or statement "
  "made prior to entry into this Agreement. Nothing in this Agreement shall, however, "
  "operate to limit or exclude any liability for fraud.")

initials()
h("11. MISCELLANEOUS")
for n, t in enumerate([
    "This Agreement together with any documents referred to in it constitutes the entire "
    "agreement and understanding between the Parties and supersedes any previous oral or "
    "written agreement between them (which shall be deemed to have been terminated by "
    "mutual consent) relating to subject matter hereof.",
    "If any term, covenant, condition or provision of this Agreement, or their "
    "application to any person or circumstance, shall to any extent be held by a court "
    "of competent jurisdiction to be illegal, invalid, or unenforceable, neither the "
    "legality, validity or enforceability of the remaining provisions nor the legality, "
    "validity or enforceability of such provision under the law of any other "
    "jurisdiction will in any way be affected or impaired.",
    "Waiver by party of performance of any covenant or condition under this Agreement "
    "shall not invalidate this Agreement nor shall it be considered a waiver of any "
    "other covenant or condition under this Agreement.",
    "Time is of the essence in the performance of services under this Agreement.",
    "The Parties agree that the present business arrangement reflected in this Agreement "
    "is on a non-exclusive basis.",
    "No variation of or supplement to this Agreement, or of any of the documents "
    "referred to in it, shall be valid unless it is in writing and signed by or on "
    "behalf of each of the Parties.",
    "This agreement may be executed in any number of counterparts, each of which, when "
    "executed and delivered, shall be an original, and all the counterparts together "
    "shall constitute one and the same instrument.",
], 1):
    p(f"11.{n}. {t}")

h("12. FORCE MAJEURE")
p('12.1. The parties hereto shall not be held liable for any failure to perform under '
  'the "Force Majeure" clause as regulated by the International Chamber of Commerce, '
  'Paris - France which clauses are deemed to be incorporated herein.')

h("13. SIGNATORIES")
p("Each of the parties hereto confirms, under penalty of perjury, that each has full "
  "legal and lawful authority to execute this contract and therefore all terms and "
  "conditions shall be fully binding.")

h("14. EXECUTION OF THIS AGREEMENT")
p("The terms and conditions of this Agreement shall be confirmed by the Buyer and the "
  "Seller executing and transmitting one copy of this Agreement to each other via "
  "facsimile or e-mail. Said executed facsimile or e-mail shall be binding and will also "
  "initiate and conclude the legal liabilities between Buyer and Seller of this "
  "Agreement.")
p("By signing below, both parties abide by their corporate and legal responsibilities "
  "and execute this Agreement under full penalty of perjury.", bold=True)

h("15. CONSULTANCY FEES IMFPA")
p('THIS IRREVOCABLE FEE PROTECTION AGREEMENT ("Agreement") is made and entered into by '
  "and among the Buyer's Group, Intermediary Groups, and the Seller's Group, all who may "
  'be individually referred to herein as "Party" or jointly as "Parties." The '
  'Intermediaries may be referred to as the "Consultants".')
p("TERM. This Agreement shall be valid for an initial term of 12 months inclusive of any "
  "and all renewals, extensions, modifications and additions, between the Parties.")
p('FEE PAYMENT: All consideration, benefits, bonuses, participation fees and/or '
  'commissions received as a result of the contributions of the Parties (herein "Fee"), '
  "relating to any and all transactions following the execution of this Agreement are to "
  'be considered none other than "a Consultancy Fee".')
p("Parties further understand and attest that they are fully aware that the banking "
  "coordinates may be changed upon a three (3) banking day written notice and that each "
  "Party shall adhere and direct all future Fees generated under this Agreement to the "
  "new coordinates without delay as provided herein. Furthermore, a copy of the entire "
  "fully executed Agreement must be sent to the appointed Paymaster.")

initials()
doc.add_page_break()
h("SIGNATURE PAGE", 14)
p("FOR & ON BEHALF OF THE COMPANY:", bold=True)
doc.add_paragraph()
kv_table([
    ("Authorized Company Director's Signature & Company Stamp", ""),
    ("Company", "INNOVATORS AND TRAILBLAZERS' HOLDINGS (PTY) LTD"),
    ("Position", "DIRECTOR/CEO"),
    ("Name", "KEKETSO MOHALE"),
    ("Date", "____ DECEMBER 2026"),
])
doc.add_paragraph()
kv_table([
    ("Authorized Buyer's Signature & Company Stamp", ""),
    ("Name", "Bryan Wayne Maiden"),
    ("Position", "CEO"),
    ("Date", "____ DECEMBER 2026"),
])

doc.add_page_break()
for annex in ["ANNEXURE 1 - COLOR COPY OF SELLER'S PASSPORT",
              "ANNEXURE 2 - COLOR COPY OF SELLER'S CERTIFICATE OF REGISTRATION",
              "ANNEXURE 3 - COLOR COPY OF BUYER'S PASSPORT",
              "ANNEXURE 4 - COLOR COPY OF BUYER'S CERTIFICATE OF REGISTRATION"]:
    h(annex, 12)
    p("[attach document image here]", italic=True)
    doc.add_page_break()

h("EDT (ELECTRONIC DOCUMENT TRANSMISSIONS)")
p("EDT (Electronic Document Transmissions) shall be deemed valid and enforceable in "
  "respect to any provisions of this Contract. As applicable, this agreement shall be: -")
p("ELECTRONIC COMMERCE AGREEMENT (ECE/TRADE/257, Geneva, May 2000) adopted by the United "
  "Nations Centre for Trade Facilitation and Electronic Business (UN/CEFACT).")
p("EDT documents shall be subject to European Community Directive No. 95/46/EEC, as "
  "applicable. Either Party may request hard copy of any document that has been "
  "previously transmitted by electronic means provided however, that any such request "
  "shall in no manner delay the parties from performing their respective obligations "
  "and duties under EDT instruments.")
doc.add_paragraph()
p("END OF DOCUMENT", bold=True)
p("NOTES", bold=True)

doc.save(DEST)
print("saved:", DEST)
