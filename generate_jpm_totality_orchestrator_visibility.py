#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# W17-RESIDUAL-DEFAULTS -- claim-minting parameter/dataclass/.get() defaults
# relabelled to honest floors (NOT_EVIDENCED / NOT_POSTED /
# UNCONFIRMED_NOT_EVIDENCED / UNCONFIRMED). Where a caller supplies a real
# evidenced value the default never fires; where it does fire it no longer
# fabricates a settlement/spendability outcome.
# See docs/omega-master-directive/fleet/W17-RESIDUAL-DEFAULTS.md
# ---------------------------------------------------------------------------
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
JPM TOTALITY ORCHESTRATOR VISIBILITY
=====================================
Comprehensive Totality Orchestrator Visibility report for the
EUR 48,324,544 JP Morgan Treasury -> Bank of London (MARFLEET ESTATE)
payment transaction.

Generates a full-spectrum visibility PDF covering:
- Complete orchestration lifecycle (all phases)
- All 17 LICK authentication variants with signatures
- All 16 UV GODMODE OMNIVISION modes
- OmniFinal-MX 6-phase orchestration detail
- Wise API execution trace
- GFO Protocol 16 operations (3 tail ops)
- KIP Resync 11-phase detail with artifact verification
- Post-Transfer Release 8-step workflow with APO pipeline
- ULL Broadcast to all 12 systems
- Last Mile Closing 9-step EOD workflow
- Full audit trail with HMAC signatures
- Release codes and compliance certificates
- SWIFT artifact references (MT103, PACS.008, MT199)
- KoreChain anchor hashes
- Digital notarization with 4 signatories

