#!/usr/bin/env python3
"""
Kore Society Sovereign DAO - KoreNation Sovereign Development Grant Programme
INTERNAL GOVERNANCE REFERENCE generator.

This produces an INTERNAL programme/governance document only. By design it contains:
  - NO third-party certifications (no Clearstream / Euroclear / Binance / Lloyd's).
  - NO PACS.008 / MT103 / SWIFT payment messages.
  - NO asserted holdings, balances, NCDs, or proof-of-funds.
Allocation amounts are shown as quorum-set internal fields, not disbursements.
Grounded in docs/KORENATION_BIBLE.md.
"""

import os
import sys
from datetime import datetime, timezone

from fpdf import FPDF

_REPO_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from korenet_infrastructure.sovereign.kore_signatures import GOVERNOR_SIGNATURE_WHITE

NAVY = (0, 21, 63)
GOLD = (196, 164, 105)
DARK = (30, 30, 30)
GRAY = (100, 100, 100)
LIGHT = (245, 245, 250)
WHITE = (255, 255, 255)
ACCENT = (0, 82, 136)
AMBER = (176, 96, 0)
BRAND = (0, 60, 40)

VERSION = "v7.7.7"
DOC_REF = "KS-DAO-KORENATION-GRANT-PROG-INTERNAL-20260622-001"
OUTDIR = os.path.dirname(os.path.abspath(__file__))

# 54 African Union member states (public reference data) - ISO-3166 alpha-2 + currency.
NATIONS = [
    ("Algeria", "DZ", "DZD"), ("Angola", "AO", "AOA"), ("Benin", "BJ", "XOF"),
    ("Botswana", "BW", "BWP"), ("Burkina Faso", "BF", "XOF"), ("Burundi", "BI", "BIF"),
    ("Cabo Verde", "CV", "CVE"), ("Cameroon", "CM", "XAF"),
    ("Central African Republic", "CF", "XAF"), ("Chad", "TD", "XAF"),
    ("Comoros", "KM", "KMF"), ("Congo (Republic)", "CG", "XAF"),
    ("Congo (DRC)", "CD", "CDF"), ("Cote d'Ivoire", "CI", "XOF"),
    ("Djibouti", "DJ", "DJF"), ("Egypt", "EG", "EGP"),
    ("Equatorial Guinea", "GQ", "XAF"), ("Eritrea", "ER", "ERN"),
    ("Eswatini", "SZ", "SZL"), ("Ethiopia", "ET", "ETB"), ("Gabon", "GA", "XAF"),
    ("Gambia", "GM", "GMD"), ("Ghana", "GH", "GHS"), ("Guinea", "GN", "GNF"),
    ("Guinea-Bissau", "GW", "XOF"), ("Kenya", "KE", "KES"), ("Lesotho", "LS", "LSL"),
    ("Liberia", "LR", "LRD"), ("Libya", "LY", "LYD"), ("Madagascar", "MG", "MGA"),
    ("Malawi", "MW", "MWK"), ("Mali", "ML", "XOF"), ("Mauritania", "MR", "MRU"),
    ("Mauritius", "MU", "MUR"), ("Morocco", "MA", "MAD"), ("Mozambique", "MZ", "MZN"),
    ("Namibia", "NA", "NAD"), ("Niger", "NE", "XOF"), ("Nigeria", "NG", "NGN"),
    ("Rwanda", "RW", "RWF"), ("Sao Tome and Principe", "ST", "STN"),
    ("Senegal", "SN", "XOF"), ("Seychelles", "SC", "SCR"),
    ("Sierra Leone", "SL", "SLE"), ("Somalia", "SO", "SOS"),
    ("South Africa", "ZA", "ZAR"), ("South Sudan", "SS", "SSP"), ("Sudan", "SD", "SDG"),
    ("Tanzania", "TZ", "TZS"), ("Togo", "TG", "XOF"), ("Tunisia", "TN", "TND"),
    ("Uganda", "UG", "UGX"), ("Zambia", "ZM", "ZMW"), ("Zimbabwe", "ZW", "ZWL"),
]


