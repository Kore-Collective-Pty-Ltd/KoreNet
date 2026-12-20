import html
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


def pdf(path, title, lines, mono=False):
    c = canvas.Canvas(path, pagesize=A4)
    w, h = A4
    font = "Courier" if mono else "Helvetica"

    def header():
        c.setFont("Helvetica-Bold", 13)
        c.drawString(20 * mm, h - 20 * mm, title)
        c.setFont("Helvetica", 8)
        c.drawString(
            20 * mm,
            h - 26 * mm,
            "KoreNet Sovereign / USettle Node Desk - generated "
            + NOW
            + " - book-transfer statement representation",
        )
        c.line(20 * mm, h - 28 * mm, w - 20 * mm, h - 28 * mm)
        return h - 36 * mm

    y = header()
    c.setFont(font, 8 if mono else 9)
    for ln in lines:
        if y < 25 * mm:
            c.showPage()
            y = header()
            c.setFont(font, 8 if mono else 9)
        if ln == "":
            y -= 4 * mm
            continue
        if ln.startswith("## "):
            c.setFont("Helvetica-Bold", 11)
            c.drawString(20 * mm, y, ln[3:])
            c.setFont(font, 8 if mono else 9)
            y -= 6 * mm
            continue
        if ln.startswith("# "):
            c.setFont("Helvetica-Bold", 9)
            c.drawString(20 * mm, y, ln[2:])
            c.setFont(font, 8 if mono else 9)
            y -= 5 * mm
            continue
        maxch = 118 if mono else 105
        s = ln
        while s:
            c.drawString(20 * mm if mono else 22 * mm, y, s[:maxch])
            s = s[maxch:]
            y -= 4.4 * mm
            if y < 25 * mm:
                c.showPage()
                y = header()
                c.setFont(font, 8 if mono else 9)
    c.save()
    print("pdf:", os.path.basename(path))


def camt053(acct, st, txns):
    """camt.053.001.02 bank statement representation built from connector ledger data."""
    bal = float(st.get("ledgerBalance", 0))
    vault = st.get("vaultId", "")
    x = []
    x.append('<?xml version="1.0" encoding="UTF-8"?>')
    x.append('<Document xmlns="urn:iso:std:iso:20022:tech:xsd:camt.053.001.02">')
    x.append("  <BkToCstmrStmt>")
    x.append(
        "    <GrpHdr><MsgId>KORENET-STMT-"
        + acct[:20].replace(" ", "")
        + "-"
        + NOW.replace("-", "")
        + "</MsgId><CreDtTm>"
        + str(st.get("asOfUtc", ""))
        + "</CreDtTm></GrpHdr>"
    )
    x.append("    <Stmt>")
    x.append("      <Id>KORENET-" + vault[:24] + "</Id>")
    x.append("      <ElctrncSeqNb>1</ElctrncSeqNb>")
    x.append(
        "      <Acct><Id><Othr><Id>"
        + html.escape(acct)
        + "</Id></Othr></Id><Ccy>USD</Ccy><Ownr><Nm>KORENET SOVEREIGN TENANT</Nm></Ownr><Svcr><FinInstnId><BIC>SMBCJPJT</BIC></FinInstnId></Svcr></Acct>"
    )
    credits = sum(
        float(t.get("amount", 0)) for t in txns if t.get("direction") == "CREDIT"
    )
    debits = sum(
        float(t.get("amount", 0)) for t in txns if t.get("direction") == "DEBIT"
    )
    opening = bal - credits + debits
    x.append(
        '      <Bal><Tp><CdOrPrtry><Cd>OPBD</Cd></CdOrPrtry></Tp><Amt Ccy="USD">'
        + fmt(opening).replace(",", "")
        + "</Amt><CdtDbtInd>CRDT</CdtDbtInd><Dt><Dt>"
        + NOW
        + "</Dt></Dt></Bal>"
    )
    x.append(
        '      <Bal><Tp><CdOrPrtry><Cd>CLBD</Cd></CdOrPrtry></Tp><Amt Ccy="USD">'
        + fmt(bal).replace(",", "")
        + "</Amt><CdtDbtInd>CRDT</CdtDbtInd><Dt><Dt>"
        + NOW
        + "</Dt></Dt></Bal>"
    )
    for t in reversed(txns):
        drcr = "CRDT" if t.get("direction") == "CREDIT" else "DBIT"
        x.append("      <Ntry>")
        x.append(
            '        <Amt Ccy="USD">'
            + fmt(t.get("amount", 0)).replace(",", "")
            + "</Amt>"
        )
        x.append("        <CdtDbtInd>" + drcr + "</CdtDbtInd>")
        x.append("        <Sts>BOOK</Sts>")
        x.append(
            "        <BookgDt><Dt>"
            + str(t.get("valueDate", ""))[:10]
            + "</Dt></BookgDt>"
        )
        x.append(
            "        <AcctSvcrRef>" + str(t.get("postingId", "")) + "</AcctSvcrRef>"
        )
        x.append(
            "        <NtryDtls><TxDtls><Refs><EndToEndId>"
            + html.escape(str(t.get("reference", ""))[:35])
            + "</EndToEndId></Refs><RltdPties><Cdtr><Nm>"
            + ("KOICHI TSUDA" if acct == "226-5267429" else "KORENET SOVEREIGN")
            + "</Nm></Cdtr></RltdPties><RmtInf><Ustrd>"
            + html.escape(str(t.get("reference", "")))
            + "</Ustrd></RmtInf></TxDtls></NtryDtls>"
        )
        x.append("      </Ntry>")
    x.append("    </Stmt>")
    x.append("  </BkToCstmrStmt>")
    x.append("</Document>")
    return x


for a in [
    "226-5267429",
    "4108061",
    "CSRB-USD-SMBC-JOINT-ESCROW-ALLOC-212",
    "KORENET-NOSTRO-JPY",
    "225-5267429",
]:
    st = docs[a].get("ledgerState", {})
    tx = docs[a].get("transactions", {}).get("transactions", [])
    lines = camt053(a, st, tx)
    safe = a.replace("/", "_")
    # save raw XML alongside
    open(os.path.join(OUT, "CAMT053-" + safe + "-20261212.xml"), "w").write(
        "\n".join(lines)
    )
    pdf(
        os.path.join(OUT, "CAMT053-STATEMENT-" + safe + "-20261212.pdf"),
        "CAMT.053 BANK STATEMENT - " + a,
        lines,
        mono=True,
    )
print("CAMT DONE")
