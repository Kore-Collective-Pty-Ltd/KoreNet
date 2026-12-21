#!/usr/bin/env python3
"""Emit the Oman pack process diagrams as branded SVG.

Offline by design: no diagram content is sent to an external renderer. The
output is consumed by Scripts/render_oman_pack_pdfs.py, which substitutes each
SVG for the corresponding Mermaid block in Annex 04.
"""

from __future__ import annotations

import argparse
from html import escape
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = REPO_ROOT / "deliverables" / "oman" / "2026-09-23" / "diagrams"

W = 1000
NAVY = "#003366"
GREEN = "#00A676"
GOLD = "#C9A227"
RED = "#A33333"
INK = "#1b2b36"
MUTED = "#5b6b76"
FONT = "Helvetica, Arial, sans-serif"

KIND = {  # fill, stroke, text
    "process": ("#ffffff", NAVY, INK),
    "gate": ("#fffaf0", GOLD, "#6b5210"),
    "stop": ("#fdf3f3", RED, "#5a2020"),
    "done": ("#f0f7f2", GREEN, "#14472c"),
    "note": ("#f4f7f9", "#8293a1", MUTED),
    "bank": ("#eef4f7", NAVY, INK),
}


class Canvas:
    def __init__(self, title: str, subtitle: str = "", footer_right: str = "") -> None:
        self.title = title
        self.subtitle = subtitle
        self.footer_right = footer_right or "Request document \u00b7 not evidence of funds"
        self.parts: list[str] = []
        self.bottom = 96

    # -- primitives -------------------------------------------------------
    def _text(self, x, y, lines, colour, size, weight="normal", anchor="middle"):
        lh = size + 4
        start = y - (len(lines) - 1) * lh / 2.0
        for n, ln in enumerate(lines):
            bold = "font-weight='bold'" if (weight == "bold" and n == 0) else ""
            self.parts.append(
                f"<text x='{x:.1f}' y='{start + n * lh + size / 3.0:.1f}' "
                f"text-anchor='{anchor}' font-size='{size}' fill='{colour}' "
                f"{bold}>{escape(ln)}</text>"
            )

    def box(self, cx, cy, w, h, lines, kind="process", size=13):
        fill, stroke, colour = KIND[kind]
        sw = 2.0 if kind in ("gate", "stop", "done") else 1.4
        self.parts.append(
            f"<rect x='{cx - w / 2:.1f}' y='{cy - h / 2:.1f}' width='{w}' "
            f"height='{h}' rx='6' fill='{fill}' stroke='{stroke}' stroke-width='{sw}'/>"
        )
        self._text(cx, cy, lines, colour, size, "bold")
        self.bottom = max(self.bottom, cy + h / 2)

    def stadium(self, cx, cy, w, h, lines, kind="stop", size=13):
        fill, stroke, colour = KIND[kind]
        self.parts.append(
            f"<rect x='{cx - w / 2:.1f}' y='{cy - h / 2:.1f}' width='{w}' "
            f"height='{h}' rx='{h / 2:.1f}' fill='{fill}' stroke='{stroke}' stroke-width='2'/>"
        )
        self._text(cx, cy, lines, colour, size, "bold")
        self.bottom = max(self.bottom, cy + h / 2)

    def diamond(self, cx, cy, w, h, lines, size=13):
        fill, stroke, colour = KIND["gate"]
        pts = f"{cx},{cy - h / 2} {cx + w / 2},{cy} {cx},{cy + h / 2} {cx - w / 2},{cy}"
        self.parts.append(
            f"<polygon points='{pts}' fill='{fill}' stroke='{stroke}' stroke-width='2'/>"
        )
        self._text(cx, cy, lines, colour, size, "bold")
        self.bottom = max(self.bottom, cy + h / 2)

    def arrow(self, x1, y1, x2, y2, label="", colour=NAVY, dashed=False):
        dash = " stroke-dasharray='6 4'" if dashed else ""
        self.parts.append(
            f"<line x1='{x1:.1f}' y1='{y1:.1f}' x2='{x2:.1f}' y2='{y2:.1f}' "
            f"stroke='{colour}' stroke-width='2'{dash} marker-end='url(#a{colour[1:]})'/>"
        )
        if label:
            mx, my = (x1 + x2) / 2.0, (y1 + y2) / 2.0
            off = -8 if abs(y2 - y1) < 4 else 0
            self.parts.append(
                f"<rect x='{mx - len(label) * 3.6 - 4:.1f}' y='{my + off - 16:.1f}' "
                f"width='{len(label) * 7.2 + 8:.1f}' height='15' rx='3' fill='#f7f5ef'/>"
            )
            self.parts.append(
                f"<text x='{mx:.1f}' y='{my + off - 5:.1f}' text-anchor='middle' "
                f"font-size='11.5' fill='{colour}' font-weight='bold'>{escape(label)}</text>"
            )

    def elbow(self, x1, y1, x2, y2, label="", colour=NAVY):
        self.parts.append(
            f"<polyline points='{x1:.1f},{y1:.1f} {x2:.1f},{y1:.1f} {x2:.1f},{y2:.1f}' "
            f"fill='none' stroke='{colour}' stroke-width='2' marker-end='url(#a{colour[1:]})'/>"
        )
        if label:
            self.parts.append(
                f"<text x='{(x1 + x2) / 2:.1f}' y='{y1 - 7:.1f}' text-anchor='middle' "
                f"font-size='11.5' fill='{colour}' font-weight='bold'>{escape(label)}</text>"
            )

    def loop_back(self, x1, y1, x_lane, y2, x2, label="", colour=NAVY):
        self.parts.append(
            f"<polyline points='{x1:.1f},{y1:.1f} {x_lane:.1f},{y1:.1f} "
            f"{x_lane:.1f},{y2:.1f} {x2:.1f},{y2:.1f}' fill='none' stroke='{colour}' "
            f"stroke-width='2' marker-end='url(#a{colour[1:]})'/>"
        )
        if label:
            self.parts.append(
                f"<text x='{x_lane:.1f}' y='{(y1 + y2) / 2:.1f}' text-anchor='middle' "
                f"font-size='11.5' fill='{colour}' font-weight='bold' "
                f"transform='rotate(-90 {x_lane:.1f} {(y1 + y2) / 2:.1f})'>{escape(label)}</text>"
            )

    def route(self, points, label="", label_at=None, colour=NAVY):
        pts = " ".join(f"{px:.1f},{py:.1f}" for px, py in points)
        self.parts.append(
            f"<polyline points='{pts}' fill='none' stroke='{colour}' "
            f"stroke-width='2' marker-end='url(#a{colour[1:]})'/>"
        )
        self.bottom = max(self.bottom, max(py for _, py in points))
        if label and label_at:
            lx, ly = label_at
            self.parts.append(
                f"<rect x='{lx - len(label) * 3.5 - 5:.1f}' y='{ly - 11:.1f}' "
                f"width='{len(label) * 7 + 10:.1f}' height='15' rx='3' fill='#ffffff'/>"
            )
            self.parts.append(
                f"<text x='{lx:.1f}' y='{ly:.1f}' text-anchor='middle' font-size='11.5' "
                f"fill='{colour}' font-weight='bold'>{escape(label)}</text>"
            )

    def cross(self, cx, cy, r=9, colour=RED):
        self.parts.append(
            f"<line x1='{cx - r}' y1='{cy - r}' x2='{cx + r}' y2='{cy + r}' "
            f"stroke='{colour}' stroke-width='3.5'/>"
            f"<line x1='{cx + r}' y1='{cy - r}' x2='{cx - r}' y2='{cy + r}' "
            f"stroke='{colour}' stroke-width='3.5'/>"
        )

    def caption(self, x, y, text, colour=MUTED, size=12, anchor="start", italic=True):
        style = " font-style='italic'" if italic else ""
        self.parts.append(
            f"<text x='{x:.1f}' y='{y:.1f}' text-anchor='{anchor}' font-size='{size}' "
            f"fill='{colour}'{style}>{escape(text)}</text>"
        )
        self.bottom = max(self.bottom, y)

    # -- output -----------------------------------------------------------
    def render(self) -> str:
        h = int(self.bottom + 58)
        markers = "".join(
            f"<marker id='a{c[1:]}' markerWidth='10' markerHeight='10' refX='9' "
            f"refY='3' orient='auto'><path d='M0,0 L0,6 L9,3 z' fill='{c}'/></marker>"
            for c in (NAVY, GREEN, RED, GOLD)
        )
        head = [
            f"<svg xmlns='http://www.w3.org/2000/svg' width='{W}' height='{h}' "
            f"viewBox='0 0 {W} {h}' font-family=\"{FONT}\">",
            f"<defs>{markers}</defs>",
            f"<rect width='{W}' height='{h}' fill='#ffffff'/>",
            f"<rect x='0' y='0' width='{W}' height='52' fill='{NAVY}'/>",
            f"<rect x='0' y='52' width='{W}' height='3' fill='{GOLD}'/>",
            f"<text x='24' y='24' font-size='11' fill='#F0D67A' "
            f"letter-spacing='2'>KORENATION</text>",
            f"<text x='24' y='43' font-size='16' fill='#ffffff' "
            f"font-weight='bold'>{escape(self.title)}</text>",
        ]
        if self.subtitle:
            head.append(
                f"<text x='{W - 24}' y='36' text-anchor='end' font-size='12' "
                f"fill='#bcd6e2'>{escape(self.subtitle)}</text>"
            )
        foot = [
            f"<rect x='0' y='{h - 24}' width='{W}' height='24' fill='{GREEN}'/>",
            f"<text x='24' y='{h - 8}' font-size='10' fill='#ffffff'>"
            f"Kore Collective (Pty) Ltd &#183; reg 2020/118214/07 &#183; "
            f"KRN-OM-MOF-20260923-001</text>",
            f"<text x='{W - 24}' y='{h - 8}' text-anchor='end' font-size='10' "
            f"fill='#ffffff'>{escape(self.footer_right)}</text>",
            "</svg>",
        ]
        return "\n".join(head + self.parts + foot)


