"""Convert markdown docs to PDF using fpdf2 (headings, pipe tables, lists, code).

Kore Collective gold letterhead: gold logo centered top, gold rule, gold
footer line with org name and page number.
"""
import os
import re
import sys
from fpdf import FPDF

_GOLD = (184, 134, 11)          # darkgoldenrod — matches Kore Collective brand
_GREY = (110, 110, 110)
_LOGO_CANDIDATES = [
    "assets/branding/korecollective_gold_logo.png",
    "../assets/branding/korecollective_gold_logo.png",
]


def _find_logo():
    here = os.path.dirname(os.path.abspath(__file__))
    for rel in _LOGO_CANDIDATES:
        for base in (os.getcwd(), here, os.path.dirname(here)):
            p = os.path.join(base, rel)
            if os.path.exists(p):
                return p
    return None


_LOGO = _find_logo()

_SIG_CANDIDATES = [
    "assets/bryan_signature.jpg",
    "assets/bryan_signature.png",
]


def _find_sig():
    here = os.path.dirname(os.path.abspath(__file__))
    for rel in _SIG_CANDIDATES:
        for base in (os.getcwd(), here, os.path.dirname(here)):
            p = os.path.join(base, rel)
            if os.path.exists(p):
                return p
    return None


_SIG = _find_sig()


class DocPDF(FPDF):
    def header(self):
        if _LOGO:
            logo_w = 55
            x = (self.w - logo_w) / 2
            self.image(_LOGO, x=x, y=6, w=logo_w)
            self.ln(18)
        else:
            self.set_font("helvetica", "B", 12)
            self.set_text_color(*_GOLD)
            self.cell(0, 8, "KORE COLLECTIVE", align="C")
            self.ln(10)
        self.set_draw_color(*_GOLD)
        self.set_line_width(0.6)
        y = self.get_y() + 1
        self.line(self.l_margin, y, self.w - self.r_margin, y)
        self.ln(5)
        self.set_text_color(0)

    def footer(self):
        self.set_y(-14)
        self.set_draw_color(*_GOLD)
        self.set_line_width(0.4)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(2)
        self.set_font("helvetica", "I", 8)
        self.set_text_color(*_GOLD)
        self.cell(0, 8, f"Kore Collective  |  KoreNet Treasury Operations  |  Page {self.page_no()}", align="C")
        self.set_text_color(0)


def render_table(pdf, rows):
    header = rows[0]
    body = [r for r in rows[1:] if not all(set(c.strip()) <= {"-", ":", " "} for c in r)]
    ncols = len(header)
    width = (pdf.w - pdf.l_margin - pdf.r_margin) / ncols
    pdf.set_font("helvetica", "B", 8.5)
    pdf.set_fill_color(230, 230, 230)
    y0, x, bottom = pdf.get_y(), pdf.l_margin, pdf.get_y()
    for c in header:
        pdf.set_xy(x, y0)
        pdf.multi_cell(width, 5.5, c.strip(), border=1, fill=True,
                       new_x="LMARGIN", new_y="NEXT", max_line_height=5.5)
        bottom = max(bottom, pdf.get_y())
        x += width
    pdf.set_xy(pdf.l_margin, bottom)
    pdf.set_font("helvetica", "", 8.5)
    for r in body:
        while len(r) < ncols:
            r.append("")
        y0, x, bottom = pdf.get_y(), pdf.l_margin, pdf.get_y()
        for c in r:
            pdf.set_xy(x, y0)
            pdf.multi_cell(width, 5.5, c.strip(), border=1,
                           new_x="LMARGIN", new_y="NEXT", max_line_height=5.5)
            bottom = max(bottom, pdf.get_y())
            x += width
        pdf.set_xy(pdf.l_margin, bottom)
        pdf.ln(0.5)
    pdf.ln(2)


_SUBS = {
    "\u2014": "--", "\u2013": "-", "\u2192": "->", "\u2190": "<-",
    "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
    "\u2026": "...", "\u2022": "\x95", "\u00d7": "x", "\u2264": "<=",
    "\u2265": ">=", "\u2248": "~", "\u00b1": "+/-", "\u20ac": "EUR",
    "\u00a0": " ", "\u2713": "[x]", "\u2717": "[ ]",
}


