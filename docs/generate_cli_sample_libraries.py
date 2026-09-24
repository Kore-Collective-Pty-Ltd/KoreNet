#!/usr/bin/env python3
"""
Generate comprehensive sample libraries and code examples for SentinelCLI and LICKCLI tools.
Based on existing KoreNet patterns and real-world usage scenarios.
"""

import os
import json
from datetime import datetime
from reportlab.lib.pagesizes import letter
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
from reportlab.lib.enums import TA_CENTER, TA_LEFT


class CLISampleLibraryGenerator:
    def __init__(self):
        self.styles = getSampleStyleSheet()
        self.setup_custom_styles()

    def setup_custom_styles(self):
        """Setup custom styles for sample library documentation"""
        self.styles.add(
            ParagraphStyle(
                name="SampleTitle",
                parent=self.styles["Title"],
                fontSize=20,
                spaceAfter=20,
                textColor=colors.HexColor("#2b6cb0"),
                alignment=TA_CENTER,
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="SampleHeading",
                parent=self.styles["Heading1"],
                fontSize=16,
                spaceAfter=10,
                textColor=colors.HexColor("#2d3748"),
                borderWidth=1,
                borderColor=colors.HexColor("#bee3f8"),
                borderPadding=6,
            )
        )

        self.styles.add(
            ParagraphStyle(
                name="CodeSample",
                parent=self.styles["Code"],
                fontSize=9,
                fontName="Courier",
                backgroundColor=colors.HexColor("#f0fff4"),
                borderWidth=1,
                borderColor=colors.HexColor("#9ae6b4"),
                borderPadding=10,
                leftIndent=15,
                rightIndent=15,
            )
        )

    def create_sample_scripts(self):
        """Create sample script files for both CLI tools"""
        scripts_dir = "/home/ubuntu/cli_samples"
        os.makedirs(scripts_dir, exist_ok=True)

        self.create_sentinel_batch_scripts(scripts_dir)

        self.create_lick_sample_scripts(scripts_dir)

        self.create_powershell_scripts(scripts_dir)

        self.create_config_files(scripts_dir)

        return scripts_dir

    def create_sentinel_batch_scripts(self, scripts_dir):
        """Create SentinelCLI batch script samples"""

        monitor_script = """@echo off
REM SentinelCLI Basic Monitoring Script
REM Monitors multiple vaults and generates status reports

echo Starting KoreNet Vault Monitoring...
echo.

REM Check system status first
echo Checking system status...
sentinel.exe status
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: System status check failed
    exit /b 1
)

REM Monitor primary vaults
echo.
echo Monitoring primary vaults...
sentinel.exe monitor --vault-name "BSUKI_wise" --interval 30 --output-format json > vault_status_bsuki.json
sentinel.exe monitor --vault-name "Treasury_Main" --interval 30 --output-format json > vault_status_treasury.json

REM Generate compliance report
echo.
echo Generating compliance report...
sentinel.exe trigger --type compliance --vault-name "BSUKI_wise" --output-file compliance_report.json

REM Sign the monitoring report
echo.
echo Signing monitoring report...
sentinel.exe sign --data "Monitoring completed at %date% %time%" --key-id "monitoring-key" --output-file monitoring_signature.txt

echo.
echo Monitoring cycle completed successfully!
echo Reports generated:
echo - vault_status_bsuki.json
echo - vault_status_treasury.json  
echo - compliance_report.json
echo - monitoring_signature.txt
"""

        with open(os.path.join(scripts_dir, "sentinel_monitor_vaults.bat"), "w") as f:
            f.write(monitor_script)

        compliance_script = """@echo off
REM SentinelCLI Advanced Compliance Monitoring
REM Performs comprehensive compliance checks and generates audit trails

setlocal enabledelayedexpansion

echo KoreNet Advanced Compliance Monitoring
echo =====================================
echo.

REM Set configuration
set VAULT_LIST=BSUKI_wise Treasury_Main Sasfin_Dissolution
set COMPLIANCE_TYPES=regulatory aml kyc sanctions
set OUTPUT_DIR=compliance_reports_%date:~-4,4%%date:~-10,2%%date:~-7,2%

REM Create output directory
mkdir %OUTPUT_DIR% 2>nul

echo Starting compliance checks for %date% %time%
echo.

REM Loop through vaults
for %%v in (%VAULT_LIST%) do (
    echo Processing vault: %%v
    
    REM Check vault status
    sentinel.exe status --vault-name "%%v" --output-format json > %OUTPUT_DIR%\%%v_status.json
    
    REM Run compliance checks
    for %%c in (%COMPLIANCE_TYPES%) do (
        echo   Running %%c compliance check...
        sentinel.exe trigger --type %%c --vault-name "%%v" --output-file %OUTPUT_DIR%\%%v_%%c_compliance.json
        
        if !ERRORLEVEL! NEQ 0 (
            echo   WARNING: %%c compliance check failed for %%v
        )
    )
    
    echo   Vault %%v processing completed
    echo.
)

REM Generate master compliance report
echo Generating master compliance report...
sentinel.exe trigger --type master-compliance --all-vaults --output-file %OUTPUT_DIR%\master_compliance_report.json

REM Sign the compliance package
echo Signing compliance package...
sentinel.exe sign --data "Compliance package generated %date% %time%" --key-id "compliance-signing-key" --output-file %OUTPUT_DIR%\compliance_signature.txt

echo.
echo Compliance monitoring completed!
echo Reports saved to: %OUTPUT_DIR%
echo.
pause
"""

        with open(os.path.join(scripts_dir, "sentinel_compliance_audit.bat"), "w") as f:
            f.write(compliance_script)

    def create_lick_sample_scripts(self, scripts_dir):
        """Create LICKCLI sample scripts"""

        key_mgmt_script = """@echo off
REM LICKCLI Key Management and Rotation Script
REM Manages cryptographic keys for KoreNet operations

echo LICK Key Management System
echo ==========================
echo.

REM Set key configuration
set KEY_PREFIX=korenet
set ALGORITHMS=HMACSHA512 RS256
set ROTATION_DAYS=90

echo Starting key management operations...
echo.

REM List current keys
echo Current keys in system:
lick.exe list-keys --format table
echo.

REM Create new keys if needed
echo Creating new operational keys...

REM HMAC keys for API authentication
lick.exe create-key --key-id "%KEY_PREFIX%_api_auth" --algorithm HMACSHA512 --description "API Authentication Key"
lick.exe create-key --key-id "%KEY_PREFIX%_transfer_auth" --algorithm HMACSHA512 --description "Transfer Authentication Key"

REM RSA keys for document signing
lick.exe create-key --key-id "%KEY_PREFIX%_doc_signing" --algorithm RS256 --description "Document Signing Key"
lick.exe create-key --key-id "%KEY_PREFIX%_compliance_signing" --algorithm RS256 --description "Compliance Document Signing"

REM BWM and BENJII keys for dual signatures
lick.exe create-key --key-id "BWM_primary" --algorithm HMACSHA512 --description "BWM Primary Signature Key"
lick.exe create-key --key-id "BENJII_primary" --algorithm HMACSHA512 --description "BENJII Primary Signature Key"

echo.
echo Key creation completed!
echo.

REM Test key operations
echo Testing key operations...

REM Test HMAC signing
echo Testing HMAC signature...
lick.exe sign --data "Test message for HMAC" --key-id "%KEY_PREFIX%_api_auth" --algorithm HMACSHA512 --output-file test_hmac_signature.txt

REM Test RSA signing
echo Testing RSA signature...
lick.exe sign --data "Test message for RSA" --key-id "%KEY_PREFIX%_doc_signing" --algorithm RS256 --output-file test_rsa_signature.txt

REM Test dual signature
echo Testing dual signature...
lick.exe dual-sign --data "Test transfer data" --bwm-key "BWM_primary" --benjii-key "BENJII_primary" --output-file test_dual_signature.json

echo.
echo Key management operations completed successfully!
echo Generated files:
echo - test_hmac_signature.txt
echo - test_rsa_signature.txt
echo - test_dual_signature.json
"""

        with open(os.path.join(scripts_dir, "lick_key_management.bat"), "w") as f:
            f.write(key_mgmt_script)

        transfer_auth_script = """@echo off
REM LICKCLI Transfer Authentication Script
REM Generates LICK authentication for secure transfers

setlocal enabledelayedexpansion

echo LICK Transfer Authentication System
echo ==================================
echo.

REM Configuration
set TRANSFER_DATA_FILE=transfer_data.json
set BWM_KEY=BWM_primary
set BENJII_KEY=BENJII_primary
set AUTH_KEY=korenet_transfer_auth

REM Check if transfer data file exists
if not exist %TRANSFER_DATA_FILE% (
    echo Creating sample transfer data...
    echo {
    echo   "amount": "5000000",
    echo   "currency": "USD",
    echo   "from_account": "BSUKI_wise",
    echo   "to_account": "Treasury_Main",
    echo   "reference": "Monthly_Transfer_001",
    echo   "timestamp": "%date% %time%"
    echo } > %TRANSFER_DATA_FILE%
)

echo Processing transfer authentication...
echo.

REM Read transfer data
set /p TRANSFER_DATA=<%TRANSFER_DATA_FILE%

REM Generate primary LICK signature
echo Generating primary LICK signature...
lick.exe sign --data "!TRANSFER_DATA!" --key-id %AUTH_KEY% --algorithm HMACSHA512 --output-file primary_signature.txt

REM Generate dual signatures for enhanced security
echo Generating dual signatures (BWM + BENJII)...
lick.exe dual-sign --data "!TRANSFER_DATA!" --bwm-key %BWM_KEY% --benjii-key %BENJII_KEY% --output-file dual_signatures.json

REM Create LICK authentication envelope
echo Creating LICK authentication envelope...
lick.exe create-envelope --payload "!TRANSFER_DATA!" --key-id %AUTH_KEY% --include-dual-sig --output-file transfer_auth_envelope.json

REM Verify signatures
echo Verifying signatures...
for /f "tokens=*" %%i in (primary_signature.txt) do set PRIMARY_SIG=%%i
lick.exe verify --data "!TRANSFER_DATA!" --signature "!PRIMARY_SIG!" --key-id %AUTH_KEY%

if %ERRORLEVEL% EQU 0 (
    echo ✓ Primary signature verification successful
) else (
    echo ✗ Primary signature verification failed
)

echo.
echo Transfer authentication completed!
echo Generated files:
echo - primary_signature.txt
echo - dual_signatures.json
echo - transfer_auth_envelope.json
echo.
echo Authentication envelope ready for API submission.
"""

        with open(os.path.join(scripts_dir, "lick_transfer_auth.bat"), "w") as f:
            f.write(transfer_auth_script)

    def create_powershell_scripts(self, scripts_dir):
        """Create PowerShell integration scripts"""

        ps_monitor = """# KoreNet CLI PowerShell Integration

param(
    [string]$VaultName = "BSUKI_wise",
    [int]$IntervalSeconds = 30,
    [string]$OutputPath = "monitoring_reports"
)

Write-Host "KoreNet PowerShell Monitoring System" -ForegroundColor Cyan
Write-Host "====================================" -ForegroundColor Cyan
Write-Host ""

if (!(Test-Path $OutputPath)) {
    New-Item -ItemType Directory -Path $OutputPath | Out-Null
}

function Invoke-SentinelCommand {
    param([string]$Command, [string]$OutputFile = $null)
    
    try {
        if ($OutputFile) {
            $result = & sentinel.exe $Command.Split(' ') | Out-String
            $result | Out-File -FilePath $OutputFile -Encoding UTF8
            return $result
        } else {
            return & sentinel.exe $Command.Split(' ') | Out-String
        }
    } catch {
        Write-Error "Failed to execute sentinel command: $Command"
        return $null
    }
}

function Invoke-LickCommand {
    param([string]$Command, [string]$OutputFile = $null)
    
    try {
        if ($OutputFile) {
            $result = & lick.exe $Command.Split(' ') | Out-String
            $result | Out-File -FilePath $OutputFile -Encoding UTF8
            return $result
        } else {
            return & lick.exe $Command.Split(' ') | Out-String
        }
    } catch {
        Write-Error "Failed to execute lick command: $Command"
        return $null
    }
}

$timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$reportFile = Join-Path $OutputPath "monitoring_report_$timestamp.json"

Write-Host "Starting monitoring for vault: $VaultName" -ForegroundColor Green
Write-Host "Report will be saved to: $reportFile" -ForegroundColor Yellow
Write-Host ""

Write-Host "Checking system status..." -ForegroundColor Blue
$systemStatus = Invoke-SentinelCommand "status"
Write-Host $systemStatus

Write-Host "Starting vault monitoring..." -ForegroundColor Blue
$monitoringData = Invoke-SentinelCommand "monitor --vault-name `"$VaultName`" --interval $IntervalSeconds --output-format json" $reportFile

Write-Host "Generating compliance report..." -ForegroundColor Blue
$complianceFile = Join-Path $OutputPath "compliance_$timestamp.json"
Invoke-SentinelCommand "trigger --type compliance --vault-name `"$VaultName`" --output-file `"$complianceFile`""

Write-Host "Creating authentication signature..." -ForegroundColor Blue
$signatureData = "Monitoring report generated at $(Get-Date)"
$signatureFile = Join-Path $OutputPath "signature_$timestamp.txt"
Invoke-LickCommand "sign --data `"$signatureData`" --key-id `"monitoring-key`" --algorithm HMACSHA512" $signatureFile

Write-Host ""
Write-Host "Monitoring completed successfully!" -ForegroundColor Green
Write-Host "Generated files:" -ForegroundColor Yellow
Write-Host "- $reportFile"
Write-Host "- $complianceFile"
Write-Host "- $signatureFile"
"""

        with open(os.path.join(scripts_dir, "KoreNet_Monitoring.ps1"), "w") as f:
            f.write(ps_monitor)

    def create_config_files(self, scripts_dir):
        """Create configuration file samples"""

        sentinel_config = {
            "api": {
                "endpoint": "https://api.korenet.cloud",
                "timeout": 30,
                "retry_attempts": 3,
            },
            "monitoring": {
                "default_interval": 30,
                "output_format": "json",
                "log_level": "info",
            },
            "vaults": {
                "default_vaults": ["BSUKI_wise", "Treasury_Main", "Sasfin_Dissolution"]
            },
            "compliance": {
                "auto_generate_reports": True,
                "report_retention_days": 90,
                "required_checks": ["regulatory", "aml", "kyc", "sanctions"],
            },
            "authentication": {
                "default_key_id": "monitoring-key",
                "signature_algorithm": "HMACSHA512",
            },
        }

        with open(os.path.join(scripts_dir, "sentinel_config.json"), "w") as f:
            json.dump(sentinel_config, f, indent=2)

        lick_config = {
            "azure": {
                "key_vault_url": "https://korenet-vault.vault.azure.net/",
                "tenant_id": "your-tenant-id",
                "client_id": "your-client-id",
            },
            "keys": {
                "default_algorithm": "HMACSHA512",
                "key_rotation_days": 90,
                "backup_enabled": True,
            },
            "dual_signature": {
                "bwm_key_id": "BWM_primary",
                "benjii_key_id": "BENJII_primary",
                "require_both": True,
            },
            "envelope": {
                "include_timestamp": True,
                "include_metadata": True,
                "compression_enabled": False,
            },
            "security": {
                "require_confirmation": True,
                "log_operations": True,
                "audit_trail": True,
            },
        }

        with open(os.path.join(scripts_dir, "lick_config.json"), "w") as f:
            json.dump(lick_config, f, indent=2)

    def generate_sample_library_pdf(self, scripts_dir, output_path):
        """Generate PDF documentation for sample libraries"""
        doc = SimpleDocTemplate(
            output_path,
            pagesize=letter,
            rightMargin=72,
            leftMargin=72,
            topMargin=72,
            bottomMargin=72,
        )

        story = []

        story.append(Paragraph("KoreNet CLI Tools", self.styles["SampleTitle"]))
        story.append(
            Paragraph("Sample Libraries & Code Examples", self.styles["Heading1"])
        )
        story.append(Spacer(1, 0.5 * inch))

        story.append(Paragraph("Overview", self.styles["SampleHeading"]))
        story.append(
            Paragraph(
                "This document provides comprehensive sample libraries, scripts, and code examples "
                "for both SentinelCLI and LICKCLI tools. These samples demonstrate real-world usage "
                "scenarios, best practices, and integration patterns for KoreNet operations.",
                self.styles["Normal"],
            )
        )
        story.append(Spacer(1, 0.3 * inch))

        story.append(Paragraph("Sample Files Included", self.styles["SampleHeading"]))

        sample_files_data = [
            ["File Name", "Type", "Description"],
            [
                "sentinel_monitor_vaults.bat",
                "Batch Script",
                "Basic vault monitoring automation",
            ],
            [
                "sentinel_compliance_audit.bat",
                "Batch Script",
                "Advanced compliance checking",
            ],
            ["lick_key_management.bat", "Batch Script", "Comprehensive key management"],
            [
                "lick_transfer_auth.bat",
                "Batch Script",
                "Transfer authentication workflow",
            ],
            ["KoreNet_Monitoring.ps1", "PowerShell", "Advanced PowerShell integration"],
            [
                "sentinel_config.json",
                "Configuration",
                "SentinelCLI configuration template",
            ],
            ["lick_config.json", "Configuration", "LICKCLI configuration template"],
        ]

        sample_table = Table(
            sample_files_data, colWidths=[2.2 * inch, 1.3 * inch, 2.5 * inch]
        )
        sample_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e6f3ff")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#1a365d")),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 11),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.white),
                    ("GRID", (0, 0), (-1, -1), 1, colors.HexColor("#bee3f8")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        story.append(sample_table)
        story.append(Spacer(1, 0.3 * inch))

        story.append(Paragraph("Common Usage Scenarios", self.styles["SampleHeading"]))

        scenarios = [
            {
                "title": "Daily Vault Monitoring",
                "description": "Automated monitoring of multiple vaults with status reporting and compliance checks.",
                "script": "sentinel_monitor_vaults.bat",
            },
            {
                "title": "Compliance Auditing",
                "description": "Comprehensive compliance verification across all vault operations.",
                "script": "sentinel_compliance_audit.bat",
            },
            {
                "title": "Key Lifecycle Management",
                "description": "Creation, rotation, and management of cryptographic keys.",
                "script": "lick_key_management.bat",
            },
            {
                "title": "Secure Transfer Authentication",
                "description": "LICK authentication for high-value transfer operations.",
                "script": "lick_transfer_auth.bat",
            },
            {
                "title": "PowerShell Integration",
                "description": "Advanced automation using PowerShell with CLI tools.",
                "script": "KoreNet_Monitoring.ps1",
            },
        ]

        for scenario in scenarios:
            story.append(Paragraph(scenario["title"], self.styles["Heading2"]))
            story.append(Paragraph(scenario["description"], self.styles["Normal"]))
            story.append(
                Paragraph(f"Script: {scenario['script']}", self.styles["CodeSample"])
            )
            story.append(Spacer(1, 0.2 * inch))

        story.append(PageBreak())

        story.append(Paragraph("Configuration Examples", self.styles["SampleHeading"]))

        story.append(Paragraph("SentinelCLI Configuration", self.styles["Heading2"]))
        story.append(
            Paragraph(
                "The sentinel_config.json file provides comprehensive configuration options "
                "for API endpoints, monitoring intervals, vault settings, and compliance requirements.",
                self.styles["Normal"],
            )
        )
        story.append(Spacer(1, 0.2 * inch))

        story.append(Paragraph("LICKCLI Configuration", self.styles["Heading2"]))
        story.append(
            Paragraph(
                "The lick_config.json file configures Azure Key Vault integration, "
                "key management policies, dual signature settings, and security parameters.",
                self.styles["Normal"],
            )
        )
        story.append(Spacer(1, 0.2 * inch))

        story.append(
            Paragraph("Implementation Best Practices", self.styles["SampleHeading"])
        )

        best_practices = [
            "Always test scripts in a development environment before production use",
            "Implement proper error handling and logging in all automation scripts",
            "Use configuration files to manage environment-specific settings",
            "Regularly rotate cryptographic keys according to security policies",
            "Monitor script execution and maintain audit trails for compliance",
            "Implement backup and recovery procedures for critical operations",
            "Use PowerShell for advanced automation and integration scenarios",
        ]

        for i, practice in enumerate(best_practices, 1):
            story.append(Paragraph(f"{i}. {practice}", self.styles["Normal"]))
            story.append(Spacer(1, 0.1 * inch))

        doc.build(story)
        print(f"Sample library documentation generated: {output_path}")


def main():
    """Generate sample libraries and documentation"""
    generator = CLISampleLibraryGenerator()

    scripts_dir = generator.create_sample_scripts()

    pdf_path = "/home/ubuntu/cli_samples/CLI_Sample_Libraries.pdf"
    generator.generate_sample_library_pdf(scripts_dir, pdf_path)

    print(f"\nSample libraries generated successfully:")
    print(f"- Scripts directory: {scripts_dir}")
    print(f"- Documentation: {pdf_path}")

    print(f"\nGenerated files:")
    for root, dirs, files in os.walk(scripts_dir):
        for file in files:
            file_path = os.path.join(root, file)
            print(f"- {file_path}")


if __name__ == "__main__":
    main()
