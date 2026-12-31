from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.units import mm

ROOT = Path(__file__).resolve().parents[1]
GOLD_LOGO = ROOT / "assets" / "branding" / "korecollective_gold_logo.png"


def draw_gold_letterhead(canvas, doc, control_text, serif_font="Times-Roman", sans_font="Helvetica", compact=False):
    width, height = canvas._pagesize
    canvas.saveState()

    logo_ratio = 783 / 2008
    logo_w = 58 * mm if compact else 87.6 * mm
    logo_h = logo_w * logo_ratio
    right_x = width - 21 * mm
    logo_x = right_x - logo_w
    logo_y = height - 7 * mm - logo_h

    if GOLD_LOGO.exists():
        canvas.drawImage(str(GOLD_LOGO), logo_x, logo_y, width=logo_w, height=logo_h, mask="auto")

    canvas.setFont(serif_font, 6.8 if compact else 8.0)
    canvas.setFillColor(colors.HexColor("#836326"))
    canvas.drawRightString(right_x, logo_y - (3.2 * mm if compact else 4.0 * mm), "K O R E   C O L L E C T I V E   ( P T Y )   L T D")

    footer_line_y = 27 * mm if compact else 29 * mm
    canvas.setStrokeColor(colors.HexColor("#B28B43"))
    canvas.setLineWidth(0.8)
    canvas.line(21 * mm, footer_line_y, width - 21 * mm, footer_line_y)

    canvas.setFillColor(colors.HexColor("#050E20"))
    canvas.setFont(serif_font, 8.0 if compact else 9.0)
    canvas.drawCentredString(width / 2, footer_line_y - 5.0 * mm, "KORE COLLECTIVE (PTY) LTD")
    canvas.setFont(serif_font, 7.0 if compact else 8.0)
    canvas.drawCentredString(width / 2, footer_line_y - 9.2 * mm, "Registration 2020/118214/07")
    canvas.setFont(serif_font, 8.0 if compact else 9.0)
    canvas.drawCentredString(width / 2, footer_line_y - 13.6 * mm, "+27 73 855 5959   |   bryan@korecollective.co.za")

    canvas.setFont(sans_font, 6.3)
    canvas.setFillColor(colors.HexColor("#64748B"))
    canvas.drawString(15 * mm, 7 * mm, control_text)
    canvas.drawRightString(width - 15 * mm, 7 * mm, f"Page {doc.page}")
    canvas.restoreState()