def san(text):
    for k, v in _SUBS.items():
        text = text.replace(k, v)
    return text.encode("latin-1", "replace").decode("latin-1")


def break_long_tokens(pdf, text):
    """Split tokens wider than the usable width so fpdf can wrap them."""
    usable = pdf.w - pdf.l_margin - pdf.r_margin
    out = []
    for tok in text.split(" "):
        while pdf.get_string_width(tok) > usable:
            hi = len(tok)
            while hi > 1 and pdf.get_string_width(tok[:hi]) > usable:
                hi -= 1
            out.append(tok[:hi])
            tok = tok[hi:]
        out.append(tok)
    return " ".join(out)


def convert(src, dst):
    pdf = DocPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("helvetica", "", 10)
    pdf.set_text_color(0)
    in_code = False
    table_buf = []

    def flush_table():
        nonlocal table_buf
        if table_buf:
            render_table(pdf, table_buf)
            table_buf = []

    for line in open(src, encoding="utf-8").read().splitlines():
        line = san(line)
        if line.strip().startswith("```"):
            flush_table()
            in_code = not in_code
            pdf.ln(1)
            continue
        if in_code:
            pdf.set_font("courier", "", 8)
            pdf.set_fill_color(245, 245, 245)
            pdf.multi_cell(0, 4.5, line if line else " ", fill=True, new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("helvetica", "", 10)
            continue
        if line.strip().startswith("|") and line.strip().endswith("|"):
            table_buf.append([c for c in line.strip().strip("|").split("|")])
            continue
        flush_table()
        s = break_long_tokens(pdf, line.strip())
        if not s:
            pdf.ln(3)
            continue
        if s.startswith("[Signature]"):
            if _SIG:
                pdf.ln(2)
                pdf.image(_SIG, x=pdf.l_margin + 4, w=48)
                pdf.ln(2)
            rest = s[len("[Signature]"):].strip().lstrip("\x95").lstrip("·").strip()
            if rest:
                pdf.multi_cell(0, 5, rest, markdown=True, new_x="LMARGIN", new_y="NEXT")
            continue
        if re.match(r"^#{1,6}\s", s):
            level = len(s) - len(s.lstrip("#"))
            sizes = {1: 16, 2: 13, 3: 11.5}
            pdf.set_font("helvetica", "B", sizes.get(level, 10.5))
            pdf.multi_cell(0, 7 if level == 1 else 6, s[level:].strip(), new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("helvetica", "", 10)
            pdf.ln(1)
        elif s == "---" or set(s) == {"-"}:
            pdf.ln(1)
            pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
            pdf.ln(3)
        elif s.startswith("> "):
            pdf.set_font("helvetica", "I", 9.5)
            pdf.set_x(pdf.l_margin + 6)
            pdf.multi_cell(0, 5, s[2:], markdown=True, new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("helvetica", "", 10)
        elif re.match(r"^- \[[ xX]\]", s):
            mark = "[x]" if "[x" in s.lower() else "[ ]"
            pdf.multi_cell(0, 5, f"  {mark} {s[5:].strip()}", markdown=True, new_x="LMARGIN", new_y="NEXT")
        elif re.match(r"^[-*]\s", s):
            pdf.multi_cell(0, 5, f"  \x95 {s[2:].strip()}", markdown=True, new_x="LMARGIN", new_y="NEXT")
        elif re.match(r"^\d+\.\s", s):
            pdf.multi_cell(0, 5, s, markdown=True, new_x="LMARGIN", new_y="NEXT")
        else:
            try:
                pdf.multi_cell(0, 5, s, markdown=True, new_x="LMARGIN", new_y="NEXT")
            except Exception:
                print(f"FAIL x={pdf.get_x():.2f} y={pdf.get_y():.2f} s={s[:100]!r}")
                raise
    flush_table()
    pdf.output(dst)
    print(f"PDF: {dst}")


if __name__ == "__main__":
    convert(sys.argv[1], sys.argv[2])
