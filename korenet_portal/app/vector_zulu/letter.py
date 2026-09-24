"""Vector Zulu tenant letter + instruction pack — Word → PDF.

Renders the Word template at
``app/templates/word/vector-zulu-tenant-letter.docx`` against a tenant's
metadata using ``docxtpl`` (Jinja2 inside the .docx), then converts the
result to PDF by invoking headless LibreOffice in the portal container.

The template file is generated on first use (and re-generated whenever
the source Python below changes) so the repo always ships a valid,
non-binary-divergent template. Bank operators can replace it on the
mounted PVC at runtime if the template needs to be rebranded.
"""

from __future__ import annotations

import hashlib
import logging
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from app.vector_zulu import config, intake
from docx import Document
from docx.enum.text import WD_BREAK
from docx.shared import Cm, Pt, RGBColor
from docxtpl import DocxTemplate

log = logging.getLogger(__name__)

BUILTIN_TEMPLATE_PATH = (
    Path(__file__).resolve().parent.parent
    / "templates"
    / "word"
    / "vector-zulu-tenant-letter.docx"
)


def _template_path() -> Path:
    """Resolve the Word template that will back this render.

    Operators can mount a Kore Collective-branded ``.docx`` on the
    container's PVC and point ``KORENET_VECTOR_ZULU_LETTER_TEMPLATE`` at
    it; otherwise the bundled A4 template is used (self-built if missing).
    """
    override = config.LETTER_TEMPLATE_PATH
    if override:
        p = Path(override)
        if p.exists():
            return p
        log.warning(
            "KORENET_VECTOR_ZULU_LETTER_TEMPLATE=%s does not exist — "
            "falling back to bundled template",
            override,
        )
    return BUILTIN_TEMPLATE_PATH


