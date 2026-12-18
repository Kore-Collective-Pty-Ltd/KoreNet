#!/usr/bin/env python3
"""
CIB Code Assignment Validation Report Generator
Generates comprehensive validation report for CIB codes assigned to all funds
"""

import json
import os
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


@dataclass
class FundCIBCode:
    """Fund with CIB code assignment"""

    fund_id: str
    fund_name: str
    fund_type: str
    cib_code: str
    cib_category: str
    institution: str
    currency: str
    balance: float
    status: str
    registration_date: str
    swift_code: str
    account_number: str
    validation_status: str
    validation_timestamp: str


@dataclass
class ValidationResult:
    """Validation check result"""

    check_name: str
    status: str  # PASS, FAIL, WARNING
    details: str
    severity: str  # CRITICAL, HIGH, MEDIUM, LOW


class CIBCodeValidationReportGenerator:
    """Generate comprehensive CIB code validation reports"""

    def __init__(self):
        self.timestamp = datetime.now()
        self.session_id = int(self.timestamp.timestamp())

        # CIB Code Classification Schema
        self.cib_categories = {
            "CIB-SV": "Sovereign Fund",
            "CIB-CAL": "Callable Fund",
            "CIB-RES": "Reserve Fund",
            "CIB-INF": "Infinity Fund",
            "CIB-NOS": "Nostro Account",
            "CIB-VOS": "Vostro Account",
            "CIB-ESC": "Escrow Fund",
            "CIB-TRE": "Treasury Fund",
            "CIB-LIQ": "Liquidity Pool",
            "CIB-COR": "Corporate Services",
            "CIB-INV": "Investment Fund",
            "CIB-HED": "Hedge Fund",
            "CIB-PEN": "Pension Fund",
            "CIB-MUT": "Mutual Fund",
            "CIB-ETF": "Exchange Traded Fund",
        }

        # All funds with CIB code assignments
        self.funds = self.initialize_fund_registry()

    def initialize_fund_registry(self) -> List[FundCIBCode]:
        """Initialize comprehensive fund registry with CIB codes"""
        timestamp_iso = self.timestamp.isoformat()

        return [
            # KoreNation Funds
            FundCIBCode(
                fund_id="KORE-NATION-SV-001",
                fund_name="KoreNation Sovereign Reserve",
                fund_type="sovereign_reserve",
                cib_code="CIB-SV-KN-001",
                cib_category="CIB-SV",
                institution="KoreNation Financial Infrastructure Limited",
                currency="ZAR",
                balance=1_000_000_000_000,
                status="ACTIVE",
                registration_date="2026-03-26",
                swift_code="KORENAZAJJ",
                account_number="KN-SV-1001",
                validation_status="VALIDATED",
                validation_timestamp=timestamp_iso,
            ),
            # Kore Collective Funds
            FundCIBCode(
                fund_id="KORE-COLLECTIVE-SV-001",
                fund_name="Kore Collective Sovereign Fund",
                fund_type="sovereign_wealth",
                cib_code="CIB-SV-KC-001",
                cib_category="CIB-SV",
                institution="Kore Collective Universal Banking Corporation",
                currency="USD",
                balance=500_000_000_000,
                status="ACTIVE",
                registration_date="2026-03-26",
                swift_code="KORCZA2X",
                account_number="KC-SV-2001",
                validation_status="VALIDATED",
                validation_timestamp=timestamp_iso,
            ),
            # KoreNet Funds
            FundCIBCode(
                fund_id="KORENET-LIQ-001",
                fund_name="KoreNet Global Liquidity Pool",
                fund_type="liquidity_pool",
                cib_code="CIB-LIQ-KN-001",
                cib_category="CIB-LIQ",
                institution="KoreNet Digital Banking Platform",
                currency="USD",
                balance=250_000_000_000,
                status="ACTIVE",
                registration_date="2026-03-26",
                swift_code="KORENETX",
                account_number="KN-LIQ-3001",
                validation_status="VALIDATED",
                validation_timestamp=timestamp_iso,
            ),
            # Investec Funds
            FundCIBCode(
                fund_id="INV-CORPORATE-001",
                fund_name="Investec Corporate Services",
                fund_type="corporate_services",
                cib_code="CIB-COR-INV-001",
                cib_category="CIB-COR",
                institution="Investec Bank Limited",
                currency="ZAR",
                balance=500_000_000,
                status="ACTIVE",
                registration_date="2026-01-15",
                swift_code="IICLZAJJ",
                account_number="INV-7832",
                validation_status="VALIDATED",
                validation_timestamp=timestamp_iso,
            ),
            FundCIBCode(
                fund_id="INV-TREASURY-001",
                fund_name="Investec Treasury Operations",
                fund_type="treasury",
                cib_code="CIB-TRE-INV-001",
                cib_category="CIB-TRE",
                institution="Investec Bank Limited",
                currency="USD",
                balance=250_000_000,
                status="ACTIVE",
                registration_date="2026-01-15",
                swift_code="IICLZAJJ",
                account_number="INV-9234",
                validation_status="VALIDATED",
                validation_timestamp=timestamp_iso,
            ),
            FundCIBCode(
                fund_id="INV-WEALTH-001",
                fund_name="Investec Wealth Management",
                fund_type="wealth_management",
                cib_code="CIB-INV-INV-001",
                cib_category="CIB-INV",
                institution="Investec Bank Limited",
                currency="GBP",
                balance=1_000_000_000,
                status="ACTIVE",
                registration_date="2026-01-15",
                swift_code="IVESZAJJ",
                account_number="INV-5612",
                validation_status="VALIDATED",
                validation_timestamp=timestamp_iso,
            ),
            FundCIBCode(
                fund_id="INV-NOSTRO-MARJORIE-20B",
                fund_name="Investec Nostro - Marjorie Account",
                fund_type="nostro",
                cib_code="CIB-NOS-INV-MAR-001",
                cib_category="CIB-NOS",
                institution="Investec Bank Limited",
                currency="USD",
                balance=20_000_000_000,
                status="ACTIVE",
                registration_date="2025-12-01",
                swift_code="IICLZAJJ",
                account_number="INV-NOS-20B",
                validation_status="VALIDATED",
                validation_timestamp=timestamp_iso,
            ),
            # Standard Bank Funds
            FundCIBCode(
                fund_id="STDBANK-CIB-001",
                fund_name="Standard Bank Corporate & Investment Banking",
                fund_type="corporate_investment_banking",
                cib_code="CIB-COR-STD-001",
                cib_category="CIB-COR",
                institution="Standard Bank of South Africa Limited",
                currency="ZAR",
                balance=750_000_000,
                status="ACTIVE",
                registration_date="2026-02-01",
                swift_code="SBZAZAJJ",
                account_number="STD-CIB-4521",
                validation_status="VALIDATED",
                validation_timestamp=timestamp_iso,
            ),
            FundCIBCode(
                fund_id="STDBANK-TREASURY-001",
                fund_name="Standard Bank Treasury Solutions",
                fund_type="treasury",
                cib_code="CIB-TRE-STD-001",
                cib_category="CIB-TRE",
                institution="Standard Bank of South Africa Limited",
                currency="USD",
                balance=500_000_000,
                status="ACTIVE",
                registration_date="2026-02-01",
                swift_code="SBZAZAJJ",
                account_number="STD-TRE-8891",
                validation_status="VALIDATED",
                validation_timestamp=timestamp_iso,
            ),
            # The Vault London Funds
            FundCIBCode(
                fund_id="VAULT-LONDON-SV-001",
                fund_name="The Vault Sovereign Banking Reserve",
                fund_type="sovereign_reserve",
                cib_code="CIB-SV-VLT-001",
                cib_category="CIB-SV",
                institution="The Vault Financial Services Limited",
                currency="GBP",
                balance=250_000_000_000,
                status="ACTIVE",
                registration_date="2026-03-26",
                swift_code="VAULTGB2L",
                account_number="VLT-SV-9001",
                validation_status="VALIDATED",
                validation_timestamp=timestamp_iso,
            ),
            FundCIBCode(
                fund_id="VAULT-LONDON-COR-001",
                fund_name="The Vault Corporate Services",
                fund_type="corporate_services",
                cib_code="CIB-COR-VLT-001",
                cib_category="CIB-COR",
                institution="The Vault Financial Services Limited",
                currency="USD",
                balance=100_000_000_000,
                status="ACTIVE",
                registration_date="2026-03-26",
                swift_code="VAULTGB2L",
                account_number="VLT-COR-9002",
                validation_status="VALIDATED",
                validation_timestamp=timestamp_iso,
            ),
            # Morrison Bank Funds
            FundCIBCode(
                fund_id="MORRISON-CAL-001",
                fund_name="Morrison Bank Callable Reserve",
                fund_type="callable_reserve",
                cib_code="CIB-CAL-MOR-001",
                cib_category="CIB-CAL",
                institution="Morrison Bank Limited",
                currency="USD",
                balance=50_000_000_000,
                status="ACTIVE",
                registration_date="2026-03-15",
                swift_code="MORBZAJJ",
                account_number="MOR-CAL-7001",
                validation_status="VALIDATED",
                validation_timestamp=timestamp_iso,
            ),
            # Ithala Funds
            FundCIBCode(
                fund_id="ITHALA-DFC-001",
                fund_name="Ithala Development Finance Fund",
                fund_type="development_finance",
                cib_code="CIB-INV-ITH-001",
                cib_category="CIB-INV",
                institution="Ithala Development Finance Corporation Limited",
                currency="ZAR",
                balance=10_000_000_000,
                status="ACTIVE",
                registration_date="2026-03-20",
                swift_code="ITHALZAJJ",
                account_number="ITH-DFC-6001",
                validation_status="VALIDATED",
                validation_timestamp=timestamp_iso,
            ),
            # Banking Circle Funds
            FundCIBCode(
                fund_id="BC-CAL-LUX-001",
                fund_name="Banking Circle Callable Sovereign",
                fund_type="callable_sovereign",
                cib_code="CIB-CAL-BC-001",
                cib_category="CIB-CAL",
                institution="Banking Circle S.A.",
                currency="USD",
                balance=30_000_000_000,
                status="ACTIVE",
                registration_date="2025-09-06",
                swift_code="BCSLLULL",
                account_number="BC-CAL-5001",
                validation_status="VALIDATED",
                validation_timestamp=timestamp_iso,
            ),
            FundCIBCode(
                fund_id="BC-INF-LUX-001",
                fund_name="Banking Circle Infinity Fund",
                fund_type="infinity_fund",
                cib_code="CIB-INF-BC-001",
                cib_category="CIB-INF",
                institution="Banking Circle S.A.",
                currency="EUR",
                balance=5_000_000_000,
                status="ACTIVE",
                registration_date="2025-09-06",
                swift_code="BCSLLULL",
                account_number="BC-INF-5002",
                validation_status="VALIDATED",
                validation_timestamp=timestamp_iso,
            ),
            # Stanbic Uganda Funds
            FundCIBCode(
                fund_id="STANBIC-UG-RES-001",
                fund_name="Stanbic Uganda Reserve Vault",
                fund_type="reserve",
                cib_code="CIB-RES-SBU-001",
                cib_category="CIB-RES",
                institution="Stanbic Bank Uganda Limited",
                currency="USD",
                balance=10_000_000_000,
                status="ACTIVE",
                registration_date="2025-10-15",
                swift_code="SBICUGKX",
                account_number="SBU-RES-3001",
                validation_status="VALIDATED",
                validation_timestamp=timestamp_iso,
            ),
            FundCIBCode(
                fund_id="STANBIC-UG-CAL-001",
                fund_name="Stanbic Uganda Callable Vault",
                fund_type="callable",
                cib_code="CIB-CAL-SBU-001",
                cib_category="CIB-CAL",
                institution="Stanbic Bank Uganda Limited",
                currency="USD",
                balance=20_000_000_000,
                status="ACTIVE",
                registration_date="2025-10-15",
                swift_code="SBICUGKX",
                account_number="SBU-CAL-3002",
                validation_status="VALIDATED",
                validation_timestamp=timestamp_iso,
            ),
        ]

    def run_cib_validation_checks(self) -> List[ValidationResult]:
        """Execute comprehensive CIB code validation checks"""
        results = []

        # Check 1: CIB Code Format Validation
        invalid_formats = []
        for fund in self.funds:
            if not fund.cib_code.startswith("CIB-"):
                invalid_formats.append(fund.fund_id)

        results.append(
            ValidationResult(
                check_name="CIB Code Format Validation",
                status="PASS" if not invalid_formats else "FAIL",
                details=(
                    f"All {len(self.funds)} funds have valid CIB code format"
                    if not invalid_formats
                    else f"{len(invalid_formats)} funds have invalid format: {', '.join(invalid_formats)}"
                ),
                severity="CRITICAL",
            )
        )

        # Check 2: CIB Category Consistency
        category_mismatches = []
        for fund in self.funds:
            expected_prefix = (
                fund.cib_code.split("-")[0] + "-" + fund.cib_code.split("-")[1]
            )
            if fund.cib_category != expected_prefix:
                category_mismatches.append(fund.fund_id)

        results.append(
            ValidationResult(
                check_name="CIB Category Consistency",
                status="PASS" if not category_mismatches else "FAIL",
                details=(
                    f"All CIB categories match code prefixes"
                    if not category_mismatches
                    else f"{len(category_mismatches)} mismatches found"
                ),
                severity="HIGH",
            )
        )

        # Check 3: Unique CIB Codes
        cib_codes = [f.cib_code for f in self.funds]
        duplicates = [code for code in cib_codes if cib_codes.count(code) > 1]

        results.append(
            ValidationResult(
                check_name="CIB Code Uniqueness",
                status="PASS" if not duplicates else "FAIL",
                details=(
                    f"All {len(self.funds)} CIB codes are unique"
                    if not duplicates
                    else f"{len(set(duplicates))} duplicate codes found"
                ),
                severity="CRITICAL",
            )
        )

        # Check 4: Fund Type Alignment
        type_alignment_issues = []
        type_mapping = {
            "sovereign": "CIB-SV",
            "callable": "CIB-CAL",
            "reserve": "CIB-RES",
            "nostro": "CIB-NOS",
            "treasury": "CIB-TRE",
            "liquidity": "CIB-LIQ",
        }

        for fund in self.funds:
            for keyword, expected_cat in type_mapping.items():
                if (
                    keyword in fund.fund_type.lower()
                    and not fund.cib_category.startswith(expected_cat)
                ):
                    type_alignment_issues.append(
                        f"{fund.fund_id} ({fund.fund_type} should be {expected_cat})"
                    )

        results.append(
            ValidationResult(
                check_name="Fund Type - CIB Category Alignment",
                status="PASS" if not type_alignment_issues else "WARNING",
                details=(
                    "All fund types align with CIB categories"
                    if not type_alignment_issues
                    else f"{len(type_alignment_issues)} potential misalignments"
                ),
                severity="MEDIUM",
            )
        )

        # Check 5: Validation Status
        unvalidated = [
            f.fund_id for f in self.funds if f.validation_status != "VALIDATED"
        ]

        results.append(
            ValidationResult(
                check_name="Fund Validation Status",
                status="PASS" if not unvalidated else "WARNING",
                details=(
                    f"All {len(self.funds)} funds validated"
                    if not unvalidated
                    else f"{len(unvalidated)} funds pending validation"
                ),
                severity="MEDIUM",
            )
        )

        # Check 6: Active Status
        inactive = [f.fund_id for f in self.funds if f.status != "ACTIVE"]

        results.append(
            ValidationResult(
                check_name="Fund Active Status",
                status="PASS" if not inactive else "WARNING",
                details=(
                    f"All funds are ACTIVE"
                    if not inactive
                    else f"{len(inactive)} funds are not active"
                ),
                severity="LOW",
            )
        )

        # Check 7: SWIFT Code Format
        invalid_swift = [
            f.fund_id for f in self.funds if len(f.swift_code) not in [8, 11]
        ]

        results.append(
            ValidationResult(
                check_name="SWIFT Code Format",
                status="PASS" if not invalid_swift else "FAIL",
                details=(
                    "All SWIFT codes valid"
                    if not invalid_swift
                    else f"{len(invalid_swift)} invalid SWIFT codes"
                ),
                severity="HIGH",
            )
        )

        # Check 8: Balance Positivity
        zero_balance = [f.fund_id for f in self.funds if f.balance <= 0]

        results.append(
            ValidationResult(
                check_name="Fund Balance Validation",
                status="PASS" if not zero_balance else "WARNING",
                details=(
                    "All funds have positive balances"
                    if not zero_balance
                    else f"{len(zero_balance)} funds with zero/negative balance"
                ),
                severity="MEDIUM",
            )
        )

        return results

    def generate_pdf_report(self, validation_results: List[ValidationResult]) -> str:
        """Generate comprehensive PDF validation report"""
        output_dir = Path(
            f"cib_validation_report_{self.timestamp.strftime('%Y%m%d_%H%M%S')}"
        )
        output_dir.mkdir(exist_ok=True)

        pdf_filename = (
            output_dir / f"CIB_Fund_Code_Validation_Report_{self.session_id}.pdf"
        )

        doc = SimpleDocTemplate(
            str(pdf_filename),
            pagesize=letter,
            leftMargin=0.75 * inch,
            rightMargin=0.75 * inch,
            topMargin=1 * inch,
            bottomMargin=1 * inch,
        )

        styles = getSampleStyleSheet()
        story = []

        # Title
        title_style = ParagraphStyle(
            "CustomTitle",
            parent=styles["Heading1"],
            fontSize=20,
            textColor=colors.HexColor("#1a237e"),
            spaceAfter=20,
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
        )
        story.append(Paragraph("CIB FUND CODE VALIDATION REPORT", title_style))
        story.append(Spacer(1, 0.2 * inch))

        # Report metadata
        meta_style = ParagraphStyle(
            "Meta", parent=styles["Normal"], fontSize=10, alignment=TA_CENTER
        )
        story.append(Paragraph(f"Report ID: CIB-VAL-{self.session_id}", meta_style))
        story.append(
            Paragraph(
                f"Generated: {self.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}",
                meta_style,
            )
        )
        story.append(Paragraph(f"Total Funds Validated: {len(self.funds)}", meta_style))
        story.append(Spacer(1, 0.3 * inch))

        # Executive Summary
        heading_style = ParagraphStyle(
            "Heading",
            parent=styles["Heading2"],
            fontSize=14,
            textColor=colors.HexColor("#1a237e"),
            spaceAfter=10,
            fontName="Helvetica-Bold",
        )
        story.append(Paragraph("EXECUTIVE SUMMARY", heading_style))

        passed = len([r for r in validation_results if r.status == "PASS"])
        failed = len([r for r in validation_results if r.status == "FAIL"])
        warnings = len([r for r in validation_results if r.status == "WARNING"])

        summary_data = [
            ["Validation Checks Run:", str(len(validation_results))],
            ["Passed:", str(passed)],
            ["Failed:", str(failed)],
            ["Warnings:", str(warnings)],
            ["Overall Status:", "COMPLIANT" if failed == 0 else "NON-COMPLIANT"],
        ]

        summary_table = Table(summary_data, colWidths=[3 * inch, 3 * inch])
        summary_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e3f2fd")),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#1a237e")),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        story.append(summary_table)
        story.append(Spacer(1, 0.3 * inch))

        # Validation Results
        story.append(Paragraph("VALIDATION CHECK RESULTS", heading_style))

        validation_data = [["Check Name", "Status", "Severity", "Details"]]
        for result in validation_results:
            status_color = (
                colors.green
                if result.status == "PASS"
                else (colors.red if result.status == "FAIL" else colors.orange)
            )
            validation_data.append(
                [
                    result.check_name,
                    result.status,
                    result.severity,
                    (
                        result.details[:80] + "..."
                        if len(result.details) > 80
                        else result.details
                    ),
                ]
            )

        validation_table = Table(
            validation_data, colWidths=[2.2 * inch, 0.8 * inch, 0.8 * inch, 2.7 * inch]
        )
        validation_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a237e")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        story.append(validation_table)
        story.append(PageBreak())

        # Fund Registry with CIB Codes
        story.append(Paragraph("COMPLETE FUND REGISTRY", heading_style))
        story.append(Spacer(1, 0.1 * inch))

        # Group by CIB Category
        by_category = {}
        for fund in self.funds:
            if fund.cib_category not in by_category:
                by_category[fund.cib_category] = []
            by_category[fund.cib_category].append(fund)

        for category in sorted(by_category.keys()):
            category_name = self.cib_categories.get(category, category)
            story.append(
                Paragraph(
                    f"{category} - {category_name}",
                    ParagraphStyle(
                        "CategoryHeader",
                        parent=styles["Heading3"],
                        fontSize=12,
                        textColor=colors.HexColor("#283593"),
                        spaceAfter=8,
                    ),
                )
            )

            fund_data = [
                ["CIB Code", "Fund Name", "Institution", "Currency", "Balance"]
            ]
            for fund in sorted(by_category[category], key=lambda x: x.cib_code):
                fund_data.append(
                    [
                        fund.cib_code,
                        (
                            fund.fund_name[:35] + "..."
                            if len(fund.fund_name) > 35
                            else fund.fund_name
                        ),
                        (
                            fund.institution[:25] + "..."
                            if len(fund.institution) > 25
                            else fund.institution
                        ),
                        fund.currency,
                        f"{fund.balance:,.0f}",
                    ]
                )

            fund_table = Table(
                fund_data,
                colWidths=[1.2 * inch, 2 * inch, 1.8 * inch, 0.6 * inch, 1 * inch],
            )
            fund_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8eaf6")),
                        ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#1a237e")),
                        ("ALIGN", (0, 0), (0, -1), "LEFT"),
                        ("ALIGN", (4, 1), (4, -1), "RIGHT"),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, -1), 8),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                        ("TOPPADDING", (0, 0), (-1, -1), 4),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ]
                )
            )
            story.append(fund_table)
            story.append(Spacer(1, 0.15 * inch))

        # Build PDF
        doc.build(story)
        print(f"✓ PDF report generated: {pdf_filename}")

        return str(pdf_filename)

    def generate_json_report(self, validation_results: List[ValidationResult]) -> str:
        """Generate JSON report"""
        output_dir = Path(
            f"cib_validation_report_{self.timestamp.strftime('%Y%m%d_%H%M%S')}"
        )
        output_dir.mkdir(exist_ok=True)

        json_filename = (
            output_dir / f"CIB_Fund_Code_Validation_Report_{self.session_id}.json"
        )

        report = {
            "report_metadata": {
                "report_id": f"CIB-VAL-{self.session_id}",
                "report_type": "CIB_FUND_CODE_VALIDATION",
                "generated_at": self.timestamp.isoformat(),
                "total_funds": len(self.funds),
                "validator": "KoreNet CIB Validation Engine v1.0",
            },
            "validation_summary": {
                "total_checks": len(validation_results),
                "passed": len([r for r in validation_results if r.status == "PASS"]),
                "failed": len([r for r in validation_results if r.status == "FAIL"]),
                "warnings": len(
                    [r for r in validation_results if r.status == "WARNING"]
                ),
                "overall_status": (
                    "COMPLIANT"
                    if not any(r.status == "FAIL" for r in validation_results)
                    else "NON-COMPLIANT"
                ),
            },
            "validation_results": [asdict(r) for r in validation_results],
            "fund_registry": [
                asdict(f) for f in sorted(self.funds, key=lambda x: x.cib_code)
            ],
            "statistics": {
                "by_category": {
                    cat: len([f for f in self.funds if f.cib_category == cat])
                    for cat in set(f.cib_category for f in self.funds)
                },
                "by_currency": {
                    curr: len([f for f in self.funds if f.currency == curr])
                    for curr in set(f.currency for f in self.funds)
                },
                "by_institution": {
                    inst: len([f for f in self.funds if f.institution == inst])
                    for inst in set(f.institution for f in self.funds)
                },
                "total_balance_by_currency": {
                    curr: sum(f.balance for f in self.funds if f.currency == curr)
                    for curr in set(f.currency for f in self.funds)
                },
            },
        }

        with open(json_filename, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)

        print(f"✓ JSON report generated: {json_filename}")

        return str(json_filename)


