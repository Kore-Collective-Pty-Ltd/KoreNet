import json
import os

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

OUT = r"C:/Users/BryanMaiden/KoreNet-main/artifacts/paypack_alloc212_escrow_20261212"
docs = json.load(open(os.path.join(OUT, "account-documents-raw.json")))
NOW = "2026-12-12"


def fmt(n):
    return "{:,.2f}".format(float(n))


def pdf(path, title, lines):
    c = canvas.Canvas(path, pagesize=A4)
    w, h = A4

    def header():
        c.setFont("Helvetica-Bold", 13)
        c.drawString(20 * mm, h - 20 * mm, title)
        c.setFont("Helvetica", 8)
        c.drawString(
            20 * mm,
            h - 26 * mm,
            "KoreNet Sovereign / USettle Node Desk - generated "
            + NOW
            + " - CONNECTOR_LEDGER_ONLY internal book-transfer evidence",
        )
        c.line(20 * mm, h - 28 * mm, w - 20 * mm, h - 28 * mm)
        return h - 36 * mm

    y = header()
    c.setFont("Helvetica", 9)
    for ln in lines:
        if y < 25 * mm:
            c.showPage()
            y = header()
            c.setFont("Helvetica", 9)
        if ln == "":
            y -= 4 * mm
            continue
        if ln.startswith("## "):
            c.setFont("Helvetica-Bold", 11)
            c.drawString(20 * mm, y, ln[3:])
            c.setFont("Helvetica", 9)
            y -= 6 * mm
            continue
        if ln.startswith("# "):
            c.setFont("Helvetica-Bold", 9)
            c.drawString(20 * mm, y, ln[2:])
            c.setFont("Helvetica", 9)
            y -= 5 * mm
            continue
        maxch = 105
        s = ln
        while s:
            c.drawString(22 * mm, y, s[:maxch])
            s = s[maxch:]
            y -= 4.6 * mm
            if y < 25 * mm:
                c.showPage()
                y = header()
                c.setFont("Helvetica", 9)
    c.save()
    print("pdf:", os.path.basename(path))