# --------------------------------------------------------------------------
# diagrams
# --------------------------------------------------------------------------
def d1_master() -> Canvas:
    c = Canvas("Master release sequence", "eleven dependent steps")
    x, stop_x = 400, 790
    y = 100
    pitch = 84

    def step(lines, kind="process", h=52):
        nonlocal y
        c.box(x, y, 440, h, lines, kind)
        y += pitch

    step(["1. Issue letter and annexes", "MoF, copied to CBO and Sohar"])
    c.arrow(x, y - pitch + 26, x, y - 26)
    step(["2. Acknowledgement returned (F-9)"])

    c.arrow(x, y - pitch + 26, x, y - 34)
    c.diamond(x, y + 12, 440, 92, ["GATE 0 (F-6)", "Does an account or entitlement exist?"])
    c.stadium(stop_x, y + 12, 330, 54, ["Process ends", "accepted without further correspondence"], "stop", 12)
    c.arrow(x + 220, y + 12, stop_x - 165, y + 12, "No", RED)
    y += 76

    c.arrow(x, y - 30, x, y + 32, "Yes", GREEN)
    y += 58
    step(["3. Account opening and KYC pack", "F-1  F-2  F-3  F-4"])

    c.arrow(x, y - pitch + 26, x, y - 34)
    c.diamond(x, y + 12, 440, 86, ["4. CDD / EDD / sanctions screening"])
    c.stadium(stop_x, y + 12, 330, 46, ["Relationship refused"], "stop", 12)
    c.arrow(x + 220, y + 12, stop_x - 165, y + 12, "Refused", RED)
    y += 72
    c.arrow(x, y - 26, x, y + 32, "Cleared", GREEN)
    y += 58

    step(["5. Account opened  \u00b7  IBAN issued"])
    c.arrow(x, y - pitch + 26, x, y - 26)
    step(["6. Payment mandate executed", "the only instrument that authorises a debit"])

    c.arrow(x, y - pitch + 26, x, y - 34)
    c.diamond(x, y + 12, 440, 86, ["7. Central Bank no-objection", "envelope USD 500,000,000"])
    c.stadium(stop_x, y + 12, 330, 46, ["No outward transfer"], "stop", 12)
    c.arrow(x + 220, y + 12, stop_x - 165, y + 12, "Refused", RED)
    y += 72
    c.arrow(x, y - 26, x, y + 32, "Granted", GREEN)
    y += 58

    step(["8. Beneficiary registered (F-5), cooling-off"])
    c.arrow(x, y - pitch + 26, x, y - 26)
    y_retry = y
    step(["9. Connectivity and statement feed certified"])
    c.arrow(x, y - pitch + 26, x, y - 26)
    step(["10. Nominal test transfer"])

    c.arrow(x, y - pitch + 26, x, y - 34)
    c.diamond(x, y + 12, 440, 86, ["Reconciled against an", "authenticated statement?"])
    c.loop_back(x - 220, y + 12, 120, y_retry, x - 220, "No", RED)
    y += 72
    c.arrow(x, y - 26, x, y + 32, "Yes", GREEN)
    y += 58

    step(["11. Tranche T-1 released", "USD 250,000,000 \u2013 500,000,000"], "done", 56)
    c.arrow(x, y - pitch + 28, x, y - 26)
    step(["SETTLEMENT ACK received (F-10)"], "done")
    c.arrow(x, y - pitch + 26, x, y - 26)
    c.box(x, y, 440, 52, ["Post to ledger from bank evidence only"], "done")
    c.caption(24, c.bottom + 30, "A negative answer at any gate ends the process cleanly. No step may be skipped.")
    return c


