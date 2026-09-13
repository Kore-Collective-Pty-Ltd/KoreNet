"""Render the owner-requested AFRA-AID proposed citizen package locally."""

from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from xml.etree import ElementTree as ET

import pymupdf
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.util import Inches, Pt
from reportlab.lib.colors import HexColor
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

import brand


ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "exports" / "citizen_package"
COLORS = brand.HEX
SERIF = "Georgia"
SANS = "Arial"
STATUS = "PROPOSED CITIZEN BENEFITS PACKAGE"
SOURCES = {
    "U": "Owner instruction, 2026-09-09: USD 500 monthly; proposed citizen benefits package; free healthcare, sovereign passport and free education.",
    "C": "00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md",
    "I": "12_Economic_Development/UBI_IMPLEMENTATION.md",
    "H": "10_Healthcare/SERVICE_MODEL.md",
    "E": "11_Education/EDUCATION_STRATEGY.md",
}


class Scene:
    def __init__(self, name, width, height, dark=False, source_keys="U C"):
        self.name, self.width, self.height = name, width, height
        self.dark, self.source_keys = dark, source_keys
        self.elements = []
        self.notes = ""
        self.rect(0, 0, width, height, "forest-deep" if dark else "white")

    @property
    def ink(self):
        return "white" if self.dark else "ink"

    def rect(self, left, top, width, height, fill, stroke=None):
        self.elements.append(dict(kind="rect", x=left, y=top, w=width, h=height,
                                  fill=fill, stroke=stroke))

    def circle(self, left, top, diameter, fill, stroke=None):
        self.elements.append(dict(kind="circle", x=left, y=top, w=diameter,
                                  h=diameter, fill=fill, stroke=stroke))

    def line(self, left, top, right, bottom, color="line", weight=2):
        self.elements.append(dict(kind="line", x=left, y=top, x2=right,
                                  y2=bottom, color=color, weight=weight))

    def text(self, left, top, value, size=24, color=None, font=SANS,
             bold=False, width=None, leading=1.22):
        color = color or self.ink
        font_name = font + ("-Bold" if bold else "")
        limit = width if width is not None else self.width - left - 70
        lines = []
        for paragraph in value.split("\n"):
            current = ""
            for word in paragraph.split():
                candidate = f"{current} {word}".strip()
                if current and stringWidth(candidate, font_name, size) > limit:
                    lines.append(current)
                    current = word
                else:
                    current = candidate
            lines.append(current)
        for index, line in enumerate(lines):
            measured = stringWidth(line, font_name, size)
            assert measured <= limit + 0.1, (self.name, line, measured, limit)
            baseline_top = top + index * size * leading
            assert left >= 0 and baseline_top >= 0
            assert left + measured < self.width and baseline_top + size < self.height
            self.elements.append(dict(kind="text", x=left, y=baseline_top,
                                      text=line, size=size, color=color,
                                      font=font, bold=bold, w=measured))
        return top + len(lines) * size * leading

    def header(self, number, category):
        self.text(70, 40, "AFRA-AID", 29, bold=True)
        self.text(self.width - 255, 44, "KoreNation", 24, font=SERIF)
        self.line(70, 93, self.width - 70, 93, "gold", 3)
        self.text(70, 120, f"{number} / {category.upper()}", 16,
                  color="gold" if self.dark else "copper", bold=True)

    def footer(self):
        self.line(70, self.height - 107, self.width - 70, self.height - 107)
        self.text(70, self.height - 89, STATUS, 15,
                  color="gold" if self.dark else "forest", bold=True)
        self.text(70, self.height - 65,
                  "Subject to funding, local approvals, eligibility and service availability.", 14)
        self.text(70, self.height - 42,
                  f"Design edition 01 / 09 SEP 2026   |   Sources: {self.source_keys} (see source notes)",
                  12, color="paper-deep" if self.dark else "muted")


def arrow(scene, left, top, right, bottom, color="gold"):
    scene.line(left, top, right, bottom, color, 3)
    angle = math.atan2(bottom - top, right - left)
    for offset in (-0.55, 0.55):
        scene.line(right, bottom, right - 12 * math.cos(angle + offset),
                   bottom - 12 * math.sin(angle + offset), color, 3)


