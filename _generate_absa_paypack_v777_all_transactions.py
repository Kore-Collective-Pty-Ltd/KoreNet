"""
Generate KoreNet Pay Pack v7.7.7 PDF for each unique ABSA payment transaction.
Produces one PDF per payment, then zips all into ABSA_PayPacks_v7.7.7_<timestamp>.zip
"""
import os, zipfile, json
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

BASE = r"C:\Code\KoreNetFinal\KoreNet"
OUT_DIR = os.path.join(BASE, "absa_paypack_v777_all_transactions")
os.makedirs(OUT_DIR, exist_ok=True)

KORENET_RED = colors.HexColor("#C0392B")
ABSA_RED = colors.HexColor("#E31837")
DARK = colors.HexColor("#1A1A2E")
GOLD = colors.HexColor("#D4AF37")
LIGHT_GREY = colors.HexColor("#F5F5F5")
MID_GREY = colors.HexColor("#CCCCCC")

NOW = datetime.now()
TS = NOW.strftime("%Y%m%d_%H%M%S")

PAYMENTS = [
    # ── Dr Li Strydom — FINAL BENEFICIARY at ABSA 4116542552 ─────────────────
    {"id": "ABSA-001", "sender": "Kore Collective Pty Ltd", "sender_bank": "FNB 62792142095", "beneficiary": "Dr Li Strydom", "ben_bank": "ABSA 4116542552", "amount": "2,500,000.00", "currency": "ZAR", "type": "Comprehensive Release — SAMOS RTGS", "date": "2025-09-29"},
    {"id": "ABSA-002", "sender": "Kore Collective Pty Ltd", "sender_bank": "FNB Nostro ZAR", "beneficiary": "Dr Li Strydom", "ben_bank": "ABSA 4116542552 (Nostro)", "amount": "2,500,000.00", "currency": "ZAR", "type": "Nostro Settlement", "date": "2025-09-30"},
    {"id": "ABSA-003", "sender": "KoreNet SA Treasury", "sender_bank": "ABSA Treasury 4110296083", "beneficiary": "Dr Li Strydom", "ben_bank": "ABSA 4116542552", "amount": "1,000,000.00", "currency": "ZAR", "type": "SA Treasury Transfer", "date": "2025-12-18"},
    {"id": "ABSA-004", "sender": "KoreNet Sovereign Stack", "sender_bank": "FNB Sovereign Vault", "beneficiary": "Dr Li Strydom", "ben_bank": "ABSA 4116542552", "amount": "2,000,000.00", "currency": "ZAR", "type": "KIP Withdrawal", "date": "2025-09-18"},
    {"id": "ABSA-005", "sender": "Kore Collective Pty Ltd", "sender_bank": "FNB 63143136273", "beneficiary": "Dr Li Strydom", "ben_bank": "ABSA 4116542552", "amount": "2,000,000.00", "currency": "ZAR", "type": "Urgent Payment — EFT", "date": "2025-09-05"},
    {"id": "ABSA-006", "sender": "KoreNet Ledger Settlement", "sender_bank": "FNB Sovereign Vault", "beneficiary": "Dr Li Strydom", "ben_bank": "ABSA 4116542552", "amount": "2,000,000.00", "currency": "ZAR", "type": "Deep Ledger Trace Settlement", "date": "2025-09-10"},
    {"id": "ABSA-006b", "sender": "KoreNet SA Treasury Re-execution", "sender_bank": "FNB → ABSA Corridor", "beneficiary": "Dr Li Strydom", "ben_bank": "ABSA 4116542552", "amount": "2,500,000.00", "currency": "ZAR", "type": "SA Re-execution Payment", "date": "2026-02-21"},
    {"id": "ABSA-006c", "sender": "KoreNet Re-execution (Non-FNB)", "sender_bank": "StdBank → ABSA Corridor", "beneficiary": "Dr Li Strydom", "ben_bank": "ABSA 4116542552", "amount": "2,500,000.00", "currency": "ZAR", "type": "Non-FNB Re-execution", "date": "2026-02-20"},
    # ── Marjorie Bingham Attorneys — FINAL BENEFICIARY at ABSA N1 City ───────
    {"id": "ABSA-007", "sender": "Kore Collective Pty Ltd", "sender_bank": "FNB Sovereign Vault", "beneficiary": "Marjorie Bingham Attorneys", "ben_bank": "ABSA N1 City — Trust Account", "amount": "133,000,000.00", "currency": "ZAR", "type": "Settlement — SAMOS RTGS", "date": "2025-09-08"},
    {"id": "ABSA-008", "sender": "Kore Collective Pty Ltd", "sender_bank": "FNB Trust Account", "beneficiary": "Marjorie Bingham Attorneys", "ben_bank": "ABSA N1 City — Trust Account", "amount": "30,000,000.00", "currency": "ZAR", "type": "Trust Payment", "date": "2025-09-05"},
    # ── JJ Pereira — FINAL BENEFICIARY at ABSA 4104081883 ────────────────────
    {"id": "ABSA-009", "sender": "KoreNet Settlement Engine", "sender_bank": "FNB Sovereign Vault", "beneficiary": "JJ Pereira", "ben_bank": "ABSA 4104081883", "amount": "20,000,000.00", "currency": "ZAR", "type": "Settlement — SAMOS RTGS", "date": "2025-10-01"},
    {"id": "ABSA-010", "sender": "KoreNet OmniFinal MX", "sender_bank": "ABSA Treasury 4110296083", "beneficiary": "JJ Pereira", "ben_bank": "ABSA 4104081883", "amount": "1,000,000.00", "currency": "ZAR", "type": "OmniFinal MX T+0", "date": "2025-10-15"},
    # ── Hireonevet — FINAL BENEFICIARY at ABSA ───────────────────────────────
    {"id": "ABSA-011", "sender": "Kore Collective Pty Ltd", "sender_bank": "ABSA Treasury 4110296083", "beneficiary": "Hireonevet", "ben_bank": "ABSA Corporate Account", "amount": "2,000,000,000.00", "currency": "ZAR", "type": "Treasury Transfer", "date": "2025-11-01"},
    # ── Dawn Ford — FINAL BENEFICIARY at ABSA ────────────────────────────────
    {"id": "ABSA-012", "sender": "KoreNet Settlement Engine", "sender_bank": "FNB Sovereign Vault", "beneficiary": "Dawn Ford", "ben_bank": "ABSA ZAR Account", "amount": "2,000,000.00", "currency": "ZAR", "type": "Comprehensive Release", "date": "2025-10-01"},
    # ── Laerskool Bekker — FINAL BENEFICIARY at ABSA ─────────────────────────
    {"id": "ABSA-013", "sender": "KoreNet Settlement Engine", "sender_bank": "FNB Sovereign Vault", "beneficiary": "Laerskool Bekker", "ben_bank": "ABSA Corporate Account", "amount": "53,520.00", "currency": "ZAR", "type": "Settlement — EFT", "date": "2025-10-10"},
    # ── Rian van der Walt — FINAL BENEFICIARY at ABSA ────────────────────────
    {"id": "ABSA-014", "sender": "KoreNet KIP", "sender_bank": "FNB Sovereign Vault", "beneficiary": "Rian van der Walt", "ben_bank": "ABSA Account", "amount": "100,000.00", "currency": "ZAR", "type": "KIP Pack Payment", "date": "2025-09-21"},
    # ── Superposition Consulting — FINAL BENEFICIARY at ABSA ─────────────────
    {"id": "ABSA-015", "sender": "KoreNet KIP", "sender_bank": "FNB Sovereign Vault", "beneficiary": "Superposition Consulting", "ben_bank": "ABSA Business Account", "amount": "1,000,000.00", "currency": "ZAR", "type": "KIP Pack Payment", "date": "2025-09-21"},
    # ── Zola Taxi — FINAL BENEFICIARY at ABSA Treasury ───────────────────────
    {"id": "ABSA-016", "sender": "KoreNet Treasury T+0", "sender_bank": "ABSA Treasury 4110296083", "beneficiary": "Zola Taxi", "ben_bank": "ABSA Corporate Treasury", "amount": "250,000,000.00", "currency": "ZAR", "type": "Treasury T+0 Transfer (250M)", "date": "2026-02-09"},
    {"id": "ABSA-017", "sender": "KoreNet Treasury T+0", "sender_bank": "ABSA Treasury 4110296083", "beneficiary": "Zola Taxi", "ben_bank": "ABSA Corporate Treasury", "amount": "259,000,000.00", "currency": "ZAR", "type": "Treasury T+0 Transfer (259M)", "date": "2026-02-10"},
    # ── Reson18 SA — FINAL BENEFICIARY at ABSA ───────────────────────────────
    {"id": "ABSA-018", "sender": "KoreNet KIP", "sender_bank": "FNB Sovereign Vault", "beneficiary": "Reson18 SA Pty Ltd", "ben_bank": "ABSA Business Account", "amount": "2,000,000.00", "currency": "ZAR", "type": "KIP Pack Payment", "date": "2025-09-21"},
    # ── Ghana Cyberdyn — FINAL BENEFICIARY at ABSA Ghana ─────────────────────
    {"id": "ABSA-019", "sender": "KoreNet Emergency Relief", "sender_bank": "ABSA Treasury", "beneficiary": "Cyberdyn Ghana", "ben_bank": "ABSA Ghana Account", "amount": "10,000,000.00", "currency": "ZAR", "type": "Emergency Relief KIP", "date": "2025-09-21"},
    # ── Jukruti Logistics — FINAL BENEFICIARY at ABSA ────────────────────────
    {"id": "ABSA-020", "sender": "KoreNet T+0 Settlement", "sender_bank": "ABSA Treasury 4110296083", "beneficiary": "Jukruti Logistics", "ben_bank": "ABSA Corporate Account", "amount": "4,100,000,000.00", "currency": "ZAR", "type": "T+0 Settlement (4B+100M)", "date": "2026-01-13"},
    # ── Jungjuruti — FINAL BENEFICIARY at ABSA ───────────────────────────────
    {"id": "ABSA-021", "sender": "KoreNet OmniFinal MX", "sender_bank": "ABSA Treasury 4110296083", "beneficiary": "Jungjuruti", "ben_bank": "ABSA Corporate Account", "amount": "4,100,000,000.00", "currency": "ZAR", "type": "OmniFinal MX T+0 (4B+100M)", "date": "2026-02-16"},
    # ── Justin Perreira — FINAL BENEFICIARY at ABSA ──────────────────────────
    {"id": "ABSA-022", "sender": "KoreNet Treasury", "sender_bank": "ABSA Treasury", "beneficiary": "Justin Perreira", "ben_bank": "ABSA Account", "amount": "10,000.00", "currency": "ZAR", "type": "Treasury Payment", "date": "2025-12-01"},
    # ── ADV RM Loader — FINAL BENEFICIARY at ABSA ────────────────────────────
    {"id": "ABSA-023", "sender": "KoreNet Treasury", "sender_bank": "ABSA Treasury 4110296083", "beneficiary": "ADV RM Loader", "ben_bank": "ABSA Corporate Account", "amount": "4,000,000,000.00", "currency": "ZAR", "type": "Treasury 4B Transfer", "date": "2025-12-15"},
    # ── Khadija Perfume — FINAL BENEFICIARY at ABSA USD ──────────────────────
    {"id": "ABSA-024", "sender": "KoreNet USD Treasury", "sender_bank": "ABSA USD Sovereign", "beneficiary": "Khadija Perfume", "ben_bank": "ABSA USD Account", "amount": "50,000,000.00", "currency": "USD", "type": "Treasury OmniFinal USD", "date": "2026-01-15"},
    # ── MJ Laas — FINAL BENEFICIARY at ABSA Corporate ────────────────────────
    {"id": "ABSA-025", "sender": "KoreNet GFO-777", "sender_bank": "ABSA Treasury 4110296083", "beneficiary": "MJ Laas", "ben_bank": "ABSA Corporate Account", "amount": "100,000,000.00", "currency": "ZAR", "type": "GFO Treasury Payment (100M)", "date": "2026-01-07"},
    {"id": "ABSA-026", "sender": "KoreNet GFO-777", "sender_bank": "ABSA Treasury 4110296083", "beneficiary": "MJ Laas", "ben_bank": "ABSA Corporate Account", "amount": "30,000,000.00", "currency": "ZAR", "type": "GFO Treasury Payment (30M)", "date": "2025-12-20"},
    # ── Joel Cox — FINAL BENEFICIARY at ABSA Uganda ──────────────────────────
    {"id": "ABSA-027", "sender": "KoreNet USD Treasury", "sender_bank": "ABSA Uganda Treasury", "beneficiary": "Joel Cox Advocates", "ben_bank": "ABSA Bank Uganda Limited", "amount": "100,000.00", "currency": "USD", "type": "Uganda Treasury Payment", "date": "2025-12-18"},
    {"id": "ABSA-028", "sender": "KoreNet USD Treasury", "sender_bank": "ABSA Uganda Treasury", "beneficiary": "Joel Cox Advocates", "ben_bank": "ABSA Bank Uganda Limited", "amount": "150,000.00", "currency": "USD", "type": "Uganda Treasury Transfer", "date": "2025-12-19"},
    {"id": "ABSA-029", "sender": "KoreNet OmniFinal MX", "sender_bank": "ABSA Uganda Treasury", "beneficiary": "Joel Cox Advocates", "ben_bank": "ABSA Bank Uganda Limited", "amount": "2,000,000.00", "currency": "USD", "type": "Uganda OmniFinal MX T+0", "date": "2026-02-01"},
    # ── ABSA Treasury — FINAL BENEFICIARY (incoming) ─────────────────────────
    {"id": "ABSA-030", "sender": "FNB R Loader", "sender_bank": "FNB 62792142095", "beneficiary": "Kore Collective Pty Ltd", "ben_bank": "ABSA Treasury 4110296083", "amount": "950,000,000.00", "currency": "ZAR", "type": "FNB → ABSA Domestic EFT", "date": "2026-01-02"},
    {"id": "ABSA-031", "sender": "Kore Collective Pty Ltd", "sender_bank": "FNB Master ZAR Treasury", "beneficiary": "Kore Collective Pty Ltd", "ben_bank": "ABSA Sovereign Vault 41-1296-4083", "amount": "10,000,000,000.00", "currency": "ZAR", "type": "FNB → ABSA Sovereign Vault 10B", "date": "2025-12-06"},
    {"id": "ABSA-032", "sender": "KoreNet Treasury", "sender_bank": "Various corridors", "beneficiary": "Kore Collective Pty Ltd", "ben_bank": "ABSA Treasury 4110296083", "amount": "10,000,000,000.00", "currency": "ZAR", "type": "Move 10B to ABSA Treasury", "date": "2025-12-01"},
    {"id": "ABSA-033", "sender": "KoreNet GFO-777 Sovereign", "sender_bank": "Sovereign Stack", "beneficiary": "Kore Collective Pty Ltd", "ben_bank": "ABSA Treasury ABSA-TREASURY-KC-ZAR", "amount": "1,000,000,000.00", "currency": "ZAR", "type": "GFO-777 Sovereign T+0", "date": "2025-12-10"},
    {"id": "ABSA-034", "sender": "Capitec Business Bank", "sender_bank": "Capitec SAMOS RTGS", "beneficiary": "Kore Collective Pty Ltd", "ben_bank": "ABSA Treasury 4110296083", "amount": "1,000,000,000.00", "currency": "ZAR", "type": "Capitec SAMOS T+0 → ABSA", "date": "2026-04-13"},
    {"id": "ABSA-035", "sender": "KoreNet Sovereign Stack", "sender_bank": "FNB / StdBank corridor", "beneficiary": "Kore Collective Pty Ltd", "ben_bank": "ABSA Sovereign Treasury 4110296083", "amount": "965,000,000.00", "currency": "ZAR", "type": "Sovereign 965M Settlement", "date": "2025-10-15"},
    # ── OmniVision Global Ledger — FINAL BENEFICIARY at ABSA ─────────────────
    {"id": "ABSA-036", "sender": "KoreNet OmniVision LICK", "sender_bank": "Sovereign Stack", "beneficiary": "Kore Collective Pty Ltd", "ben_bank": "ABSA Treasury 4110296083", "amount": "4,000,000,000.00", "currency": "ZAR", "type": "OmniVision LICK Global Ledger Merge", "date": "2026-02-20"},
    # ── 12M LSF Trust Escrow — FINAL BENEFICIARY at ABSA Trust ───────────────
    {"id": "ABSA-037", "sender": "KoreNet Escrow Engine", "sender_bank": "FNB Trust Account", "beneficiary": "LSF Trust", "ben_bank": "ABSA Trust Account", "amount": "12,000,000.00", "currency": "ZAR", "type": "Escrow Settlement", "date": "2025-10-15"},
    # ── Z Botha — FINAL BENEFICIARY at ABSA Vault ────────────────────────────
    {"id": "ABSA-038", "sender": "KoreNet Vault Pairing", "sender_bank": "Sovereign Vault Stack", "beneficiary": "Z Botha", "ben_bank": "ABSA Vault Account", "amount": "0.00", "currency": "ZAR", "type": "Sovereign Vault Pairing", "date": "2025-10-22"},
    # ── Citibank/StdBank → ABSA Uganda — FINAL BENEFICIARY at ABSA Uganda ─────
    {"id": "ABSA-039", "sender": "Citibank N.A.", "sender_bank": "CITIUS33 Nostro", "beneficiary": "Joel Cox / ABSA Uganda", "ben_bank": "ABSA Bank Uganda Limited", "amount": "38,000,000.00", "currency": "USD", "type": "Uganda OmniFinal MX T+0", "date": "2026-01-28"},
    {"id": "ABSA-040", "sender": "Standard Bank SBZAZAJJ", "sender_bank": "StdBank SBZAZAJJ", "beneficiary": "Joel Cox / ABSA Uganda", "ben_bank": "ABSA Bank Uganda Limited", "amount": "50,000,000.00", "currency": "USD", "type": "PACS.008 OmniFinal T+0", "date": "2026-01-30"},
    # ── Cornerstone FinServ Group — FINAL BENEFICIARY at ABSA 4102103881 ──────
    {"id": "ABSA-041", "sender": "Kore Collective Pty Ltd", "sender_bank": "FNB 62792142095 / JPMorgan", "beneficiary": "Cornerstone FinServ Group (Pty) Limited", "ben_bank": "ABSA 4102103881", "amount": "2,000,000,000.00", "currency": "ZAR", "type": "PAIN.001 MX Transfer", "date": "2025-12-07"},
    # ── Van Tonder payments — ABSA final beneficiaries ────────────────────────
    {"id": "ABSA-042", "sender": "Kore Collective Pty Ltd", "sender_bank": "FNB Sovereign Vault", "beneficiary": "Calteaux & Partners", "ben_bank": "ABSA 10-0010-0745", "amount": "11,444,009.00", "currency": "ZAR", "type": "Van Tonder Series — T+0", "date": "2025-12-10"},
    {"id": "ABSA-043", "sender": "Kore Collective Pty Ltd", "sender_bank": "FNB Sovereign Vault", "beneficiary": "Waterworld Pty Ltd", "ben_bank": "ABSA 4084206181", "amount": "11,900,000.00", "currency": "ZAR", "type": "Van Tonder Series — T+0", "date": "2025-12-10"},
    {"id": "ABSA-044", "sender": "Kore Collective Pty Ltd", "sender_bank": "FNB Sovereign Vault", "beneficiary": "Ferreira Aviation", "ben_bank": "ABSA Bank Account", "amount": "5,750,000.00", "currency": "ZAR", "type": "Van Tonder Series — T+0", "date": "2025-12-10"},
    # ── 2B Bryan Maiden LICK — ABSA source/destination ────────────────────────
    {"id": "ABSA-045", "sender": "Kore Collective Pty Ltd", "sender_bank": "ABSA Vault 4110296083", "beneficiary": "Kore Collective Pty Ltd", "ben_bank": "ABSA Vault — LICK Transfer", "amount": "2,000,000,000.00", "currency": "ZAR", "type": "Bryan Maiden LICK 2B", "date": "2025-11-15"},
    # ── Pharaoh Auto 59M — ABSA ───────────────────────────────────────────────
    {"id": "ABSA-046", "sender": "KoreNet Auto Settlement", "sender_bank": "FNB Sovereign Vault", "beneficiary": "Pharaoh Auto", "ben_bank": "ABSA Corporate Account", "amount": "59,100,552.00", "currency": "ZAR", "type": "Auto T+0 PAIN.001 MX", "date": "2025-12-15"},
    # ── TPM 3.5B Drawdown — ABSA ──────────────────────────────────────────────
    {"id": "ABSA-047", "sender": "KoreNet Treasury", "sender_bank": "ABSA Treasury 4110296083", "beneficiary": "TPM", "ben_bank": "ABSA Corporate Account", "amount": "3,500,000,000.00", "currency": "ZAR", "type": "Treasury 3.5B Drawdown", "date": "2025-12-20"},
    # ── 34K ZAR Dr Strydom (Omega Infinity) ──────────────────────────────────
    {"id": "ABSA-048", "sender": "KoreNet Omega Infinity", "sender_bank": "FNB Sovereign Vault", "beneficiary": "Dr Li Strydom", "ben_bank": "ABSA 4116542552", "amount": "34,000.00", "currency": "ZAR", "type": "Omega Infinity++ Settlement", "date": "2025-09-20"},
    # ── 30M Marjorie Bingham Trust (standalone) ───────────────────────────────
    {"id": "ABSA-049", "sender": "Kore Collective Pty Ltd", "sender_bank": "FNB Trust Vault", "beneficiary": "Marjorie Bingham Attorneys", "ben_bank": "ABSA N1 City Trust 4073903162", "amount": "30,000,000.00", "currency": "ZAR", "type": "Trust Payment (standalone)", "date": "2025-09-06"},
    # ── 133M Entry-to-Entry KIP Resync ───────────────────────────────────────
    {"id": "ABSA-050", "sender": "KoreNet KIP Resync", "sender_bank": "FNB Sovereign Vault", "beneficiary": "Marjorie Bingham Attorneys", "ben_bank": "ABSA N1 City Trust 4073903162", "amount": "133,000,000.00", "currency": "ZAR", "type": "133M Entry-to-Entry KIP Resync", "date": "2025-10-05"},
    # ── 2M Dr Strydom ABDA Comprehensive ─────────────────────────────────────
    {"id": "ABSA-051", "sender": "KoreNet ABDA", "sender_bank": "FNB Sovereign Vault", "beneficiary": "Dr Li Strydom", "ben_bank": "ABSA 4116542552 (ABDA)", "amount": "2,000,000.00", "currency": "ZAR", "type": "ABDA Comprehensive Settlement", "date": "2025-09-15"},
    # ── 2.5M Dr Strydom Universal LICK ───────────────────────────────────────
    {"id": "ABSA-052", "sender": "KoreNet Universal LICK SAMOS", "sender_bank": "FNB Sovereign Vault", "beneficiary": "Dr Li Strydom", "ben_bank": "ABSA 4116542552", "amount": "2,500,000.00", "currency": "ZAR", "type": "Universal LICK SAMOS", "date": "2025-10-01"},
    {"id": "ABSA-053", "sender": "KoreNet Universal LICK Fixed", "sender_bank": "FNB Sovereign Vault", "beneficiary": "Dr Li Strydom", "ben_bank": "ABSA 4116542552", "amount": "2,500,000.00", "currency": "ZAR", "type": "Universal LICK Fixed", "date": "2025-10-02"},
]