def d2_gate0() -> Canvas:
    c = Canvas("Gate 0 - the threshold question", "Form F-6")
    c.box(500, 100, 420, 48, ["F-6 issued to Sohar International Bank"])
    c.arrow(500, 124, 500, 156)
    c.diamond(500, 200, 420, 84, ["Bank ticks (A) or (B)"])

    # (A) left column - closes out
    c.box(200, 310, 340, 62, ["(A) No account exists", "record it; correct any internal record"], "note", 12)
    c.arrow(395, 221, 218, 276, "A", RED)
    c.stadium(200, 400, 300, 46, ["END - no further action"], "stop", 12)
    c.arrow(200, 341, 200, 375)

    # (B) right column - continues
    c.box(790, 310, 340, 62, ["(B) An account exists", "complete F-6 sections 2-5"], "bank", 12)
    c.arrow(605, 221, 772, 276, "B", GREEN)

    c.diamond(790, 470, 380, 88, ["Is KCPL holder, beneficiary", "or mandate holder?"])
    c.arrow(790, 341, 790, 424)

    c.stadium(250, 470, 330, 46, ["No standing - END"], "stop", 12)
    c.arrow(600, 470, 417, 470, "None", RED)

    c.diamond(790, 610, 380, 92, ["Any restriction in F-6 section 4?", "hold / lien / freeze / dispute"])
    c.arrow(790, 514, 790, 562, "Yes", GREEN)

    c.box(250, 610, 340, 62, ["Resolve the restriction first", "no transfer possible until cleared"], "stop", 12)
    c.arrow(600, 610, 422, 610, "Yes", RED)

    c.box(790, 730, 380, 52, ["Proceed to account opening / mandate"], "done")
    c.arrow(790, 656, 790, 702, "No", GREEN)
    return c