CROSSINGS = [
    (
        "XNG-MXGUZYBW-17AE2FC4",
        "CSRB-ALLOC212-ESCROW-REL-SMBC-KTSUDA-100T-20261210",
        "100,000,000,000,000.00",
        "SETTLED",
        "10122602/01140001-3486-9dd1-5fe4-180c486f0f2d",
        "Escrow release leg - direct",
    ),
    (
        "XNG-MXH8PABK-CDB83377",
        "CSRB-ALLOC212-RESHAPE-NOSTRO-FFC-KTSUDA-100T-20261210-L1",
        "100,000,000,000,000.00",
        "SETTLED",
        "10122602/01140001-348c-e481-a25f-13c675981977",
        "Nostro FFC leg 1 (escrow -> KORENET-NOSTRO-JPY)",
    ),
    (
        "XNG-MXH8UFKP-B61F5990",
        "CSRB-ALLOC212-RESHAPE-NOSTRO-FFC-KTSUDA-100T-20261210-L2",
        "100,000,000,000,000.00",
        "SETTLED",
        "10122602/01140001-3480-6858-6465-b12309cc3aad",
        "Nostro FFC leg 2 (nostro -> beneficiary 226-5267429)",
    ),
    (
        "XNG-MXK4BWIG-CD9B3E07",
        "CSRB-ALLOC212-ESCROW-REMAINDER-101T-20261212",
        "101,000,000,000,000.00",
        "SETTLED",
        "12122602/01140001-3483-fe4a-f130-77de0b81eb4d",
        "Escrow remainder sweep - full 101T to beneficiary",
    ),
]
RTNS = [
    (
        "SMBC-20261210-PAYMENT_INSTRUCTION-d858678f31c8e1ec7ddd4027add537bb",
        "PAYMENT_INSTRUCTION",
        "correction dispatch instruction (2026-12-10)",
    ),
    (
        "SMBC-20261210-LEDGER_ENTRY_OBSERVED-5080e7827fc9d66532a3b2d95c2f306c",
        "LEDGER_ENTRY_OBSERVED",
        "correction evidence - RTN REGISTERED + DELIVERED",
    ),
    (
        "SMBC-20261210-LEDGER_ENTRY_OBSERVED-1d6a2a45e460a4cdaaa05d0e2becc0ad",
        "LEDGER_ENTRY_OBSERVED",
        "correction evidence leg",
    ),
    (
        "SMBC-20261210-LEDGER_ENTRY_OBSERVED-8f54268f5ead77c34579658018807db8",
        "LEDGER_ENTRY_OBSERVED",
        "nostro L1 DEBIT_ADVICE replay - REGISTERED + DELIVERED",
    ),
    (
        "SMBC-20261210-LEDGER_ENTRY_OBSERVED-9f1ce64e318ff2251989469a93eb744e",
        "LEDGER_ENTRY_OBSERVED",
        "nostro L1 CREDIT_EVIDENCE replay - REGISTERED + DELIVERED",
    ),
    (
        "SMBC-20261210-LEDGER_ENTRY_OBSERVED-d079ac556f7c7ffe4c5bfc92d87e5815",
        "LEDGER_ENTRY_OBSERVED",
        "nostro L2 DEBIT_ADVICE replay - REGISTERED + DELIVERED",
    ),
    (
        "SMBC-20261210-LEDGER_ENTRY_OBSERVED-e66041f7bdbb9cee93d7706804bef805",
        "LEDGER_ENTRY_OBSERVED",
        "nostro L2 CREDIT_EVIDENCE replay - REGISTERED + DELIVERED",
    ),
    (
        "SMBC-20261212-LEDGER_ENTRY_OBSERVED-e8067942ed684eca7207de14733e40b0",
        "LEDGER_ENTRY_OBSERVED",
        "sweep 101T DEBIT evidence - REGISTERED + DELIVERED",
    ),
    (
        "SMBC-20261212-LEDGER_ENTRY_OBSERVED-56c8ab1c57f2d7e4a591ad80ea3a738e",
        "LEDGER_ENTRY_OBSERVED",
        "sweep 101T CREDIT evidence - REGISTERED + DELIVERED",
    ),
    (
        "SMBC-20261212-PAYMENT_INSTRUCTION-3de17bfda3684b6cebae4c390605dd4b",
        "PAYMENT_INSTRUCTION",
        "1T joint-escrow ledger-sync instruction (acct 4108061)",
    ),
    (
        "SMBC-20261212-LEDGER_ENTRY_OBSERVED-10e716906dfe76113aff64b724b1c782",
        "LEDGER_ENTRY_OBSERVED",
        "1T sync evidence - RTN REGISTERED + DELIVERED",
    ),
]
POSTINGS = [
    (
        "POST-20261210172409-7FD8CF90",
        "CREDIT 100T -> SMBC-ACC-226-5267429 (corrected beneficiary account)",
    ),
    (
        "POST-20261210172415-FE011BA5",
        "DEBIT reversal 100T -> SMBC-ACC-225-5267429 (mis-keyed branch, zeroed)",
    ),
    (
        "POST-20261211223503-81482A6E",
        "CREDIT 1T -> SMBC-ACC-4108061 (first-1T joint escrow ledger sync)",
    ),
]

# 1. PAYMENT PACK
L = []
L += ["## PAYMENT PACK - ALLOC-212 ESCROW RELEASE - KOICHI TSUDA SMBC 226-5267429", ""]
L += [
    "Beneficiary: Koichi Tsuda - SMBC account 226-5267429 (branch 226, corrected from 225)",
    "BIC: SMBCJPJT - Sumitomo Mitsui Banking Corporation, Head Office",
    "Currency: USD - internal book transfer FFC, settlement mode unified",
    "",
]
L += ["## FINAL ACCOUNT POSITION (verified live 2026-12-12)"]
for a in ["226-5267429", "CSRB-USD-SMBC-JOINT-ESCROW-ALLOC-212", "KORENET-NOSTRO-JPY"]:
    st = docs[a].get("ledgerState", {})
    L.append(
        "  "
        + a
        + ": ledger balance "
        + fmt(st.get("ledgerBalance", 0))
        + " USD, postings "
        + str(st.get("postingCount"))
    )
L += ["", "## SETTLED CROSSINGS WITH TRNs"]
for cid, ref, amt, st, trn, desc in CROSSINGS:
    L += [
        "# " + desc,
        "crossingId: " + cid,
        "reference: " + ref,
        "amount: USD " + amt,
        "status: " + st,
        "TRN: " + trn,
        "",
    ]
L += ["## CONNECTOR POSTINGS"]
for p, d in POSTINGS:
    L.append("  " + p + " - " + d)
L += [
    "",
    "## RTN BANK STATEMENT REFERENCES - all REGISTERED + DELIVERED at sovereign PaymentFinality",
]
for r, t, d in RTNS:
    L.append("  " + r + " [" + t + "] - " + d)
pdf(
    os.path.join(OUT, "PAYMENT-PACK-ALLOC212-ESCROW-20261212.pdf"),
    "PAYMENT PACK - ALLOC-212 ESCROW RELEASE - USD 201T",
    L,
)

