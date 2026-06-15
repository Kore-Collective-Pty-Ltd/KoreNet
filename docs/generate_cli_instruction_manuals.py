#!/usr/bin/env python3
"""
Generate comprehensive PDF instruction manuals for SentinelCLI and LICKCLI tools.
Based on existing KoreNet PDF generation patterns.
"""

import os
import sys
from datetime import datetime
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
from reportlab.pdfgen import canvas


class CLIManualGenerator:
    def __init__(self):
        self.styles = getSampleStyleSheet()
        self.setup_custom_styles()

    def setup_custom_styles(self):
        """Setup custom styles following KoreNet branding patterns"""
        self.styles.add(
            ParagraphStyle(
                name="KoreTitle",
                parent=self.styles["Title"],
                fontSize=24,
                spaceAfter=30,
                textColor=colors.HexColor("#1a365d"),
                alignment=TA_CENTER,
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="KoreHeading1",
                parent=self.styles["Heading1"],
                fontSize=18,
                spaceAfter=12,
                textColor=colors.HexColor("#2d3748"),
                borderWidth=1,
                borderColor=colors.HexColor("#e2e8f0"),
                borderPadding=8,
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="KoreHeading2",
                parent=self.styles["Heading2"],
                fontSize=14,
                spaceAfter=8,
                textColor=colors.HexColor("#4a5568"),
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="CodeBlock",
                parent=self.styles["Code"],
                fontSize=10,
                fontName="Courier",
                backgroundColor=colors.HexColor("#f7fafc"),
                borderWidth=1,
                borderColor=colors.HexColor("#e2e8f0"),
                borderPadding=8,
                leftIndent=20,
                rightIndent=20,
            )
        )

    def create_header_footer(self, canvas, doc):
        """Create header and footer for each page"""
        canvas.saveState()

        canvas.setFont("Helvetica-Bold", 12)
        canvas.setFillColor(colors.HexColor("#1a365d"))
        canvas.drawString(50, letter[1] - 50, "KoreNet CLI Tools - Instruction Manual")
        canvas.drawString(
            letter[0] - 150,
            letter[1] - 50,
            f"Generated: {datetime.now().strftime('%Y-%m-%d')}",
        )

        canvas.setFont("Helvetica", 10)
        canvas.setFillColor(colors.HexColor("#718096"))
        canvas.drawString(50, 30, "© 2024 Kore Collective Pty Ltd - Confidential")
        canvas.drawString(letter[0] - 100, 30, f"Page {doc.page}")

        canvas.restoreState()

    def generate_sentinel_manual(self, output_path):
        """Generate SentinelCLI instruction manual"""
        doc = SimpleDocTemplate(
            output_path,
            pagesize=letter,
            rightMargin=72,
            leftMargin=72,
            topMargin=72,
            bottomMargin=72,
        )

        story = []

        story.append(Paragraph("SentinelCLI", self.styles["KoreTitle"]))
        story.append(
            Paragraph("Windows Command Line Interface", self.styles["Heading1"])
        )
        story.append(Spacer(1, 0.5 * inch))
        story.append(
            Paragraph("Comprehensive Instruction Manual", self.styles["Heading2"])
        )
        story.append(Spacer(1, 1 * inch))

        story.append(Paragraph("Overview", self.styles["KoreHeading1"]))
        story.append(
            Paragraph(
                "SentinelCLI is a powerful command-line interface tool designed for monitoring, "
                "managing, and securing KoreNet infrastructure operations. It provides comprehensive "
                "capabilities for system monitoring, vault operations, compliance checks, and LICK "
                "authentication signature generation.",
                self.styles["Normal"],
            )
        )
        story.append(Spacer(1, 0.3 * inch))

        story.append(Paragraph("Installation & Setup", self.styles["KoreHeading1"]))
        story.append(
            Paragraph(
                "SentinelCLI is distributed as a self-contained Windows executable that requires "
                "no additional runtime dependencies. Simply download sentinel.exe and place it in "
                "your desired directory or add it to your system PATH for global access.",
                self.styles["Normal"],
            )
        )
        story.append(Spacer(1, 0.2 * inch))

        story.append(Paragraph("System Requirements:", self.styles["KoreHeading2"]))
        requirements_data = [
            ["Operating System", "Windows 10/11 (x64)"],
            ["Memory", "Minimum 512 MB RAM"],
            ["Disk Space", "Minimum 50 MB available"],
            ["Network", "Internet connection for KoreNet API access"],
            ["Permissions", "Administrator privileges for some operations"],
        ]

        requirements_table = Table(requirements_data, colWidths=[2 * inch, 3 * inch])
        requirements_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#2d3748")),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 12),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.white),
                    ("GRID", (0, 0), (-1, -1), 1, colors.HexColor("#cbd5e0")),
                ]
            )
        )
        story.append(requirements_table)
        story.append(Spacer(1, 0.3 * inch))

        story.append(Paragraph("Command Reference", self.styles["KoreHeading1"]))

        story.append(Paragraph("Getting Help", self.styles["KoreHeading2"]))
        story.append(Paragraph("sentinel.exe --help", self.styles["CodeBlock"]))
        story.append(
            Paragraph(
                "Displays comprehensive help information including all available commands, "
                "options, and usage examples.",
                self.styles["Normal"],
            )
        )
        story.append(Spacer(1, 0.2 * inch))

        story.append(Paragraph("System Status", self.styles["KoreHeading2"]))
        story.append(Paragraph("sentinel.exe status", self.styles["CodeBlock"]))
        story.append(
            Paragraph(
                "Checks and displays the current status of KoreNet infrastructure components, "
                "including API connectivity, service health, and system metrics.",
                self.styles["Normal"],
            )
        )
        story.append(Spacer(1, 0.2 * inch))

        story.append(Paragraph("Vault Monitoring", self.styles["KoreHeading2"]))
        story.append(
            Paragraph(
                'sentinel.exe monitor --vault-name "VaultName"',
                self.styles["CodeBlock"],
            )
        )
        story.append(
            Paragraph(
                "Continuously monitors specified vault operations, displaying real-time "
                "transaction data, compliance status, and operational metrics.",
                self.styles["Normal"],
            )
        )
        story.append(Spacer(1, 0.2 * inch))

        story.append(Paragraph("Compliance Triggers", self.styles["KoreHeading2"]))
        story.append(
            Paragraph(
                "sentinel.exe trigger --type compliance", self.styles["CodeBlock"]
            )
        )
        story.append(
            Paragraph(
                "Initiates compliance verification processes, regulatory checks, and "
                "audit trail generation for specified operations.",
                self.styles["Normal"],
            )
        )
        story.append(Spacer(1, 0.2 * inch))

        story.append(Paragraph("LICK Authentication", self.styles["KoreHeading2"]))
        story.append(
            Paragraph(
                'sentinel.exe sign --data "message" --key-id "key-identifier"',
                self.styles["CodeBlock"],
            )
        )
        story.append(
            Paragraph(
                "Generates LICK authentication signatures for secure API communications "
                "and transaction verification using specified cryptographic keys.",
                self.styles["Normal"],
            )
        )

        story.append(PageBreak())

        story.append(Paragraph("Advanced Usage Examples", self.styles["KoreHeading1"]))

        story.append(Paragraph("Batch Monitoring", self.styles["KoreHeading2"]))
        story.append(
            Paragraph(
                'sentinel.exe monitor --vault-name "Vault1" --vault-name "Vault2" --interval 30',
                self.styles["CodeBlock"],
            )
        )
        story.append(
            Paragraph(
                "Monitor multiple vaults simultaneously with custom polling intervals.",
                self.styles["Normal"],
            )
        )
        story.append(Spacer(1, 0.2 * inch))

        story.append(Paragraph("Configuration Management", self.styles["KoreHeading2"]))
        story.append(
            Paragraph(
                'sentinel.exe config --api-endpoint "https://api.korenet.cloud" --timeout 30',
                self.styles["CodeBlock"],
            )
        )
        story.append(
            Paragraph(
                "Configure API endpoints, timeouts, and authentication parameters.",
                self.styles["Normal"],
            )
        )
        story.append(Spacer(1, 0.2 * inch))

        story.append(Paragraph("Troubleshooting", self.styles["KoreHeading1"]))
        story.append(
            Paragraph("Common issues and their solutions:", self.styles["Normal"])
        )

        troubleshooting_data = [
            ["Issue", "Solution"],
            [
                "Connection timeout",
                "Check network connectivity and API endpoint configuration",
            ],
            ["Authentication failed", "Verify LICK key configuration and permissions"],
            ["Permission denied", "Run as administrator or check file permissions"],
            ["Command not found", "Ensure sentinel.exe is in PATH or use full path"],
        ]

        troubleshooting_table = Table(
            troubleshooting_data, colWidths=[2.5 * inch, 3.5 * inch]
        )
        troubleshooting_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#fed7d7")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#742a2a")),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 12),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.white),
                    ("GRID", (0, 0), (-1, -1), 1, colors.HexColor("#feb2b2")),
                ]
            )
        )
        story.append(troubleshooting_table)

        doc.build(
            story,
            onFirstPage=self.create_header_footer,
            onLaterPages=self.create_header_footer,
        )
        print(f"SentinelCLI manual generated: {output_path}")

    def generate_lick_manual(self, output_path):
        """Generate LICKCLI instruction manual"""
        doc = SimpleDocTemplate(
            output_path,
            pagesize=letter,
            rightMargin=72,
            leftMargin=72,
            topMargin=72,
            bottomMargin=72,
        )

        story = []

        story.append(Paragraph("LICKCLI", self.styles["KoreTitle"]))
        story.append(
            Paragraph("LICK Authentication & Key Management", self.styles["Heading1"])
        )
        story.append(Spacer(1, 0.5 * inch))
        story.append(
            Paragraph("Comprehensive Instruction Manual", self.styles["Heading2"])
        )
        story.append(Spacer(1, 1 * inch))

        story.append(Paragraph("Overview", self.styles["KoreHeading1"]))
        story.append(
            Paragraph(
                "LICKCLI is a specialized command-line interface for comprehensive LICK "
                "(Lightweight Identity & Cryptographic Key) authentication and key management. "
                "It provides advanced cryptographic operations, Azure Key Vault integration, "
                "dual signature generation, and authentication envelope creation for secure "
                "KoreNet operations.",
                self.styles["Normal"],
            )
        )
        story.append(Spacer(1, 0.3 * inch))

        story.append(Paragraph("Key Features", self.styles["KoreHeading1"]))
        features_data = [
            ["Feature", "Description"],
            ["Key Management", "Create, list, rotate, and manage cryptographic keys"],
            [
                "Multiple Algorithms",
                "Support for HMACSHA512 and RS256 signature algorithms",
            ],
            [
                "Azure Integration",
                "Seamless Azure Key Vault integration for enterprise security",
            ],
            [
                "Dual Signatures",
                "BWM + BENJII dual signature generation for enhanced security",
            ],
            ["LICK Envelopes", "Authentication envelope creation for API requests"],
            ["Key Rotation", "Automated key lifecycle management and rotation"],
        ]

        features_table = Table(features_data, colWidths=[2 * inch, 4 * inch])
        features_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e6fffa")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#234e52")),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 12),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.white),
                    ("GRID", (0, 0), (-1, -1), 1, colors.HexColor("#81e6d9")),
                ]
            )
        )
        story.append(features_table)
        story.append(Spacer(1, 0.3 * inch))

        story.append(Paragraph("Installation & Setup", self.styles["KoreHeading1"]))
        story.append(
            Paragraph(
                "LICKCLI is distributed as a self-contained Windows executable with all "
                "dependencies included. No additional runtime or library installations required.",
                self.styles["Normal"],
            )
        )
        story.append(Spacer(1, 0.2 * inch))

        story.append(Paragraph("Command Reference", self.styles["KoreHeading1"]))

        story.append(Paragraph("Getting Help", self.styles["KoreHeading2"]))
        story.append(Paragraph("lick.exe --help", self.styles["CodeBlock"]))
        story.append(
            Paragraph(
                "Displays comprehensive help information for all available commands and options.",
                self.styles["Normal"],
            )
        )
        story.append(Spacer(1, 0.2 * inch))

        story.append(Paragraph("Key Management", self.styles["KoreHeading2"]))

        story.append(Paragraph("Create New Key:", self.styles["Normal"]))
        story.append(
            Paragraph(
                'lick.exe create-key --key-id "my-key" --algorithm HMACSHA512',
                self.styles["CodeBlock"],
            )
        )
        story.append(Spacer(1, 0.1 * inch))

        story.append(Paragraph("List Available Keys:", self.styles["Normal"]))
        story.append(Paragraph("lick.exe list-keys", self.styles["CodeBlock"]))
        story.append(Spacer(1, 0.1 * inch))

        story.append(Paragraph("Rotate Existing Key:", self.styles["Normal"]))
        story.append(
            Paragraph('lick.exe rotate-key --key-id "my-key"', self.styles["CodeBlock"])
        )
        story.append(Spacer(1, 0.2 * inch))

        story.append(Paragraph("Signature Operations", self.styles["KoreHeading2"]))

        story.append(Paragraph("HMACSHA512 Signature:", self.styles["Normal"]))
        story.append(
            Paragraph(
                'lick.exe sign --data "test message" --key-id "my-key" --algorithm HMACSHA512',
                self.styles["CodeBlock"],
            )
        )
        story.append(Spacer(1, 0.1 * inch))

        story.append(Paragraph("RS256 (RSA) Signature:", self.styles["Normal"]))
        story.append(
            Paragraph(
                'lick.exe sign --data "test message" --key-id "rsa-key" --algorithm RS256',
                self.styles["CodeBlock"],
            )
        )
        story.append(Spacer(1, 0.1 * inch))

        story.append(Paragraph("Verify Signature:", self.styles["Normal"]))
        story.append(
            Paragraph(
                'lick.exe verify --data "test message" --signature "base64signature" --key-id "my-key"',
                self.styles["CodeBlock"],
            )
        )
        story.append(Spacer(1, 0.2 * inch))

        story.append(Paragraph("Advanced Operations", self.styles["KoreHeading2"]))

        story.append(
            Paragraph(
                "Dual Signature Generation (BWM + BENJII):", self.styles["Normal"]
            )
        )
        story.append(
            Paragraph(
                'lick.exe dual-sign --data "transfer data" --bwm-key "bwm-key-id" --benjii-key "benjii-key-id"',
                self.styles["CodeBlock"],
            )
        )
        story.append(Spacer(1, 0.1 * inch))

        story.append(Paragraph("LICK Authentication Envelope:", self.styles["Normal"]))
        story.append(
            Paragraph(
                'lick.exe create-envelope --payload "api-request-data" --key-id "auth-key"',
                self.styles["CodeBlock"],
            )
        )
        story.append(Spacer(1, 0.2 * inch))

        story.append(PageBreak())

        story.append(
            Paragraph("Azure Key Vault Integration", self.styles["KoreHeading1"])
        )
        story.append(
            Paragraph(
                "LICKCLI seamlessly integrates with Azure Key Vault for enterprise-grade "
                "key management and security. Configure your Azure credentials and vault "
                "settings for production-ready key operations.",
                self.styles["Normal"],
            )
        )
        story.append(Spacer(1, 0.2 * inch))

        story.append(Paragraph("Configuration:", self.styles["KoreHeading2"]))
        story.append(
            Paragraph(
                'lick.exe config --azure-vault "https://myvault.vault.azure.net/" --tenant-id "tenant-id"',
                self.styles["CodeBlock"],
            )
        )
        story.append(Spacer(1, 0.2 * inch))

        story.append(Paragraph("Security Best Practices", self.styles["KoreHeading1"]))

        best_practices = [
            "Always use unique key identifiers for different applications and environments",
            "Implement regular key rotation schedules (recommended: every 90 days)",
            "Store Azure credentials securely using environment variables or secure vaults",
            "Use dual signatures for high-value transactions and critical operations",
            "Regularly audit key usage and access patterns",
            "Implement proper access controls and permissions for key operations",
            "Monitor and log all cryptographic operations for compliance and security",
        ]

        for i, practice in enumerate(best_practices, 1):
            story.append(Paragraph(f"{i}. {practice}", self.styles["Normal"]))
            story.append(Spacer(1, 0.1 * inch))

        story.append(Spacer(1, 0.2 * inch))

        story.append(
            Paragraph("Error Handling & Troubleshooting", self.styles["KoreHeading1"])
        )

        error_data = [
            ["Error Type", "Common Causes", "Solutions"],
            [
                "Key Not Found",
                "Invalid key ID or key deleted",
                "Verify key ID and check key vault",
            ],
            [
                "Authentication Failed",
                "Invalid Azure credentials",
                "Check tenant ID and credentials",
            ],
            [
                "Signature Verification Failed",
                "Data tampering or wrong key",
                "Verify data integrity and key",
            ],
            [
                "Network Timeout",
                "Azure connectivity issues",
                "Check network and Azure status",
            ],
            [
                "Permission Denied",
                "Insufficient Azure permissions",
                "Verify Key Vault access policies",
            ],
        ]

        error_table = Table(error_data, colWidths=[1.8 * inch, 2.1 * inch, 2.1 * inch])
        error_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#fef5e7")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#744210")),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.white),
                    ("GRID", (0, 0), (-1, -1), 1, colors.HexColor("#f6e05e")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        story.append(error_table)

        doc.build(
            story,
            onFirstPage=self.create_header_footer,
            onLaterPages=self.create_header_footer,
        )
        print(f"LICKCLI manual generated: {output_path}")


def main():
    """Generate both CLI instruction manuals"""
    generator = CLIManualGenerator()

    output_dir = "/home/ubuntu/cli_manuals"
    os.makedirs(output_dir, exist_ok=True)

    sentinel_path = os.path.join(output_dir, "SentinelCLI_Instruction_Manual.pdf")
    lick_path = os.path.join(output_dir, "LICKCLI_Instruction_Manual.pdf")

    generator.generate_sentinel_manual(sentinel_path)
    generator.generate_lick_manual(lick_path)

    print(f"\nInstruction manuals generated successfully:")
    print(f"- SentinelCLI: {sentinel_path}")
    print(f"- LICKCLI: {lick_path}")


if __name__ == "__main__":
    main()
