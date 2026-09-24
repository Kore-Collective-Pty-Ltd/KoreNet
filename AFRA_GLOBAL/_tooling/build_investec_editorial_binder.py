"""Apply the approved editorial proof to the complete source-linked JV binder."""

from __future__ import annotations

import ast
import csv
import io
import json
import math
import shutil
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from uuid import uuid4
from xml.sax.saxutils import escape
from zipfile import ZipFile, ZIP_DEFLATED

import pymupdf
from PIL import Image
from reportlab.lib.colors import HexColor
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, Table, TableStyle

import build_investec_design_proof as design
import build_investec_jv_binder as source


OUT = source.OUT / "editorial_with_afra_aid_brochure"
FINAL_NAME = "KORENATION_INVESTEC_BINDER_WITH_AFRA_AID.pdf"
COMPENDIUM = source.DOWNLOADS / "DOC-20260528-WA0032.pdf"
COMPENDIUM_TITLE = "Sovereign Licenses & Registrations Compendium"
AFRA_URL = "https://afra.korenet.cloud"
AFRA_DIRECTORY = AFRA_URL + "/directory.html"
WEB_REFERENCE = {
    "website": AFRA_URL, "directory": AFRA_DIRECTORY,
    "reviewed_date": "2026-09-09", "published_snapshot": "14 August 2026",
    "method": "Home and public-directory content retrieved using fetch_webpage",
    "limitation": "Directory inclusion confirms repository records; external statutory licensure, issuer authority and registry acceptance are not independently established.",
}
W = design.WIDTH
H = design.HEIGHT
LEFT = design.MARGIN
INNER = design.TEXT_WIDTH