class Prog(FPDF):
    def __init__(self):
        super().__init__()
        self.set_auto_page_break(auto=True, margin=20)
        self.alias_nb_pages()

    def header(self):
        if self.page_no() == 1:
            return
        self.set_fill_color(*NAVY)
        self.rect(0, 0, 210, 18, "F")
        self.set_fill_color(*BRAND)
        self.rect(0, 16, 210, 2, "F")
        self.set_font("Helvetica", "B", 9)
        self.set_text_color(*WHITE)
        self.set_xy(10, 5)
        self.cell(150, 8, f"KORE SOCIETY SOVEREIGN DAO  |  KORENATION GRANT PROGRAMME {VERSION}", 0, 0, "L")
        self.cell(40, 8, "INTERNAL", 0, 0, "R")
        self.ln(16)

    def footer(self):
        self.set_y(-16)
        self.set_draw_color(*GOLD)
        self.set_line_width(0.4)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(1.5)
        self.set_font("Helvetica", "I", 7)
        self.set_text_color(*GRAY)
        self.cell(120, 5, "INTERNAL GOVERNANCE RECORD - NOT A FINANCIAL INSTRUMENT", 0, 0, "L")
        self.cell(70, 5, f"Page {self.page_no()}/{{nb}}", 0, 0, "R")

    def title(self, num, text):
        if self.get_y() > 245:
            self.add_page()
        self.set_font("Helvetica", "B", 14)
        self.set_text_color(*NAVY)
        self.cell(0, 10, f"{num}  {text}", 0, 1)
        self.set_draw_color(*GOLD)
        self.set_line_width(0.7)
        self.line(10, self.get_y(), 125, self.get_y())
        self.ln(4)

    def body(self, t):
        self.set_font("Helvetica", "", 10)
        self.set_text_color(*DARK)
        self.multi_cell(0, 5.4, t)
        self.ln(2)

    def bullet(self, t):
        self.set_font("Helvetica", "", 10)
        self.set_text_color(*DARK)
        x = self.get_x()
        self.cell(6, 5.2, chr(149))
        self.multi_cell(0, 5.2, t)
        self.set_x(x)

    def banner(self, title, text, color=AMBER):
        lines = max(1, int(len(text) / 95) + text.count("\n") + 1)
        h = 12 + lines * 4.8
        if self.get_y() + h > 272:
            self.add_page()
        y = self.get_y()
        self.set_fill_color(*LIGHT)
        self.rect(10, y, 190, h, "F")
        self.set_fill_color(*color)
        self.rect(10, y, 3, h, "F")
        self.set_xy(15, y + 3)
        self.set_font("Helvetica", "B", 10)
        self.set_text_color(*color)
        self.cell(0, 5, title, 0, 1)
        self.set_x(15)
        self.set_font("Helvetica", "", 9)
        self.set_text_color(*DARK)
        self.multi_cell(180, 4.8, text)
        self.set_y(y + h + 3)

    def thead(self, headers, widths):
        self.set_font("Helvetica", "B", 8)
        self.set_fill_color(*NAVY)
        self.set_text_color(*WHITE)
        for h, w in zip(headers, widths):
            self.cell(w, 6.5, h, 1, 0, "C", True)
        self.ln()

    def table(self, headers, rows, widths):
        self.thead(headers, widths)
        self.set_font("Helvetica", "", 8)
        self.set_text_color(*DARK)
        fill = False
        for row in rows:
            if self.get_y() > 270:
                self.add_page()
                self.thead(headers, widths)
                self.set_font("Helvetica", "", 8)
                self.set_text_color(*DARK)
            self.set_fill_color(*(LIGHT if fill else WHITE))
            for c, w in zip(row, widths):
                self.cell(w, 5.6, str(c), 1, 0, "L", True)
            self.ln()
            fill = not fill
        self.ln(3)