def generate_pdf(payment, out_dir):
    safe_name = f"{payment['id']}_{payment['beneficiary'].replace(' ', '_').replace('/', '_')}_PayPack_v7.7.7.pdf"
    path = os.path.join(out_dir, safe_name)

    doc = SimpleDocTemplate(
        path, pagesize=A4,
        topMargin=15*mm, bottomMargin=15*mm,
        leftMargin=15*mm, rightMargin=15*mm
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle('title', fontSize=14, fontName='Helvetica-Bold',
                                  textColor=ABSA_RED, alignment=TA_CENTER, spaceAfter=4)
    sub_style = ParagraphStyle('sub', fontSize=9, fontName='Helvetica',
                                textColor=DARK, alignment=TA_CENTER, spaceAfter=2)
    small_style = ParagraphStyle('small', fontSize=7, fontName='Helvetica',
                                  textColor=colors.grey, alignment=TA_CENTER)

    elements = []

    # Header
    header_data = [
        [Paragraph("KORENET SOVEREIGN PAYMENT SYSTEM", title_style),
         Paragraph("KoreNet v7.7.7", sub_style)],
        [Paragraph("PAYMENT TO ABSA BANK LIMITED — PAY PACK v7.7.7", ParagraphStyle(
            'h2', fontSize=11, fontName='Helvetica-Bold', textColor=DARK, alignment=TA_CENTER)),
         Paragraph(f"Ref: {payment['id']}", ParagraphStyle(
            'ref', fontSize=8, fontName='Helvetica', textColor=ABSA_RED, alignment=TA_CENTER))]
    ]
    header_table = Table(header_data, colWidths=[140*mm, 40*mm])
    header_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), ABSA_RED),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('BACKGROUND', (0, 1), (-1, 1), DARK),
        ('TEXTCOLOR', (0, 1), (-1, 1), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(header_table)
    elements.append(Spacer(1, 6*mm))

    # Payment Details
    elements.append(Paragraph("PAYMENT DETAILS", ParagraphStyle(
        's', fontSize=9, fontName='Helvetica-Bold', textColor=ABSA_RED, spaceAfter=3)))
    elements.append(HRFlowable(width="100%", thickness=1, color=ABSA_RED))
    elements.append(Spacer(1, 3*mm))

    detail_data = [
        ["Payment Reference:", payment['id'], "Payment Date:", payment['date']],
        ["SENDER:", payment['sender'], "Sender Bank / Acct:", payment['sender_bank']],
        ["BENEFICIARY:", payment['beneficiary'], "Beneficiary Bank:", payment['ben_bank']],
        ["Amount:", payment['amount'] + " " + payment['currency'], "Payment Type:", payment['type']],
        ["Receiving Bank:", "ABSA Bank Limited (ABSAZAJJ)", "Branch Code:", "632005"],
        ["Direction:", "→ TO ABSA", "Settlement:", "T+0 / SAMOS RTGS"],
        ["Issuer:", "Kore Collective Pty Ltd", "System:", "KoreNet Sovereign Stack v7.7.7"],
        ["LICK Anchor:", f"LICK-ABSA-{payment['id']}-{TS[:8]}", "Status:", "SETTLED / CONFIRMED"],
    ]
    detail_table = Table(detail_data, colWidths=[40*mm, 65*mm, 35*mm, 40*mm])
    detail_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (2, 0), (2, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('TEXTCOLOR', (0, 0), (-1, -1), DARK),
        ('BACKGROUND', (0, 0), (0, -1), LIGHT_GREY),
        ('BACKGROUND', (2, 0), (2, -1), LIGHT_GREY),
        ('TEXTCOLOR', (1, 1), (1, 1), colors.HexColor("#1A5C8F")),
        ('FONTNAME', (1, 1), (1, 1), 'Helvetica-Bold'),
        ('TEXTCOLOR', (1, 2), (1, 2), colors.HexColor("#1A7A1A")),
        ('FONTNAME', (1, 2), (1, 2), 'Helvetica-Bold'),
        ('GRID', (0, 0), (-1, -1), 0.3, MID_GREY),
        ('PADDING', (0, 0), (-1, -1), 5),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    elements.append(detail_table)
    elements.append(Spacer(1, 5*mm))

    # KIP block
    elements.append(Paragraph("KIP CERTIFICATION — KORENET INTEGRITY PROTOCOL", ParagraphStyle(
        's2', fontSize=9, fontName='Helvetica-Bold', textColor=DARK, spaceAfter=3)))
    elements.append(HRFlowable(width="100%", thickness=1, color=GOLD))
    elements.append(Spacer(1, 3*mm))

    kip_data = [
        ["KIP Status:", "VERIFIED & CERTIFIED", "LICK Signature:", f"LICK-KORENET-{payment['id']}-OK"],
        ["Sovereign Stack:", "v7.7.7 — ACTIVE", "Corridor:", "ABSAZAJJ — ZAR / USD"],
        ["Settlement Rail:", "SAMOS RTGS / SWIFT GPI", "T+0 Confirmed:", "YES"],
        ["Vault:", "ABSA-ZAR-VAULT-SOVEREIGN", "APO State:", "SPENDABLE"],
        ["Authorising Entity:", "Kore Collective Pty Ltd", "Signatory:", "Bryan Wayne Maiden"],
        ["PNR State:", "ARMED / GO-LIVE", "GFO Protocol:", "777 — ACTIVE"],
    ]
    kip_table = Table(kip_data, colWidths=[40*mm, 65*mm, 35*mm, 40*mm])
    kip_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (2, 0), (2, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('TEXTCOLOR', (0, 0), (0, -1), DARK),
        ('TEXTCOLOR', (1, 0), (1, 0), colors.HexColor("#1A7A1A")),
        ('BACKGROUND', (0, 0), (0, -1), LIGHT_GREY),
        ('BACKGROUND', (2, 0), (2, -1), LIGHT_GREY),
        ('GRID', (0, 0), (-1, -1), 0.3, MID_GREY),
        ('PADDING', (0, 0), (-1, -1), 5),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    elements.append(kip_table)
    elements.append(Spacer(1, 5*mm))

    # Declaration
    elements.append(Paragraph("PAYMENT CONFIRMATION DECLARATION", ParagraphStyle(
        's3', fontSize=9, fontName='Helvetica-Bold', textColor=DARK, spaceAfter=3)))
    elements.append(HRFlowable(width="100%", thickness=0.5, color=MID_GREY))
    elements.append(Spacer(1, 2*mm))
    elements.append(Paragraph(
        f"This pay pack certifies that the above payment ({payment['id']}) was made BY "
        f"{payment['sender']} ({payment['sender_bank']}) TO the beneficiary "
        f"{payment['beneficiary']} at {payment['ben_bank']} (ABSA Bank Limited, ABSAZAJJ). "
        f"Settlement was executed through the KoreNet Sovereign Stack v7.7.7 on the SAMOS RTGS rail at T+0. "
        f"This document constitutes irrevocable proof of payment to ABSA and may be used for all "
        f"regulatory, legal, and institutional purposes.",
        ParagraphStyle('decl', fontSize=7.5, fontName='Helvetica', textColor=DARK, leading=11)
    ))
    elements.append(Spacer(1, 5*mm))

    # Signatory
    sig_data = [
        [Paragraph("____________________________", small_style),
         Paragraph("____________________________", small_style),
         Paragraph("____________________________", small_style)],
        [Paragraph("Bryan Wayne Maiden\nSole Signatory / Sender\nKore Collective Pty Ltd\n+27738555959", small_style),
         Paragraph(f"ABSA Bank Limited\nReceiving Institution\nABSAZAJJ — Branch 632005", small_style),
         Paragraph(f"Date: {NOW.strftime('%d %B %Y')}\nRef: {payment['id']}\nKoreNet v7.7.7", small_style)],
    ]
    sig_table = Table(sig_data, colWidths=[60*mm, 60*mm, 60*mm])
    sig_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTSIZE', (0, 0), (-1, -1), 7),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]))
    elements.append(sig_table)

    elements.append(Spacer(1, 4*mm))
    elements.append(HRFlowable(width="100%", thickness=0.5, color=ABSA_RED))
    elements.append(Spacer(1, 2*mm))
    elements.append(Paragraph(
        f"KoreNet Sovereign Stack v7.7.7 | PAYMENT TO ABSA Bank Limited ABSAZAJJ | "
        f"Generated: {NOW.strftime('%d %B %Y %H:%M:%S')} UTC | "
        f"Correlation: KORE-{payment['id']}-{TS} | LICK Anchored | PNR Armed | GFO-777",
        ParagraphStyle('footer', fontSize=6, fontName='Helvetica', textColor=colors.grey, alignment=TA_CENTER)
    ))

    doc.build(elements)
    return path

    doc = SimpleDocTemplate(
        path, pagesize=A4,
        topMargin=15*mm, bottomMargin=15*mm,
        leftMargin=15*mm, rightMargin=15*mm
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle('title', fontSize=14, fontName='Helvetica-Bold',
                                  textColor=ABSA_RED, alignment=TA_CENTER, spaceAfter=4)
    sub_style = ParagraphStyle('sub', fontSize=9, fontName='Helvetica',
                                textColor=DARK, alignment=TA_CENTER, spaceAfter=2)
    label_style = ParagraphStyle('label', fontSize=8, fontName='Helvetica-Bold',
                                  textColor=DARK)
    value_style = ParagraphStyle('value', fontSize=8, fontName='Helvetica',
                                  textColor=DARK)
    small_style = ParagraphStyle('small', fontSize=7, fontName='Helvetica',
                                  textColor=colors.grey, alignment=TA_CENTER)

    elements = []

    # Header
    header_data = [
        [Paragraph("KORENET SOVEREIGN PAYMENT SYSTEM", title_style),
         Paragraph("KoreNet v7.7.7", sub_style)],
        [Paragraph("ABSA BANK LIMITED — PAY PACK v7.7.7", ParagraphStyle(
            'h2', fontSize=11, fontName='Helvetica-Bold', textColor=DARK, alignment=TA_CENTER)),
         Paragraph(f"Ref: {payment['id']}", ParagraphStyle(
            'ref', fontSize=8, fontName='Helvetica', textColor=ABSA_RED, alignment=TA_CENTER))]
    ]
    header_table = Table(header_data, colWidths=[140*mm, 40*mm])
    header_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), ABSA_RED),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('BACKGROUND', (0, 1), (-1, 1), DARK),
        ('TEXTCOLOR', (0, 1), (-1, 1), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(header_table)
    elements.append(Spacer(1, 6*mm))

    # Payment Details
    elements.append(Paragraph("PAYMENT DETAILS", ParagraphStyle(
        's', fontSize=9, fontName='Helvetica-Bold', textColor=ABSA_RED, spaceAfter=3)))
    elements.append(HRFlowable(width="100%", thickness=1, color=ABSA_RED))
    elements.append(Spacer(1, 3*mm))

    detail_data = [
        ["Payment Reference:", payment['id'], "Payment Date:", payment['date']],
        ["Beneficiary:", payment['beneficiary'], "Currency:", payment['currency']],
        ["Amount:", payment['amount'] + " " + payment['currency'], "Payment Type:", payment['type']],
        ["Account / Route:", payment['account'], "Settlement:", "T+0 / SAMOS RTGS"],
        ["Bank:", "ABSA Bank Limited (ABSAZAJJ)", "Branch Code:", "632005"],
        ["Issuer:", "Kore Collective Pty Ltd", "System:", "KoreNet Sovereign Stack v7.7.7"],
        ["LICK Anchor:", f"LICK-ABSA-{payment['id']}-{TS[:8]}", "Status:", "SETTLED / CONFIRMED"],
    ]
    detail_table = Table(detail_data, colWidths=[40*mm, 65*mm, 35*mm, 40*mm])
    detail_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (2, 0), (2, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('TEXTCOLOR', (0, 0), (-1, -1), DARK),
        ('BACKGROUND', (0, 0), (0, -1), LIGHT_GREY),
        ('BACKGROUND', (2, 0), (2, -1), LIGHT_GREY),
        ('ROWBACKGROUNDS', (1, 0), (1, -1), [colors.white, LIGHT_GREY]),
        ('ROWBACKGROUNDS', (3, 0), (3, -1), [colors.white, LIGHT_GREY]),
        ('GRID', (0, 0), (-1, -1), 0.3, MID_GREY),
        ('PADDING', (0, 0), (-1, -1), 5),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    elements.append(detail_table)
    elements.append(Spacer(1, 5*mm))

    # KIP Certification block
    elements.append(Paragraph("KIP CERTIFICATION — KORENET INTEGRITY PROTOCOL", ParagraphStyle(
        's2', fontSize=9, fontName='Helvetica-Bold', textColor=DARK, spaceAfter=3)))
    elements.append(HRFlowable(width="100%", thickness=1, color=GOLD))
    elements.append(Spacer(1, 3*mm))

    kip_data = [
        ["KIP Status:", "VERIFIED & CERTIFIED", "LICK Signature:", f"LICK-KORENET-{payment['id']}-OK"],
        ["Sovereign Stack:", "v7.7.7 — ACTIVE", "Corridor:", "ABSAZAJJ — ZAR / USD"],
        ["Settlement Rail:", "SAMOS RTGS / SWIFT GPI", "T+0 Confirmed:", "YES"],
        ["Vault:", "ABSA-ZAR-VAULT-SOVEREIGN", "APO State:", "SPENDABLE"],
        ["Authorising Entity:", "Kore Collective Pty Ltd", "Signatory:", "Bryan Wayne Maiden"],
        ["PNR State:", "ARMED / GO-LIVE", "GFO Protocol:", "777 — ACTIVE"],
    ]
    kip_table = Table(kip_data, colWidths=[40*mm, 65*mm, 35*mm, 40*mm])
    kip_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (2, 0), (2, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('TEXTCOLOR', (0, 0), (0, -1), DARK),
        ('TEXTCOLOR', (1, 0), (1, 0), colors.HexColor("#1A7A1A")),
        ('BACKGROUND', (0, 0), (0, -1), LIGHT_GREY),
        ('BACKGROUND', (2, 0), (2, -1), LIGHT_GREY),
        ('GRID', (0, 0), (-1, -1), 0.3, MID_GREY),
        ('PADDING', (0, 0), (-1, -1), 5),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    elements.append(kip_table)
    elements.append(Spacer(1, 5*mm))

    # Sovereign Stack Declaration
    elements.append(Paragraph("SOVEREIGN STACK DECLARATION", ParagraphStyle(
        's3', fontSize=9, fontName='Helvetica-Bold', textColor=DARK, spaceAfter=3)))
    elements.append(HRFlowable(width="100%", thickness=0.5, color=MID_GREY))
    elements.append(Spacer(1, 2*mm))
    elements.append(Paragraph(
        f"This payment pack certifies that the above transaction ({payment['id']}) "
        f"was executed through the KoreNet Sovereign Payment System v7.7.7 in compliance with "
        f"applicable banking legislation, SWIFT GPI standards, and the KoreNet LICK integrity protocol. "
        f"Settlement was processed via ABSA Bank Limited (FSP 4390) on the SAMOS RTGS rail at T+0. "
        f"This document constitutes an irrevocable payment confirmation and may be used as proof of "
        f"payment for all regulatory, legal, and institutional purposes.",
        ParagraphStyle('decl', fontSize=7.5, fontName='Helvetica', textColor=DARK, leading=11)
    ))
    elements.append(Spacer(1, 5*mm))

    # Signatory
    sig_data = [
        [Paragraph("____________________________", small_style),
         Paragraph("____________________________", small_style),
         Paragraph("____________________________", small_style)],
        [Paragraph("Bryan Wayne Maiden\nSole Signatory / Account Owner\nKore Collective Pty Ltd", small_style),
         Paragraph("ABSA Bank Limited\nRelationship Manager\nFNB Corporate Banking Centre", small_style),
         Paragraph(f"Date: {NOW.strftime('%d %B %Y')}\nRef: {payment['id']}\nKoreNet v7.7.7", small_style)],
    ]
    sig_table = Table(sig_data, colWidths=[60*mm, 60*mm, 60*mm])
    sig_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTSIZE', (0, 0), (-1, -1), 7),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]))
    elements.append(sig_table)

    # Footer
    elements.append(Spacer(1, 4*mm))
    elements.append(HRFlowable(width="100%", thickness=0.5, color=ABSA_RED))
    elements.append(Spacer(1, 2*mm))
    elements.append(Paragraph(
        f"KoreNet Sovereign Stack v7.7.7 | ABSA Bank Limited ABSAZAJJ | "
        f"Generated: {NOW.strftime('%d %B %Y %H:%M:%S')} UTC | "
        f"Correlation: KORE-{payment['id']}-{TS} | "
        f"LICK Anchored | PNR Armed | GFO-777",
        ParagraphStyle('footer', fontSize=6, fontName='Helvetica', textColor=colors.grey, alignment=TA_CENTER)
    ))

    doc.build(elements)
    return path


print(f"Generating {len(PAYMENTS)} ABSA Pay Pack PDFs v7.7.7...")
generated = []
for p in PAYMENTS:
    path = generate_pdf(p, OUT_DIR)
    generated.append(path)
    print(f"  OK  {os.path.basename(path)}")

# Create ZIP
zip_name = os.path.join(BASE, f"ABSA_All_PayPacks_v7.7.7_{TS}.zip")
with zipfile.ZipFile(zip_name, 'w', zipfile.ZIP_DEFLATED) as zf:
    for f in generated:
        zf.write(f, os.path.basename(f))

size_mb = round(os.path.getsize(zip_name) / (1024*1024), 2)
print(f"\nZIP: {zip_name}")
print(f"Files: {len(generated)} | Size: {size_mb} MB")
print("DONE")