class Editorial(design.Proof):
    def __init__(self, path):
        super().__init__(path)
        self.canvas.setTitle("KoreNation / Investec - Sovereign partnership proposal")
        self.entries = []

    def text(self, value, *args, **kwargs):
        value = value.replace("this is a design proof.", "this is a discussion draft.")
        return super().text(value, *args, **kwargs)

    def new_page(self, section, dark=False):
        if self.page:
            self.canvas.showPage()
        self.page += 1
        self.rect(0, 0, W, H, design.NAVY if dark else design.PAPER)
        self.text("KoreNation", LEFT, 27, 225, 20, color=design.PALE_GOLD if dark else design.NAVY)
        self.text("KORE COLLECTIVE", 408, 34, 145, 8, "Helvetica-Bold", design.PALE_GOLD if dark else design.SLATE)
        self.rule(LEFT, 64, INNER, design.GOLD)
        self.text(section.upper(), LEFT, 84, size=8, font="Helvetica-Bold", color=design.GOLD if dark else design.SLATE)
        self.rule(LEFT, 783, INNER, design.GOLD)
        self.canvas.setFont("Helvetica", 7)
        self.canvas.setFillColor(HexColor(design.PALE_GOLD if dark else design.SLATE))
        self.canvas.drawString(LEFT, 42, "CONFIDENTIAL  /  EXECUTIVE DISCUSSION DRAFT  /  NOT INVESTEC-ISSUED")
        self.canvas.drawRightString(W - LEFT, 42, f"09 SEP 2026    /    {getattr(self, 'folio_override', self.page):02d}")

    def entry(self, title):
        self.entries.append((title, self.page))

    def height(self, value, width, size=11, leading=16, font="Georgia"):
        paragraph = Paragraph(escape(value).replace("\n", "<br/>"),
                              ParagraphStyle("measure", fontName=font, fontSize=size, leading=leading))
        return paragraph.wrap(width, H)[1]

    def contents(self, entries):
        assert len(entries) <= 44, "Printed contents needs another page"
        for part in range(2):
            self.new_page(f"Reading guide / {part + 1:02d}")
            self.text("The proposal, at a glance." if part == 0 else "Evidence and supporting material.",
                      LEFT, 118, size=26, leading=34)
            self.text("Proposed terms are distinguished from bank-confirmed facts.\nBookmarks link to chapters and to the unchanged source annexures.",
                      LEFT, 177, size=10.5, color=design.SLATE, leading=16)
            self.rule(LEFT, 234, INNER)
            for index, (title, page) in enumerate(entries[part * 22:(part + 1) * 22]):
                top = 252 + index * 21
                self.text(title, LEFT, top, width=455, size=9, font="Helvetica")
                self.text(f"{page:02d}", 527, top, width=27, size=9, font="Helvetica-Bold")
            self.text("Country packs remain conditional proposals; the NCD register is an unverified candidate snapshot. The owner-supplied licence compendium and AFRA website are now referenced. Their contents require independent verification; authoritative NCD selection remains unresolved. Brand marks do not establish regulatory approval.",
                      LEFT, 733, size=8, font="Helvetica", color=design.SLATE, leading=11)

    def chapter(self, chapter, number):
        label = f"{number:02d} / {chapter['title']}"
        self.new_page(label)
        self.entry(chapter["title"])
        title_end = self.text(chapter["title"], LEFT, 119, size=27, leading=34)
        top = title_end + 39
        for index, (heading, body) in enumerate(chapter["paragraphs"]):
            heading_height = self.height(heading, 382, 14, 19)
            body_height = self.height(body, 382)
            required = heading_height + 15 + body_height
            if top + required > 723:
                self.page_source(chapter["sources"])
                self.new_page(label + " / continued")
                title_end = self.text(chapter["title"], LEFT, 119, size=25, leading=32)
                top = title_end + 39
            assert top + required < 725, (chapter["title"], heading, "paragraph does not fit")
            self.text(f"{index + 1:02d}", LEFT, top, width=82, size=34, color=design.GOLD)
            end = self.text(heading, 168, top, width=382, size=14, leading=19)
            end = self.text(body, 168, end + 15, width=382, size=11, leading=16)
            top = end + 33
            if index < len(chapter["paragraphs"]) - 1 and top < 710:
                self.rule(168, top - 12, 384)
        self.page_source(chapter["sources"])

    def page_source(self, keys):
        self.text("SOURCE BASIS: " + keys + " / See source register. Design and proposed terms are not evidence of bank acceptance.",
                  LEFT, 756, size=7, font="Helvetica", color=design.SLATE, leading=10)

    def table(self, rows, widths, top, size=9, measure_only=False):
        cells = []
        for index, row in enumerate(rows):
            style = ParagraphStyle("cell", fontName="Helvetica-Bold" if index == 0 else "Helvetica",
                                   fontSize=size, leading=size * 1.5,
                                   textColor=HexColor(design.NAVY if index == 0 else design.SLATE))
            cells.append([Paragraph(escape(str(value)), style) for value in row])
        table = Table(cells, colWidths=widths)
        table.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LINEBELOW", (0, 0), (-1, 0), 1, HexColor(design.GOLD)),
            ("LINEBELOW", (0, 1), (-1, -1), 0.4, HexColor(design.LINE)),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 13),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ]))
        _, height = table.wrap(INNER, H)
        if measure_only:
            return height
        assert top + height < 728, (self.page, "table overflow", top + height)
        table.drawOn(self.canvas, LEFT, H - top - height)
        return top + height

    def table_pages(self, header, rows, widths, top, bottom=710, size=9):
        pages = []
        current = []
        for row in rows:
            candidate = [header, *current, row]
            if top + self.table(candidate, widths, top, size, measure_only=True) > bottom:
                assert current, "An appendix row exceeds the available page height"
                pages.append([header, *current])
                current = []
                assert top + self.table([header, row], widths, top, size, measure_only=True) <= bottom
            current.append(row)
        if current:
            pages.append([header, *current])
        assert [row for page in pages for row in page[1:]] == rows
        for index, page in enumerate(pages[:-1]):
            next_row = pages[index + 1][1]
            assert top + self.table([*page, next_row], widths, top, size, measure_only=True) > bottom
        return pages

    def ownership(self):
        self.new_page("Visual brief / Ownership and responsibilities", dark=True)
        self.entry("Visual brief: ownership and responsibilities")
        self.text("Shared purpose.\nDefined decision rights.", LEFT, 120, size=30, color=design.WHITE, leading=39)
        self.text("51%", LEFT, 250, width=230, size=60, color=design.PALE_GOLD)
        self.text("49%", 334, 250, width=210, size=60, color=design.PALE_GOLD)
        self.text("KORE / PROPOSED", LEFT, 342, width=225, size=9, font="Helvetica-Bold", color=design.WHITE)
        self.text("INVESTEC / PROPOSED", 334, 342, width=210, size=9, font="Helvetica-Bold", color=design.WHITE)
        split = float(Decimal("0.51")) * INNER
        self.rect(LEFT, 388, split, 13, design.GOLD)
        self.rect(LEFT + split, 388, INNER - split, 13, design.BLUE)
        self.text("Proportional ownership illustration; not a concluded agreement.", LEFT, 419, size=8, font="Helvetica", color=design.PALE_GOLD)
        for index, (title, body) in enumerate([
            ("Economic ownership", "Kore's proposed 51/49 split remains distinct from the supplied 50/50 and 40/60 alternatives."),
            ("Board representation", "Three nominees per party and an independent chair are proposed; a casting vote is not assumed."),
            ("Reserved matters", "Capital, risk appetite, client-asset use, debt portfolios and related-party dealings need explicit agreement.")]):
            top = 470 + index * 83
            self.rule(LEFT, top, INNER, design.BLUE)
            self.text(title, LEFT, top + 16, width=166, size=13, color=design.PALE_GOLD)
            self.text(body, 230, top + 16, width=320, size=10.5, color=design.WHITE, leading=15)
        self.text("Source U: proponent instructions and supplied comments; no authenticated bank acceptance or legal control determination is implied.",
                  LEFT, 749, size=8, font="Helvetica", color=design.PALE_GOLD, leading=11)

    def integration(self):
        self.new_page("Visual brief / Bank integration architecture")
        self.entry("Visual brief: bank integration architecture")
        self.text("Connect the channels.\nPreserve the evidence.", LEFT, 119, size=29, leading=37)
        self.text("Bank records remain authoritative for balances and final credit.\nKore interfaces preserve provenance; they do not create settlement.",
                  LEFT, 215, size=11, color=design.SLATE, leading=17)
        rows = [
            ("BANK CHANNELS", "API / host-to-host / secure files", "Authenticated origin; agreed statements, payment and status profiles."),
            ("VALIDATE", "Identity / permissions / message checks", "Reject replay and duplicate instructions; quarantine unsupported evidence."),
            ("RECONCILE", "Source record / obligation / receipt", "Match currency, value date, amount and status. A timeout remains unknown."),
            ("CONTROLLED SERVICES", "Treasury / payroll / KoreOne", "Separate maker, checker and reviewer. Keep roles and permitted uses explicit."),
        ]
        for index, (label, title, detail) in enumerate(rows):
            top = 295 + index * 98
            self.rule(LEFT, top, INNER)
            self.text(f"{index + 1:02d}", LEFT, top + 16, 61, 24, color=design.GOLD)
            self.text(label, 116, top + 12, 435, 8, "Helvetica-Bold", design.SLATE)
            self.text(title, 116, top + 32, 435, 13)
            self.text(detail, 116, top + 60, 435, 9.5, "Helvetica", design.SLATE, leading=13)
            if index < 3:
                self.canvas.setStrokeColor(HexColor(design.GOLD))
                self.canvas.setLineWidth(1)
                self.canvas.line(62, H - top - 61, 62, H - top - 94)
                self.canvas.line(62, H - top - 94, 58, H - top - 87)
                self.canvas.line(62, H - top - 94, 66, H - top - 87)
        self.rect(LEFT, 716, INNER, 38, design.NAVY)
        self.text("ACROSS EVERY LAYER  /  Audit, privacy, incident response and tested continuity",
                  LEFT + 13, 728, INNER - 26, 8.5, "Helvetica", design.WHITE)

    def assets(self):
        self.new_page("Visual brief / Asset admission")
        self.entry("Visual brief: asset admission")
        self.text("Evidence before value.\nAcceptance before AUM.", LEFT, 119, size=29, leading=37)
        self.text("One asset, one traceable decision. Pending assets are not admitted\nsimply because they appear in a portfolio presentation.",
                  LEFT, 215, size=11, color=design.SLATE, leading=17)
        rows = [
            ("1. Mandate", "Competent owner and authority to instruct", "Not a title, introduction or unsigned letter"),
            ("2. Rights", "Verified scope, expiry, title and restrictions", "Not processing/registration labels"),
            ("3. Substance", "Existence, location, custody and quantities", "Not mixed units or an internal certificate"),
            ("4. Value", "Independent technical and economic assessment", "Not gross in-ground headline values"),
            ("5. Admission", "Bank-accepted interest, limits and haircut", "Not tokenisation or a ledger entry"),
        ]
        self.table([("CHECK", "REQUIRED EVIDENCE", "NOT A SUBSTITUTE"), *rows], [82, 220, INNER - 302], 298, 9.5)
        for index, (title, body) in enumerate([
            ("ADMIT", "Only the accepted legal interest and valuation."),
            ("HOLD", "Keep missing or conflicting evidence visible."),
            ("EXCLUDE", "Do not use unsupported assets as collateral.")]):
            left = LEFT + index * 174
            self.rule(left, 646, 157, design.GOLD, 1)
            self.text(title, left, 663, 157, 10, "Helvetica-Bold", design.NAVY)
            self.text(body, left, 688, 155, 10, leading=14)
        self.text("Source: proponent requirements and ACE source presentations. No title, valuation, reserve, custody or bank-acceptance conclusion is made by this diagram.",
                  LEFT, 750, size=8, font="Helvetica", color=design.SLATE, leading=11)

    def afra_aid(self):
        self.new_page("AFRA-AID / Proposed citizen benefits", dark=True)
        self.entry("AFRA-AID brochure and programme infographic")
        self.text("AFRA-AID", LEFT, 119, size=41, color=design.WHITE)
        self.text("A foundation for everyday life.", LEFT, 191, size=24, color=design.PALE_GOLD)
        self.text("A proposed development offering within KoreNation: connecting income, covered care and learning with fair access and accountable local delivery.",
                  LEFT, 242, size=12, color=design.WHITE, leading=19)
        self.rule(LEFT, 322, INNER, design.GOLD)
        self.text("US$500", LEFT, 349, width=270, size=53, color=design.PALE_GOLD)
        self.text("PROPOSED MONTHLY UBI", 329, 359, width=225, size=9, font="Helvetica-Bold", color=design.PALE_GOLD)
        self.text("Per eligible person.\nNot an adopted payment schedule.", 329, 383, width=225, size=11, color=design.WHITE, leading=17)
        for index, (heading, body) in enumerate([
            ("COVERED CARE", "Free at the point of delivery through appropriately qualified local providers."),
            ("COVERED EDUCATION", "Free at the point of delivery, with local curriculum and recognition requirements."),
            ("PROGRAMME ACCESS", "A proposed sovereign programme passport: not citizenship, a visa or a travel document.")]):
            top = 465 + index * 81
            self.rule(LEFT, top, INNER, design.BLUE)
            self.text(heading, LEFT, top + 17, width=174, size=9, font="Helvetica-Bold", color=design.PALE_GOLD)
            self.text(body, 231, top + 14, width=321, size=11, color=design.WHITE, leading=16)
        self.text("PROPOSED PACKAGE / NOT AN ENROLMENT ANNOUNCEMENT", LEFT, 724, size=8, font="Helvetica-Bold", color=design.PALE_GOLD)
        self.text("Subject to funding, local permissions, eligibility, covered scope and provider capacity.\nSource U: owner-proposed US$500 benefit. Sources A, H, E, I: programme designs.",
                  LEFT, 745, size=7.5, font="Helvetica", color=design.WHITE, leading=11)

        self.new_page("AFRA-AID / Programme infographic")
        self.text("Connected support.\nDistinct responsibilities.", LEFT, 119, size=29, leading=37)
        self.text("A service network around the person, not a condition that every person must participate in every programme.",
                  LEFT, 211, size=11, color=design.SLATE, leading=17)
        center_x, center_top = 297, 423
        nodes = [(LEFT, 292, "INCOME", "Proposed monthly support\nwithin an eligible cohort"),
                 (336, 292, "HEALTHCARE", "Covered services\nwith qualified providers"),
                 (LEFT, 482, "EDUCATION", "Covered learning\nand verified recognition"),
                 (336, 482, "ACCESS", "Programme passport concept\nwith privacy safeguards")]
        for left, top, heading, body in nodes:
            edge_x = left + 214 if left == LEFT else left
            edge_top = top + 53
            self.canvas.setStrokeColor(HexColor(design.GOLD))
            self.canvas.setLineWidth(1.2)
            self.canvas.line(center_x, H - center_top, edge_x, H - edge_top)
        for left, top, heading, body in nodes:
            self.rect(left, top, 214, 110, design.NAVY)
            self.text(heading, left + 14, top + 17, width=186, size=9, font="Helvetica-Bold", color=design.PALE_GOLD)
            self.text(body, left + 14, top + 43, width=186, size=10.5, color=design.WHITE, leading=16)
        self.canvas.setFillColor(HexColor(design.PAPER))
        self.canvas.setStrokeColor(HexColor(design.GOLD))
        self.canvas.circle(center_x, H - center_top, 40, stroke=1, fill=1)
        self.text("PERSON", 265, 411, width=65, size=11, font="Helvetica-Bold")
        self.text("THE WIDER PROGRAMME", LEFT, 623, size=9, font="Helvetica-Bold", color=design.SLATE)
        self.text("Housing / livelihoods / food systems\nInfrastructure / digital inclusion / climate resilience", LEFT, 650, size=16, leading=24)
        self.text("These are planning areas, not guaranteed homes, jobs, devices or additional cash entitlements. Links are conceptual, not measured impact. Optional work, training or research must not become a condition for UBI within its eligible cohort.",
                  LEFT, 714, size=9, color=design.SLATE, leading=13)
        self.text("Source basis: A H E I and owner instruction U. Proposed design; no service delivery established.",
                  LEFT, 762, size=7, font="Helvetica", color=design.SLATE, leading=9)

        self.new_page("AFRA-AID / Banking partnership and safeguards")
        self.text("Turn programme intent\ninto accountable delivery.", LEFT, 119, size=27, leading=35)
        self.text("The proposed role for a banking partner is to support lawful, traceable services, not to certify outcomes or choose clinical and learning decisions.",
                  LEFT, 211, size=11, color=design.SLATE, leading=17)
        stages = [
            ("01", "Verify the local commitment", "Confirm the competent client, eligible cohort, covered services, accountable providers and the full funded horizon before enrolment."),
            ("02", "Enable controlled delivery", "Assess appropriate accounts, provider payments and disbursement channels, with authorisation, beneficiary checks and accessible customer support."),
            ("03", "Reconcile what happened", "Use bank-originated evidence for receipts. Keep a referral, enrolment, payment submission and actual outcome distinct. Unresolved status is not success."),
            ("04", "Protect people and review", "Require safeguarding, proportionate data collection, fair review and independent reporting routes. Publish evidenced results and limitations, including poor outcomes.")]
        for index, (number, title, body) in enumerate(stages):
            top = 297 + index * 94
            self.rule(LEFT, top, INNER)
            self.text(number, LEFT, top + 13, width=55, size=24, color=design.GOLD)
            self.text(title, 111, top + 12, width=439, size=13)
            self.text(body, 111, top + 39, width=439, size=10, leading=15)
        self.text("FUNDING AND EVIDENCE", LEFT, 687, size=8, font="Helvetica-Bold", color=design.SLATE)
        self.text("The Charter specifies yield-funded UBI, with reduction or pause if yield is insufficient. No funding or launch approval is established here. AFRA licence information: https://afra.korenet.cloud/directory.html. Directory publication is not independent statutory verification.",
                  LEFT, 709, size=9, color=design.SLATE, leading=13)
        self.canvas.linkURL(AFRA_DIRECTORY, (LEFT, H - 764, LEFT + INNER, H - 707), relative=0, thickness=0)