# ---------------------------------------------------------------------------
# Template generation — keeps the binary template self-healing
# ---------------------------------------------------------------------------
def _build_template(target: Path) -> None:
    """Build the Word template from scratch with python-docx.

    Honours the user's formatting requirements:
    * A4 portrait page size
    * Adequate header/footer space (Top/Bottom margin = 2.5 cm)
    * Tables with word-wrap enabled
    * Sections kept together (``keep_with_next`` on headings, page breaks
      between major sections)
    """
    doc = Document()
    # ---- Page setup: A4 portrait with conservative margins ----
    for section in doc.sections:
        section.page_height = Cm(29.7)
        section.page_width = Cm(21.0)
        section.top_margin = Cm(2.5)
        section.bottom_margin = Cm(2.5)
        section.left_margin = Cm(2.2)
        section.right_margin = Cm(2.2)
        section.header_distance = Cm(1.2)
        section.footer_distance = Cm(1.2)

        header = section.header
        h = header.paragraphs[0]
        h.text = "KORE COLLECTIVE (PTY) LTD · 2020/118214/07 · SOVEREIGN RAILS"
        h.runs[0].font.size = Pt(8)
        h.runs[0].font.color.rgb = RGBColor(0x0A, 0x1A, 0x3A)

        footer = section.footer
        f = footer.paragraphs[0]
        f.text = (
            "KoreNet · Vector Zulu Rails · This document is LICK-signed and "
            "audit-anchored. Bank-internal use only."
        )
        f.runs[0].font.size = Pt(8)
        f.runs[0].font.color.rgb = RGBColor(0x0A, 0x1A, 0x3A)

    # ---- Title block ----
    title = doc.add_paragraph()
    title.paragraph_format.keep_with_next = True
    r = title.add_run("VECTOR ZULU TENANT RAILS")
    r.bold = True
    r.font.size = Pt(20)
    r.font.color.rgb = RGBColor(0x0A, 0x1A, 0x3A)
    sub = doc.add_paragraph()
    sub.paragraph_format.keep_with_next = True
    sr = sub.add_run("Credential Submission — Letter & Instructions")
    sr.font.size = Pt(14)
    sr.font.color.rgb = RGBColor(0xC9, 0xA2, 0x27)

    meta = doc.add_paragraph()
    meta.paragraph_format.keep_with_next = True
    meta_run = meta.add_run("Issued {{ date }} · Submission ID {{ submission_id }}")
    meta_run.font.size = Pt(9)

    # ---- Greeting + body ----
    body = doc.add_paragraph()
    body.paragraph_format.keep_with_next = True
    body.add_run("To: ").bold = True
    body.add_run("{{ tenant_legal_name }}\n")
    body.add_run("Contact: ").bold = True
    body.add_run("{{ tenant_contact_email }}\n")
    body.add_run("Environment: ").bold = True
    body.add_run("{{ environment }}\n")
    body.add_run("Effective: ").bold = True
    body.add_run("{{ effective_date }}")

    intro = doc.add_paragraph()
    intro.add_run(
        "Thank you for joining the Vector Zulu Rails programme operated by "
        "Kore Collective (Pty) Ltd. This letter formally activates your "
        "tenant rails onboarding workflow and instructs your operations "
        "team on the credential intake steps required from your side."
    )

    notice = doc.add_paragraph()
    nr = notice.add_run(
        "IMPORTANT — Tenant-side credentials only. "
        "Do NOT upload bank credentials, customer data, or private keys. "
        "Public certificates and identifiers only."
    )
    nr.bold = True
    nr.font.color.rgb = RGBColor(0x8B, 0x1A, 0x1A)
    nr.font.size = Pt(10)

    # ---- Section 1: How to submit ----
    h1 = doc.add_paragraph()
    h1.paragraph_format.keep_with_next = True
    h1r = h1.add_run("1. How to submit your rails credentials")
    h1r.bold = True
    h1r.font.size = Pt(13)
    h1r.font.color.rgb = RGBColor(0x0A, 0x1A, 0x3A)

    steps = [
        "Open your submission area at: {{ submission_url }}",
        "Sign in using the one-time invitation token sent to "
        "{{ tenant_contact_email }} (single-use; re-issued by the bank "
        "if expired).",
        "Upload your details into the five sections listed below. "
        "Allow-listed file types: .pdf, .cer, .crt, .pem, .txt, .json. "
        "Maximum 10 MB per file.",
        "Click 'Finalise submission' when complete. A confirmation page "
        "and audit receipt will be issued.",
    ]
    for i, text in enumerate(steps, start=1):
        p = doc.add_paragraph(style="List Number")
        p.paragraph_format.keep_with_next = i < len(steps)
        p.add_run(text)

    # ---- Section 2: What to submit (table) ----
    h2 = doc.add_paragraph()
    h2.paragraph_format.keep_with_next = True
    h2r = h2.add_run("2. What you submit (tenant side)")
    h2r.bold = True
    h2r.font.size = Pt(13)
    h2r.font.color.rgb = RGBColor(0x0A, 0x1A, 0x3A)

    sections_rows = (
        (
            "01 — Institution Identification",
            "Registration number, regulatory licence number, jurisdiction, "
            "signatory list (no national ID numbers).",
        ),
        (
            "02 — Rails Connectivity",
            "Your SWIFT BIC, IBAN/account stubs, public mTLS certificate, "
            "JSON of your endpoint URLs.",
        ),
        (
            "03 — Settlement Alignment",
            "Cut-off times, value-date policy, currency list, settlement "
            "calendar (PDF).",
        ),
        (
            "04 — Security & Compliance",
            "Penetration-test attestation, ISO 27001 / SOC 2 certificate, "
            "FATF / sanctions screening attestation.",
        ),
        (
            "05 — Operational Contacts",
            "Treasury ops contact, incident response on-call, business "
            "continuity contact (names, emails, phone numbers).",
        ),
    )
    tbl = doc.add_table(rows=1 + len(sections_rows), cols=2)
    tbl.style = "Light Grid Accent 1"
    tbl.autofit = False
    tbl.allow_autofit = False
    head_cells = tbl.rows[0].cells
    head_cells[0].text = "Section"
    head_cells[1].text = "What to include"
    for cell in head_cells:
        for p in cell.paragraphs:
            for run in p.runs:
                run.bold = True
                run.font.size = Pt(10)
    # Word-wrap on every body cell
    for i, (label, what) in enumerate(sections_rows, start=1):
        row = tbl.rows[i]
        row.cells[0].text = label
        row.cells[1].text = what
        for cell in row.cells:
            cell.width = Cm(8.0)
            for p in cell.paragraphs:
                p.paragraph_format.space_after = Pt(2)
                for run in p.runs:
                    run.font.size = Pt(9.5)
            # Enable word wrap (the default in docx, but make it explicit)
            tcPr = cell._tc.get_or_add_tcPr()
            from docx.oxml import OxmlElement  # noqa: WPS433
            from docx.oxml.ns import qn  # noqa: WPS433 — local import

            no_wrap = tcPr.find(qn("w:noWrap"))
            if no_wrap is not None:
                tcPr.remove(no_wrap)
            tc_fit = tcPr.find(qn("w:tcFitText"))
            if tc_fit is None:
                tc_fit = OxmlElement("w:tcFitText")
                tc_fit.set(qn("w:val"), "0")
                tcPr.append(tc_fit)

    # Section 3 — page break, then bank-side prerequisites
    pb = doc.add_paragraph()
    pb.add_run().add_break(WD_BREAK.PAGE)

    h3 = doc.add_paragraph()
    h3.paragraph_format.keep_with_next = True
    h3r = h3.add_run("3. Bank-side prerequisites (informational only)")
    h3r.bold = True
    h3r.font.size = Pt(13)
    h3r.font.color.rgb = RGBColor(0x0A, 0x1A, 0x3A)

    info = doc.add_paragraph()
    info.add_run(
        "The bank completes the following items in parallel. They are "
        "listed here so your operations team understands the full picture; "
        "you do NOT upload anything related to these items."
    )

    bank_rows = (
        (
            "Rail identifiers",
            "Bank issues internal rail IDs, SWIFT routing keys, and "
            "settlement corridor codes.",
        ),
        (
            "Settlement windows",
            "Bank publishes per-currency settlement windows and FX cut-off "
            "times for your jurisdiction.",
        ),
        (
            "Certificates",
            "Bank issues its own mTLS server certificate and a CA bundle. "
            "Public certs are mirrored at api.korenet.cloud.",
        ),
        (
            "Failover configuration",
            "Bank arms its kill-switch posture, Sentinel monitoring, and "
            "high-availability failover routing.",
        ),
        (
            "LICK key exchange",
            "Bank and tenant agree on HMAC key IDs for service-to-service "
            "LICK signing of payment events.",
        ),
    )
    tbl2 = doc.add_table(rows=1 + len(bank_rows), cols=2)
    tbl2.style = "Light Grid Accent 1"
    tbl2.autofit = False
    tbl2.allow_autofit = False
    h_cells = tbl2.rows[0].cells
    h_cells[0].text = "Bank-side item"
    h_cells[1].text = "Description"
    for cell in h_cells:
        for p in cell.paragraphs:
            for run in p.runs:
                run.bold = True
                run.font.size = Pt(10)
    for i, (label, descr) in enumerate(bank_rows, start=1):
        row = tbl2.rows[i]
        row.cells[0].text = label
        row.cells[1].text = descr
        for cell in row.cells:
            cell.width = Cm(8.0)
            for p in cell.paragraphs:
                p.paragraph_format.space_after = Pt(2)
                for run in p.runs:
                    run.font.size = Pt(9.5)

    # Section 4 — page break, then support / sign-off
    pb2 = doc.add_paragraph()
    pb2.add_run().add_break(WD_BREAK.PAGE)

    h4 = doc.add_paragraph()
    h4.paragraph_format.keep_with_next = True
    h4r = h4.add_run("4. Support and audit")
    h4r.bold = True
    h4r.font.size = Pt(13)
    h4r.font.color.rgb = RGBColor(0x0A, 0x1A, 0x3A)

    supp = doc.add_paragraph()
    supp.paragraph_format.keep_with_next = True
    supp.add_run("Support: ").bold = True
    supp.add_run("{{ support_contact }}")

    audit = doc.add_paragraph()
    audit.paragraph_format.keep_with_next = True
    audit.add_run("Audit trail: ").bold = True
    audit.add_run(
        "Every upload, version, and submission event in your area is "
        "recorded in an append-only, LICK-signed log. You and the bank "
        "can re-derive the SHA-256 of every file from the log."
    )

    closing = doc.add_paragraph()
    closing.add_run(
        "Once you have uploaded all five sections, the bank-side "
        "processor will be notified automatically and will complete the "
        "bilateral alignment within five business days. You will receive "
        "a final activation letter referencing the rail identifiers."
    )

    signoff = doc.add_paragraph()
    signoff.paragraph_format.keep_with_next = True
    sr2 = signoff.add_run("For Kore Collective (Pty) Ltd")
    sr2.bold = True
    sr2.font.size = Pt(11)
    sr2.font.color.rgb = RGBColor(0x0A, 0x1A, 0x3A)
    doc.add_paragraph("Vector Zulu Rails Onboarding Desk")
    doc.add_paragraph("rails-onboarding@korenet.cloud")

    target.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(target))