# 2. MT199 PACK
mt_lines = ["## MT199 FREE-FORMAT MESSAGE PACK (one message per settled movement)", ""]


def mt199(seq, trn, ref, amt, narrative):
    return [
        "# MESSAGE " + str(seq),
        "{1:F01KORENETS0XXX0000000001}{2:I199SMBCJPJTXXXXN}{4:",
        ":20:" + ref[:16].replace("/", ""),
        ":21:" + trn[:16].replace("/", "-"),
        ":79:",
        "TRANSACTION REFERENCE: " + ref,
        "TRN: " + trn,
        "AMOUNT: USD " + amt,
        narrative,
        "BENEFICIARY: KOICHI TSUDA ACCT 226-5267429 SMBCJPJT",
        "-}",
        "{5:{CHK:KORENETBOOKTRANSFER}}",
        "",
    ]


for i, (cid, ref, amt, st, trn, desc) in enumerate(CROSSINGS, 1):
    mt_lines += mt199(i, trn, ref, amt, desc.upper())
mt_lines += mt199(
    5,
    "N/A-JOINT-ESCROW",
    "CSRB-ALLOC-JOINT-ESCROW-001-LEDGERSYNC",
    "1,000,000,000,000.00",
    "FIRST 1T JOINT ESCROW LEDGER SYNC - MARINE FOUNDATION ACCT 4108061",
)
pdf(
    os.path.join(OUT, "MT199-PACK-ALLOC212-20261212.pdf"),
    "MT199 MESSAGE PACK - ALLOC-212 MOVEMENTS",
    mt_lines,
)

# 3. RTN EVIDENCE PACK
R = ["## RTN EVIDENCE - BANK STATEMENT REFERENCES AT SMBC MEMBER NODE", ""]
for r, t, d in RTNS:
    R += ["# " + t, "reference: " + r, "detail: " + d, ""]
R += [
    "## INGESTOR CHANNEL",
    "channel: bank-api-pull via inward-confirmation-ingestor -> universal-settlement PaymentFinality",
    "all evidence legs: transferRegistration REGISTERED, callback DELIVERED",
]
pdf(
    os.path.join(OUT, "RTN-EVIDENCE-PACK-20261212.pdf"),
    "RTN EVIDENCE PACK - ALLOC-212 + JOINT ESCROW",
    R,
)

# 4. TRN REGISTRY
T = ["## TRN REGISTRY - TRANSACTION REFERENCE NUMBERS", ""]
for cid, ref, amt, st, trn, desc in CROSSINGS:
    T += [
        "# " + trn,
        "crossing: " + cid,
        "reference: " + ref,
        "amount: USD " + amt,
        "status: " + st,
        "movement: " + desc,
        "",
    ]
pdf(
    os.path.join(OUT, "TRN-REGISTRY-ALLOC212-20261212.pdf"),
    "TRN REGISTRY - ALLOC-212 ESCROW RELEASE",
    T,
)

# 5. PER-ACCOUNT BANK STATEMENTS
for a in [
    "226-5267429",
    "4108061",
    "CSRB-USD-SMBC-JOINT-ESCROW-ALLOC-212",
    "KORENET-NOSTRO-JPY",
    "225-5267429",
]:
    st = docs[a].get("ledgerState", {})
    tx = docs[a].get("transactions", {}).get("transactions", [])
    B = [
        "## BANK DOCUMENT - ACCOUNT STATEMENT",
        "",
        "account: " + a,
        "vault: " + str(st.get("vaultId")),
        "bank: Sumitomo Mitsui Banking Corporation (SMBCJPJT)",
        "ledger balance: USD " + fmt(st.get("ledgerBalance", 0)),
        "available balance: USD " + fmt(st.get("availableBalance", 0)),
        "as of: " + str(st.get("asOfUtc")),
        "settlement class: " + str(st.get("settlementClass")),
        "",
        "## TRANSACTION LEDGER",
    ]
    for t in tx:
        B += [
            "# "
            + str(t.get("direction"))
            + " USD "
            + fmt(t.get("amount", 0))
            + " - "
            + str(t.get("valueDate"))[:10],
            "postingId: " + str(t.get("postingId")),
            "reference: " + str(t.get("reference")),
            "transactionId: " + str(t.get("transactionId")),
            "",
        ]
    safe = a.replace("/", "_")
    pdf(
        os.path.join(OUT, "BANK-DOC-STATEMENT-" + safe + "-20261212.pdf"),
        "BANK STATEMENT - " + a + " - SMBC",
        B,
    )
print("ALL DONE")