def number_row(scene, top, number, title, body, width=900):
    scene.circle(70, top, 48, "copper")
    scene.text(82, top + 10, number, 20, "white", bold=True)
    scene.text(140, top - 2, title, 27, bold=True, width=width)
    scene.text(140, top + 41, body, 22, width=width)


def income():
    scene = Scene("01_income_for_everyday_life", 1200, 1500, True, "U C I")
    scene.header("01", "Income")
    scene.text(70, 185, "More room\nto live.", 84, font=SERIF)
    scene.text(70, 410, "US$500", 145, color="gold", font=SERIF)
    scene.text(77, 615, "PROPOSED MONTHLY UBI / PER ELIGIBLE PERSON", 20, bold=True)
    scene.text(70, 685, "A proposed income foundation.\nYour priorities. Your choices.", 31, width=990)
    for month in range(12):
        left = 70 + (month % 6) * 180
        top = 820 + (month // 6) * 98
        scene.rect(left, top, 162, 78, "forest")
        scene.rect(left, top, 162, 5, "gold")
        scene.text(left + 13, top + 17, f"{month + 1:02d}", 14, "paper-deep")
        scene.text(left + 52, top + 20, "$500", 27, "white", bold=True)
    scene.text(70, 1048, "US$6,000", 60, color="gold", font=SERIF)
    scene.text(460, 1065, "12-month illustration: $500 x 12.\nNot an approved annual commitment.", 23, width=660)
    scene.line(70, 1160, 1130, 1160, "forest", 2)
    scene.text(70, 1190, "No work or recruitment condition", 27, bold=True)
    scene.text(70, 1235, "Proposed as unconditional support within an eligible cohort.\nLocations, eligibility, start date and funded duration remain to be agreed.", 24)
    scene.notes = "The user proposed USD 500 monthly. The annual figure is multiplication, not a funding or duration promise. Month labels illustrate twelve equal periods, not a launch calendar. Do not imply universal current enrolment."
    scene.footer()
    return scene


def healthcare():
    scene = Scene("02_healthcare_without_cost_barriers", 1200, 1500, source_keys="U C H")
    scene.header("02", "Healthcare")
    scene.text(70, 185, "Care comes\ncloser.", 84, font=SERIF)
    scene.text(70, 418, "FREE HEALTHCARE", 26, "forest", bold=True)
    scene.text(70, 470, "Covered services, free at the point of delivery.\nA proposed pathway through qualified local providers.", 29)
    steps = [("01", "Find support", "Accessible information\nand assisted enquiries."),
             ("02", "Connect to care", "Eligibility and covered\nservices explained."),
             ("03", "Keep care connected", "Provider referral and\nfollow-up coordination.")]
    for index, (number, title, body) in enumerate(steps):
        left = 70 + index * 365
        scene.circle(left + 90, 650, 140, "forest" if index != 1 else "copper")
        scene.text(left + 122, 688, number, 45, "white", font=SERIF)
        if index < 2:
            arrow(scene, left + 250, 720, left + 335, 720, "copper")
        scene.text(left, 838, title, 25, "forest", bold=True, width=325)
        scene.text(left, 885, body, 22, width=325)
    scene.rect(70, 1015, 1060, 260, "paper")
    scene.text(100, 1048, "Your care. Professional decisions.", 35, "forest", font=SERIF)
    scene.text(100, 1110, "Clinical decisions stay with qualified providers.\nThe local package must name covered services, exclusions and access routes.\nThis proposal does not promise every treatment in every location.", 25, width=995)
    scene.notes = "Free means covered care at the point of delivery, not unlimited worldwide insurance. No clinical advice is given. Provider capacity, funded scope and local permissions require confirmation."
    scene.footer()
    return scene


def education():
    scene = Scene("03_education_for_the_next_chapter", 1200, 1500, source_keys="U C E")
    scene.header("03", "Education")
    scene.text(70, 185, "A future you\ncan build.", 84, font=SERIF)
    scene.text(70, 415, "FREE EDUCATION", 26, "copper", bold=True)
    scene.text(70, 469, "Covered learning, free at the point of delivery.\nA proposed route from access to opportunity.", 29)
    blocks = [(70, 755, 265, 245, "forest", "01", "FOUNDATIONS", "Support access\nto learning."),
              (360, 675, 265, 325, "copper", "02", "PROGRESSION", "Build knowledge\nand capabilities."),
              (650, 595, 480, 405, "forest-deep", "03", "NEW POSSIBILITIES", "Explore skills, further study\nand pathways into work.")]
    for left, top, width, height, color, number, title, body in blocks:
        scene.rect(left, top, width, height, color)
        scene.text(left + 25, top + 25, number, 42, "white" if color == "copper" else "gold", font=SERIF)
        scene.text(left + 25, top + 103, title, 17, "white", bold=True, width=width - 50)
        scene.text(left + 25, top + 143, body, 23, "white", width=width - 50)
    scene.text(70, 1060, "Learning with dignity", 38, "forest", font=SERIF)
    scene.text(70, 1125, "Accessible provision. Safeguarding. Learner privacy.\nNational curriculum alignment and verified provider recognition.", 27)
    scene.text(70, 1234, "Courses, places, included costs and recognised awards must be confirmed locally.\nParticipation is not a guarantee of a qualification or employment.", 22)
    scene.notes = "The staircase is a conceptual learning pathway, not measured attainment. Proposed coverage and recognition depend on verified providers. Education is not a work condition for UBI."
    scene.footer()
    return scene


def passport():
    scene = Scene("04_sovereign_programme_passport", 1200, 1500, True, "U C")
    scene.header("04", "Programme passport")
    scene.text(70, 185, "Your access.\nYour identity.", 79, font=SERIF)
    scene.text(70, 415, "PROPOSED SOVEREIGN PROGRAMME PASSPORT", 23, "gold", bold=True)
    scene.rect(70, 510, 485, 470, "forest", "gold")
    scene.text(105, 550, "AFRA-AID / KoreNation", 23, "white", bold=True, width=420)
    scene.circle(225, 635, 160, "forest-deep", "gold")
    scene.text(258, 682, "ID", 58, "gold", font=SERIF)
    scene.text(105, 840, "PROGRAMME PASSPORT", 23, "white", bold=True, width=420)
    scene.text(105, 907, "CONCEPT ONLY / NOT A VALID CREDENTIAL", 14, "gold", width=420)
    for index, (title, body) in enumerate([
        ("Connect", "A proposed way to link eligible programme services."),
        ("Understand", "Clear information about access and permitted data use."),
        ("Stay in control", "Correction, privacy and assisted-access routes in the design.")]):
        top = 535 + index * 150
        scene.line(610, top, 1130, top, "gold", 2)
        scene.text(610, top + 19, title, 32, "gold", font=SERIF, width=510)
        scene.text(610, top + 69, body, 24, width=510)
    scene.text(70, 1060, "A service-access concept.\nNot a border document.", 43, font=SERIF)
    scene.text(70, 1198, "It does not establish citizenship, travel rights, a visa or government identity.\nIssuer, verification method, fees and legal recognition remain to be decided.", 24)
    scene.notes = "The passport concept comes from the owner request. Access/data features are proposed editorial design, not an implemented system. No seal, personal data, number, machine-readable zone or government emblem is shown."
    scene.footer()
    return scene


def ecosystem():
    scene = Scene("05_a_connected_citizen_package", 1200, 1500, source_keys="U C I H E")
    scene.header("05", "The wider offering")
    scene.text(70, 185, "More than\none benefit.", 84, font=SERIF)
    scene.text(70, 419, "A proposed package built around everyday life.", 28, "forest")
    center_x, center_y = 600, 835
    nodes = [("INCOME", "US$500 / month", 150, 590),
             ("HEALTH", "Covered care, free", 755, 590),
             ("EDUCATION", "Covered learning, free", 150, 975),
             ("PASSPORT", "Programme access", 755, 975)]
    for title, body, left, top in nodes:
        scene.line(center_x, center_y, left + 140, top + 50, "copper", 3)
        scene.rect(left, top, 300, 110, "paper")
        scene.text(left + 20, top + 20, title, 20, "forest", bold=True, width=260)
        scene.text(left + 20, top + 62, body, 21, width=260)
    scene.circle(465, 700, 270, "forest")
    scene.text(521, 797, "YOU", 63, "white", font=SERIF, width=210)
    scene.text(70, 1140, "WIDER PROGRAMME AREAS", 18, "copper", bold=True)
    scene.text(70, 1182, "Housing / livelihoods / food systems\nInfrastructure / digital access / climate resilience", 30, "forest", font=SERIF)
    scene.text(70, 1280, "These are planning areas, not additional guaranteed individual entitlements.", 21)
    scene.notes = "Connections show conceptual relationships, not measured effects or a bundled entitlement. Wider areas are in the programme Charter; no housing, device, job or cash entitlement beyond the owner's proposal is invented."
    scene.footer()
    return scene


def slide(number, category, title, dark=False, source_keys="U C"):
    scene = Scene(f"slide_{number:02d}", 1600, 900, dark, source_keys)
    scene.header(f"{number:02d}", category)
    scene.text(70, 175, title, 66, font=SERIF, width=1460)
    return scene


def presentation():
    scenes = []
    cover = slide(1, "The citizen offering", "A stronger foundation\nfor everyday life.", True)
    cover.text(70, 394, "AFRA-AID / KoreNation", 32, "gold", bold=True)
    for index, (title, body) in enumerate([
        ("US$500", "Proposed monthly UBI"), ("HEALTH", "Covered care, free"),
        ("LEARNING", "Covered education, free"), ("PASSPORT", "Programme access concept")]):
        left = 70 + index * 375
        cover.line(left, 525, left + 335, 525, "gold", 3)
        cover.text(left, 562, title, 35, "gold", font=SERIF, width=340)
        cover.text(left, 625, body, 24, width=340)
    cover.notes = "Introduce a proposed citizen benefits package, not an enrolment launch. The owner supplied the USD 500 monthly proposal. Local eligibility, funded duration and covered service schedules require adoption."
    scenes.append(cover)

    overview = slide(2, "The idea", "Four connections. One everyday life.")
    for index, (title, body) in enumerate([
        ("Income", "A proposed unconditional monthly foundation within an eligible cohort."),
        ("Care", "Covered healthcare through accountable local providers."),
        ("Learning", "Covered education aligned to local requirements."),
        ("Access", "A proposed programme passport connecting eligible services.")]):
        left = 70 + index * 375
        overview.circle(left, 348, 62, "forest" if index % 2 == 0 else "copper")
        overview.text(left + 18, 360, str(index + 1), 30, "white", font=SERIF)
        overview.text(left, 440, title, 39, "forest", font=SERIF, width=325)
        overview.text(left, 510, body, 28, width=325)
    overview.notes = "This is a conceptual package; each service has its own eligibility, coverage and readiness requirements. Participation in one optional programme should not be portrayed as a UBI condition."
    scenes.append(overview)

    cash = slide(3, "Income", "US$500. Every proposed month.", True, "U C I")
    cash.text(70, 337, "$500", 158, "gold", font=SERIF)
    cash.text(78, 550, "PER ELIGIBLE PERSON / MONTH", 22, bold=True)
    cash.text(755, 352, "A proposed income foundation", 38, "gold", font=SERIF, width=755)
    cash.text(755, 430, "No work or recruitment requirement within the eligible cohort.\n\nPayment arrangements, geography and funded duration still need to be confirmed.", 29, width=720)
    cash.notes = "The owner requested 500 USD monthly as a proposal. Do not say payments are scheduled or funding secured. The existing UBI implementation document still leaves adopted benefit parameters unset. This campaign does not amend those records."
    scenes.append(cash)

    annual = slide(4, "Income illustration", "What twelve months would look like.", source_keys="U I")
    for month in range(12):
        left = 70 + (month % 6) * 130
        top = 345 + (month // 6) * 130
        annual.rect(left, top, 112, 108, "forest")
        annual.text(left + 14, top + 16, f"{month + 1:02d}", 17, "gold")
        annual.text(left + 14, top + 53, "$500", 28, "white", bold=True)
    annual.text(970, 350, "$6,000", 91, "forest", font=SERIF, width=550)
    annual.text(975, 490, "$500 x 12 months", 30, "copper", bold=True, width=540)
    annual.text(975, 548, "An illustration only.\nNot an approved annual commitment.", 29, width=540)
    annual.notes = "The arithmetic is 500 multiplied by 12, independently asserted in the generator. There are no inflation, exchange-rate, tax, funding or programme-duration assumptions in this illustrative calculation."
    scenes.append(annual)

    care = slide(5, "Healthcare", "Free covered care. Connected locally.", source_keys="U C H")
    for index, (title, body) in enumerate([
        ("Information", "Understand eligibility, coverage and access routes."),
        ("Care access", "Connect with qualified, accountable local providers."),
        ("Follow-up", "Keep referrals and administrative support connected.")]):
        left = 70 + index * 500
        care.circle(left + 130, 350, 95, "forest")
        care.text(left + 161, 370, str(index + 1), 43, "white", font=SERIF)
        if index < 2:
            arrow(care, left + 245, 398, left + 465, 398, "copper")
        care.text(left, 485, title, 38, "forest", font=SERIF, width=435)
        care.text(left, 551, body, 28, width=430)
    care.text(70, 700, "Free at the point of delivery for covered services. Not unlimited worldwide coverage.", 25)
    care.notes = "The local service schedule must identify covered care, exclusions, provider availability and access channels. Clinical decisions remain with qualified professionals. Do not advertise live appointments or insurance coverage."
    scenes.append(care)

    learning = slide(6, "Education", "Learning for the next chapter.", source_keys="U C E")
    for index, (title, body) in enumerate([
        ("Access", "Covered education, free at the point of delivery."),
        ("Quality", "Aligned curricula and verified provider recognition."),
        ("Progression", "Learning, skills and future opportunities, without a job guarantee.")]):
        left, top = 70 + index * 500, 400 - index * 40
        learning.rect(left, top, 460, 310 + index * 40, "forest" if index != 1 else "copper")
        learning.text(left + 30, top + 28, f"0{index + 1}", 38, "white" if index == 1 else "gold", font=SERIF)
        learning.text(left + 30, top + 96, title, 36, "white", font=SERIF, width=395)
        learning.text(left + 30, top + 160, body, 27, "white", width=395)
    learning.notes = "The steps are conceptual, not an attainment chart. Local courses, places, supported costs and recognised awards need evidence before being advertised. Safeguarding and learner privacy are integral."
    scenes.append(learning)

    identity = slide(7, "Sovereign programme passport", "A connection to services. Not a visa.", True)
    identity.rect(70, 330, 560, 345, "forest", "gold")
    identity.text(108, 364, "AFRA-AID / KoreNation", 25, bold=True, width=480)
    identity.text(108, 439, "PROGRAMME\nPASSPORT", 48, "gold", font=SERIF, width=480)
    identity.text(108, 610, "CONCEPT ONLY / NOT A VALID CREDENTIAL", 17, width=490)
    identity.text(745, 342, "Proposed: service access, clear permissions,\ncorrections and assisted support.", 32, width=770)
    identity.text(745, 478, "Not citizenship. Not travel rights.\nNot a substitute for government ID.", 31, "gold", width=770)
    identity.text(745, 610, "Issuer, technical design, fees and recognition are not established by this proposal.", 26, width=750)
    identity.notes = "Passport is the owner's requested programme concept, not an assertion of sovereign statehood, diplomatic status or border recognition. Proposed privacy/access features are design directions. No official credential details are fabricated."
    scenes.append(identity)

    wider = slide(8, "The wider offering", "Everyday needs are connected.")
    for index, (title, body) in enumerate([
        ("Housing", "Living conditions and support pathways"),
        ("Livelihoods", "Skills, employment and enterprise pathways"),
        ("Food systems", "Agriculture and food-security planning"),
        ("Infrastructure", "The foundations of local service access"),
        ("Digital access", "Connectivity and inclusion"),
        ("Climate resilience", "Planning for environmental pressures")]):
        left = 70 + (index % 3) * 500
        top = 330 + (index // 3) * 205
        wider.line(left, top, left + 440, top, "copper", 3)
        wider.text(left, top + 25, title, 35, "forest", font=SERIF, width=440)
        wider.text(left, top + 85, body, 27, width=430)
    wider.notes = "These are wider Charter planning domains, not six additional guaranteed individual benefits. Do not promise free housing, a device, a job, land, food payments or utilities from this slide. Local scope and resources remain subject to decisions."
    scenes.append(wider)

    rights = slide(9, "People first", "Dignity is part of the design.")
    number_row(rights, 330, "01", "Clear terms before you decide", "Eligibility, coverage and costs explained in accessible language.", 1300)
    number_row(rights, 475, "02", "Your information deserves protection", "Minimum necessary data, understandable permissions and correction routes.", 1300)
    number_row(rights, 620, "03", "A fair way to ask questions", "Assisted access, safeguards and a review route for decisions.", 1300)
    rights.notes = "Present these as proposed standards requiring implementation, not as operational channels. Do not invent a phone number, application portal or complaint address. Never ask for passwords, PINs or financial credentials."
    scenes.append(rights)

    ready = slide(10, "Before any launch", "What still needs to be confirmed.", source_keys="U C I H E")
    for index, (title, body) in enumerate([
        ("Eligibility", "Countries, local cohorts and fair access rules."),
        ("Funding", "Resources for the full stated commitment."),
        ("Delivery", "Approved service scope and accountable providers."),
        ("Timing", "Start dates, access channels and published terms.")]):
        left = 70 + index * 375
        ready.text(left, 345, f"0{index + 1}", 69, "copper", font=SERIF, width=330)
        ready.line(left, 451, left + 325, 451, "line", 2)
        ready.text(left, 483, title, 35, "forest", font=SERIF, width=325)
        ready.text(left, 550, body, 27, width=325)
    ready.notes = "This is a proposed benefits package. The presentation is not an application invitation, financial instrument, provider commitment or confirmation that any funding/approval exists or does not exist. State unknowns plainly."
    scenes.append(ready)

    closing = slide(11, "Citizen conversation", "What would make this\nwork for you?", True)
    closing.text(70, 412, "Which need matters most?\nWhat makes services difficult to reach?\nWhat would fair access look like in your community?", 38, width=1400)
    closing.text(70, 657, "A conversation about the proposal, not an enrolment or payment request.", 27, "gold")
    closing.notes = "Use these as discussion prompts. Do not collect participant identity, financial details or sensitive health information in a public presentation. Community engagement must itself have appropriate safeguarding and consent arrangements."
    scenes.append(closing)

    sources = slide(12, "Source notes", "What this presentation is based on.")
    for index, (key, reference) in enumerate(SOURCES.items()):
        top = 310 + index * 79
        sources.text(70, top, key, 26, "copper", bold=True)
        sources.text(135, top, reference, 21, width=1390)
    sources.text(70, 722, "Diagrams describe a proposed design. They are not outcome data or proof of delivery.", 22, "forest")
    sources.notes = "User instruction is the source of USD 500 and proposed passport. The exact repository source snapshots and hashes are in campaign_manifest.json. The US$6,000 illustration is 500 x 12, not a forecast. These materials do not amend the Charter."
    scenes.append(sources)
    for scene in scenes:
        scene.footer()
    return scenes


def render_pdf(scenes, path):
    canvas = Canvas(str(path), pagesize=(scenes[0].width, scenes[0].height))
    canvas.setTitle("AFRA-AID | Proposed citizen benefits package")
    canvas.setAuthor("AFRA-AID / KoreNation - proposed design edition")
    for scene in scenes:
        canvas.setPageSize((scene.width, scene.height))
        for element in scene.elements:
            kind = element["kind"]
            if kind == "text":
                canvas.setFillColor(HexColor(COLORS[element["color"]]))
                canvas.setFont(element["font"] + ("-Bold" if element["bold"] else ""), element["size"])
                canvas.drawString(element["x"], scene.height - element["y"] - element["size"], element["text"])
            elif kind == "line":
                canvas.setStrokeColor(HexColor(COLORS[element["color"]]))
                canvas.setLineWidth(element["weight"])
                canvas.line(element["x"], scene.height - element["y"], element["x2"], scene.height - element["y2"])
            else:
                canvas.setFillColor(HexColor(COLORS[element["fill"]]))
                canvas.setStrokeColor(HexColor(COLORS[element["stroke"] or element["fill"]]))
                canvas.setLineWidth(2)
                bounds = (element["x"], scene.height - element["y"] - element["h"], element["w"], element["h"])
                if kind == "rect":
                    canvas.rect(*bounds, stroke=bool(element["stroke"]), fill=1)
                else:
                    left, bottom, width, height = bounds
                    canvas.ellipse(left, bottom, left + width, bottom + height, stroke=bool(element["stroke"]), fill=1)
        canvas.showPage()
    canvas.save()


def render_svg(scene, path):
    ns = "http://www.w3.org/2000/svg"
    ET.register_namespace("", ns)
    root = ET.Element(f"{{{ns}}}svg", {"viewBox": f"0 0 {scene.width} {scene.height}",
                                      "width": str(scene.width), "height": str(scene.height),
                                      "role": "img", "aria-labelledby": "title desc"})
    ET.SubElement(root, f"{{{ns}}}title", {"id": "title"}).text = scene.name.replace("_", " ")
    ET.SubElement(root, f"{{{ns}}}desc", {"id": "desc"}).text = scene.notes
    for element in scene.elements:
        kind = element["kind"]
        attrs = {"x": str(element["x"]), "y": str(element["y"])}
        if kind == "text":
            attrs.update({"y": str(element["y"] + element["size"]), "fill": COLORS[element["color"]],
                          "font-family": element["font"], "font-size": str(element["size"]),
                          "font-weight": "700" if element["bold"] else "400"})
            ET.SubElement(root, f"{{{ns}}}text", attrs).text = element["text"]
        elif kind == "line":
            attrs = {"x1": str(element["x"]), "y1": str(element["y"]), "x2": str(element["x2"]),
                     "y2": str(element["y2"]), "stroke": COLORS[element["color"]], "stroke-width": str(element["weight"])}
            ET.SubElement(root, f"{{{ns}}}line", attrs)
        else:
            attrs.update({"fill": COLORS[element["fill"]], "stroke": COLORS[element["stroke"]] if element["stroke"] else "none"})
            if kind == "circle":
                attrs.pop("x"); attrs.pop("y")
                attrs.update({"cx": str(element["x"] + element["w"] / 2), "cy": str(element["y"] + element["h"] / 2), "r": str(element["w"] / 2)})
            else:
                attrs.update({"width": str(element["w"]), "height": str(element["h"])})
            ET.SubElement(root, f"{{{ns}}}{kind}", attrs)
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)


def render_pptx(scenes, path):
    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(16), Inches(9)
    scale = 0.72
    rgb = lambda name: RGBColor.from_string(COLORS[name][1:])
    for scene in scenes:
        page = deck.slides.add_slide(deck.slide_layouts[6])
        for element in scene.elements:
            left, top = Pt(element["x"] * scale), Pt(element["y"] * scale)
            kind = element["kind"]
            if kind == "text":
                box = page.shapes.add_textbox(left, top, Pt((element["w"] + 18) * scale), Pt(element["size"] * 1.4 * scale))
                frame = box.text_frame
                frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
                frame.word_wrap = False
                paragraph = frame.paragraphs[0]
                paragraph.text = element["text"]
                paragraph.font.name = element["font"]
                paragraph.font.size = Pt(element["size"] * scale)
                paragraph.font.bold = element["bold"]
                paragraph.font.color.rgb = rgb(element["color"])
            elif kind == "line":
                shape = page.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, left, top,
                                                  Pt(element["x2"] * scale), Pt(element["y2"] * scale))
                shape.line.color.rgb = rgb(element["color"])
                shape.line.width = Pt(element["weight"] * scale)
            else:
                shape = page.shapes.add_shape(MSO_SHAPE.OVAL if kind == "circle" else MSO_SHAPE.RECTANGLE,
                                               left, top, Pt(element["w"] * scale), Pt(element["h"] * scale))
                shape.fill.solid()
                shape.fill.fore_color.rgb = rgb(element["fill"])
                if element["stroke"]:
                    shape.line.color.rgb = rgb(element["stroke"])
                else:
                    shape.line.fill.background()
        page.notes_slide.notes_text_frame.text = scene.notes + "\nSources: " + "; ".join(SOURCES[key] for key in scene.source_keys.split())
    deck.core_properties.title = "AFRA-AID | Proposed citizen benefits package"
    deck.core_properties.subject = "Owner-proposed US$500 monthly UBI and citizen services; not a launch announcement"
    deck.save(path)


def build():
    brand.register_fonts()
    assert brand.SERIF == SERIF and brand.SANS == SANS, "Install Georgia and Arial before rendering this edition"
    assert 500 * 12 == 6000
    OUT.mkdir(parents=True, exist_ok=True)
    posters = [income(), healthcare(), education(), passport(), ecosystem()]
    slides = presentation()
    for scene in posters:
        render_pdf([scene], OUT / f"{scene.name}.pdf")
        render_svg(scene, OUT / f"{scene.name}.svg")
        with pymupdf.open(OUT / f"{scene.name}.pdf") as document:
            document[0].get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False).save(OUT / f"{scene.name}.png")
    render_pdf(posters, OUT / "AFRA_AID_five_infographics.pdf")
    render_pdf(slides, OUT / "AFRA_AID_citizen_presentation.pdf")
    render_pptx(slides, OUT / "AFRA_AID_citizen_presentation.pptx")
    sheet = Image.new("RGB", (1600, 1250), COLORS["paper-deep"])
    with pymupdf.open(OUT / "AFRA_AID_citizen_presentation.pdf") as document:
        for index, page in enumerate(document):
            pixels = page.get_pixmap(matrix=pymupdf.Matrix(0.32, 0.32), alpha=False)
            image = Image.frombytes("RGB", (pixels.width, pixels.height), pixels.samples)
            sheet.paste(image, ((index % 3) * 533, (index // 3) * 310))
    sheet.save(OUT / "presentation_contact_sheet.png")
    source_records = {}
    for key, reference in SOURCES.items():
        source_records[key] = {"reference": reference}
        if key != "U":
            source_records[key]["sha256"] = hashlib.sha256((ROOT / reference).read_bytes()).hexdigest()
    manifest = {"eventType": "afra.citizen_campaign.generated", "correlationId": str(uuid4()),
                "causationId": "owner-proposed-citizen-package-20260909", "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "status": STATUS, "monthly_ubi_usd": 500, "annual_illustration_usd": 6000,
                "annual_formula": "500 * 12", "sources": source_records,
                "poster_count": len(posters), "slide_count": len(slides),
                "limits": ["No operational, funding or approval claim", "Passport is a programme concept, not a travel document",
                           "Free healthcare and education refer to covered services for eligible people", "No government or partner endorsement implied"],
                "files": {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(OUT.iterdir()) if path.suffix in {".png", ".svg", ".pdf", ".pptx"}}}
    (OUT / "campaign_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    transcript = []
    for scene in posters + slides:
        transcript.extend([scene.name, "=" * len(scene.name)])
        transcript.extend(element["text"] for element in scene.elements if element["kind"] == "text")
        transcript.extend(["", "Presenter / accessibility notes: " + scene.notes, ""])
    transcript.extend(["SOURCE KEY", "=========="])
    transcript.extend(f"{key}: {reference}" for key, reference in SOURCES.items())
    transcript.append("The USD 500 figure is the owner's proposal. USD 6,000 = USD 500 multiplied by 12 illustrative months; no annual commitment is implied.")
    (OUT / "accessible_transcript.txt").write_text("\n".join(transcript), encoding="utf-8")
    print(json.dumps({"eventType": manifest["eventType"], "correlationId": manifest["correlationId"],
                      "posters": len(posters), "slides": len(slides), "output": str(OUT)}))


if __name__ == "__main__":
    build()