SUPPLEMENTS = [
    {"title": "ACE evidence reconciliation", "sources": "U / ACE originals", "paragraphs": [
        ("Headlines and document scope", "The proponent's 600-billion fixed and 100-trillion in-ground headlines are not independently verified AUM. Currency, asset perimeter and Kore's legally owned interest require confirmation. The original mine and F-A2 presentations use different estimated values and registration/completion categories; no combined verified portfolio valuation is asserted."),
        ("Originals preserved", "Both ACE originals are included in full for controlled review. Their inclusion does not endorse the financial claims or certify mining rights, reserves, custody or ownership. A separate internal AI-authored review is not admitted counsel's advice and has not been used as primary asset evidence or attached as a legal opinion."),
        ("Admission requirements", "For fixed assets obtain lot identification, consistently stated quantities, specification/assay, custodian confirmation, insurance and an independent market valuation. For concessions obtain authority-issued rights, expiry and transfer terms, geography, technical/resource status, development economics and environmental obligations. Do not add units of mass and length or treat certificate values as market realizability.")
    ]},
    {"title": "Requested annexures: actual status", "sources": "U N / originals", "paragraphs": [
        ("Sovereign licences and projects: original supplied", "The owner supplied DOC-20260528-WA0032.pdf from Downloads as the licences/projects annexure. Its cover identifies it as Sovereign Licenses & Registrations Compendium. All original pages are appended unchanged and a byte-identical copy is provided separately. This resolves the missing-document issue, not verification of each licence or project. Consult https://afra.korenet.cloud and its public directory for AFRA's published licence information; authority, validity, holder, scope and project status still require suitable independent evidence."),
        ("Corporate NCD list", "The appendix and CSV contain a clearly labelled candidate internal snapshot. Multiple snapshots differ; authoritative selection and issuer verification remain outstanding. Third-party names and source status labels do not establish issuer acceptance, title, enforceability or bank-recognised collateral."),
        ("Included original documents", "The two ACE presentations dated 4 July 2026, the existing opening funds-acknowledgement addendum and the supplied licence compendium follow the authored proposal unchanged, after labelled divider pages. The addendum is a proponent requirement, not an Investec statement. The supplied executive framework is incorporated in the main chapters; its attribution as bank comments has not been independently authenticated.")
    ]},
]


