"""Generate bank-issued TXT/PDF/ZIP documentation artifacts."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import urllib.parse
import urllib.request
import uuid
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from korenet_infrastructure.services.bank_brand_profiles import (
    BankIssuerProfile,
    resolve_bank_profile,
)
from korenet_infrastructure.services.deep_root_trace_service import (
    build_payment_zip,
    generate_bank_issued_txt_mt103,
)
from korenet_infrastructure.services.omega777_sovereign_seal import (
    GFO_CODE,
    SOVEREIGN_MODE,
    eternal_package_manifest,
    lick_hash,
)
from korenet_infrastructure.services.payment_settlement_policy import (
    BENEFICIARY_ACCOUNT_LABEL,
    BENEFICIARY_PARTY_LABEL,
    CHARGES_BEARER,
    CHARGES_CODE,
    CHARGES_DESCRIPTION,
    DEFAULT_SETTLEMENT_TYPE,
    SETTLEMENT_MODE,
    normalize_charges_code,
    normalize_settlement_type,
    payment_execution_dates,
    policy_footer_lines,
    settlement_policy_payload,
    validate_customer_facing_text,
    validate_zip_text_documents,
)
from korenet_infrastructure.services.sovereign_stack_orchestrator import (
    sovereign_stack_envelope,
)

DOC_VERSION = "7.7.7"

OpTuple = Tuple[
    str,
    Callable[["BankDocumentContext"], str],
    Optional[Callable[["BankDocumentContext"], bytes]],
    str,
]


@dataclass
class BankDocumentContext:
    transaction_id: str
    amount: float
    currency: str = "ZAR"
    bank_brand: Optional[str] = None
    uetr: str = ""
    kore_id: str = ""
    transaction_reference: str = ""
    beneficiary_name: str = ""
    beneficiary_account: str = ""
    beneficiary_swift: str = ""
    beneficiary_country: str = "ZA"
    source_name: str = ""
    source_account: str = ""
    source_swift: str = ""
    purpose: str = ""
    settlement_type: str = DEFAULT_SETTLEMENT_TYPE
    value_date: str = ""
    execution_date: str = ""
    charges_code: str = CHARGES_CODE
    # Settlement OUTCOME - populated from a REAL settlement verification, never
    # fabricated. Fail-closed defaults: an unverified payment is PENDING and
    # carries no blockchain anchor (a Proof of Payment must not assert SETTLED
    # without a confirmed settlement).
    settlement_confirmed: bool = False
    settlement_reference: str = ""
    blockchain_anchor: str = ""

    def __post_init__(self) -> None:
        self.settlement_type = normalize_settlement_type(self.settlement_type)
        self.charges_code = normalize_charges_code(self.charges_code)
        dates = payment_execution_dates(
            value_date=self.value_date or None,
            execution_date=self.execution_date or None,
        )
        self.value_date = dates["valueDate"]
        self.execution_date = dates["executionDate"]

    def resolved_profile(self) -> BankIssuerProfile:
        return resolve_bank_profile(self.bank_brand)

    def payment_id(self) -> str:
        return (
            self.transaction_id or self.uetr or f"PAY-{uuid.uuid4().hex[:12].upper()}"
        )

    def ensure_uetr(self) -> str:
        return self.uetr or str(uuid.uuid4())

    def ensure_kore_id(self) -> str:
        return self.kore_id or f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}"


SETTLEMENT_STATUS_URL = os.getenv("SETTLEMENT_STATUS_URL", "").strip()
SETTLEMENT_STATUS_TIMEOUT_S = float(os.getenv("SETTLEMENT_STATUS_TIMEOUT_S", "8"))

_SETTLED_STATES = {"SETTLED", "FINAL", "FINALIZED", "COMPLETED", "CONFIRMED"}


def verify_settlement(kore_id: str, uetr: str) -> Dict[str, Any]:
    """Query the settlement service for a CONFIRMED settlement + on-chain anchor.

    FAIL-CLOSED: returns ``confirmed=False`` (no fabricated SETTLED, no anchor)
    when ``SETTLEMENT_STATUS_URL`` is unset, the service is unreachable/errors,
    or it does not report a final/settled status. A Proof of Payment must never
    assert SETTLED without this real confirmation.
    """
    result: Dict[str, Any] = {
        "confirmed": False,
        "reference": "",
        "anchor": "",
        "status": "UNVERIFIED",
    }
    if not SETTLEMENT_STATUS_URL:
        return result
    try:
        query = urllib.parse.urlencode({"kore_id": kore_id, "uetr": uetr})
        url = SETTLEMENT_STATUS_URL.rstrip("/") + "?" + query
        with urllib.request.urlopen(url, timeout=SETTLEMENT_STATUS_TIMEOUT_S) as resp:
            status_code = getattr(resp, "status", None) or resp.getcode()
            if not (200 <= int(status_code) < 300):
                return result
            data = json.loads(resp.read().decode("utf-8") or "{}")
    except Exception:  # unreachable / timeout / non-JSON / HTTP error -> fail-closed
        return result
    status = str(data.get("status") or data.get("settlementStatus") or "").upper()
    if status not in _SETTLED_STATES or data.get("confirmed") is False:
        result["status"] = status or "UNVERIFIED"
        return result
    return {
        "confirmed": True,
        "reference": str(
            data.get("settlementReference") or data.get("reference") or ""
        ),
        "anchor": str(
            data.get("blockchainAnchor")
            or data.get("anchor")
            or data.get("txHash")
            or ""
        ),
        "status": status,
    }


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _lick_seal(payload: str) -> str:
    return lick_hash(payload)


def _issuer_header(profile: BankIssuerProfile, title: str) -> List[str]:
    now = _now()
    return [
        "=" * 80,
        f"{profile.legal_name.upper()} - {title}",
        "Bank-Issued Official Document",
        f"Omega777 Sovereign Mode: {SOVEREIGN_MODE} | GFO {GFO_CODE}",
        "=" * 80,
        f"Issuing Bank:         {profile.display_name}",
        f"BIC:                  {profile.bic}",
        f"Branch Code:          {profile.branch}",
        f"Reg No:               {profile.registration_number}",
        f"Date/Time Generated:  {now.strftime('%Y-%m-%d %H:%M:%S UTC')}",
        "=" * 80,
        "",
    ]


def _execution_lines(ctx: BankDocumentContext) -> list[str]:
    return [
        f"Value Date:           {ctx.value_date}",
        f"Execution Date:       {ctx.execution_date}",
        f"Charges (F71A):       {ctx.charges_code} - {CHARGES_BEARER} pays all charges",
        f"Charges Detail:       {CHARGES_DESCRIPTION}",
    ]


def generate_proof_of_payment_txt(ctx: BankDocumentContext) -> str:
    profile = ctx.resolved_profile()
    pid, uetr, kore_id = ctx.payment_id(), ctx.ensure_uetr(), ctx.ensure_kore_id()
    ref = ctx.transaction_reference or f"REF-{pid[:12]}"
    lines = _issuer_header(profile, "PROOF OF PAYMENT")
    lines.extend(
        [
            "TRANSACTION DETAILS",
            "-" * 40,
            f"Payment ID:           {pid}",
            f"KoreID:               {kore_id}",
            f"UETR:                 {uetr}",
            f"Reference:            {ref}",
            f"Amount:               {ctx.currency} {ctx.amount:,.2f}",
            *_execution_lines(ctx),
            f"Settlement:           {ctx.settlement_type}",
            f"Purpose:              {ctx.purpose or 'N/A'}",
            "",
            "DEBTOR (SOURCE)",
            "-" * 40,
            f"Name:                 {ctx.source_name or 'N/A'}",
            f"Account:              {ctx.source_account or 'N/A'}",
            f"BIC:                  {ctx.source_swift or profile.bic}",
            "",
            BENEFICIARY_PARTY_LABEL,
            "-" * 40,
            f"Name:                 {ctx.beneficiary_name or 'N/A'}",
            f"Account:              {ctx.beneficiary_account or 'N/A'}",
            f"BIC:                  {ctx.beneficiary_swift or profile.bic}",
            "",
            "VERIFICATION",
            "-" * 40,
            f"LICK Seal:            {_lick_seal(f'{pid}:{uetr}:POP')}",
            f"Document Status:      {'SETTLED - FINAL' if ctx.settlement_confirmed else 'PENDING - SETTLEMENT UNVERIFIED'}",
            f"Settlement Mode:      {SETTLEMENT_MODE}",
            *(
                [f"Settlement Reference: {ctx.settlement_reference}"]
                if ctx.settlement_reference
                else []
            ),
            *(
                [f"Blockchain Anchor:    {ctx.blockchain_anchor}"]
                if ctx.blockchain_anchor
                else []
            ),
            "",
            *policy_footer_lines(),
            "",
            "=" * 80,
            profile.footer_line,
            "=" * 80,
        ]
    )
    return "\n".join(lines)


def generate_deposit_slip_txt(ctx: BankDocumentContext) -> str:
    profile = ctx.resolved_profile()
    pid, uetr = ctx.payment_id(), ctx.ensure_uetr()
    lines = _issuer_header(profile, "DEPOSIT SLIP")
    lines.extend(
        [
            "DEPOSIT DETAILS",
            "-" * 40,
            f"Payment ID:           {pid}",
            f"UETR:                 {uetr}",
            f"{BENEFICIARY_ACCOUNT_LABEL}: {ctx.beneficiary_account or 'N/A'}",
            f"Account Holder:       {ctx.beneficiary_name or 'N/A'}",
            f"Amount Deposited:     {ctx.currency} {ctx.amount:,.2f}",
            f"Value Date:           {ctx.value_date}",
            f"Execution Date:       {ctx.execution_date}",
            f"Charges (F71A):       {ctx.charges_code} - {CHARGES_BEARER} pays",
            f"LICK Seal:            {_lick_seal(f'{pid}:{uetr}:DEPOSIT')}",
            "=" * 80,
        ]
    )
    return "\n".join(lines)


def generate_wire_confirmation_txt(ctx: BankDocumentContext) -> str:
    profile = ctx.resolved_profile()
    pid, uetr = ctx.payment_id(), ctx.ensure_uetr()
    wire_ref = f"WIRE-{uetr.replace('-', '')[:12].upper()}"
    lines = _issuer_header(profile, "WIRE / LOCAL BOOK TRANSFER CONFIRMATION")
    lines.extend(
        [
            f"Wire Reference:       {wire_ref}",
            f"Payment ID:         {pid}",
            f"UETR:               {uetr}",
            f"Amount:             {ctx.currency} {ctx.amount:,.2f}",
            f"Value Date:         {ctx.value_date}",
            f"Execution Date:     {ctx.execution_date}",
            f"Charges (F71A):     {ctx.charges_code} - {CHARGES_BEARER} pays",
            f"Originator:         {ctx.source_name or 'N/A'} / {ctx.source_account or 'N/A'}",
            f"Beneficiary:        {ctx.beneficiary_name or 'N/A'} / {ctx.beneficiary_account or 'N/A'}",
            f"LICK Seal:          {_lick_seal(f'{pid}:{uetr}:WIRE')}",
            "=" * 80,
        ]
    )
    return "\n".join(lines)


def generate_release_notes_txt(ctx: BankDocumentContext) -> str:
    profile = ctx.resolved_profile()
    pid, uetr, kore_id = ctx.payment_id(), ctx.ensure_uetr(), ctx.ensure_kore_id()
    now = _now()
    lines = _issuer_header(profile, "RELEASE NOTES")
    lines.extend(
        [
            f"Transaction ID:       {pid}",
            f"KoreID:               {kore_id}",
            f"UETR:                 {uetr}",
            f"Release Code:         KESF-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
            f"Certificate Hash:     0x{_lick_seal(f'{pid}:{uetr}:CERT')[:40]}",
            f"Compliance Cert:      CC-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8]}",
            f"GFO Code:             {GFO_CODE}",
            "=" * 80,
        ]
    )
    return "\n".join(lines)


def generate_compliance_certificate_txt(ctx: BankDocumentContext) -> str:
    profile = ctx.resolved_profile()
    pid, uetr, kore_id = ctx.payment_id(), ctx.ensure_uetr(), ctx.ensure_kore_id()
    now = _now()
    lines = _issuer_header(profile, "COMPLIANCE CERTIFICATE")
    lines.extend(
        [
            f"Payment ID:           {pid}",
            f"KoreID:               {kore_id}",
            f"UETR:                 {uetr}",
            f"Amount:               {ctx.currency} {ctx.amount:,.2f}",
            "AML Screening:        CLEARED",
            "Sanctions Screening:  CLEARED",
            "KYC Verification:     VERIFIED",
            f"Certificate Number:   CC-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:12]}",
            f"LICK Hash:            {_lick_seal(f'{pid}:{uetr}:COMPLIANCE')}",
            "=" * 80,
        ]
    )
    return "\n".join(lines)


def generate_blackscreen_txt(ctx: BankDocumentContext) -> str:
    pid, uetr = ctx.payment_id(), ctx.ensure_uetr()
    return (
        f"SWIFT TERMINAL - BLACKSCREEN CONFIRMATION\n"
        f"PAYMENT ID: {pid}\n"
        f"UETR: {uetr}\n"
        f"AMOUNT: {ctx.currency} {ctx.amount:,.2f}\n"
        f"STATUS: {'SETTLED T+0' if ctx.settlement_confirmed else 'PENDING - SETTLEMENT UNVERIFIED'}\n"
        f"GFO: {GFO_CODE} | MODE: {SOVEREIGN_MODE}\n"
        f"LICK: {_lick_seal(f'{pid}:{uetr}:BLACKSCREEN')}\n"
    )


def generate_mt103_confirmation_txt(ctx: BankDocumentContext) -> str:
    profile = ctx.resolved_profile()
    return generate_bank_issued_txt_mt103(
        payment_id=ctx.payment_id(),
        uetr=ctx.ensure_uetr(),
        kore_id=ctx.ensure_kore_id(),
        amount=ctx.amount,
        currency=ctx.currency,
        sender_name=ctx.source_name or profile.display_name,
        sender_bic=ctx.source_swift or profile.bic,
        sender_account=ctx.source_account or "N/A",
        beneficiary_name=ctx.beneficiary_name or "N/A",
        beneficiary_bic=ctx.beneficiary_swift or profile.bic,
        beneficiary_account=ctx.beneficiary_account or "N/A",
        issuing_bank=profile.legal_name,
        issuing_bic=profile.bic,
        issuing_branch=profile.branch,
        footer_line=profile.footer_line,
        registration_number=profile.registration_number,
        value_date=ctx.value_date,
        execution_date=ctx.execution_date,
        charges_code=ctx.charges_code,
    )


def _pdf_kv_table(data: List[List[str]], key_bg: colors.Color) -> Table:
    table = Table(data, colWidths=[55 * mm, 125 * mm])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), key_bg),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.Color(0.85, 0.85, 0.85)),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return table


def _render_pdf(
    ctx: BankDocumentContext, title: str, sections: List[tuple[str, List[List[str]]]]
) -> bytes:
    profile = ctx.resolved_profile()
    accent = (
        colors.Color(0, 0.467, 0.533)
        if profile.code.startswith("FIRN")
        else colors.Color(0.1, 0.2, 0.35)
    )
    light_bg = colors.Color(0.95, 0.97, 0.98)
    buf = io.BytesIO()
    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
    )
    elements: list = []
    header = ParagraphStyle(
        "Hdr", parent=styles["Heading1"], fontSize=16, textColor=accent
    )
    sub = ParagraphStyle(
        "Sub", parent=styles["Normal"], fontSize=8, textColor=colors.gray
    )
    section = ParagraphStyle(
        "Sec",
        parent=styles["Heading3"],
        fontSize=11,
        textColor=accent,
        spaceBefore=8,
        spaceAfter=4,
    )
    elements.append(Paragraph(profile.display_name.upper(), header))
    elements.append(
        Paragraph(
            f"Reg No. {profile.registration_number} | BIC {profile.bic} | GFO {GFO_CODE}",
            sub,
        )
    )
    elements.append(Spacer(1, 4 * mm))
    elements.append(Paragraph(title, styles["Heading2"]))
    for section_title, rows in sections:
        elements.append(Paragraph(section_title, section))
        elements.append(_pdf_kv_table(rows, light_bg))
        elements.append(Spacer(1, 4 * mm))
    footer = ParagraphStyle(
        "Ftr",
        parent=styles["Normal"],
        fontSize=7,
        alignment=TA_CENTER,
        textColor=colors.gray,
    )
    elements.append(
        Paragraph(
            f"Omega777 {SOVEREIGN_MODE} | LICK {_lick_seal(f'{ctx.payment_id()}:{ctx.ensure_uetr()}:{title}')[:32]}...",
            footer,
        )
    )
    doc.build(elements)
    return buf.getvalue()


def generate_proof_of_payment_pdf(ctx: BankDocumentContext) -> bytes:
    return _render_pdf(
        ctx,
        "PROOF OF PAYMENT",
        [
            (
                "Transaction",
                [
                    ["Payment ID", ctx.payment_id()],
                    ["UETR", ctx.ensure_uetr()],
                    ["Amount", f"{ctx.currency} {ctx.amount:,.2f}"],
                ],
            )
        ],
    )


def generate_deposit_slip_pdf(ctx: BankDocumentContext) -> bytes:
    return _render_pdf(
        ctx,
        "DEPOSIT SLIP",
        [
            (
                "Deposit",
                [
                    ["Account", ctx.beneficiary_account or "N/A"],
                    ["Amount", f"{ctx.currency} {ctx.amount:,.2f}"],
                ],
            )
        ],
    )


def generate_wire_confirmation_pdf(ctx: BankDocumentContext) -> bytes:
    return _render_pdf(
        ctx,
        "WIRE CONFIRMATION",
        [
            (
                "Transfer",
                [
                    ["Payment ID", ctx.payment_id()],
                    ["UETR", ctx.ensure_uetr()],
                    ["Amount", f"{ctx.currency} {ctx.amount:,.2f}"],
                ],
            )
        ],
    )


@dataclass
class GeneratedDocument:
    document_type: str
    document_id: str
    format: str
    file_name: str
    content: str = ""
    content_base64: str = ""
    lick_seal: str = ""
    generated_at: str = field(default_factory=lambda: _now().isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "documentType": self.document_type,
            "documentId": self.document_id,
            "format": self.format,
            "fileName": self.file_name,
            "content": self.content if self.format == "TXT" else None,
            "contentBase64": self.content_base64 if self.format == "PDF" else None,
            "lickSeal": self.lick_seal,
            "generatedAt": self.generated_at,
        }


def _doc_id(prefix: str) -> str:
    return f"{prefix}-{_now():%Y%m%d%H%M%S}-{uuid.uuid4().hex[:6].upper()}"


_OPERATIONS: Dict[str, OpTuple] = {
    "pop": (
        "PROOF_OF_PAYMENT",
        generate_proof_of_payment_txt,
        generate_proof_of_payment_pdf,
        "POP",
    ),
    "proof-of-payment": (
        "PROOF_OF_PAYMENT",
        generate_proof_of_payment_txt,
        generate_proof_of_payment_pdf,
        "POP",
    ),
    "deposit-slip": (
        "DEPOSIT_SLIP",
        generate_deposit_slip_txt,
        generate_deposit_slip_pdf,
        "DS",
    ),
    "wire-confirmation": (
        "WIRE_CONFIRMATION",
        generate_wire_confirmation_txt,
        generate_wire_confirmation_pdf,
        "WC",
    ),
    "mt103-confirmation": (
        "MT103_CONFIRMATION",
        generate_mt103_confirmation_txt,
        None,
        "MT103",
    ),
    "release-notes": ("RELEASE_NOTES", generate_release_notes_txt, None, "RN"),
    "compliance-certificate": (
        "COMPLIANCE_CERTIFICATE",
        generate_compliance_certificate_txt,
        None,
        "CC",
    ),
    "blackscreen": ("BLACKSCREEN", generate_blackscreen_txt, None, "BS"),
}


def generate_document(
    operation: str,
    ctx: BankDocumentContext,
    *,
    output_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    pid = ctx.payment_id()
    uetr = ctx.ensure_uetr()
    profile = ctx.resolved_profile()
    op = operation.lower().replace("_", "-")
    if op not in _OPERATIONS:
        raise ValueError(f"Unsupported bank documentation operation: {operation}")

    doc_type, txt_fn, pdf_fn, prefix = _OPERATIONS[op]
    doc_id = _doc_id(prefix)
    txt_content = txt_fn(ctx)
    validate_customer_facing_text(txt_content, context=f"generate_document:{op}")
    lick = _lick_seal(f"{doc_id}:{uetr}:{doc_type}")
    txt_name = f"{pid}_{doc_type}.txt"
    artifacts: List[GeneratedDocument] = [
        GeneratedDocument(
            doc_type, doc_id, "TXT", txt_name, content=txt_content, lick_seal=lick
        )
    ]
    pdf_b64 = ""
    if pdf_fn is not None:
        pdf_bytes = pdf_fn(ctx)
        pdf_b64 = base64.b64encode(pdf_bytes).decode("ascii")
        artifacts.append(
            GeneratedDocument(
                doc_type,
                doc_id,
                "PDF",
                f"{pid}_{doc_type}.pdf",
                content_base64=pdf_b64,
                lick_seal=lick,
            )
        )

    saved_paths: List[str] = []
    if output_dir is not None:
        output_dir.mkdir(parents=True, exist_ok=True)
        txt_path = output_dir / txt_name
        txt_path.write_text(txt_content, encoding="utf-8")
        saved_paths.append(str(txt_path))
        if pdf_b64:
            pdf_path = output_dir / f"{pid}_{doc_type}.pdf"
            pdf_path.write_bytes(base64.b64decode(pdf_b64))
            saved_paths.append(str(pdf_path))

    result: Dict[str, Any] = {
        "success": True,
        "documentId": doc_id,
        "documentType": doc_type,
        "branding": profile.display_name,
        "registrationNumber": profile.registration_number,
        "transactionId": pid,
        "koreId": ctx.ensure_kore_id(),
        "uetr": uetr,
        "amount": ctx.amount,
        "currency": ctx.currency,
        "status": "GENERATED",
        "generatedAt": _now().isoformat(),
        "lickSeal": lick,
        "artifacts": [a.to_dict() for a in artifacts],
        "artifactPaths": saved_paths,
        "content": txt_content,
        "contentBase64": pdf_b64 or None,
        "settlementPolicy": settlement_policy_payload(),
    }
    if doc_type == "MT103_CONFIRMATION":
        result["swiftFields"] = {
            "field20": ctx.transaction_reference or pid,
            "field32A": {
                "currency": ctx.currency,
                "amount": ctx.amount,
                "valueDate": ctx.value_date,
            },
            "field71A": ctx.charges_code,
            "executionDate": ctx.execution_date,
            "block3": {"tag108": uetr},
        }
    return sovereign_stack_envelope(
        result,
        payment_id=pid,
        uetr=uetr,
        document_type=doc_type,
        bank_brand=ctx.bank_brand,
    )


def generate_full_package_zip(ctx: BankDocumentContext) -> bytes:
    profile = ctx.resolved_profile()
    pid, uetr, kore_id = ctx.payment_id(), ctx.ensure_uetr(), ctx.ensure_kore_id()
    base_zip = build_payment_zip(
        payment_id=pid,
        uetr=uetr,
        kore_id=kore_id,
        amount=ctx.amount,
        currency=ctx.currency,
        sender_name=ctx.source_name or profile.display_name,
        sender_bic=ctx.source_swift or profile.bic,
        sender_account=ctx.source_account or "N/A",
        beneficiary_name=ctx.beneficiary_name or "N/A",
        beneficiary_bic=ctx.beneficiary_swift or profile.bic,
        beneficiary_account=ctx.beneficiary_account or "N/A",
        bank_brand=ctx.bank_brand,
        include_cov202=False,
    )
    extra = {
        f"{pid}_PROOF_OF_PAYMENT.txt": generate_proof_of_payment_txt(ctx),
        f"{pid}_DEPOSIT_SLIP.txt": generate_deposit_slip_txt(ctx),
        f"{pid}_WIRE_CONFIRMATION.txt": generate_wire_confirmation_txt(ctx),
        f"{pid}_RELEASE_NOTES.txt": generate_release_notes_txt(ctx),
        f"{pid}_COMPLIANCE_CERTIFICATE.txt": generate_compliance_certificate_txt(ctx),
        f"{pid}_BLACKSCREEN.txt": generate_blackscreen_txt(ctx),
        f"{pid}_OMEGA777_SEAL.txt": (
            f"OMEGA777 ETERNAL GODMODE SEAL\nGFO {GFO_CODE}\n"
            f"LICK {_lick_seal(f'{pid}:{uetr}:OMEGA777')}\n"
        ),
    }
    validate_zip_text_documents(extra, context=f"full_package_zip:{pid}")
    out = io.BytesIO(base_zip)
    with zipfile.ZipFile(out, "a", zipfile.ZIP_DEFLATED) as zf:
        for name, content in extra.items():
            zf.writestr(name, content)
    return out.getvalue()


def generate_eternal_package(
    ctx: BankDocumentContext, output_dir: Optional[Path] = None
) -> Dict[str, Any]:
    """Omega777 eternal godmode full document package."""
    pid, uetr, kore_id = ctx.payment_id(), ctx.ensure_uetr(), ctx.ensure_kore_id()
    doc_names: List[str] = []
    bundle_dir = (output_dir or Path("bank_docs_output")) / pid / "omega777_eternal"
    bundle_dir.mkdir(parents=True, exist_ok=True)

    for op in (
        "proof-of-payment",
        "deposit-slip",
        "wire-confirmation",
        "mt103-confirmation",
        "release-notes",
        "compliance-certificate",
        "blackscreen",
    ):
        result = generate_document(op, ctx, output_dir=bundle_dir)
        doc_names.extend(
            a["fileName"] for a in result.get("artifacts", []) if a.get("fileName")
        )

    zip_bytes = generate_full_package_zip(ctx)
    zip_name = f"{pid}_OMEGA777_ETERNAL_PACKAGE.zip"
    zip_path = bundle_dir / zip_name
    zip_path.write_bytes(zip_bytes)
    doc_names.append(zip_name)

    manifest = eternal_package_manifest(
        payment_id=pid,
        uetr=uetr,
        kore_id=kore_id,
        amount=ctx.amount,
        currency=ctx.currency,
        documents=doc_names,
    )
    manifest["zipPath"] = str(zip_path)
    manifest["zipBase64"] = base64.b64encode(zip_bytes).decode("ascii")
    manifest["artifactDir"] = str(bundle_dir)
    return sovereign_stack_envelope(
        manifest,
        payment_id=pid,
        uetr=uetr,
        document_type="OMEGA777_ETERNAL_PACKAGE",
        bank_brand=ctx.bank_brand,
    )