def d3_sof() -> Canvas:
    c = Canvas("Source of funds and origin of wealth", "Form F-4")
    c.box(500, 100, 300, 44, ["F-4 opened"])
    c.box(250, 190, 400, 62, ["Part A - Source of Funds", "where did THIS money come from"], "bank", 12)
    c.box(750, 190, 400, 62, ["Part B - Origin of Wealth", "how was the wealth built over time"], "bank", 12)
    c.arrow(430, 122, 290, 156)
    c.arrow(570, 122, 710, 156)

    # diamond: centre (500,306) w460 h92 -> top (500,260) right (730,306) left (270,306)
    c.diamond(500, 306, 460, 92, ["Primary documents exist", "for each component?"])
    c.arrow(250, 221, 378, 280)
    c.arrow(750, 221, 622, 280)

    c.box(240, 420, 400, 58, ["Part C - record it as", "'Unable to evidence'"], "note", 12)
    c.arrow(385, 330, 285, 388, "No", RED)

    c.box(760, 420, 400, 58, ["Attach documents", "per the category table"], "done", 12)
    c.arrow(615, 330, 715, 388, "Yes", GREEN)

    c.diamond(240, 540, 400, 88, ["Is the unevidenced", "portion material?"])
    c.arrow(240, 449, 240, 492)

    c.stadium(240, 662, 380, 58, ["PAUSE - do not submit", "do not construct a narrative"], "stop", 12)
    c.arrow(240, 584, 240, 630, "Yes", RED)

    c.box(760, 640, 400, 44, ["Part D - prohibited-source attestation"], "process", 12)
    c.arrow(760, 449, 760, 616)
    c.route([(440, 540), (520, 540), (520, 640), (556, 640)], "No", (520, 530), GREEN)

    c.box(760, 710, 400, 44, ["Part E - sanctions and screening consent"], "process", 12)
    c.arrow(760, 662, 760, 686)
    c.box(760, 786, 400, 58, ["Part F - signature plus INDEPENDENT", "compliance countersignature"], "done", 12)
    c.arrow(760, 732, 760, 755)
    return c