def data_sources():
    countries = json.loads((source.REPO / source.SOURCES["C"]).read_text(encoding="utf-8-sig"))
    ncd = json.loads((source.REPO / source.SOURCES["N"]).read_text(encoding="utf-8-sig"), parse_float=Decimal)
    packs = sorted(countries["packs"], key=lambda row: row["country"])
    assert len(packs) == countries["countryCount"] == len({row["iso2"] for row in packs})
    total = sum((Decimal(row["proposedGrantUsd"]) for row in packs), Decimal(0))
    assert total == Decimal(countries["totalProposedGrantUsd"])
    assert countries["fundsCommitted"] is False and countries["fundsDisbursed"] is False
    assert len(ncd["instruments"]) == ncd["total_instruments"]
    return countries, packs, total, ncd


def render_manuscript(stream, index_entries, packs, total, ncd):
    book = Editorial(stream)
    book.cover()
    book.entry("Executive cover")
    book.contents(index_entries)
    book.executive_left()
    book.entry("Executive proposition")
    book.executive_right()
    book.entry("Opening engagement")
    for number, chapter in enumerate(source.CHAPTERS, 1):
        book.chapter(chapter, number)
        if chapter["title"] == "KoreNation and AFRA-AID":
            book.afra_aid()
        if chapter["title"] == "Ownership and governance negotiation":
            book.ownership()
        elif chapter["title"] == "The 130% placement proposal":
            book.funding()
            book.entry("Visual brief: exact funding allocations")
        elif chapter["title"] == "Full bank integration blueprint":
            book.integration()
        elif chapter["title"] == "ACE portfolio: scope and admission":
            book.assets()
    book.chapter(SUPPLEMENTS[0], len(source.CHAPTERS) + 1)
    country_rows = [(row["country"] + " / " + row["iso2"], source.money(row["proposedGrantUsd"]), "Conditional proposal")
                    for row in packs]
    country_widths = [216, 173, INNER - 389]
    country_pages = book.table_pages(("COUNTRY / SOURCE ISO2", "PROPOSED GRANT USD", "STATUS"),
                                    country_rows, country_widths, 217)
    for page_index, rows in enumerate(country_pages):
        book.new_page("Appendix A / Conditional country proposals")
        if page_index == 0:
            book.entry("Country proposal inventory")
        book.text("Country proposal inventory", LEFT, 112, size=24)
        book.text(f"{len(packs)} source entries / Proposed total USD {source.money(total)}\nNO FUNDS COMMITTED OR DISBURSED", LEFT, 151, size=9, font="Helvetica-Bold", color=design.SLATE)
        book.text("Amounts are source proposals, not bank exposure, cash, awarded grants or verified national commitments. Each entry requires a project dossier.",
                  LEFT, 185, size=8.5, font="Helvetica", color=design.SLATE, leading=12)
        book.table(rows, country_widths, 217, 9)
        book.text("Programme themes include health, education, income support, housing, food systems, infrastructure, livelihoods, digital inclusion and climate resilience. These are not proven country-specific projects. Names, sites, milestones and delivery evidence require separate dossiers. Source classifications are preserved, not a sovereignty determination. Source C.",
                  LEFT, 725, size=8, font="Helvetica", color=design.SLATE, leading=11)
    instruments = ncd["instruments"]
    instrument_rows = [(f"{index + 1:02d} / {row['issuer']} / {row['instrument_type']}",
                        row["currency"] + " " + source.money(row["principal"]),
                        f"{row['issue_date']} / {row['maturity_date']} / {row['status']}")
                       for index, row in enumerate(instruments)]
    instrument_widths = [216, 136, INNER - 352]
    instrument_pages = book.table_pages(("ROW / ATTRIBUTED ISSUER / TYPE", "SOURCE PRINCIPAL", "ISSUE / MATURITY / STATUS"),
                                       instrument_rows, instrument_widths, 222)
    for page_index, rows in enumerate(instrument_pages):
        book.new_page("Appendix B / Unverified candidate register")
        if page_index == 0:
            book.entry("Corporate NCD candidate inventory")
        book.text("Corporate NCD source inventory", LEFT, 112, size=24)
        book.text(f"Source N / {len(instruments)} entries / Generated {ncd['generated_at']}",
                  LEFT, 151, size=9, font="Helvetica", color=design.SLATE)
        book.text("Not confirmed as the owner's intended authoritative list. These are internal attributions and source labels, not proof of issuance, ownership, bank acceptance or enforceability. No aggregate collateral value is calculated.",
                  LEFT, 177, size=9, color=design.SLATE, leading=13)
        book.table(rows, instrument_widths, 222, 9)
        book.text("Obtain independent issuer/agent/custodian confirmation before relying on any entry. Source principals, types and status labels are preserved. Personal holder information, account identifiers and sensitive registry details are excluded from this discussion copy. Multiple source snapshots differ; authoritative selection remains unresolved.",
                  LEFT, 719, size=8.5, font="Helvetica", color=design.SLATE, leading=12)
    book.chapter(SUPPLEMENTS[1], len(source.CHAPTERS) + 2)
    book.new_page("Public reference / AFRA licences")
    book.entry("AFRA website and supplied licence compendium")
    book.text("AFRA licence information", LEFT, 119, size=27)
    book.text("Published records and the original compendium", LEFT, 170, size=13, color=design.SLATE)
    for url, top in [(AFRA_URL, 218), (AFRA_DIRECTORY, 258)]:
        end = book.text(url, LEFT, top, size=12, font="Helvetica-Bold", color=design.BLUE)
        book.canvas.linkURL(url, (LEFT, H - end, LEFT + INNER, H - top), relative=0, thickness=0)
    top = 323
    with pymupdf.open(COMPENDIUM) as compendium:
        compendium_pages = len(compendium)
    for heading, body in [
        ("Website reference", "At the owner's request, refer to the AFRA website for published licence information. The home page links to a searchable public directory containing licences/accreditations and other record categories. The pages reviewed on 9 September 2026 display a public-record snapshot dated 14 August 2026; do not present that snapshot as a fresh authority-issued certification."),
        ("What the directory establishes", "The directory states that inclusion confirms the repository record described by an entry, not independent statutory licensure, issuer authority, asset value, custody, certificate-chain validity or external-registry acceptance. Retain those entry-specific limitations. A displayed ACTIVE label is a source status, not this proposal's legal conclusion."),
        ("Original now included", f"{COMPENDIUM_TITLE}: {compendium_pages} original pages, supplied as DOC-20260528-WA0032.pdf. The owner identifies it as the licences/projects annexure. Its full inclusion and source hash establish document integrity, not the validity of every assertion or operating project. The shorter executive proposal is supplied separately for practical review.")]:
        top = book.text(heading, LEFT, top, size=14) + 10
        top = book.text(body, LEFT, top, size=10.5, leading=15) + 24
    book.text("Source: owner-supplied original; AFRA home and directory reviewed 9 September 2026. No independent statutory verification is represented.", LEFT, 749, size=8, font="Helvetica", color=design.SLATE, leading=11)
    book.new_page("Appendix D / Source register")
    book.entry("Source register and preparation limits")
    book.text("Provenance, not endorsement.", LEFT, 119, size=27)
    top = book.text("The sources below establish documentary provenance, not the truth of every assertion they contain. Hashes, original-file copies and build verification are included in the package manifest.",
                    LEFT, 174, size=10.5, color=design.SLATE) + 25
    for key, reference in source.SOURCES.items():
        top = book.text(f"{key} / {reference}", LEFT, top, size=8.5, font="Helvetica", color=design.NAVY, leading=12) + 11
    book.text("Design: approved four-page proof; original navy #0B1F3A and gold #C6A15B. The crest identifies KoreNation only, not statutory sovereignty, bank endorsement or certification. No external message, payment, account change or securities transaction was performed to produce this document.",
              LEFT, 714, size=8.5, font="Helvetica", color=design.SLATE, leading=12)
    book.canvas.save()
    return book.entries, book.page