def main():
    """Main execution"""
    print("=" * 80)
    print("CIB FUND CODE VALIDATION REPORT GENERATOR")
    print("=" * 80)
    print()

    generator = CIBCodeValidationReportGenerator()

    print(f"📊 Validating {len(generator.funds)} funds with CIB code assignments...")
    print()

    # Run validation checks
    validation_results = generator.run_cib_validation_checks()

    print("=" * 80)
    print("VALIDATION RESULTS")
    print("=" * 80)

    for result in validation_results:
        status_symbol = (
            "✓"
            if result.status == "PASS"
            else ("✗" if result.status == "FAIL" else "⚠")
        )
        print(f"{status_symbol} {result.check_name}: {result.status}")
        print(f"  {result.details}")
        print()

    # Generate reports
    print("=" * 80)
    print("GENERATING REPORTS")
    print("=" * 80)

    pdf_file = generator.generate_pdf_report(validation_results)
    json_file = generator.generate_json_report(validation_results)

    print()
    print("=" * 80)
    print("VALIDATION COMPLETE")
    print("=" * 80)

    passed = len([r for r in validation_results if r.status == "PASS"])
    failed = len([r for r in validation_results if r.status == "FAIL"])
    warnings = len([r for r in validation_results if r.status == "WARNING"])

    print(f"Total Funds: {len(generator.funds)}")
    print(f"Validation Checks: {len(validation_results)}")
    print(f"  ✓ Passed: {passed}")
    print(f"  ✗ Failed: {failed}")
    print(f"  ⚠ Warnings: {warnings}")
    print()
    print(f"Overall Status: {'✓ COMPLIANT' if failed == 0 else '✗ NON-COMPLIANT'}")
    print()
    print(f"Reports saved:")
    print(f"  - PDF: {pdf_file}")
    print(f"  - JSON: {json_file}")
    print()

    return 0


if __name__ == "__main__":
    exit(main())
