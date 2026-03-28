"""
KoreNet PDF Document Renderer
Renders the 9-document KoreNet documentation suite as professional PDFs.

Uses fpdf2 (already in project dependencies) to generate:
1. KoreNet Architecture White Paper
2. LIFE Infrastructure White Paper
3. Global Settlement Atlas
4. Transaction Bible
5. Bank Onboarding Pack
6. South Africa Launch Binder
7. Compliance Architecture Paper
8. Operations Command Manual
9. PayPack Specification 7777.7.7
"""

import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fpdf import FPDF

logger = logging.getLogger("KoreNet.PDFRenderer")

# ── KoreNet branded PDF base ─────────────────────────────────────────


class KoreNetPDF(FPDF):
    """Custom PDF with KoreNet branding and consistent layout."""

    def __init__(self, title: str = "", subtitle: str = "") -> None:
        super().__init__()
        self._doc_title = title
        self._doc_subtitle = subtitle
        self.set_auto_page_break(auto=True, margin=25)

    def header(self) -> None:
        # Brand bar
        self.set_fill_color(10, 14, 23)
        self.rect(0, 0, 210, 12, "F")
        self.set_font("Helvetica", "B", 8)
        self.set_text_color(59, 130, 246)
        self.set_xy(10, 3)
        self.cell(0, 6, "KORENET v7777.7.7", align="L")
        self.set_text_color(156, 163, 175)
        self.set_font("Helvetica", "", 7)
        self.set_xy(160, 3)
        self.cell(0, 6, f"Page {self.page_no()}", align="R")
        self.ln(15)

    def footer(self) -> None:
        self.set_y(-15)
        self.set_font("Helvetica", "I", 7)
        self.set_text_color(107, 114, 128)
        self.cell(
            0,
            10,
            f"Kore Collective Pty Ltd  |  Confidential  |  Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d')}",
            align="C",
        )

    def add_title_page(self, title: str, subtitle: str = "") -> None:
        self.add_page()
        self.ln(50)
        # Title
        self.set_font("Helvetica", "B", 28)
        self.set_text_color(59, 130, 246)
        self.multi_cell(0, 14, title, align="C")
        self.ln(5)
        # Subtitle
        if subtitle:
            self.set_font("Helvetica", "", 14)
            self.set_text_color(156, 163, 175)
            self.multi_cell(0, 8, subtitle, align="C")
        self.ln(10)
        # Version
        self.set_font("Helvetica", "B", 12)
        self.set_text_color(139, 92, 246)
        self.cell(0, 8, "Version 7777.7.7", align="C")
        self.ln(15)
        # Date
        self.set_font("Helvetica", "", 10)
        self.set_text_color(107, 114, 128)
        self.cell(
            0, 8, datetime.now(timezone.utc).strftime("%d %B %Y"), align="C"
        )
        self.ln(5)
        self.cell(0, 8, "Kore Collective Pty Ltd", align="C")

    def add_section(self, title: str, level: int = 1) -> None:
        self.ln(6)
        if level == 1:
            self.set_font("Helvetica", "B", 16)
            self.set_text_color(59, 130, 246)
            # Underline
            self.cell(0, 10, title)
            y = self.get_y() + 10
            self.set_draw_color(59, 130, 246)
            self.line(10, y, 200, y)
            self.ln(14)
        elif level == 2:
            self.set_font("Helvetica", "B", 13)
            self.set_text_color(139, 92, 246)
            self.cell(0, 8, title)
            self.ln(10)
        else:
            self.set_font("Helvetica", "B", 11)
            self.set_text_color(6, 182, 212)
            self.cell(0, 7, title)
            self.ln(9)

    def add_paragraph(self, text: str) -> None:
        self.set_font("Helvetica", "", 10)
        self.set_text_color(55, 65, 81)
        self.multi_cell(0, 6, text)
        self.ln(3)

    def add_bullet(self, text: str, indent: int = 10) -> None:
        self.set_font("Helvetica", "", 10)
        self.set_text_color(55, 65, 81)
        x = self.get_x()
        self.set_x(x + indent)
        self.cell(5, 6, "-")
        self.multi_cell(0, 6, text)
        self.ln(1)

    def add_table(
        self, headers: List[str], rows: List[List[str]], col_widths: Optional[List[int]] = None
    ) -> None:
        if col_widths is None:
            w = int(190 / len(headers))
            col_widths = [w] * len(headers)
        # Header
        self.set_font("Helvetica", "B", 9)
        self.set_fill_color(31, 41, 55)
        self.set_text_color(249, 250, 251)
        for i, h in enumerate(headers):
            self.cell(col_widths[i], 8, h, border=1, fill=True, align="C")
        self.ln()
        # Rows
        self.set_font("Helvetica", "", 9)
        self.set_text_color(55, 65, 81)
        fill = False
        for row in rows:
            if fill:
                self.set_fill_color(243, 244, 246)
            else:
                self.set_fill_color(255, 255, 255)
            for i, cell in enumerate(row):
                self.cell(col_widths[i], 7, cell, border=1, fill=True)
            self.ln()
            fill = not fill
        self.ln(4)

    def add_code_block(self, code: str) -> None:
        self.set_fill_color(17, 24, 39)
        self.set_font("Courier", "", 8)
        self.set_text_color(167, 243, 208)
        lines = code.strip().split("\n")
        y_start = self.get_y()
        block_height = len(lines) * 5 + 6
        if y_start + block_height > 270:
            self.add_page()
            y_start = self.get_y()
        self.rect(10, y_start, 190, block_height, "F")
        self.set_xy(14, y_start + 3)
        for line in lines:
            self.cell(0, 5, line[:100])
            self.ln(5)
            self.set_x(14)
        self.ln(5)