def attachment_specs():
    attachments = [("Opening funds acknowledgement condition", source.OUT / "OPENING_FUNDS_ACKNOWLEDGEMENT_ADDENDUM.pdf",
                    "Opening_funds_condition_ORIGINAL.pdf", "Kore-authored condition, not a bank-issued acknowledgement.")]
    attachments.extend((title, source.DOWNLOADS / title, filename,
                        "Unverified source presentation; inclusion does not certify title, custody, reserves or valuation.")
                       for filename, title in source.ACE)
    attachments.append((COMPENDIUM_TITLE, COMPENDIUM, "Sovereign_Licences_Projects_Compendium_ORIGINAL.pdf",
                        "Owner-supplied licences/projects annexure. Published assertions are not independently verified statutory licences or established projects. Refer also to https://afra.korenet.cloud/directory.html."))
    return attachments


def append_originals(manuscript, entries):
    merged = pymupdf.open(stream=manuscript, filetype="pdf")
    originals = OUT / "original_annexures"
    originals.mkdir(exist_ok=True)
    attachments = attachment_specs()
    records = []
    for title, original, filename, note in attachments:
        assert original.is_file(), original
        copied = originals / filename
        shutil.copy2(original, copied)
        assert original.read_bytes() == copied.read_bytes()
        divider_stream = io.BytesIO()
        divider = Editorial(divider_stream)
        divider.folio_override = len(merged) + 1
        divider.new_page("Original source annexure", dark=True)
        divider.text(title, LEFT, 132, size=27, color=design.WHITE, leading=35)
        divider.rule(LEFT, 293, 60, design.GOLD, 2)
        divider.text(note, LEFT, 326, size=16, color=design.PALE_GOLD, leading=24)
        divider.text("Original pages follow unchanged. Logos, signatures, identifiers and claims remain the source author's material. They are not newly issued, independently verified evidence or proof of Investec acceptance. Review through a controlled confidential channel.",
                     LEFT, 453, size=12, color=design.WHITE, leading=19)
        divider.text("ORIGINAL FILE SHA-256", LEFT, 636, size=8, font="Helvetica-Bold", color=design.PALE_GOLD)
        digest = sha256(original.read_bytes()).hexdigest()
        divider.text(digest, LEFT, 663, size=8, font="Helvetica", color=design.WHITE)
        divider.canvas.save()
        entries.append((title, len(merged) + 1))
        with pymupdf.open(stream=divider_stream.getvalue(), filetype="pdf") as pages:
            merged.insert_pdf(pages)
        start_page = len(merged) + 1
        with pymupdf.open(original) as pages:
            count = len(pages)
            merged.insert_pdf(pages)
        records.append({"title": title, "source": str(original), "copy": str(copied.relative_to(OUT)),
                        "sha256": digest, "start_page": start_page, "pages": count})
    merged.set_toc([[1, title, page] for title, page in entries])
    merged.set_metadata({"title": "KoreNation / Investec - Sovereign partnership proposal", "author": "KoreNation / Kore Collective",
                         "subject": "Executive discussion draft with unverified source annexures; approved editorial design"})
    return merged, records


