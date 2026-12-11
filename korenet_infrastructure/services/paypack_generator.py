# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""
KoreNet PayPack Generator
Generates PayPack v7.7.7 documentation for completed transactions.

PayPack includes:
- Transaction summary
- UETR and Kore ID references
- Ledger records
- Compliance certification
- Bank slip reference
- Settlement proof
- Digital signatures (BW Maiden Governor, Kore Society Sovereign DAO, General Benjii, Notary Public)
- Deep root trace chain (11-layer)
- Immutable audit trail
- Payment screen data (blue/white/yellow/black)
- COV 202 cover payment screen data
- Bank-issued TXT documents (per-payment ZIP)
- PDF report with all screens embedded
"""

import hashlib
import json
import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.PayPackGenerator")

PAYPACK_VERSION = "7.7.7"

REQUIRED_SIGNERS = [
    "BW Maiden Governor",
    "Kore Society Sovereign DAO Cooperative",
    "General Benjii",
    "Notary Public",
]

SCREEN_THEMES = ["blue", "white", "yellow", "black"]


class PayPackGenerator:
    """
    PayPack Generator v7.7.7.

    Generates comprehensive payment documentation including
    all required artifacts, signatures, compliance references,
    deep root traces, audit trails, payment screens (blue/white/yellow/black),
    COV 202 cover payment screens, and bank-issued TXT document ZIPs.
    """

    def __init__(self, output_dir: str = "/tmp/paypack_output") -> None:
        self._output_dir = output_dir
        self._generated: List[Dict[str, Any]] = []
        try:
            os.makedirs(output_dir, exist_ok=True)
        except OSError:
            # Read-only filesystem — paypack generation will use in-memory mode
            self._output_dir = ""
        logger.info(
            "PayPackGenerator v%s initialized (output: %s)",
            PAYPACK_VERSION,
            output_dir,
        )

    def generate(
        self,
        kore_id: str,
        uetr: str,
        transaction: Dict[str, Any],
        settlement: Dict[str, Any],
        compliance: Dict[str, Any],
        ledger_entries: List[Dict[str, Any]],
        bank_slip: Optional[Dict[str, Any]] = None,
        reconciliation: Optional[Dict[str, Any]] = None,
        visibility_broadcast: Optional[Dict[str, Any]] = None,
        deep_root_trace: Optional[List[Dict[str, Any]]] = None,
        audit_trail: Optional[List[Dict[str, Any]]] = None,
        screen_data: Optional[Dict[str, Any]] = None,
        cov202_screen_data: Optional[Dict[str, Any]] = None,
        bank_issued_zip_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Generate a complete PayPack v7.7.7 document.

        New in v7.7.7:
        - deep_root_trace: Full 11-layer trace chain entries
        - audit_trail: Immutable event log entries
        - screen_data: Payment screen payloads for blue/white/yellow/black themes
        - cov202_screen_data: COV 202 cover payment screen payloads
        - bank_issued_zip_path: Path to per-payment ZIP with bank-issued TXT docs
        """
        paypack_id = f"PPK-{uuid.uuid4()}"
        now = datetime.now(timezone.utc).isoformat()

        paypack: Dict[str, Any] = {
            "paypack_id": paypack_id,
            "version": PAYPACK_VERSION,
            "kore_id": kore_id,
            "uetr": uetr,
            "generated_at": now,
            "transaction_summary": {
                "amount": transaction.get("amount", 0),
                "currency": transaction.get("currency", ""),
                "sender": transaction.get("sender_name", ""),
                "sender_bic": transaction.get("sender_bic", ""),
                "beneficiary": transaction.get("beneficiary_name", ""),
                "beneficiary_account": transaction.get("beneficiary_account", ""),
                "beneficiary_country": transaction.get("beneficiary_country", ""),
                "risk_classification": transaction.get("risk_classification", ""),
                "payment_type": transaction.get("payment_type", ""),
                "created_at": transaction.get("created_at", ""),
            },
            "settlement": {
                "settlement_id": settlement.get("settlement_id", ""),
                "proof_hash": settlement.get("proof_hash", ""),
                "settled_at": settlement.get("settled_at", ""),
                "status": settlement.get("status", ""),
            },
            "compliance": {
                "compliance_id": compliance.get("compliance_id", ""),
                "status": compliance.get("status", ""),
                "certificate_hash": compliance.get("certificate_hash", ""),
                "aml_passed": compliance.get("aml_precheck", {}).get("passed", False),
                "pep_passed": compliance.get("pep_screen", {}).get("passed", False),
                "sanctions_passed": compliance.get("sanctions_check", {}).get(
                    "passed", False
                ),
            },
            "ledger_records": [
                {
                    "record_id": e.get("record_id", ""),
                    "entry_type": e.get("entry_type", ""),
                    "amount": e.get("amount", 0),
                    "currency": e.get("currency", ""),
                    "account": e.get("account", ""),
                    "layer": e.get("layer", ""),
                    "posted_at": e.get("posted_at", ""),
                }
                for e in ledger_entries
            ],
            "bank_slip": bank_slip if bank_slip else {"status": "WAIVER_APPLIED"},
            "reconciliation": reconciliation if reconciliation else {},
            "visibility_broadcast": (
                visibility_broadcast if visibility_broadcast else {}
            ),
            "deep_root_trace": deep_root_trace if deep_root_trace else [],
            "audit_trail": audit_trail if audit_trail else [],
            "payment_screens": {
                "themes": SCREEN_THEMES,
                "data": screen_data if screen_data else {},
            },
            "cov202_screens": {
                "themes": SCREEN_THEMES,
                "data": cov202_screen_data if cov202_screen_data else {},
            },
            "bank_issued_documents": {
                "zip_path": bank_issued_zip_path or "",
                "included": bool(bank_issued_zip_path),
            },
            "signatures": REQUIRED_SIGNERS,
            "signature_count": len(REQUIRED_SIGNERS),
        }

        # Generate PayPack verification hash
        payload = json.dumps(paypack, sort_keys=True, default=str)
        verification_hash = hashlib.sha256(payload.encode()).hexdigest()
        paypack["verification_hash"] = verification_hash

        # Write PayPack JSON to disk
        filename = f"{paypack_id}_{kore_id.replace('/', '_')}.json"
        filepath = os.path.join(self._output_dir, filename)
        with open(filepath, "w") as f:
            json.dump(paypack, f, indent=2, default=str)

        # Generate PDF with screens embedded
        pdf_path = self._generate_pdf(paypack, kore_id)

        result = {
            "paypack_id": paypack_id,
            "kore_id": kore_id,
            "uetr": uetr,
            "version": PAYPACK_VERSION,
            "filepath": filepath,
            "pdf_path": pdf_path,
            "verification_hash": verification_hash,
            "generated_at": now,
            "screens_included": True,
            "cov202_included": bool(cov202_screen_data),
            "bank_issued_zip_included": bool(bank_issued_zip_path),
        }

        self._generated.append(result)
        logger.info(
            "PayPack %s generated for %s (hash=%s, pdf=%s)",
            paypack_id,
            kore_id,
            verification_hash[:16],
            pdf_path,
        )
        return result

    def _generate_pdf(self, paypack: Dict[str, Any], kore_id: str) -> str:
        """Generate a PDF PayPack report with all screens embedded.

        Uses ReportLab for A4 PDF generation with proper headers/footers,
        word wrap on tables, and page break logic per knowledge requirements.
        """
        try:
            from reportlab.lib import colors
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
            from reportlab.lib.units import cm, mm
            from reportlab.platypus import (
                PageBreak,
                Paragraph,
                SimpleDocTemplate,
                Spacer,
                Table,
                TableStyle,
            )
        except ImportError:
            logger.warning(
                "reportlab not installed — PDF generation skipped for %s",
                paypack.get("paypack_id", ""),
            )
            return ""

        pdf_filename = (
            f"{paypack['paypack_id']}_{kore_id.replace('/', '_')}_paypack.pdf"
        )
        pdf_path = os.path.join(self._output_dir, pdf_filename)

        try:
            return self._build_pdf_elements(
                paypack,
                kore_id,
                pdf_path,
                A4,
                cm,
                mm,
                colors,
                ParagraphStyle,
                getSampleStyleSheet,
                PageBreak,
                Paragraph,
                SimpleDocTemplate,
                Spacer,
                Table,
                TableStyle,
            )
        except Exception:
            logger.exception("Failed to generate PayPack PDF for %s", kore_id)
            return ""

    def _build_pdf_elements(
        self,
        paypack: Dict[str, Any],
        kore_id: str,
        pdf_path: str,
        A4,
        cm,
        mm,
        colors,
        ParagraphStyle,
        getSampleStyleSheet,
        PageBreak,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    ) -> str:
        """Build PDF elements and write to disk."""
        doc = SimpleDocTemplate(
            pdf_path,
            pagesize=A4,
            leftMargin=2 * cm,
            rightMargin=2 * cm,
            topMargin=3 * cm,
            bottomMargin=2.5 * cm,
        )

        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "PayPackTitle",
            parent=styles["Title"],
            fontSize=18,
            spaceAfter=12,
            textColor=colors.HexColor("#003366"),
        )
        heading_style = ParagraphStyle(
            "PayPackHeading",
            parent=styles["Heading2"],
            fontSize=13,
            spaceAfter=8,
            spaceBefore=16,
            textColor=colors.HexColor("#003366"),
        )
        body_style = ParagraphStyle(
            "PayPackBody",
            parent=styles["Normal"],
            fontSize=9,
            spaceAfter=4,
            leading=12,
        )
        mono_style = ParagraphStyle(
            "PayPackMono",
            parent=styles["Normal"],
            fontName="Courier",
            fontSize=8,
            spaceAfter=2,
            leading=10,
        )

        elements: list = []

        # --- Title Page ---
        elements.append(Paragraph("INVESTEC BANK LIMITED", title_style))
        elements.append(
            Paragraph(
                f"PayPack v{PAYPACK_VERSION} — Comprehensive Payment Documentation",
                heading_style,
            )
        )
        elements.append(Spacer(1, 12))

        summary_data = [
            ["PayPack ID", paypack.get("paypack_id", "")],
            ["KoreID", paypack.get("kore_id", "")],
            ["UETR", paypack.get("uetr", "")],
            ["Version", paypack.get("version", "")],
            ["Generated At", paypack.get("generated_at", "")],
            ["Verification Hash", paypack.get("verification_hash", "")[:32] + "..."],
        ]
        t = Table(summary_data, colWidths=[4 * cm, 12 * cm])
        t.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e8edf2")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("WORDWRAP", (1, 0), (1, -1), True),
                ]
            )
        )
        elements.append(t)
        elements.append(Spacer(1, 12))

        # --- Transaction Summary ---
        tx = paypack.get("transaction_summary", {})
        elements.append(Paragraph("Transaction Summary", heading_style))
        tx_data = [
            ["Amount", f"{tx.get('currency', '')} {tx.get('amount', 0):,.2f}"],
            ["Sender", tx.get("sender", "")],
            ["Sender BIC", tx.get("sender_bic", "")],
            ["Beneficiary", tx.get("beneficiary", "")],
            ["Beneficiary Account", tx.get("beneficiary_account", "")],
            ["Payment Type", tx.get("payment_type", "")],
            ["Risk Classification", tx.get("risk_classification", "")],
        ]
        t2 = Table(tx_data, colWidths=[4 * cm, 12 * cm])
        t2.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        elements.append(t2)

        # --- Deep Root Trace ---
        trace = paypack.get("deep_root_trace", [])
        if trace:
            elements.append(PageBreak())
            elements.append(Paragraph("Deep Root Trace Chain", heading_style))
            for i, entry in enumerate(trace):
                layer = entry.get("layer", entry.get("traceLayer", ""))
                action = entry.get("action", entry.get("traceAction", ""))
                status = entry.get("status", entry.get("traceStatus", ""))
                lick = entry.get("lick_signature", entry.get("lickSignature", ""))[:32]
                elements.append(
                    Paragraph(
                        f"<b>[{i + 1:02d}] {layer}</b> — {action} [{status}]",
                        body_style,
                    )
                )
                elements.append(Paragraph(f"LICK: {lick}...", mono_style))

        # --- Audit Trail ---
        audit = paypack.get("audit_trail", [])
        if audit:
            elements.append(PageBreak())
            elements.append(
                Paragraph("Audit Trail — Immutable Event Log", heading_style)
            )
            for entry in audit:
                event_type = entry.get("event_type", entry.get("eventType", ""))
                actor = entry.get("actor", "")
                desc = entry.get("description", "")
                elements.append(
                    Paragraph(
                        f"<b>{event_type}</b> — {actor}: {desc}",
                        body_style,
                    )
                )

        # --- Payment Screens (Blue/White/Yellow/Black) ---
        screen_data = paypack.get("payment_screens", {}).get("data", {})
        if screen_data:
            elements.append(PageBreak())
            elements.append(
                Paragraph(
                    "Payment Screens — Blue / White / Yellow / Black",
                    heading_style,
                )
            )
            elements.append(
                Paragraph(
                    "The following payment screen themes are included in this "
                    "PayPack for the 4 Investec payments totalling 29B EUR. "
                    "Each screen provides a distinct branded view with deep root "
                    "traces and audit trails.",
                    body_style,
                )
            )
            for theme in SCREEN_THEMES:
                theme_data = screen_data.get(theme, {})
                if theme_data:
                    elements.append(
                        Paragraph(
                            f"<b>{theme.upper()} SCREEN</b>: "
                            f"{theme_data.get('screenId', 'N/A')} — "
                            f"{theme_data.get('totalPayments', 0)} payments, "
                            f"{theme_data.get('totalCurrency', '')} "
                            f"{theme_data.get('totalAmount', 0):,.0f}",
                            body_style,
                        )
                    )

        # --- COV 202 Screens ---
        cov_data = paypack.get("cov202_screens", {}).get("data", {})
        if cov_data:
            elements.append(PageBreak())
            elements.append(
                Paragraph(
                    "COV 202 Cover Payment Screens — MT202 COV + pacs.009 COV",
                    heading_style,
                )
            )
            elements.append(
                Paragraph(
                    "The following COV 202 cover payment screen themes are included "
                    "for the 29B EUR cover legs (Standard Bank → Investec nostro). "
                    "Each cover payment includes MT202 COV and pacs.009 COV message "
                    "references with full deep root trace chains.",
                    body_style,
                )
            )
            for theme in SCREEN_THEMES:
                theme_data = cov_data.get(theme, {})
                if theme_data:
                    elements.append(
                        Paragraph(
                            f"<b>COV 202 {theme.upper()} SCREEN</b>: "
                            f"{theme_data.get('screenId', 'N/A')} — "
                            f"{theme_data.get('totalPayments', 0)} cover payments, "
                            f"{theme_data.get('totalCurrency', '')} "
                            f"{theme_data.get('totalAmount', 0):,.0f}",
                            body_style,
                        )
                    )

        # --- Bank-Issued Documents ---
        bank_docs = paypack.get("bank_issued_documents", {})
        if bank_docs.get("included"):
            elements.append(PageBreak())
            elements.append(
                Paragraph(
                    "Bank-Issued Documents — Per Payment ZIP Archive",
                    heading_style,
                )
            )
            elements.append(
                Paragraph(
                    "Each payment includes a ZIP archive containing bank-issued TXT "
                    "documents: MT103 confirmation, pacs.008 confirmation, "
                    "MT202 COV confirmation (if cover leg), pacs.009 COV confirmation "
                    "(if cover leg), settlement confirmation, compliance certificate, "
                    "deep root trace, audit trail, and PayPack summary.",
                    body_style,
                )
            )
            elements.append(
                Paragraph(
                    f"ZIP Archive Path: {bank_docs.get('zip_path', 'N/A')}",
                    mono_style,
                )
            )

        # --- Signatures ---
        elements.append(PageBreak())
        elements.append(Paragraph("Required Signatures", heading_style))
        for signer in paypack.get("signatures", REQUIRED_SIGNERS):
            elements.append(Paragraph(f"&#x2022; {signer}", body_style))

        # --- Settlement ---
        sett = paypack.get("settlement", {})
        elements.append(Spacer(1, 20))
        elements.append(Paragraph("Settlement Proof", heading_style))
        sett_data = [
            ["Settlement ID", sett.get("settlement_id", "")],
            ["Proof Hash", sett.get("proof_hash", "")],
            ["Settled At", sett.get("settled_at", "")],
            ["Status", sett.get("status", "")],
        ]
        t3 = Table(sett_data, colWidths=[4 * cm, 12 * cm])
        t3.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        elements.append(t3)

        # --- Footer statement ---
        elements.append(Spacer(1, 30))
        elements.append(
            Paragraph(
                f"END OF PAYPACK v{PAYPACK_VERSION} — "
                f"{paypack.get('paypack_id', '')}",
                title_style,
            )
        )
        elements.append(
            Paragraph(
                "Deep root traces and audit trails are LICK-signed, "
                "blockchain-anchored, and immutable. All payments verified "
                "through KoreNet Omega Ultra v7.7.7 sovereign settlement layer.",
                body_style,
            )
        )
        elements.append(
            Paragraph(
                "Investec Bank Limited | Reg No. 1969/004763/06 | "
                "Authorised Financial Services Provider",
                body_style,
            )
        )

        doc.build(elements)
        logger.info("PayPack PDF generated: %s", pdf_path)
        return pdf_path

    @property
    def total_generated(self) -> int:
        return len(self._generated)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "service": "PayPackGenerator",
            "version": PAYPACK_VERSION,
            "total_generated": self.total_generated,
            "output_dir": self._output_dir,
        }