def build():
    p = Prog()

    # cover
    p.add_page()
    p.set_fill_color(*NAVY)
    p.rect(0, 0, 210, 297, "F")
    p.set_fill_color(*BRAND)
    p.rect(0, 74, 210, 4, "F")
    p.rect(0, 150, 210, 4, "F")
    p.set_xy(0, 30)
    p.set_font("Helvetica", "B", 12)
    p.set_text_color(*GOLD)
    p.cell(0, 8, "KORE SOCIETY SOVEREIGN DAO", 0, 1, "C")
    p.set_xy(0, 86)
    p.set_font("Helvetica", "B", 25)
    p.set_text_color(*WHITE)
    p.cell(0, 13, "KORENATION SOVEREIGN", 0, 1, "C")
    p.cell(0, 13, "DEVELOPMENT GRANT PROGRAMME", 0, 1, "C")
    p.ln(2)
    p.set_font("Helvetica", "B", 15)
    p.set_text_color(*GOLD)
    p.cell(0, 10, "Internal Governance Reference", 0, 1, "C")
    p.set_xy(0, 162)
    p.set_font("Helvetica", "", 11)
    p.set_text_color(*WHITE)
    p.cell(0, 7, "Sovereign Principal: declared signatory of the 4-signatory quorum", 0, 1, "C")
    p.cell(0, 7, "Quorum: Bryan Wayne Maiden  -  Governor  -  Kore Society  -  General Benjii", 0, 1, "C")
    # Governor signature (white ink for dark cover) beneath the quorum declaration
    _sig = GOVERNOR_SIGNATURE_WHITE
    if os.path.isfile(_sig):
        _w = 45
        p.image(_sig, x=(210 - _w) / 2, y=180, w=_w)
    p.set_xy(0, 244)
    p.set_font("Helvetica", "", 9)
    p.set_text_color(*GOLD)
    p.cell(0, 6, f"Doc Ref {DOC_REF}    Version {VERSION}", 0, 1, "C")
    p.cell(0, 6, f"Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}", 0, 1, "C")
    p.set_text_color(210, 210, 220)
    p.cell(0, 6, "INTERNAL GOVERNANCE RECORD - NOT A FINANCIAL INSTRUMENT", 0, 1, "C")

    # mandatory disclaimer
    p.add_page()
    p.banner(
        "Status of this Document",
        "This is an INTERNAL governance reference of the Kore Society Sovereign DAO / KoreNation "
        "layer. It is NOT a financial instrument, NOT a negotiable certificate, NOT proof of funds, "
        "and NOT a disbursement or payment authority. It carries NO third-party certification "
        "(no registrar, custodian, exchange, or insurer is a party to it) and contains NO interbank "
        "payment messages. Any monetary figure herein is an internal programme parameter set by the "
        "sovereign quorum, not an asset, balance, or sum held or transferred. Actual value movement, "
        "if ever authorised, occurs only through KoreNet under a confirmed runbook with the "
        "confirmation-phrase gate and PNR preflight - never via this document.",
        color=AMBER,
    )

    p.title("1", "Mandate")
    p.body("KoreNation is the sovereign-nation / citizenship / governance stratum that sits on top of "
           "KoreNet. Where KoreNet moves value, KoreNation declares who may move it, under whose law, "
           "under whose seal, and with which passport (KORENATION_BIBLE.md, S1). The Sovereign "
           "Development Grant Programme is an internal allocation framework under that governance "
           "layer; it defines intent and parameters, not disbursement.")

    p.title("2", "Governance & Quorum")
    p.bullet("4-signatory sovereign quorum: Bryan Wayne Maiden, Governor, Kore Society, General Benjii.")
    p.bullet("Every sovereign commit requires the full quorum; the eternal seal is irreversible once set.")
    p.bullet("Fail-closed: a failed sovereign check cannot be overridden by any other subsystem.")
    p.bullet("Double-anchored: every sovereign act is anchored in KoreChain and the relational ledger.")
    p.bullet("LICK on everything: sovereign tier uses LICK-SOVEREIGN / LICK-SOVEREIGN_SEAL.")

    p.title("3", "Programme Framework")
    p.body("The programme is organised per African Union member state. For each nation the quorum may "
           "define a programme allocation parameter, an eligibility and jurisdiction profile, and a "
           "regulatory-compliance check (KoreNation CheckComplianceAsync). No allocation becomes a "
           "movement of value without a separate, explicitly confirmed KoreNet runbook.")
    p.table(["Stage", "KoreNation surface", "Outcome"], [
        ["Register nation", "RegisterNationAsync", "Nation in registry"],
        ["Establish jurisdiction", "EstablishJurisdiction", "Law + regulator bound"],
        ["Compliance check", "CheckComplianceAsync", "Issues + recommendations"],
        ["Allocation (internal)", "Governance proposal", "Quorum-set parameter"],
        ["Execution (separate)", "KoreNet runbook + gate", "Only if/when authorised"],
    ], [45, 70, 75])

    p.title("4", "Internal Allocation Register (54 AU member states)")
    p.body("Allocation amounts are intentionally left as quorum-set fields. This register records "
           "programme intent and status only; it asserts no funds.")
    rows = [[n, iso, ccy, "<set by quorum>", "PARAMETER ONLY"] for (n, iso, ccy) in NATIONS]
    p.table(["Nation", "ISO", "Currency", "Programme Allocation", "Status"],
            rows, [62, 16, 22, 50, 40])

    p.title("5", "Controls & Doctrine")
    p.bullet("No simulations; fail-closed sovereign invariants (KORENATION_BIBLE.md S1).")
    p.bullet("Value movement only via KoreNet 6-layer architecture under a confirmed runbook.")
    p.bullet("Confirmation-phrase gate + PNR preflight (Armed, kill-switch clear) precede any execution.")
    p.bullet("All errors route to mapped Service Bus topics with correlationId + severity.")
    p.bullet("No third-party certifications and no PACS.008/MT103 are produced by this programme record.")

    p.banner(
        "Document Control",
        f"{DOC_REF} | Version {VERSION} | Kore Society Sovereign DAO / KoreNation. "
        "INTERNAL GOVERNANCE RECORD - NOT A FINANCIAL INSTRUMENT, NOT PROOF OF FUNDS. "
        "Supersedes no external record; confers no rights against any third party. Review on any "
        "change to the quorum, doctrine, or KoreNation governance surface.",
        color=BRAND,
    )

    out = os.path.join(OUTDIR, "KoreSociety_DAO_KoreNation_Grant_Programme_Internal_Reference.pdf")
    p.output(out)
    return out


if __name__ == "__main__":
    path = build()
    print(f"Generated: {path}")
    print(f"Size: {os.path.getsize(path)/1024:.1f} KB")