def write_letter():
    tree = ast.parse(Path(source.__file__).read_text(encoding="utf-8"))
    candidates = [node for node in ast.walk(tree) if isinstance(node, ast.For)
                  and isinstance(node.target, ast.Name) and node.target.id == "paragraph"
                  and isinstance(node.iter, ast.List)]
    assert len(candidates) == 1
    paragraphs = ast.literal_eval(candidates[0].iter)
    letter = Editorial(OUT / "URGENT_USD10M_EXECUTIVE_REQUEST_EDITORIAL.pdf")
    letter.new_page("Urgent executive correspondence / 9 September 2026")
    letter.text("An urgent decision:\nUS$10 million.", LEFT, 119, size=29, leading=35)
    top = letter.text("Dear Investec Executive Leadership,", LEFT, 213, size=11) + 18
    for paragraph in paragraphs:
        needed = letter.height(paragraph, INNER, 10, 14.3)
        if top + needed > 720:
            letter.new_page("Urgent executive correspondence / continued")
            top = 123
        top = letter.text(paragraph, LEFT, top, size=10, leading=14.3) + 13
    if top + 55 > 747:
        letter.new_page("Urgent executive correspondence / signature")
        top = 123
    letter.text("Respectfully,\nKoreNation Sovereign Banking / Kore Collective\nFor authorised proponent review and signature; no signature is represented here.",
                LEFT, top + 6, size=9, color=design.SLATE, leading=13)
    letter.canvas.save()
    return paragraphs