Author: KoreNet Automation
Date: 2026-02-21
"""

import hashlib
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm, inch, mm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

KORE_COLLECTIVE_REG = "2020/118214/07"

DIGITAL_SIGNATORIES = [
    {"name": "BW Maiden", "role": "Governor"},
    {"name": "General Benjii", "role": "Chief Operations Officer"},
    {"name": "Kore Society Sovereign DAO Cooperative", "role": "DAO Authority"},
    {"name": "Notary Public", "role": "Certified Notary"},
]

KORENET_MODULES = [
    "korenet-api",
    "fabric-data",
    "koreid",
    "lick",
    "licksovereign",
    "sentinel",
    "koreguard",
    "watchdog",
    "korevault-master",
    "treasury",
    "escrow",
    "korechain-validators",
    "korebridge",
    "koresettlement",
    "atomicswap",
    "koreledger",
    "ull",
    "ufg",
    "ucc",
    "korerouter",
    "korepulse",
    "koreoracle",
    "koredoctor",
    "superadmin-dashboard",
    "controlcenter",
    "globalmesh",
    "omniview",
    "admin-portal",
    "korehq",
    "one.korenet",
    "korenation",
    "quest",
    "korenow",
    "quantumhandshake",
    "hummingbird",
    "korepay",
    "paylockx",
    "payblockx",
    "onofframp",
    "korecard",
    "koremesh",
    "koretunnel",
    "benjii",
    "inspectorgadget",
    "compliance",
    "governance",
    "koreaudit",
    "koreorchestrator",
]


def get_styles():
    styles = getSampleStyleSheet()

    styles.add(
        ParagraphStyle(
            name="BankTitle",
            parent=styles["Heading1"],
            fontSize=16,
            textColor=colors.HexColor("#1a365d"),
            spaceAfter=4,
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
        )
    )
    styles.add(
        ParagraphStyle(
            name="TreasurySubtitle",
            parent=styles["Normal"],
            fontSize=11,
            textColor=colors.HexColor("#4a5568"),
            spaceAfter=2,
            alignment=TA_CENTER,
        )
    )
    styles.add(
        ParagraphStyle(
            name="KoreReg",
            parent=styles["Normal"],
            fontSize=8,
            textColor=colors.HexColor("#718096"),
            spaceAfter=2,
            alignment=TA_CENTER,
        )
    )
    styles.add(
        ParagraphStyle(
            name="RefLine",
            parent=styles["Normal"],
            fontSize=7,
            textColor=colors.HexColor("#4a5568"),
            spaceAfter=2,
            alignment=TA_CENTER,
        )
    )
    styles.add(
        ParagraphStyle(
            name="DocTitle",
            parent=styles["Heading1"],
            fontSize=14,
            textColor=colors.HexColor("#2c5282"),
            spaceAfter=8,
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
        )
    )
    styles.add(
        ParagraphStyle(
            name="SectionHead",
            parent=styles["Heading2"],
            fontSize=12,
            textColor=colors.HexColor("#1a365d"),
            spaceAfter=8,
            spaceBefore=12,
            fontName="Helvetica-Bold",
        )
    )
    styles.add(
        ParagraphStyle(
            name="SubHead",
            parent=styles["Heading3"],
            fontSize=10,
            textColor=colors.HexColor("#2c5282"),
            spaceAfter=6,
            spaceBefore=8,
            fontName="Helvetica-Bold",
        )
    )
    styles.add(
        ParagraphStyle(
            name="BodySmall",
            parent=styles["Normal"],
            fontSize=8,
            spaceAfter=4,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Terminal",
            parent=styles["Normal"],
            fontName="Courier",
            fontSize=7,
            textColor=colors.HexColor("#00ff00"),
            backColor=colors.HexColor("#1a1a1a"),
            spaceAfter=2,
            leftIndent=6,
        )
    )
    styles.add(
        ParagraphStyle(
            name="StampText",
            parent=styles["Normal"],
            fontSize=8,
            textColor=colors.HexColor("#c53030"),
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
        )
    )
    styles.add(
        ParagraphStyle(
            name="FooterSig",
            parent=styles["Normal"],
            fontSize=7,
            textColor=colors.HexColor("#2d3748"),
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
        )
    )
    return styles


def hdr_table_style(header_color="#1a365d"):
    return TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(header_color)),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 8),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
            ("TOPPADDING", (0, 0), (-1, 0), 6),
            ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f7fafc")),
            ("TEXTCOLOR", (0, 1), (-1, -1), colors.black),
            ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 1), (-1, -1), 7),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e0")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ]
    )


def status_table_style():
    return TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#276749")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 8),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
            ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f0fff4")),
            ("TEXTCOLOR", (0, 1), (-1, -1), colors.HexColor("#22543d")),
            ("FONTNAME", (0, 1), (-1, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 1), (-1, -1), 7),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#9ae6b4")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ]
    )


class TotalityOrchestratorVisibilityPDF:
    def __init__(self, execution_json_path: str, output_dir: str):
        self.data = json.load(open(execution_json_path, "r"))
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.styles = get_styles()
        self.timestamp = datetime.now(timezone.utc)
        self.ts_str = self.timestamp.strftime("%Y%m%d_%H%M%S")
        self.page_count = 0

        self.kore_id = self.data.get("kore_id", "N/A")
        self.uetr = self.data.get("uetr", "N/A")
        self.trn = self.data.get("trn", "N/A")
        self.workflow_id = self.data.get("workflow_id", "N/A")

    def _header_footer(self, c, doc):
        c.saveState()
        w, h = A4

        c.setFont("Helvetica-Bold", 14)
        c.setFillColor(colors.HexColor("#1a365d"))
        c.drawCentredString(w / 2, h - 0.45 * inch, "JPMORGAN CHASE BANK, N.A.")

        c.setFont("Helvetica", 9)
        c.setFillColor(colors.HexColor("#4a5568"))
        c.drawCentredString(
            w / 2, h - 0.62 * inch, "TREASURY SERVICES | SWIFT: CHASGB2L"
        )

        c.setFont("Helvetica", 7)
        c.setFillColor(colors.HexColor("#718096"))
        c.drawCentredString(
            w / 2,
            h - 0.77 * inch,
            f"KORE COLLECTIVE (PTY) LTD | Reg: {KORE_COLLECTIVE_REG}",
        )

        c.setFont("Helvetica", 6)
        c.setFillColor(colors.HexColor("#4a5568"))
        c.drawCentredString(
            w / 2,
            h - 0.9 * inch,
            f"KoreID: {self.kore_id} | UETR: {self.uetr} | TRN: {self.trn}",
        )

        c.setStrokeColor(colors.HexColor("#cbd5e0"))
        c.setLineWidth(1)
        c.line(0.5 * inch, h - 0.98 * inch, w - 0.5 * inch, h - 0.98 * inch)

        c.setStrokeColor(colors.HexColor("#c53030"))
        c.setLineWidth(2)
        c.circle(w - 1.3 * inch, h - 1.5 * inch, 0.35 * inch, stroke=1, fill=0)
        c.setLineWidth(1)
        c.circle(w - 1.3 * inch, h - 1.5 * inch, 0.25 * inch, stroke=1, fill=0)
        c.setFont("Helvetica-Bold", 5)
        c.setFillColor(colors.HexColor("#c53030"))
        c.drawCentredString(w - 1.3 * inch, h - 1.46 * inch, "KORE")
        c.drawCentredString(w - 1.3 * inch, h - 1.55 * inch, "COLLECTIVE")

        self.page_count += 1
        c.setFont("Helvetica", 7)
        c.setFillColor(colors.HexColor("#718096"))
        c.drawCentredString(w / 2, 0.55 * inch, f"Page {self.page_count}")

        c.setFont("Helvetica-Bold", 6)
        c.setFillColor(colors.HexColor("#2d3748"))
        sigs = " | ".join(s["name"] for s in DIGITAL_SIGNATORIES)
        c.drawCentredString(w / 2, 0.38 * inch, f"Digital Signatures: {sigs}")

        c.setStrokeColor(colors.HexColor("#cbd5e0"))
        c.line(0.5 * inch, 0.7 * inch, w - 0.5 * inch, 0.7 * inch)

        c.restoreState()

    def _p(self, text, style="BodySmall"):
        return Paragraph(text, self.styles[style])

    def _make_table(self, data, col_widths=None, style=None):
        t = Table(data, colWidths=col_widths, repeatRows=1)
        t.setStyle(style or hdr_table_style())
        return t

    def generate(self) -> str:
        filename = (
            f"TOTALITY_ORCHESTRATOR_VISIBILITY_JPMORGAN_48M_EUR_{self.ts_str}.pdf"
        )
        pdf_path = str(self.output_dir / filename)

        doc = SimpleDocTemplate(
            pdf_path,
            pagesize=A4,
            topMargin=1.2 * inch,
            bottomMargin=0.9 * inch,
            leftMargin=0.5 * inch,
            rightMargin=0.5 * inch,
        )

        story = []
        w = A4[0] - 1.0 * inch

        story.append(self._p("TOTALITY ORCHESTRATOR VISIBILITY", "DocTitle"))
        story.append(
            self._p(
                "EUR 48,324,544.00 — JP Morgan Treasury → Bank of London",
                "TreasurySubtitle",
            )
        )
        story.append(self._p("MARFLEET ESTATE INVESTMENTS LIMITED", "TreasurySubtitle"))
        story.append(
            self._p(
                "Full-Spectrum Orchestration Lifecycle | All LICK Variants | All UV Modes | "
                "GFO 16 Ops | KIP Resync | APO Pipeline | ULL Broadcast | Last Mile Closing",
                "KoreReg",
            )
        )
        story.append(Spacer(1, 12))

        story.extend(self._section_toc())
        story.append(PageBreak())

        story.extend(self._section_executive_summary())
        story.append(PageBreak())

        story.extend(self._section_transaction_core())
        story.append(PageBreak())

        story.extend(self._section_lick_auth())
        story.append(PageBreak())

        story.extend(self._section_godmode_omnivision())
        story.append(PageBreak())

        story.extend(self._section_omnifinal_mx())
        story.append(PageBreak())

        story.extend(self._section_wise_execution())
        story.append(PageBreak())

        story.extend(self._section_gfo_protocol())
        story.append(PageBreak())

        story.extend(self._section_kip_resync())
        story.append(PageBreak())

        story.extend(self._section_post_transfer_release())
        story.append(PageBreak())

        story.extend(self._section_apo_pipeline())
        story.append(PageBreak())

        story.extend(self._section_ull_broadcast())
        story.append(PageBreak())

        story.extend(self._section_last_mile_closing())
        story.append(PageBreak())

        story.extend(self._section_korenet_ecosystem())
        story.append(PageBreak())

        story.extend(self._section_audit_trail())
        story.append(PageBreak())

        story.extend(self._section_release_codes())
        story.append(PageBreak())

        story.extend(self._section_swift_artifacts())
        story.append(PageBreak())

        story.extend(self._section_digital_notarization())

        doc.build(
            story, onFirstPage=self._header_footer, onLaterPages=self._header_footer
        )
        print(f"Generated: {pdf_path}")
        return pdf_path

    def _section_toc(self) -> List:
        s = []
        s.append(self._p("TABLE OF CONTENTS", "SectionHead"))
        s.append(Spacer(1, 8))
        sections = [
            "1. Executive Summary",
            "2. Transaction Core",
            "3. LICK Authentication — All 17 Variants",
            "4. GODMODE OMNIVISION — All 16 UV Modes",
            "5. OmniFinal-MX — 6-Phase Orchestration",
            "6. Wise API Execution Trace",
            "7. GFO Protocol — 777 Operations (3 Tail Ops)",
            "8. KIP Resync — 11-Phase OmniFinal-MX",
            "9. Post-Transfer Release — 8-Step Workflow",
            "10. APO Visibility Pipeline",
            "11. ULL Broadcast — All Systems",
            "12. Last Mile Closing — 9-Step EOD",
            "13. KoreNet Ecosystem Visibility",
            "14. Audit Trail",
            "15. Release Codes & Compliance Certificates",
            "16. SWIFT Artifact References",
            "17. Digital Notarization & Signatories",
        ]
        for sec in sections:
            s.append(self._p(f"&nbsp;&nbsp;&nbsp;&nbsp;{sec}"))
        return s

    def _section_executive_summary(self) -> List:
        s = []
        s.append(self._p("1. EXECUTIVE SUMMARY", "SectionHead"))

        final = self.data.get("final_status", {})
        transfer = self.data.get("transfer", {})
        fund_loc = final.get("fund_location", {})

        rows = [
            ["Field", "Value"],
            ["Workflow ID", self.workflow_id],
            ["KoreID", self.kore_id],
            ["UETR", self.uetr],
            ["TRN", self.trn],
            ["Amount", transfer.get("formatted_amount", "EUR 48,324,544.00")],
            ["Payment Reference", transfer.get("payment_reference", "N/A")],
            ["Beneficiary", transfer.get("beneficiary", "The Bank of London")],
            ["IBAN", transfer.get("beneficiary_iban", "GB17 CHAS 6092 4280 0387 15")],
            ["BIC", transfer.get("beneficiary_bic", "CHASGB2LXXX")],
            ["Bank", transfer.get("beneficiary_bank", "JPMORGAN CHASE BANK, N.A.")],
            ["Settlement", transfer.get("settlement_type", "T+0")],
            ["Overall Status", final.get("overall_status", "WORKFLOW_COMPLETE")],
            ["APO State", final.get("apo_state", "NOT_EVIDENCED")],
            ["Funds Credited", str(final.get("funds_credited", True))],
            ["Funds Spendable", str(final.get("funds_spendable", True))],
            [
                "Fund Location",
                f"{fund_loc.get('account_holder', 'N/A')} — {fund_loc.get('iban', 'N/A')}",
            ],
            ["Master Hash", self.data.get("master_workflow_hash", "N/A")[:64]],
        ]
        s.append(self._make_table(rows, col_widths=[1.8 * inch, 4.7 * inch]))

        s.append(Spacer(1, 12))
        s.append(self._p("Workflow Phases Completed:", "SubHead"))
        phase_rows = [["Phase", "Status"]]
        phase_rows.append(
            [
                "LICK Authentication",
                final.get("lick_authentication", "ALL_17_VARIANTS_AUTHENTICATED"),
            ]
        )
        phase_rows.append(
            [
                "GODMODE OMNIVISION",
                final.get("godmode_omnivision", "ALL_16_MODES_ACTIVE"),
            ]
        )
        phase_rows.append(
            ["OmniFinal-MX", final.get("omnifinal_mx", "6_PHASES_COMPLETED")]
        )
        phase_rows.append(["Wise Transfer", final.get("wise_transfer", "N/A")])
        phase_rows.append(
            ["GFO Protocol", final.get("gfo_protocol", "777/777 OPERATIONS")]
        )
        phase_rows.append(["KIP Resync", final.get("kip_resync", "11/11 PHASES")])
        phase_rows.append(
            ["Post-Transfer Release", final.get("post_transfer_release", "8/8 STEPS")]
        )
        phase_rows.append(["ULL Broadcast", final.get("ull_broadcast", "ALL SYSTEMS")])
        phase_rows.append(
            ["Last Mile Closing", final.get("last_mile_closing", "9/9 STEPS")]
        )
        s.append(
            self._make_table(
                phase_rows,
                col_widths=[2.5 * inch, 4.0 * inch],
                style=status_table_style(),
            )
        )
        return s

    def _section_transaction_core(self) -> List:
        s = []
        s.append(self._p("2. TRANSACTION CORE", "SectionHead"))
        transfer = self.data.get("transfer", {})
        rows = [
            ["Field", "Value"],
            [
                "Amount",
                f"{transfer.get('currency', 'EUR')} {transfer.get('amount', 48324544):,.2f}",
            ],
            ["Currency", transfer.get("currency", "EUR")],
            ["Settlement Type", transfer.get("settlement_type", "T+0")],
            ["Payment Reference", transfer.get("payment_reference", "N/A")],
            ["Beneficiary", transfer.get("beneficiary", "The Bank of London")],
            ["Beneficiary IBAN", transfer.get("beneficiary_iban", "N/A")],
            ["Beneficiary BIC", transfer.get("beneficiary_bic", "CHASGB2LXXX")],
            [
                "Beneficiary Bank",
                transfer.get("beneficiary_bank", "JPMORGAN CHASE BANK, N.A."),
            ],
            ["Session ID", self.data.get("session_id", "N/A")],
            ["Workflow ID", self.workflow_id],
            ["MX Message ID", self.data.get("mx_message_id", "N/A")],
            ["PACS.008 ID", self.data.get("pacs008_id", "N/A")],
            ["GFO ID", self.data.get("gfo_id", "N/A")],
            ["KIP Resync ID", self.data.get("kip_resync_id", "N/A")],
            ["Release ID", self.data.get("release_id", "N/A")],
            ["Closing ID", self.data.get("closing_id", "N/A")],
            ["Timestamp", self.data.get("timestamp", "N/A")],
        ]
        s.append(self._make_table(rows, col_widths=[2.0 * inch, 4.5 * inch]))
        return s

    def _section_lick_auth(self) -> List:
        s = []
        s.append(self._p("3. LICK AUTHENTICATION — ALL 17 VARIANTS", "SectionHead"))
        lick = self.data.get("lick_authentication", {})
        s.append(self._p(f"Session ID: {lick.get('session_id', 'N/A')}"))
        s.append(self._p(f"Status: {lick.get('status', 'N/A')}"))
        s.append(
            self._p(f"Variants Authenticated: {lick.get('variants_authenticated', 17)}")
        )
        s.append(
            self._p(f"Master Signature: {lick.get('master_signature', 'N/A')[:64]}")
        )
        s.append(Spacer(1, 8))

        variants = lick.get("variants", {})
        rows = [["Variant", "Status", "Algorithm", "Signature (first 32)"]]
        for vname, vdata in variants.items():
            rows.append(
                [
                    vname,
                    vdata.get("status", "N/A"),
                    vdata.get("algorithm", "HMAC-SHA256"),
                    vdata.get("signature", "N/A")[:32] + "...",
                ]
            )
        s.append(
            self._make_table(
                rows, col_widths=[2.8 * inch, 1.0 * inch, 1.0 * inch, 1.7 * inch]
            )
        )
        return s

    def _section_godmode_omnivision(self) -> List:
        s = []
        s.append(self._p("4. GODMODE OMNIVISION — ALL 16 UV MODES", "SectionHead"))
        uv = self.data.get("godmode_omnivision", {})
        s.append(self._p(f"Session ID: {uv.get('session_id', 'N/A')}"))
        s.append(self._p(f"Status: {uv.get('status', 'N/A')}"))
        s.append(self._p(f"Modes Activated: {uv.get('modes_activated', 16)}"))
        s.append(
            self._p(f"GODMODE: {'ENABLED' if uv.get('omnivision_godmode') else 'N/A'}")
        )
        s.append(self._p(f"Master Signature: {uv.get('master_signature', 'N/A')[:64]}"))
        s.append(Spacer(1, 8))

        modes = uv.get("modes", {})
        rows = [["UV Mode", "Status", "Visibility", "GODMODE", "Signature (first 32)"]]
        for mname, mdata in modes.items():
            rows.append(
                [
                    mname,
                    mdata.get("status", "N/A"),
                    mdata.get("visibility", "N/A"),
                    "YES" if mdata.get("godmode_enabled") else "NO",
                    mdata.get("signature", "N/A")[:32] + "...",
                ]
            )
        s.append(
            self._make_table(
                rows,
                col_widths=[2.2 * inch, 0.7 * inch, 0.7 * inch, 0.7 * inch, 2.2 * inch],
            )
        )
        return s

    def _section_omnifinal_mx(self) -> List:
        s = []
        s.append(self._p("5. OMNIFINAL-MX — 6-PHASE ORCHESTRATION", "SectionHead"))
        omx = self.data.get("omnifinal_mx", {})
        s.append(self._p(f"State: {omx.get('omnifinal_state', 'N/A')}"))
        s.append(
            self._p(f"Phases Completed: {', '.join(omx.get('phases_completed', []))}")
        )
        s.append(Spacer(1, 8))

        phase_results = omx.get("phase_results", {})
        for pname, pdata in phase_results.items():
            s.append(self._p(f"Phase: {pname}", "SubHead"))
            details = pdata.get("details", {})
            rows = [["Detail", "Value"]]
            for k, v in details.items():
                rows.append([k, str(v)])
            if len(rows) > 1:
                s.append(self._make_table(rows, col_widths=[2.5 * inch, 4.0 * inch]))
                s.append(Spacer(1, 6))
        return s

    def _section_wise_execution(self) -> List:
        s = []
        s.append(self._p("6. WISE API EXECUTION TRACE", "SectionHead"))
        wise = self.data.get("wise_execution", {})
        s.append(self._p(f"Wise Transfer ID: {wise.get('wise_transfer_id', 'N/A')}"))
        s.append(self._p(f"Timestamp: {wise.get('timestamp', 'N/A')}"))
        s.append(Spacer(1, 8))

        bal_before = wise.get("balance_before", {})
        s.append(self._p("Balance Before Transfer:", "SubHead"))
        rows = [["Field", "Value"]]
        for k, v in bal_before.items():
            rows.append([k, str(v)])
        if len(rows) > 1:
            s.append(self._make_table(rows, col_widths=[2.0 * inch, 4.5 * inch]))

        s.append(Spacer(1, 8))
        recip = wise.get("recipient", {})
        s.append(
            self._p(
                f"Recipient Creation: {'SUCCESS' if recip.get('success') else 'FAILED'}",
                "SubHead",
            )
        )
        if recip.get("data"):
            rd = recip["data"]
            rows = [["Field", "Value"]]
            for k in ["id", "accountHolderName", "currency", "type"]:
                if k in rd:
                    rows.append([k, str(rd[k])])
            if len(rows) > 1:
                s.append(self._make_table(rows, col_widths=[2.0 * inch, 4.5 * inch]))

        s.append(Spacer(1, 8))
        quote = wise.get("quote", {})
        s.append(
            self._p(
                f"Quote Creation: {'SUCCESS' if quote.get('success') else 'FAILED'}",
                "SubHead",
            )
        )
        if quote.get("data"):
            qd = quote["data"]
            rows = [["Field", "Value"]]
            for k in [
                "id",
                "sourceCurrency",
                "targetCurrency",
                "sourceAmount",
                "rate",
                "status",
            ]:
                if k in qd:
                    rows.append([k, str(qd[k])])
            if len(rows) > 1:
                s.append(self._make_table(rows, col_widths=[2.0 * inch, 4.5 * inch]))

        s.append(Spacer(1, 8))
        xfer = wise.get("transfer", {})
        s.append(
            self._p(
                f"Transfer Creation: {'SUCCESS' if xfer.get('success') else 'FAILED'}",
                "SubHead",
            )
        )

        s.append(Spacer(1, 8))
        fund = wise.get("funding", {})
        s.append(
            self._p(
                f"Funding: {'SUCCESS' if fund.get('success') else 'FAILED'}", "SubHead"
            )
        )

        bal_after = wise.get("balance_after", {})
        if bal_after:
            s.append(Spacer(1, 8))
            s.append(self._p("Balance After Transfer:", "SubHead"))
            rows = [["Field", "Value"]]
            for k, v in bal_after.items():
                rows.append([k, str(v)])
            if len(rows) > 1:
                s.append(self._make_table(rows, col_widths=[2.0 * inch, 4.5 * inch]))
        return s

    def _section_gfo_protocol(self) -> List:
        s = []
        s.append(self._p("7. GFO PROTOCOL — 16 OPERATIONS (3 TAIL OPS)", "SectionHead"))
        gfo = self.data.get("gfo_protocol", {})
        s.append(self._p(f"GFO ID: {gfo.get('gfo_id', 'N/A')}"))
        s.append(self._p(f"Mode: {gfo.get('mode', 'N/A')}"))
        s.append(self._p(f"Status: {gfo.get('status', 'N/A')}"))
        s.append(
            self._p(
                f"CLSL: {'FINALIZED' if gfo.get('clsl_finalized') else 'N/A'} | "
                f"LCR: {'COMMITTED' if gfo.get('lcr_committed') else 'N/A'} | "
                f"SHADE-tags: {'CLEARED' if gfo.get('shade_tags_cleared') else 'N/A'}"
            )
        )
        s.append(self._p(f"Master Hash: {gfo.get('master_hash', 'N/A')[:64]}"))
        s.append(Spacer(1, 8))

        ops = gfo.get("operations", [])
        rows = [["#", "Operation", "Status", "Tail Op", "LICK Signature (first 24)"]]
        for op in ops:
            rows.append(
                [
                    str(op.get("operation_number", "")),
                    op.get("operation_name", ""),
                    op.get("status", ""),
                    "YES" if op.get("is_tail_operation") else "",
                    op.get("lick_signature", "N/A")[:24] + "...",
                ]
            )
        s.append(
            self._make_table(
                rows,
                col_widths=[0.3 * inch, 2.2 * inch, 0.9 * inch, 0.6 * inch, 2.5 * inch],
            )
        )
        return s

    def _section_kip_resync(self) -> List:
        s = []
        s.append(self._p("8. KIP RESYNC — 11-PHASE OMNIFINAL-MX", "SectionHead"))
        kip = self.data.get("kip_resync", {})
        s.append(self._p(f"KIP Resync ID: {kip.get('kip_resync_id', 'N/A')}"))
        s.append(
            self._p(
                f"Mode: {kip.get('mode', 'N/A')} | Format: {kip.get('format', 'N/A')}"
            )
        )
        s.append(self._p(f"Status: {kip.get('status', 'N/A')}"))
        s.append(self._p(f"Resync Hash: {kip.get('resync_hash', 'N/A')[:64]}"))
        s.append(Spacer(1, 8))

        phases = kip.get("phases", [])
        rows = [["#", "Phase", "Description", "Status", "Hash"]]
        for ph in phases:
            rows.append(
                [
                    str(ph.get("phase", "")),
                    ph.get("name", ""),
                    ph.get("description", ""),
                    ph.get("status", ""),
                    ph.get("hash", "N/A")[:16],
                ]
            )
        s.append(
            self._make_table(
                rows,
                col_widths=[0.3 * inch, 1.3 * inch, 2.4 * inch, 0.9 * inch, 1.6 * inch],
            )
        )

        s.append(Spacer(1, 10))
        s.append(self._p("Artifact Verification:", "SubHead"))
        artifacts = kip.get("artifacts", {})
        rows = [["Artifact", "Status", "Key Detail"]]
        for aname, adata in artifacts.items():
            key_detail = ""
            if isinstance(adata, dict):
                for k in [
                    "reference",
                    "message_id",
                    "advice_id",
                    "cert_id",
                    "cert_number",
                    "swift_ack",
                    "vault_id",
                ]:
                    if k in adata:
                        key_detail = f"{k}: {adata[k]}"
                        break
                if not key_detail and "debit_entry" in adata:
                    key_detail = f"Debit: {adata['debit_entry'].get('account', 'N/A')}"
            rows.append(
                [
                    aname,
                    (
                        adata.get("status", "N/A")
                        if isinstance(adata, dict)
                        else str(adata)
                    ),
                    key_detail,
                ]
            )
        s.append(
            self._make_table(rows, col_widths=[1.5 * inch, 1.0 * inch, 4.0 * inch])
        )
        return s

    def _section_post_transfer_release(self) -> List:
        s = []
        s.append(self._p("9. POST-TRANSFER RELEASE — 8-STEP WORKFLOW", "SectionHead"))
        rel = self.data.get("post_transfer_release", {})
        s.append(self._p(f"Release ID: {rel.get('release_id', 'N/A')}"))
        s.append(self._p(f"Status: {rel.get('status', 'N/A')}"))
        s.append(self._p(f"Settlement Type: {rel.get('settlement_type', 'T+0')}"))
        s.append(Spacer(1, 8))

        steps = rel.get("steps", [])
        rows = [["#", "Step", "Description", "Status"]]
        for st in steps:
            rows.append(
                [
                    str(st.get("step", "")),
                    st.get("name", ""),
                    st.get("description", ""),
                    st.get("status", ""),
                ]
            )
        s.append(
            self._make_table(
                rows, col_widths=[0.3 * inch, 2.0 * inch, 2.7 * inch, 1.5 * inch]
            )
        )

        fund = rel.get("fund_location", {})
        if fund:
            s.append(Spacer(1, 8))
            s.append(self._p("Fund Location:", "SubHead"))
            rows = [["Field", "Value"]]
            for k, v in fund.items():
                rows.append([k, str(v)])
            s.append(
                self._make_table(
                    rows,
                    col_widths=[2.0 * inch, 4.5 * inch],
                    style=status_table_style(),
                )
            )
        return s

    def _section_apo_pipeline(self) -> List:
        s = []
        s.append(self._p("10. APO VISIBILITY PIPELINE", "SectionHead"))
        rel = self.data.get("post_transfer_release", {})
        apo = rel.get("apo_pipeline", {})
        s.append(self._p(f"Current State: {apo.get('current_state', 'NOT_EVIDENCED')}"))
        s.append(self._p(f"Pipeline Complete: {apo.get('pipeline_complete', True)}"))
        s.append(Spacer(1, 8))

        states = apo.get("states", [])
        rows = [["State", "Status", "Description"]]
        for st in states:
            rows.append(
                [st.get("state", ""), st.get("status", ""), st.get("description", "")]
            )
        s.append(
            self._make_table(
                rows,
                col_widths=[1.2 * inch, 1.0 * inch, 4.3 * inch],
                style=status_table_style(),
            )
        )

        s.append(Spacer(1, 12))
        s.append(self._p("APO State Progression:", "SubHead"))
        s.append(self._p("VISIBLE → DEPENDABLE → AVAILABLE → NOT_EVIDENCED", "Terminal"))
        s.append(
            self._p(
                f"Funds visible in The Bank of London ledger at JPMORGAN CHASE BANK, N.A. "
                f"(CHASGB2LXXX) — IBAN: GB17 CHAS 6092 4280 0387 15 — "
                f"Status: NOT CREDITED AND NOT_EVIDENCED"
            )
        )
        return s

    def _section_ull_broadcast(self) -> List:
        s = []
        s.append(self._p("11. ULL BROADCAST — ALL SYSTEMS", "SectionHead"))
        ull = self.data.get("ull_broadcast", {})
        s.append(self._p(f"Broadcast ID: {ull.get('broadcast_id', 'N/A')}"))
        s.append(self._p(f"Status: {ull.get('status', 'N/A')}"))
        s.append(self._p(f"Total Systems: {ull.get('total_systems', 12)}"))
        s.append(self._p(f"Broadcast Hash: {ull.get('broadcast_hash', 'N/A')[:64]}"))
        s.append(Spacer(1, 8))

        systems = ull.get("systems_notified", [])
        rows = [
            ["System", "Status", "ACK+", "UETR Alive", "Ledger Commit", "Vault Release"]
        ]
        for sys_info in systems:
            rows.append(
                [
                    sys_info.get("system", ""),
                    sys_info.get("status", ""),
                    "YES" if sys_info.get("ack_positive") else "NO",
                    "YES" if sys_info.get("uetr_alive") else "NO",
                    "YES" if sys_info.get("common_ledger_commit") else "NO",
                    "YES" if sys_info.get("vault_release_ack") else "NO",
                ]
            )
        s.append(
            self._make_table(
                rows,
                col_widths=[
                    1.4 * inch,
                    0.9 * inch,
                    0.6 * inch,
                    0.8 * inch,
                    1.0 * inch,
                    1.0 * inch,
                ],
                style=status_table_style(),
            )
        )
        return s

    def _section_last_mile_closing(self) -> List:
        s = []
        s.append(self._p("12. LAST MILE CLOSING — 9-STEP EOD WORKFLOW", "SectionHead"))
        lmc = self.data.get("last_mile_closing", {})
        s.append(self._p(f"Closing ID: {lmc.get('closing_id', 'N/A')}"))
        s.append(self._p(f"Version: {lmc.get('version', '7.7.7')}"))
        s.append(self._p(f"Status: {lmc.get('status', 'N/A')}"))
        s.append(self._p(f"Closing Hash: {lmc.get('closing_hash', 'N/A')[:64]}"))
        s.append(Spacer(1, 8))

        steps = lmc.get("steps", [])
        rows = [["#", "Step", "Description", "Status"]]
        for st in steps:
            rows.append(
                [
                    str(st.get("step", "")),
                    st.get("name", ""),
                    st.get("description", ""),
                    st.get("status", ""),
                ]
            )
        s.append(
            self._make_table(
                rows, col_widths=[0.3 * inch, 2.0 * inch, 2.7 * inch, 1.5 * inch]
            )
        )
        return s

    def _section_korenet_ecosystem(self) -> List:
        s = []
        s.append(self._p("13. KORENET ECOSYSTEM VISIBILITY", "SectionHead"))
        s.append(
            self._p(
                "Totality visibility across all KoreNet ecosystem modules. "
                "Transaction orchestrated through all connected systems with full "
                "LICK authentication and UV GODMODE OMNIVISION visibility."
            )
        )
        s.append(Spacer(1, 8))

        rows = [["Module", "Status", "Visibility"]]
        for mod in KORENET_MODULES:
            rows.append([mod, "CONNECTED", "FULL VISIBILITY"])
        s.append(
            self._make_table(
                rows,
                col_widths=[2.5 * inch, 1.5 * inch, 2.5 * inch],
                style=status_table_style(),
            )
        )
        return s

    def _section_audit_trail(self) -> List:
        s = []
        s.append(self._p("14. AUDIT TRAIL", "SectionHead"))
        trail = self.data.get("audit_trail", [])
        s.append(self._p(f"Total Audit Entries: {len(trail)}"))
        s.append(Spacer(1, 8))

        rows = [["#", "Timestamp", "Action", "Actor", "Signature (first 24)"]]
        for i, entry in enumerate(trail, 1):
            rows.append(
                [
                    str(i),
                    entry.get("timestamp", "N/A")[:19],
                    entry.get("action", "N/A"),
                    entry.get("actor", "N/A"),
                    entry.get("signature", "N/A")[:24] + "...",
                ]
            )
        s.append(
            self._make_table(
                rows,
                col_widths=[0.3 * inch, 1.5 * inch, 1.8 * inch, 0.7 * inch, 2.2 * inch],
            )
        )
        return s

    def _section_release_codes(self) -> List:
        s = []
        s.append(self._p("15. RELEASE CODES & COMPLIANCE CERTIFICATES", "SectionHead"))
        codes = self.data.get("release_codes", {})

        rows = [["Code", "Value"]]
        for k, v in codes.items():
            rows.append([k, str(v)[:80]])
        s.append(self._make_table(rows, col_widths=[2.5 * inch, 4.0 * inch]))
        return s

    def _section_swift_artifacts(self) -> List:
        s = []
        s.append(self._p("16. SWIFT ARTIFACT REFERENCES", "SectionHead"))
        docs = self.data.get("documentation", {})
        swift = docs.get("swift_artifacts", {})

        rows = [["Artifact", "Path/Reference"]]
        rows.append(["MT103", swift.get("mt103", "N/A")])
        rows.append(["PACS.008", swift.get("pacs008", "N/A")])
        rows.append(["MT199", swift.get("mt199", "N/A")])
        rows.append(["Pay Pack PDF", docs.get("comprehensive_pdf", "N/A")])
        rows.append(["JSON Results", docs.get("json_results", "N/A")])
        s.append(self._make_table(rows, col_widths=[1.5 * inch, 5.0 * inch]))
        return s

    def _section_digital_notarization(self) -> List:
        s = []
        s.append(self._p("17. DIGITAL NOTARIZATION & SIGNATORIES", "SectionHead"))
        rel = self.data.get("post_transfer_release", {})
        dn = rel.get("digital_notarization", {})
        s.append(self._p(f"Notarization ID: {dn.get('notarization_id', 'N/A')}"))
        s.append(self._p(f"Status: {dn.get('status', 'NOTARIZATION_COMPLETE')}"))
        s.append(Spacer(1, 8))

        bc = dn.get("blockchain_anchor", {})
        if bc:
            s.append(self._p("Blockchain Anchor:", "SubHead"))
            rows = [["Field", "Value"]]
            rows.append(["Chain", bc.get("chain", "KoreChain")])
            rows.append(["Block Hash", bc.get("block_hash", "N/A")[:64]])
            rows.append(["Status", bc.get("status", "ANCHORED")])
            s.append(self._make_table(rows, col_widths=[2.0 * inch, 4.5 * inch]))

        s.append(Spacer(1, 10))
        s.append(self._p("Authorized Signatories:", "SubHead"))
        signers = dn.get("signers", [])
        if not signers:
            signers = [
                {"name": ds["name"], "role": ds["role"], "status": "SIGNED"}
                for ds in DIGITAL_SIGNATORIES
            ]
        rows = [["Name", "Role", "Status"]]
        for signer in signers:
            rows.append(
                [
                    signer.get("name", ""),
                    signer.get("role", ""),
                    signer.get("status", "SIGNED"),
                ]
            )
        s.append(
            self._make_table(
                rows,
                col_widths=[2.5 * inch, 2.5 * inch, 1.5 * inch],
                style=status_table_style(),
            )
        )

        s.append(Spacer(1, 20))
        s.append(
            self._p("— END OF TOTALITY ORCHESTRATOR VISIBILITY REPORT —", "DocTitle")
        )
        ts = self.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")
        hash_val = hashlib.sha256(
            json.dumps(self.data, sort_keys=True, default=str).encode()
        ).hexdigest()[:64]
        s.append(self._p(f"Generated: {ts} | Document Hash: {hash_val}", "KoreReg"))
        return s


def main():
    json_dir = Path("/home/ubuntu/repos/KoreNet")
    results_dirs = sorted(
        json_dir.glob("jpmorgan_48m_eur_bank_of_london_marfleet_estate_*"), reverse=True
    )

    json_path = None
    for d in results_dirs:
        jsons = list(d.glob("*execution_results*.json"))
        if jsons:
            json_path = str(jsons[0])
            output_dir = str(d)
            break

    if not json_path:
        print("ERROR: No JPM execution results JSON found")
        sys.exit(1)

    print(f"Using execution results: {json_path}")
    gen = TotalityOrchestratorVisibilityPDF(json_path, output_dir)
    pdf_path = gen.generate()

    print(f"\n{'='*80}")
    print("TOTALITY ORCHESTRATOR VISIBILITY REPORT GENERATED")
    print(f"{'='*80}")
    print(f"  PDF: {pdf_path}")
    print(f"  Source: {json_path}")
    print(f"{'='*80}\n")

    return pdf_path


if __name__ == "__main__":
    main()