def d4_ack() -> Canvas:
    c = Canvas("ACK classification", "why an early acknowledgement is not money")
    rows = [
        ("RECEIPT", "HTTP 202 / control file", "the bank has the instruction", False),
        ("VALIDATION", "pain.002 ACTC", "the instruction is well-formed", False),
        ("ACCEPTANCE", "pain.002 ACSP", "accepted for processing", False),
        ("SETTLEMENT", "MT103 + camt.053 entry", "value has moved, on a statement", True),
        ("REJECTION", "pain.002 RJCT", "refused - reason code applies", False),
        ("RETURN", "camt.054 / MT103 return", "returned after the fact - reverse", False),
    ]
    y = 104
    for name, carrier, meaning, ok in rows:
        kind = "done" if ok else "process"
        c.box(300, y, 500, 54, [f"{name}  -  {carrier}", meaning], kind, 12)
        if ok:
            c.box(760, y, 300, 44, ["POST TO LEDGER permitted"], "done", 12)
            c.arrow(555, y, 605, y, "", GREEN)
        else:
            c.box(760, y, 300, 40, ["no balance created"], "stop", 12)
            c.arrow(555, y, 605, y, "", RED)
        y += 76
    c.caption(
        24, c.bottom + 32,
        "Enforced in code: the posting adapter refuses to set funds_credited from a pain.002.",
    )
    c.caption(
        24, c.bottom + 22,
        "Only a SETTLEMENT-class ACK corroborated by an authenticated statement may post a credit.",
        colour=INK, italic=False,
    )
    return c


def d5_direction() -> Canvas:
    c = Canvas("Attribution runs one way", "the bank ledger is authoritative")
    c.caption(24, 84, "Bank core ledger - AUTHORITATIVE", colour=NAVY, size=13, italic=False)
    c.box(250, 150, 380, 78, ["Common account", "bank-confirmed balance"], "bank")
    c.caption(620, 84, "KoreNet - memorandum records", colour=GOLD, size=13, italic=False)
    c.box(750, 150, 380, 78, ["Vault subledger", "attribution record"], "gate")

    c.arrow(442, 128, 558, 128, "PERMITTED", GREEN)
    c.caption(500, 108, "attribute confirmed entries for reporting", colour=GREEN, size=11, anchor="middle")

    c.parts.append(
        f"<line x1='558' y1='180' x2='448' y2='180' stroke='{RED}' "
        f"stroke-width='2.5' stroke-dasharray='6 4'/>"
    )
    c.cross(500, 180)
    c.caption(500, 208, "NEVER - a vault row cannot become money", colour=RED, size=11, anchor="middle")

    c.box(500, 290, 900, 58,
         ["Bank-confirmed money MAY be attributed to a vault for reporting, reconciliation and audit."],
         "note", 12)
    c.box(500, 366, 900, 58,
         ["A vault record can NEVER become an account balance, available funds, or anything spendable."],
         "stop", 12)
    c.caption(24, 430, "Source: SAMPLE_BANK_PERMISSION_VAULT_COMMON_ACCOUNT_SUBLEDGER_20260826 sections 3, 4, 5, 8, 9.")
    return c