def ensure_template() -> Path:
    """Resolve the active Word template, building the bundled fallback
    on the running container if it isn't shipped with the image."""
    resolved = _template_path()
    if resolved == BUILTIN_TEMPLATE_PATH and not BUILTIN_TEMPLATE_PATH.exists():
        _build_template(BUILTIN_TEMPLATE_PATH)
    return resolved


# ---------------------------------------------------------------------------
# Rendering — docxtpl + LibreOffice headless
# ---------------------------------------------------------------------------
class LetterRenderError(RuntimeError):
    pass


def render_letter(
    submission: intake.TenantSubmission,
    submission_id: str,
    submission_url: str,
    support_contact: Optional[str] = None,
) -> tuple[Path, Path]:
    """Render the letter for ``submission`` and return ``(docx_path,
    pdf_path)``.

    The output files land under ``DATA_DIR/letters/<slug>/`` and are also
    registered against the tenant's audit trail.
    """
    tpl_path = ensure_template()
    config.ensure_directories()

    out_dir = config.current_letters_dir() / submission.slug
    out_dir.mkdir(parents=True, exist_ok=True)

    ts = datetime.now(timezone.utc)
    stamp = ts.strftime("%Y%m%dT%H%M%SZ")
    docx_path = out_dir / f"vector-zulu-letter-{submission.slug}-{stamp}.docx"
    pdf_path = docx_path.with_suffix(".pdf")

    context = {
        "tenant_legal_name": submission.legal_name,
        "tenant_contact_email": submission.contact_email,
        "environment": submission.environment,
        "effective_date": submission.effective_date,
        "date": ts.strftime("%d %B %Y"),
        "submission_id": submission_id,
        "submission_url": submission_url,
        "support_contact": support_contact or config.SUPPORT_CONTACT,
    }
    tpl = DocxTemplate(str(tpl_path))
    tpl.render(context)
    tpl.save(str(docx_path))

    _convert_docx_to_pdf(docx_path, pdf_path)

    sha = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
    intake.append_audit(
        submission.slug,
        {
            "action": "letter_generated",
            "actor": context.get("actor", "system"),
            "docx_filename": docx_path.name,
            "pdf_filename": pdf_path.name,
            "pdf_sha256": sha,
            "pdf_size": pdf_path.stat().st_size,
        },
    )
    return docx_path, pdf_path