def normal(value):
    return " ".join(value.split())


def verify(path, authored_count, attachments, packs, ncd, letter_paragraphs):
    with pymupdf.open(path) as document:
        assert document.get_toc()
        assert len(document) == authored_count + len(attachments) + sum(record["pages"] for record in attachments)
        authored = list(document)[:authored_count]
        text = normal(" ".join(page.get_text() for page in authored))
        for chapter in source.CHAPTERS:
            for heading, paragraph in chapter["paragraphs"]:
                assert normal(heading) in text, heading
                assert normal(paragraph) in text, (chapter["title"], "missing paragraph")
        for stale in ["DESIGN PROOF", "92.3%", "29% of P", "US$0 left in this pool", "original not located", "original was not identified"]:
            assert stale not in text, stale
        assert AFRA_URL in text and AFRA_DIRECTORY in text and COMPENDIUM_TITLE in text
        assert "not independent statutory licensure" in text
        brochure = [page for page in authored if "AFRA-AID /" in page.get_text()]
        assert len(brochure) == 3
        brochure_text = normal(" ".join(page.get_text() for page in brochure))
        for phrase in ["US$500", "PROPOSED PACKAGE", "Free at the point of delivery", "not citizenship", "yield-funded UBI", "not measured impact"]:
            assert phrase in brochure_text, phrase
        urls = {link.get("uri") for page in authored for link in page.get_links()}
        assert {AFRA_URL, AFRA_DIRECTORY} <= urls
        country_text = normal(" ".join(page.get_text() for page in authored if "APPENDIX A / CONDITIONAL" in page.get_text()))
        for row in packs:
            assert row["country"] + " / " + row["iso2"] in country_text, row["country"]
            assert source.money(row["proposedGrantUsd"]) in country_text
        instrument_text = normal(" ".join(page.get_text() for page in authored if "APPENDIX B / UNVERIFIED" in page.get_text()))
        for number, row in enumerate(ncd["instruments"], 1):
            assert normal(f"{number:02d} / {row['issuer']} / {row['instrument_type']}") in instrument_text
            assert row["currency"] + " " + source.money(row["principal"]) in instrument_text
        funding = next(page for page in authored if "One base." in page.get_text())
        funding_text = normal(funding.get_text())
        for recipient, percent in source.ALLOCATIONS:
            assert f"{recipient} {percent}% {Decimal(500) * percent / 100:.0f}" in funding_text
        original_pages = set()
        for record in attachments:
            original = Path(record["source"])
            assert sha256(original.read_bytes()).hexdigest() == record["sha256"]
            assert original.read_bytes() == (OUT / record["copy"]).read_bytes()
            with pymupdf.open(original) as annex:
                for offset, page in enumerate(annex):
                    target_index = record["start_page"] - 1 + offset
                    target = document[target_index]
                    original_pages.add(target_index)
                    assert page.rect == target.rect and page.get_text() == target.get_text()
                    assert page.get_pixmap(matrix=pymupdf.Matrix(.25, .25)).digest == target.get_pixmap(matrix=pymupdf.Matrix(.25, .25)).digest
        for page in document:
            if page.number in original_pages:
                continue
            spans = [span for block in page.get_text("dict")["blocks"] if "lines" in block
                     for line in block["lines"] for span in line["spans"] if span["text"].strip()]
            assert spans
            for index, span in enumerate(spans):
                bounds = pymupdf.Rect(span["bbox"])
                assert page.rect.contains(bounds), (page.number + 1, span["text"], "clipped")
                for other in spans[index + 1:]:
                    assert (bounds & pymupdf.Rect(other["bbox"])).get_area() < 1, (page.number + 1, span["text"], other["text"], "overlap")
    with pymupdf.open(OUT / "URGENT_USD10M_EXECUTIVE_REQUEST_EDITORIAL.pdf") as letter:
        text = normal(" ".join(page.get_text() for page in letter))
        assert all(normal(paragraph) in text for paragraph in letter_paragraphs)


