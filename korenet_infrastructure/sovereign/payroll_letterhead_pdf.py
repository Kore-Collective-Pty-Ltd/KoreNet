"""Kore Collective letterhead PDF builder (Urban Hub Payslip_Template branding)."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import shutil
import subprocess
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

REPO = Path(__file__).resolve().parents[2]

LOCKED_TEMPLATE = Path(
    os.environ.get(
        "KORE_PAYSLIP_TEMPLATE_PATH",
        r"c:\Users\BryanMaiden\OneDrive - Urban Hub\CI\Payslip_Template.docx",
    )
)
LETTERHEAD_CACHE = REPO / "services" / "crm-portal" / "assets" / "templates" / "letterhead_cache"

OMEGA_SEALS = [
    "OMEGA777",
    "ETERNAL",
    "GODMODE",
    "SUPREME SATOSHI",
    "LIFE",
    "GENESIS",
    "ETERNAL DRAGON KINGDOM",
    "FASTPASS",
    "ETERNAL GATEWAY",
]

try:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        Image,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    REPORTLAB_OK = True
except ImportError:
    REPORTLAB_OK = False


def resolve_locked_template() -> Path:
    override = (os.environ.get("KORE_PAYSLIP_TEMPLATE_PATH") or "").strip()
    for candidate in (override, str(LOCKED_TEMPLATE)):
        if candidate and Path(candidate).is_file():
            return Path(candidate).resolve()
    bundled = REPO / "services" / "crm-portal" / "assets" / "templates" / "Payslip_Template.docx"
    if bundled.is_file():
        return bundled.resolve()
    raise FileNotFoundError("Locked Payslip_Template.docx not found")


def sync_locked_template_to_repo() -> Path:
    src = resolve_locked_template()
    dest = REPO / "services" / "crm-portal" / "assets" / "templates" / "Payslip_Template.docx"
    dest.parent.mkdir(parents=True, exist_ok=True)
    if src.resolve() != dest.resolve():
        shutil.copy2(src, dest)
    return dest.resolve()


def extract_letterhead_images(template: Optional[Path] = None) -> List[Path]:
    template = template or resolve_locked_template()
    LETTERHEAD_CACHE.mkdir(parents=True, exist_ok=True)
    extracted: List[Path] = []
    with zipfile.ZipFile(template, "r") as zf:
        for name in sorted(n for n in zf.namelist() if n.startswith("word/media/")):
            data = zf.read(name)
            out = LETTERHEAD_CACHE / Path(name).name
            if not out.is_file() or out.stat().st_size != len(data):
                out.write_bytes(data)
            extracted.append(out)
    return extracted


def _load_lick_key() -> str:
    for name in ("KORE_LICK_HMAC_KEY", "LICK_HMAC_KEY", "UNIVERSAL_LICK_HMAC_KEY"):
        val = (os.environ.get(name) or "").strip()
        if val:
            return val
    try:
        proc = subprocess.run(
            [
                "az",
                "keyvault",
                "secret",
                "show",
                "--vault-name",
                "koreconfigsa",
                "--name",
                "LICK-HMAC-KEY",
                "--query",
                "value",
                "-o",
                "tsv",
            ],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        if proc.returncode == 0 and (proc.stdout or "").strip():
            return proc.stdout.strip()
    except Exception:
        pass
    raise RuntimeError("LICK HMAC key not available")


def _lick_hex(payload: str, key: str) -> str:
    return hmac.new(key.encode(), payload.encode(), hashlib.sha256).hexdigest()


def seals_for(canonical: str, correlation_id: str, lick_key: str) -> Dict[str, str]:
    return {seal: _lick_hex(f"{seal}|{canonical}|{correlation_id}", lick_key) for seal in OMEGA_SEALS}


def _escape_xml(text: str) -> str:
    return (
        str(text or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _wrap_table(
    headers: Sequence[str],
    rows: Sequence[Sequence[str]],
    col_widths: Sequence[float],
    *,
    header_color: str = "#1a365d",
) -> Table:
    cell_style = ParagraphStyle(
        "KC_CELL",
        fontName="Helvetica",
        fontSize=8,
        leading=10,
        wordWrap="CJK",
    )
    hdr_style = ParagraphStyle(
        "KC_HDR",
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=10,
        textColor=colors.white,
        wordWrap="CJK",
    )
    data: List[List[Any]] = [
        [Paragraph(f"<b>{_escape_xml(h)}</b>", hdr_style) for h in headers]
    ]
    for row in rows:
        data.append([Paragraph(_escape_xml(str(c)), cell_style) for c in row])
    table = Table(data, colWidths=list(col_widths), repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(header_color)),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return table


def _letterhead_banner(images: List[Path], max_width_mm: float = 180) -> Any:
    if not images:
        return Spacer(1, 2)
    img_path = images[0]
    try:
        return Image(str(img_path), width=max_width_mm * mm, height=28 * mm)
    except Exception:
        return Spacer(1, 2)


def build_stamped_pdf(
    output_path: Path,
    *,
    title: str,
    rows: List[List[str]],
    canonical: str,
    correlation_id: str,
    lick_key: Optional[str] = None,
    bank_subbrand: Optional[str] = None,
    footer_note: str = "",
) -> Path:
    if not REPORTLAB_OK:
        raise RuntimeError("reportlab required for payroll letterhead PDFs")

    lick_key = lick_key or _load_lick_key()
    seals = seals_for(canonical, correlation_id, lick_key)
    images = extract_letterhead_images()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=12 * mm,
        bottomMargin=16 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "KC_TITLE",
        parent=styles["Heading1"],
        alignment=TA_CENTER,
        fontSize=12,
        textColor=colors.HexColor("#1a56a0"),
        spaceAfter=4,
    )
    sub_style = ParagraphStyle(
        "KC_SUB",
        parent=styles["Normal"],
        alignment=TA_CENTER,
        fontSize=8,
        textColor=colors.grey,
    )

    story: List[Any] = [_letterhead_banner(images)]
    if bank_subbrand:
        story.append(
            Paragraph(
                f"<b>Bank sub-brand:</b> {_escape_xml(bank_subbrand)} "
                f"(issued under Kore Collective letterhead frame)",
                sub_style,
            )
        )
    story.extend(
        [
            Paragraph("KORE COLLECTIVE (PTY) LTD", title_style),
            Paragraph("Reg: 2020/118214/07 | Sovereign Stack Confirmation", sub_style),
            Spacer(1, 4),
            Paragraph(_escape_xml(title), title_style),
            Spacer(1, 8),
            _wrap_table(["Field", "Value"], rows, [52 * mm, 122 * mm]),
            Spacer(1, 10),
            Paragraph("<b>OMEGA777 STAMPED AND SEALED</b>", sub_style),
            Spacer(1, 4),
        ]
    )
    seal_rows = [[seal, seals[seal][:48] + "..."] for seal in OMEGA_SEALS]
    story.append(_wrap_table(["Seal", "LICK-SHA256 (truncated)"], seal_rows, [58 * mm, 116 * mm], header_color="#2d3748"))
    story.append(Spacer(1, 6))
    note = footer_note or f"Canonical: {canonical}"
    story.append(Paragraph(f"<font size='7'>{_escape_xml(note)}</font>", sub_style))
    doc.build(story)
    return output_path


def safe_employee_filename(full_name: str, employee_id: str, doc_label: str) -> str:
    base = re.sub(r"[^\w]+", "_", (full_name or "").strip())
    base = re.sub(r"_+", "_", base).strip("_") or employee_id
    safe_label = re.sub(r"[^\w.-]+", "_", doc_label).strip("_")
    return f"{base}_{employee_id}_{safe_label}.pdf"


def policy_snapshot() -> Dict[str, Any]:
    tpl = resolve_locked_template()
    return {
        "locked": True,
        "template": str(tpl),
        "templateBytes": tpl.stat().st_size if tpl.is_file() else 0,
        "omegaSeals": OMEGA_SEALS,
        "paypackVersion": "7.7.7",
        "syncedAtUtc": datetime.now(timezone.utc).isoformat(),
    }