# ── PDF Document Renderer ────────────────────────────────────────────


class PDFDocumentRenderer:
    """Renders all 9 KoreNet documentation suite documents as PDFs."""

    def __init__(self, output_dir: str = "docs_output") -> None:
        self._output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)

    def render_all(self) -> Dict[str, Any]:
        """Render all 9 documents and return manifest."""
        docs = {
            "architecture_white_paper": self._render_architecture(),
            "life_infrastructure": self._render_life(),
            "global_settlement_atlas": self._render_atlas(),
            "transaction_bible": self._render_bible(),
            "bank_onboarding_pack": self._render_onboarding(),
            "south_africa_launch_binder": self._render_sa_binder(),
            "compliance_architecture": self._render_compliance(),
            "operations_command_manual": self._render_ops_manual(),
            "paypack_specification": self._render_paypack_spec(),
        }
        manifest = {
            "suite": "KoreNet Documentation Suite (PDF)",
            "version": "7777.7.7",
            "format": "PDF",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "documents": docs,
            "total_documents": len(docs),
            "output_dir": self._output_dir,
        }
        return manifest

    def _save(self, pdf: KoreNetPDF, filename: str) -> Dict[str, str]:
        path = os.path.join(self._output_dir, filename)
        pdf.output(path)
        logger.info("PDF generated: %s", path)
        return {"title": filename.replace("_", " ").replace(".pdf", "").title(), "path": path}

    # ── 1. Architecture White Paper ──────────────────────────────

    def _render_architecture(self) -> Dict[str, str]:
        pdf = KoreNetPDF()
        pdf.add_title_page("KoreNet Architecture", "White Paper")
        pdf.add_page()
        pdf.add_section("Executive Summary")
        pdf.add_paragraph(
            "KoreNet is a sovereign financial operations platform designed to execute, "
            "document, and monitor real bank payments with production-grade security "
            "and compliance. The platform processes payments through a 32-state lifecycle "
            "with FAIL CLOSED policy on all validation gates."
        )

        pdf.add_section("Core Modules (16)")
        modules = [
            ("Kore Now", "Real-time operational layer"),
            ("Kore ID", "Universal identity system (KID-TYPE-UUID)"),
            ("Kore Router", "Payment routing engine"),
            ("Kore Orchestrator", "Transaction orchestration"),
            ("Kore Oracle", "External data and rate oracle"),
            ("Infinity Engine", "Continuous pre-settlement readiness validation"),
            ("Omega Engine", "Final commit release authorization"),
            ("Escrow Manager", "Escrow lock/release management"),
            ("Atomic Settlement", "Atomic settlement execution"),
            ("Ledger Fabric", "Five-layer immutable ledger system"),
            ("Common Ledger Merge", "Cross-layer reconciliation with drift scoring"),
            ("Reconciliation Engine", "Transaction reconciliation with proofs"),
            ("Transaction Repair", "Historical transaction repair via replay"),
            ("Compliance Engine", "AML/PEP/Sanctions (FAIL CLOSED)"),
            ("Monitoring Fabric", "Real-time monitoring and alerting"),
            ("PayPack Generator", "PayPack v7777.7.7 document generation"),
        ]
        for name, desc in modules:
            pdf.add_bullet(f"{name} - {desc}")

        pdf.add_section("KorePaymentInterceptor")
        pdf.add_paragraph(
            "All payments pass through the central interceptor which orchestrates "
            "15 responsibilities in strict order: Kore ID assignment, UETR assignment, "
            "compliance checks, route selection, orchestration, oracle consultation, "
            "Infinity readiness, Omega release, escrow management, atomic settlement, "
            "ledger posting/merge, bank slip capture, PayPack generation, "
            "visibility broadcast, and monitoring activation."
        )

        pdf.add_section("Payment State Machine")
        pdf.add_paragraph("32 normal states + 7 exception states:")
        pdf.add_code_block(
            "CREATED -> INGESTED -> UETR_ASSIGNED -> KORE_NOW_INTERCEPTED ->\n"
            "AML_PRECHECK -> PEP_SCREEN -> SANCTIONS_CHECK -> COMPLIANCE_PASS ->\n"
            "ROUTER_SELECTION -> ROUTE_CONFIRMED -> INFINITY_READY ->\n"
            "ESCROW_OPEN -> ESCROW_LOCK -> OMEGA_RELEASE_AUTHORIZED ->\n"
            "RAIL_DISPATCH -> RAIL_ACKNOWLEDGED -> ATOMIC_SETTLEMENT ->\n"
            "LEDGER_DEBIT_POSTED -> LEDGER_CREDIT_POSTED -> LEDGER_MERGED ->\n"
            "COMMON_LEDGER_SYNC -> RECONCILIATION_CONFIRMED ->\n"
            "BANK_SLIP_REQUESTED -> BANK_SLIP_CAPTURED -> FINAL_RELEASE ->\n"
            "FUNDS_VISIBLE -> FUNDS_AVAILABLE -> FUNDS_SPENDABLE ->\n"
            "VISIBILITY_BROADCAST -> PAYPACK_GENERATED ->\n"
            "POST_SETTLEMENT_MONITORING -> FINAL_SETTLED"
        )

        pdf.add_section("Security Architecture")
        pdf.add_bullet("FAIL CLOSED on any validation failure")
        pdf.add_bullet("Immutable ledger with Merkle roots")
        pdf.add_bullet("SHA-256 proof hashes for settlement atomicity")
        pdf.add_bullet("LICK/UV sovereign authentication variants")

        pdf.add_section("Banking Rail Integration")
        pdf.add_paragraph(
            "Real banking rail connectors for South African payment infrastructure: "
            "PASA EFT, PayShap (instant, R3000 limit), SAMOS RTGS (high-value real-time). "
            "All connectors implement the BankingRailConnector interface with credential isolation."
        )

        return self._save(pdf, "korenet_architecture_white_paper.pdf")

    # ── 2. LIFE Infrastructure ───────────────────────────────────

    def _render_life(self) -> Dict[str, str]:
        pdf = KoreNetPDF()
        pdf.add_title_page("LIFE Infrastructure", "Ledger Infrastructure for Financial Ecosystems")
        pdf.add_page()

        pdf.add_section("Overview")
        pdf.add_paragraph(
            "LIFE provides the foundational ledger layer for KoreNet's financial operations. "
            "It implements a five-layer immutable ledger system with cryptographic proof "
            "of balance and cross-layer reconciliation."
        )

        pdf.add_section("Ledger Layers")
        pdf.add_table(
            ["Layer", "Purpose", "Write Pattern"],
            [
                ["Rail Ledger", "Payment rail entries", "Append-only"],
                ["Core Ledger", "KoreNet core entries", "Append-only"],
                ["GL Ledger", "General ledger", "Append-only"],
                ["Nostro Ledger", "Correspondent bank entries", "Append-only"],
                ["Vault Mirror", "Vault synchronization", "Append-only"],
            ],
            [50, 80, 60],
        )

        pdf.add_section("Integrity Model")
        pdf.add_bullet("Every entry receives a SHA-256 hash")
        pdf.add_bullet("Blocks are formed with Merkle roots")
        pdf.add_bullet("Drift scoring detects cross-layer variance")
        pdf.add_bullet("Reconciliation proofs bind settlements to ledger entries")

        pdf.add_section("Settlement Atomicity")
        pdf.add_paragraph(
            "The Atomic Settlement Engine ensures debit and credit are posted "
            "together or not at all, with a cryptographic proof linking both entries."
        )

        pdf.add_section("Common Ledger Merge")
        pdf.add_paragraph(
            "Cross-layer reconciliation merges entries from all five ledger layers, "
            "computing a canonical hash and drift score to detect discrepancies."
        )

        return self._save(pdf, "life_infrastructure_white_paper.pdf")

    # ── 3. Global Settlement Atlas ───────────────────────────────

    def _render_atlas(self) -> Dict[str, str]:
        pdf = KoreNetPDF()
        pdf.add_title_page("Global Settlement Atlas", "Payment Rails & Corridor Map")
        pdf.add_page()

        pdf.add_section("Payment Rails")
        pdf.add_table(
            ["Rail", "Region", "Currency", "Speed"],
            [
                ["PASA EFT", "South Africa", "ZAR", "T+1"],
                ["PASA EFT Same-Day", "South Africa", "ZAR", "T+0"],
                ["PayShap", "South Africa", "ZAR", "Instant (R3000)"],
                ["SAMOS RTGS", "South Africa", "ZAR", "T+0 Real-time"],
                ["SWIFT gpi", "Global", "Multi-currency", "T+1 to T+3"],
                ["SWIFT MT103", "Global", "Multi-currency", "T+1 to T+3"],
                ["SEPA", "Europe", "EUR", "T+0 to T+1"],
                ["FEDWIRE", "United States", "USD", "T+0"],
                ["Faster Payments", "United Kingdom", "GBP", "T+0"],
            ],
            [40, 45, 50, 55],
        )

        pdf.add_section("Corridor Map")
        pdf.add_table(
            ["Corridor", "Rails Available"],
            [
                ["ZA-ZA (Domestic)", "PASA EFT, PayShap, SAMOS RTGS"],
                ["ZA-EU", "SWIFT, SEPA"],
                ["ZA-US", "SWIFT, FEDWIRE"],
                ["ZA-GB", "SWIFT, Faster Payments"],
                ["International", "SWIFT gpi"],
            ],
            [60, 130],
        )

        pdf.add_section("South Africa Banking Infrastructure")
        pdf.add_table(
            ["Bank", "BIC", "EFT", "RTGS", "PayShap"],
            [
                ["Standard Bank", "SBZAZAJJ", "Yes", "Yes", "Yes"],
                ["FirstRand/FNB", "FIRNZAJJ", "Yes", "Yes", "Yes"],
                ["Absa", "ABSAZAJJ", "Yes", "Yes", "Yes"],
                ["Nedbank", "NEDSZAJJ", "Yes", "Yes", "Yes"],
                ["Capitec", "CABLZAJJ", "Yes", "No", "Yes"],
                ["Investec", "IVESZAJJ", "Yes", "Yes", "No"],
            ],
            [38, 38, 38, 38, 38],
        )

        return self._save(pdf, "global_settlement_atlas.pdf")

    # ── 4. Transaction Bible ─────────────────────────────────────

    def _render_bible(self) -> Dict[str, str]:
        pdf = KoreNetPDF()
        pdf.add_title_page("Transaction Bible", "Complete Transaction Lifecycle Reference")
        pdf.add_page()

        pdf.add_section("Transaction Lifecycle")
        pdf.add_paragraph(
            "Every KoreNet transaction follows a strict 32-state lifecycle from CREATED "
            "to FINAL_SETTLED. The state machine enforces FAIL CLOSED policy: any invalid "
            "transition raises an error and blocks the payment."
        )
        pdf.add_code_block(
            "CREATED -> INGESTED -> UETR_ASSIGNED -> KORE_NOW_INTERCEPTED ->\n"
            "AML_PRECHECK -> PEP_SCREEN -> SANCTIONS_CHECK -> COMPLIANCE_PASS ->\n"
            "ROUTER_SELECTION -> ROUTE_CONFIRMED -> INFINITY_READY ->\n"
            "ESCROW_OPEN -> ESCROW_LOCK -> OMEGA_RELEASE_AUTHORIZED ->\n"
            "RAIL_DISPATCH -> RAIL_ACKNOWLEDGED -> ATOMIC_SETTLEMENT ->\n"
            "LEDGER_DEBIT_POSTED -> LEDGER_CREDIT_POSTED -> LEDGER_MERGED ->\n"
            "COMMON_LEDGER_SYNC -> RECONCILIATION_CONFIRMED ->\n"
            "BANK_SLIP_REQUESTED -> BANK_SLIP_CAPTURED -> FINAL_RELEASE ->\n"
            "FUNDS_VISIBLE -> FUNDS_AVAILABLE -> FUNDS_SPENDABLE ->\n"
            "VISIBILITY_BROADCAST -> PAYPACK_GENERATED ->\n"
            "POST_SETTLEMENT_MONITORING -> FINAL_SETTLED"
        )

        pdf.add_section("Exception States")
        pdf.add_table(
            ["State", "Description", "Recovery"],
            [
                ["FAILED", "Terminal failure", "None (terminal)"],
                ["BLOCKED", "Compliance or route block", "-> FAILED or UNRECOVERABLE"],
                ["AML_REVIEW", "AML investigation required", "-> PEP_SCREEN or BLOCKED"],
                ["SANCTIONS_REVIEW", "Sanctions match found", "-> COMPLIANCE_PASS or BLOCKED"],
                ["REPAIR_REQUIRED", "Missing artifacts", "-> CREATED or UNRECOVERABLE"],
                ["UNRECOVERABLE", "Cannot be repaired", "None (terminal)"],
                ["SLIP_MISSING", "Bank slip not captured", "-> BANK_SLIP_CAPTURED or REPAIR"],
            ],
            [45, 70, 75],
        )

        pdf.add_section("Identity System")
        pdf.add_paragraph("Format: KID-<TYPE>-<UUID v4>")
        pdf.add_table(
            ["Type", "Entity", "Example"],
            [
                ["TXN", "Transaction", "KID-TXN-7c8eab42-..."],
                ["BNK", "Bank", "KID-BNK-a1b2c3d4-..."],
                ["INS", "Institution", "KID-INS-e5f6a7b8-..."],
                ["USR", "User", "KID-USR-c9d0e1f2-..."],
                ["DOC", "Document", "KID-DOC-34567890-..."],
                ["SLP", "Bank Slip", "KID-SLP-abcdef01-..."],
                ["PPK", "PayPack", "KID-PPK-12345678-..."],
            ],
            [30, 60, 100],
        )

        pdf.add_section("UETR")
        pdf.add_paragraph(
            "UUID v4, lowercase, hyphenated, globally unique. "
            "Present in: ledger entries, PayPack, monitoring events, dashboards."
        )

        return self._save(pdf, "transaction_bible.pdf")

    # ── 5. Bank Onboarding Pack ──────────────────────────────────

    def _render_onboarding(self) -> Dict[str, str]:
        pdf = KoreNetPDF()
        pdf.add_title_page("Bank Onboarding Pack", "Integration Guide for Financial Institutions")
        pdf.add_page()

        pdf.add_section("Prerequisites")
        pdf.add_bullet("Valid BIC (ISO 9362)")
        pdf.add_bullet("BIC must not contain 'ABOR' substring")
        pdf.add_bullet("Confirmed payment rail connectivity")
        pdf.add_bullet("Compliance pipeline integration (AML/PEP/Sanctions)")

        pdf.add_section("Onboarding Steps")
        steps = [
            "Bank profile registration with BIC validation",
            "Payment rail connectivity verification",
            "Compliance pipeline setup (AML/PEP/Sanctions)",
            "Ledger fabric deployment (5 layers)",
            "PayPack generation configuration",
            "Visibility dashboard deployment",
            "End-to-end test transaction",
        ]
        for i, step in enumerate(steps, 1):
            pdf.add_bullet(f"Step {i}: {step}")

        pdf.add_section("Components Deployed Per Bank")
        pdf.add_table(
            ["Component", "Description", "Status"],
            [
                ["Payment Interceptor", "Central pipeline", "Deployed"],
                ["Ledger Fabric", "5-layer ledger", "Deployed"],
                ["Compliance Pipeline", "AML/PEP/Sanctions", "Deployed"],
                ["PayPack Generator", "v7777.7.7 documents", "Deployed"],
                ["Monitoring Fabric", "Real-time monitoring", "Deployed"],
                ["Visibility Dashboard", "Kore Now dashboard", "Deployed"],
            ],
            [50, 80, 60],
        )

        pdf.add_section("Connectivity Labels")
        pdf.add_bullet("LIVE: Verified real-time connectivity")
        pdf.add_bullet("INTEGRATION_READY: Components deployed, connectivity not verified")
        pdf.add_bullet("OFFLINE: Connectivity unavailable")

        return self._save(pdf, "bank_onboarding_pack.pdf")

    # ── 6. South Africa Launch Binder ────────────────────────────

    def _render_sa_binder(self) -> Dict[str, str]:
        pdf = KoreNetPDF()
        pdf.add_title_page("South Africa Launch Binder", "Phase 1 Deployment")
        pdf.add_page()

        pdf.add_section("Target Banks")
        pdf.add_table(
            ["Bank", "BIC", "Branch", "EFT", "RTGS", "Status"],
            [
                ["Standard Bank", "SBZAZAJJ", "051001", "Yes", "Yes", "SOVEREIGN"],
                ["FirstRand/FNB", "FIRNZAJJ", "250655", "Yes", "Yes", "READY"],
                ["Absa", "ABSAZAJJ", "632005", "Yes", "Yes", "READY"],
                ["Nedbank", "NEDSZAJJ", "198765", "Yes", "Yes", "READY"],
                ["Capitec", "CABLZAJJ", "470010", "Yes", "No", "READY"],
                ["Investec", "IVESZAJJ", "580105", "Yes", "Yes", "READY"],
            ],
            [35, 30, 25, 20, 20, 60],
        )

        pdf.add_section("Payment Rails")
        pdf.add_bullet("EFT: Standard electronic funds transfer (all banks)")
        pdf.add_bullet("PayShap: Instant payments up to R3,000")
        pdf.add_bullet("SAMOS RTGS: Real-Time Gross Settlement (high-value)")

        pdf.add_section("Regulatory Framework")
        pdf.add_bullet("South African Reserve Bank (SARB) compliance")
        pdf.add_bullet("Financial Intelligence Centre Act (FICA)")
        pdf.add_bullet("Protection of Personal Information Act (POPIA)")
        pdf.add_bullet("Exchange Control Regulations")

        pdf.add_section("Genesis Transaction")
        pdf.add_paragraph(
            "The KoreNet Genesis Transaction was executed via SAMOS RTGS T+0: "
            "R10.00 ZAR from Standard Bank Treasury (SBZAZAJJ) to "
            "Capiteus Pty Ltd at Capitec Bank (CABLZAJJ), account 1051305969. "
            "All 7 success criteria met: bank payment, confirmation slip, "
            "Kore ID, UETR, PayPack 7777.7.7, ledger records, visibility broadcast."
        )

        return self._save(pdf, "south_africa_launch_binder.pdf")

    # ── 7. Compliance Architecture ───────────────────────────────

    def _render_compliance(self) -> Dict[str, str]:
        pdf = KoreNetPDF()
        pdf.add_title_page("Compliance Architecture", "AML/PEP/Sanctions Pipeline")
        pdf.add_page()

        pdf.add_section("FAIL CLOSED Policy")
        pdf.add_paragraph(
            "All compliance checks operate under FAIL CLOSED policy. "
            "Any validation failure blocks the transaction immediately. "
            "No exceptions, no overrides."
        )

        pdf.add_section("Three-Phase Compliance Pipeline")
        pdf.add_section("Phase 1: AML Pre-Check", level=2)
        pdf.add_bullet("High-value threshold detection (>1M)")
        pdf.add_bullet("Structuring pattern detection")
        pdf.add_bullet("Risk score computation")

        pdf.add_section("Phase 2: PEP Screening", level=2)
        pdf.add_bullet("Politically Exposed Person matching")
        pdf.add_bullet("Sender and beneficiary screening")
        pdf.add_bullet("Configurable PEP watchlist")

        pdf.add_section("Phase 3: Sanctions Check", level=2)
        pdf.add_bullet("OFAC/EU/UN list matching")
        pdf.add_bullet("BIC-level screening")
        pdf.add_bullet("Country-level screening")

        pdf.add_section("BIC Validation")
        pdf.add_paragraph(
            "ISO 9362 format enforcement with ABOR pattern detection. "
            "Any BIC containing the 'ABOR' substring is marked INVALID_BIC_PATTERN."
        )

        pdf.add_section("Compliance Certificate")
        pdf.add_bullet("SHA-256 certificate hash")
        pdf.add_bullet("Links to Kore ID and UETR")
        pdf.add_bullet("Timestamped compliance record")
        pdf.add_bullet("Included in PayPack v7777.7.7")

        return self._save(pdf, "compliance_architecture_paper.pdf")

    # ── 8. Operations Command Manual ─────────────────────────────

    def _render_ops_manual(self) -> Dict[str, str]:
        pdf = KoreNetPDF()
        pdf.add_title_page("Operations Command Manual", "Operational Procedures & Runbooks")
        pdf.add_page()

        pdf.add_section("Payment Processing")
        pdf.add_paragraph(
            "All payments enter through KorePaymentInterceptor.process_payment(). "
            "The interceptor manages the complete 32-state lifecycle with 15 ordered "
            "responsibilities."
        )

        pdf.add_section("REST API Endpoints")
        pdf.add_table(
            ["Method", "Endpoint", "Description"],
            [
                ["POST", "/api/v1/payments", "Process a payment"],
                ["GET", "/api/v1/payments", "List payments"],
                ["GET", "/api/v1/payments/{id}", "Get payment details"],
                ["POST", "/api/v1/bic/validate", "Validate BIC"],
                ["GET", "/api/v1/rails/health", "Rail health"],
                ["GET", "/api/v1/health", "System health"],
                ["GET", "/dashboard", "Monitoring dashboard"],
            ],
            [25, 75, 90],
        )

        pdf.add_section("Monitoring")
        pdf.add_bullet("Events emitted for every state transition")
        pdf.add_bullet("Alerts auto-generated for WARNING/ERROR/CRITICAL severity")
        pdf.add_bullet("Kore Now dashboard with 5-second refresh")

        pdf.add_section("Escrow Operations")
        pdf.add_code_block("OPEN -> LOCK -> RELEASE (success)\nOPEN -> LOCK -> CANCEL (failure)")

        pdf.add_section("Operational Phases")
        pdf.add_table(
            ["Phase", "Name", "Description"],
            [
                ["0", "Inventory", "System inventory and dependency mapping"],
                ["1", "SA Deployment", "South Africa readiness deployment"],
                ["2", "Repair", "Transaction repair and reconciliation"],
                ["3", "Onboarding", "Bank onboarding readiness"],
                ["4", "Expansion", "Topology expansion"],
                ["5", "Certification", "Documentation and certification"],
            ],
            [20, 50, 120],
        )

        return self._save(pdf, "operations_command_manual.pdf")

    # ── 9. PayPack Specification ─────────────────────────────────

    def _render_paypack_spec(self) -> Dict[str, str]:
        pdf = KoreNetPDF()
        pdf.add_title_page("PayPack Specification", "Version 7777.7.7")
        pdf.add_page()

        pdf.add_section("Overview")
        pdf.add_paragraph(
            "PayPack is the universal payment documentation package generated "
            "for every KoreNet transaction. It provides a complete, immutable "
            "record of the payment lifecycle."
        )

        pdf.add_section("Required Fields")
        pdf.add_table(
            ["Field", "Type", "Description"],
            [
                ["paypack_id", "KID-PPK-UUID", "Unique PayPack identifier"],
                ["version", "string", "7777.7.7"],
                ["kore_id", "KID-TXN-UUID", "Transaction Kore ID"],
                ["uetr", "UUID v4", "Universal End-to-End Reference"],
                ["amount", "decimal", "Payment amount"],
                ["currency", "ISO 4217", "Currency code"],
                ["sender", "object", "Sender details (name, BIC, account)"],
                ["beneficiary", "object", "Beneficiary details"],
                ["state_history", "array", "Complete state transitions"],
                ["compliance", "object", "Compliance certificate"],
                ["settlement", "object", "Settlement details"],
                ["bank_slip", "object", "Bank confirmation slip"],
                ["ledger_entries", "array", "Ledger records"],
                ["generated_at", "ISO 8601", "Generation timestamp"],
            ],
            [45, 40, 105],
        )

        pdf.add_section("Generation Rules")
        pdf.add_bullet("PayPack is generated ONLY after VISIBILITY_BROADCAST state")
        pdf.add_bullet("PayPack must contain all 7 Genesis artifacts")
        pdf.add_bullet("PayPack is immutable once generated")
        pdf.add_bullet("SHA-256 hash computed over all fields")
        pdf.add_bullet("Output format: JSON file on disk")

        return self._save(pdf, "paypack_specification_v777.pdf")