def d6_parties() -> Canvas:
    c = Canvas("Parties and what each controls")
    c.box(500, 110, 360, 62, ["Kore Collective (Pty) Ltd", "reg 2020/118214/07  -  applicant"], "bank")
    c.box(150, 250, 250, 56, ["Ministry of Finance", "Sultanate of Oman"])
    c.box(500, 250, 250, 56, ["Sohar International Bank", "BIC BSHROMRU"])
    c.box(850, 250, 250, 56, ["Central Bank of Oman"])

    c.arrow(390, 141, 175, 219, "letter + KYC")
    c.arrow(500, 141, 500, 219, "F-1..F-5")
    c.arrow(610, 141, 825, 219, "no-objection request")

    c.arrow(725, 250, 629, 250, "approval", GREEN)

    c.box(500, 390, 250, 56, ["USD correspondent bank"])
    c.arrow(500, 278, 500, 360, "payment instruction")

    c.box(500, 520, 700, 72,
         ["Destination  -  Option 1 corporate account (preferred)  |  "
          "Option 2 attorney trust  |  Option 3 regulated VASP"], "note", 12)
    c.arrow(500, 418, 500, 482, "settlement", GREEN)

    c.box(150, 390, 250, 56, ["KCPL receives", "F-10 SETTLEMENT ACK"], "done", 12)
    c.arrow(375, 268, 279, 372, "ACK + statement", GREEN)
    return c


def d7_tranches() -> Canvas:
    c = Canvas("Tranche structure", "amounts requested, not amounts held")
    c.box(500, 104, 460, 56, ["Approval envelope requested", "USD 500,000,000"], "gate")

    c.box(260, 220, 380, 68, ["T-1  \u00b7  Bank wire", "USD 250,000,000 \u2013 500,000,000", "tranching acceptable"], "bank", 12)
    c.box(740, 220, 380, 68, ["T-2  \u00b7  Digital asset", "not less than USD 20,000,000 equiv."], "gate", 12)
    c.arrow(420, 132, 300, 184)
    c.arrow(580, 132, 700, 184)

    c.box(180, 360, 320, 62, ["Option 1", "KCPL corporate account  -  PREFERRED"], "done", 12)
    c.box(530, 360, 320, 62, ["Option 2", "attorney trust  -  heightened scrutiny"], "note", 12)
    c.box(860, 360, 250, 62, ["Option 3", "VASP  -  LIKELY REFUSED"], "stop", 12)

    c.arrow(220, 254, 200, 328)
    c.arrow(320, 254, 500, 328)
    c.arrow(760, 254, 850, 328)
    c.route(
        [(860, 392), (860, 432), (260, 432), (260, 256)],
        "if refused, folds into T-1",
        (560, 428),
        RED,
    )
    c.caption(24, c.bottom + 34, "T-2 is flagged in our own letter as the leg most likely to be refused.")
    return c


DIAGRAMS = [
    ("01-master-release-sequence", d1_master),
    ("02-gate-0-threshold-question", d2_gate0),
    ("03-source-of-funds", d3_sof),
    ("04-ack-classification", d4_ack),
    ("05-direction-of-travel", d5_direction),
    ("06-parties", d6_parties),
    ("07-tranche-structure", d7_tranches),
]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out-dir", type=Path, default=OUT_DIR)
    args = ap.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)

    for name, fn in DIAGRAMS:
        path = args.out_dir / f"{name}.svg"
        path.write_text(fn().render(), encoding="utf-8")
        print(f"  OK  {path.name:40} {path.stat().st_size / 1024:6.1f} KB")

    print(f"\n  {len(DIAGRAMS)} diagrams -> {args.out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