def build():
    design.brand.register_fonts()
    assert design.brand.SERIF == "Georgia"
    OUT.mkdir(parents=True, exist_ok=True)
    countries, packs, total, ncd = data_sources()
    initial = io.BytesIO()
    entries, count = render_manuscript(initial, [], packs, total, ncd)
    future = []
    next_page = count + 1
    for title, original, filename, note in attachment_specs():
        future.append((title, next_page))
        with pymupdf.open(original) as document:
            next_page += 1 + len(document)
    complete_index = entries + future
    final_stream = io.BytesIO()
    new_entries, final_count = render_manuscript(final_stream, complete_index, packs, total, ncd)
    assert new_entries == entries and final_count == count
    manuscript = OUT / "KORENATION_INVESTEC_EXECUTIVE_PROPOSAL_EDITORIAL.pdf"
    manuscript.write_bytes(final_stream.getvalue())
    merged, attachments = append_originals(final_stream.getvalue(), new_entries)
    assert new_entries == complete_index
    path = OUT / FINAL_NAME
    merged.save(path, garbage=4, deflate=True)
    merged.close()
    letter_paragraphs = write_letter()
    verify(path, count, attachments, packs, ncd, letter_paragraphs)
    with pymupdf.open(path) as document:
        full_count = len(document)
        brochure_pages = [index for index in range(count) if "AFRA-AID /" in document[index].get_text()]
        assert len(brochure_pages) == 3
        with pymupdf.open() as brochure:
            for index in brochure_pages:
                brochure.insert_pdf(document, from_page=index, to_page=index)
            brochure.set_metadata({"title": "AFRA-AID / Proposed citizen benefits and banking partnership", "author": "KoreNation / Kore Collective"})
            brochure.save(OUT / "AFRA_AID_BROCHURE.pdf", garbage=4, deflate=True)
            for index, page in enumerate(brochure):
                page.get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False).save(OUT / f"AFRA_AID_BROCHURE_{index + 1:02d}.png")
        selected = [document[0], document[3], document[4]] + [page for page in document[:count]
                    if any(label in page.get_text() for label in ["One base.", "Shared purpose.", "Connect the channels.", "Evidence before value."])]
        for index, page in enumerate(selected):
            page.get_pixmap(matrix=pymupdf.Matrix(1.5, 1.5), alpha=False).save(OUT / f"PREVIEW_{index + 1:02d}.png")
        contact = Image.new("RGB", (1250, math.ceil(count / 5) * 362), design.LINE)
        for index in range(count):
            pixels = document[index].get_pixmap(matrix=pymupdf.Matrix(.40, .40), alpha=False)
            contact.paste(Image.frombytes("RGB", (pixels.width, pixels.height), pixels.samples), ((index % 5) * 250, (index // 5) * 362))
        contact.save(OUT / "ALL_AUTHORED_PAGES.png")
    for name in ["CORPORATE_NCD_CANDIDATE_INVENTORY.csv"]:
        shutil.copy2(source.OUT / name, OUT / name)
    lines = ["# KoreNation / Investec executive proposal", "", "Executive discussion draft / 9 September 2026", ""]
    for chapter in [*source.CHAPTERS, *SUPPLEMENTS]:
        lines.extend(["## " + chapter["title"], ""])
        for heading, paragraph in chapter["paragraphs"]:
            lines.extend(["### " + heading, "", paragraph, ""])
    lines.extend(["## AFRA licence references", "", AFRA_URL, AFRA_DIRECTORY, "", WEB_REFERENCE["limitation"]])
    (OUT / "INVESTEC_PROPOSAL_EDITABLE_SOURCE.md").write_text("\n".join(lines), encoding="utf-8")
    manifest = {"eventType": "investec.approved_editorial_edition.built", "correlationId": str(uuid4()),
                "causationId": "owner-approved-design-proof", "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "authored_pages": count, "total_pages": full_count, "country_count": len(packs), "ncd_count": len(ncd["instruments"]),
                "chapter_count": len(source.CHAPTERS), "brand": {"navy": design.NAVY, "gold": design.GOLD,
                "reference": str(design.REFERENCE), "crest_sha256": sha256(design.CREST.read_bytes()).hexdigest()},
                "annexures": attachments, "contents": complete_index,
                "afra_aid_brochure": {"file": "AFRA_AID_BROCHURE.pdf", "pages": 3, "binder_pages": [index + 1 for index in brochure_pages]},
                "checks": ["Every original chapter paragraph retained", "All country and NCD rows retained", "Exact allocation amounts",
                           "No clipped or overlapping authored text", "Original annexure bytes and rendered pixels unchanged", "Printed contents match bookmarks"],
                "web_references": WEB_REFERENCE,
                "unresolved": ["Independent licence and project verification pending; original now supplied", "Authoritative NCD snapshot not confirmed",
                               "Professional review and bank acceptance remain pending"],
                "sources": {key: source.source_record(source.REPO / value) if key != "U" else {"reference": value}
                            for key, value in source.SOURCES.items()},
                "files": {file.name: sha256(file.read_bytes()).hexdigest() for file in sorted(OUT.iterdir()) if file.is_file() and file.suffix != ".json"}}
    (OUT / "EDITION_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    archive = source.OUT / "KORENATION_INVESTEC_AFRA_AID_COMPLETE_PACKAGE.zip"
    with ZipFile(archive, "w", ZIP_DEFLATED) as bundle:
        for file in sorted(OUT.rglob("*")):
            if file.is_file():
                bundle.write(file, file.relative_to(OUT))
    with ZipFile(archive) as bundle:
        assert bundle.testzip() is None
        assert bundle.read(FINAL_NAME) == path.read_bytes()
    print(json.dumps({"authored_pages": count, "full_binder_pages": full_count, "chapters_preserved": len(source.CHAPTERS),
                      "countries": len(packs), "ncd_rows": len(ncd["instruments"]), "pdf": str(path), "package": str(archive)}))


if __name__ == "__main__":
    build()