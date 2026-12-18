from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

COMPANY_NAME = "Kore Collective Pty Ltd"
REG_NO = "2020/118214/07"
TAGLINE = "Shaping the Character of Africa"
COLOR_PRIMARY = colors.HexColor("#003366")
COLOR_SECONDARY = colors.HexColor("#00A676")


def _draw_header(c: canvas.Canvas, title: str = ""):
    w, h = c._pagesize
    c.setFillColor(COLOR_PRIMARY)
    c.rect(0, h - 14 * mm, w, 14 * mm, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 14)
    c.drawString(15 * mm, h - 9 * mm, COMPANY_NAME)
    c.setFont("Helvetica", 9)
    c.drawRightString(w - 15 * mm, h - 8.5 * mm, TAGLINE)
    if title:
        c.setFont("Helvetica", 9)
        c.drawString(15 * mm, h - 13.5 * mm, title)


def _draw_footer(c: canvas.Canvas):
    w, _ = c._pagesize
    c.setFillColor(COLOR_SECONDARY)
    c.rect(0, 0, w, 10 * mm, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont("Helvetica", 8)
    c.drawString(15 * mm, 4 * mm, f"Registration No: {REG_NO}")
    c.drawRightString(w - 15 * mm, 4 * mm, "Confidential • KoreNet")


def on_first_page(c: canvas.Canvas, doc):
    _draw_header(c)
    _draw_footer(c)


def on_later_pages(c: canvas.Canvas, doc):
    _draw_header(c)
    _draw_footer(c)