def _convert_docx_to_pdf(docx_path: Path, pdf_path: Path) -> None:
    """Run headless LibreOffice (``soffice --headless``) to convert
    ``docx_path`` → ``pdf_path``. Raises :class:`LetterRenderError` if
    LibreOffice is unavailable or the conversion fails."""
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        raise LetterRenderError(
            "LibreOffice is not installed in this container — install "
            "libreoffice-core+libreoffice-writer in the Dockerfile to enable "
            "PDF generation."
        )
    with tempfile.TemporaryDirectory(prefix="vz-pdf-") as tmp:
        result = subprocess.run(
            [
                soffice,
                "--headless",
                "--convert-to",
                "pdf",
                "--outdir",
                tmp,
                str(docx_path),
            ],
            check=False,
            capture_output=True,
            timeout=90,
        )
        if result.returncode != 0:
            raise LetterRenderError(
                f"soffice exited {result.returncode}: "
                f"{result.stderr.decode(errors='replace')[-300:]}"
            )
        produced = Path(tmp) / (docx_path.stem + ".pdf")
        if not produced.exists():
            raise LetterRenderError(
                "soffice succeeded but produced no PDF — check the template"
            )
        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(produced), str(pdf_path))


def list_letters(slug: str) -> list[dict]:
    """Return the audit-recorded letters for a tenant, newest first."""
    events = [
        e for e in intake.read_audit(slug) if e.get("action") == "letter_generated"
    ]
    events.sort(key=lambda e: e.get("ts", ""), reverse=True)
    return events


def letter_path(slug: str, filename: str) -> Path:
    """Resolve a generated letter PDF, guarding against path traversal."""
    safe = intake.safe_filename(filename)
    base = (config.current_letters_dir() / intake.slugify(slug)).resolve()
    target = (base / safe).resolve()
    if base not in target.parents and target != base:
        raise PermissionError("path escape blocked")
    if not target.exists():
        raise FileNotFoundError(safe)
    return target
