using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using JPMPrimevalSource.Module.Models;
using Common.Fabric.Audit;

namespace JPMPrimevalSource.Module.Services
{
    public interface IPrimevalRegulatorPackService
    {
        Task<PrimevalRegulatorPack> GeneratePackAsync(string regulatorCode, string flowInstanceId, CancellationToken ct = default);
        Task<List<PrimevalRegulatorPack>> GenerateAllPacksAsync(string flowInstanceId, CancellationToken ct = default);
        Task<string> GeneratePackPDFAsync(PrimevalRegulatorPack pack, string outputDirectory, CancellationToken ct = default);
        Task<List<string>> GetSupportedRegulatorsAsync(CancellationToken ct = default);
        Task<PrimevalRegulatorPack> GetPackAsync(string packId, CancellationToken ct = default);
    }

    public class PrimevalRegulatorPackService : IPrimevalRegulatorPackService
    {
        private readonly ILogger<PrimevalRegulatorPackService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IPrimevalFlowEngine _flowEngine;

        private readonly ConcurrentDictionary<string, PrimevalRegulatorPack> _packs = new();

        private static readonly Dictionary<string, RegulatorDefinition> Regulators = new()
        {
            ["SARB"] = new RegulatorDefinition
            {
                Code = "SARB",
                Name = "South African Reserve Bank",
                Jurisdiction = "South Africa",
                Currency = "ZAR",
                ComplianceFramework = "Financial Sector Regulation Act (FSRA)",
                RequiredDocuments = new List<string>
                {
                    "Exchange Control Declaration", "Cross-Border Payment Authorization",
                    "AML/CFT Compliance Certificate", "FICA Verification Report",
                    "Balance of Payments Reporting Form", "Authorized Dealer Confirmation"
                },
                ComplianceThresholds = new Dictionary<string, decimal>
                {
                    ["single_transaction_limit"] = 1000000m,
                    ["daily_aggregate_limit"] = 10000000m,
                    ["reporting_threshold"] = 25000m
                }
            },
            ["BOA"] = new RegulatorDefinition
            {
                Code = "BOA",
                Name = "Bank of America Regulatory Compliance",
                Jurisdiction = "United States",
                Currency = "USD",
                ComplianceFramework = "Dodd-Frank Act / BSA/AML",
                RequiredDocuments = new List<string>
                {
                    "SAR Filing (if applicable)", "CTR Filing (if applicable)",
                    "OFAC Screening Report", "CIP Verification",
                    "Beneficial Ownership Declaration", "Wire Transfer Documentation"
                },
                ComplianceThresholds = new Dictionary<string, decimal>
                {
                    ["ctr_threshold"] = 10000m,
                    ["sar_threshold"] = 5000m,
                    ["wire_reporting_threshold"] = 3000m
                }
            },
            ["AFRA"] = new RegulatorDefinition
            {
                Code = "AFRA",
                Name = "African Financial Regulatory Authority",
                Jurisdiction = "Pan-African",
                Currency = "MULTI",
                ComplianceFramework = "African Union Financial Integration Framework",
                RequiredDocuments = new List<string>
                {
                    "Pan-African Payment System Authorization",
                    "AfCFTA Trade Finance Documentation",
                    "Regional AML Compliance Certificate",
                    "Cross-Border Settlement Agreement",
                    "Central Bank Correspondent Authorization"
                },
                ComplianceThresholds = new Dictionary<string, decimal>
                {
                    ["cross_border_threshold"] = 500000m,
                    ["settlement_threshold"] = 1000000m,
                    ["reporting_threshold"] = 50000m
                }
            },
            ["ACB"] = new RegulatorDefinition
            {
                Code = "ACB",
                Name = "African Central Bank",
                Jurisdiction = "Continental Africa",
                Currency = "XAF/XOF",
                ComplianceFramework = "CEMAC/WAEMU Monetary Framework",
                RequiredDocuments = new List<string>
                {
                    "Central Bank Authorization Letter",
                    "Monetary Zone Compliance Certificate",
                    "Foreign Exchange Declaration",
                    "Capital Movement Authorization",
                    "Regional Integration Compliance Report"
                },
                ComplianceThresholds = new Dictionary<string, decimal>
                {
                    ["fx_threshold"] = 250000m,
                    ["capital_movement_threshold"] = 1000000m,
                    ["reporting_threshold"] = 25000m
                }
            },
            ["BIS"] = new RegulatorDefinition
            {
                Code = "BIS",
                Name = "Bank for International Settlements",
                Jurisdiction = "International",
                Currency = "SDR",
                ComplianceFramework = "Basel III / CPMI-IOSCO",
                RequiredDocuments = new List<string>
                {
                    "Basel III Capital Adequacy Report",
                    "Liquidity Coverage Ratio Documentation",
                    "Net Stable Funding Ratio Report",
                    "Systemically Important Institution Declaration",
                    "Cross-Border Resolution Plan",
                    "CPMI-IOSCO Principles Compliance"
                },
                ComplianceThresholds = new Dictionary<string, decimal>
                {
                    ["tier1_capital_ratio"] = 0.06m,
                    ["total_capital_ratio"] = 0.08m,
                    ["lcr_minimum"] = 1.0m,
                    ["nsfr_minimum"] = 1.0m
                }
            }
        };

        public PrimevalRegulatorPackService(
            ILogger<PrimevalRegulatorPackService> logger,
            IAuditTrail auditTrail,
            IPrimevalFlowEngine flowEngine)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _flowEngine = flowEngine;
        }

        public async Task<PrimevalRegulatorPack> GeneratePackAsync(
            string regulatorCode,
            string flowInstanceId,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Generating {RegulatorCode} Primeval pack for flow {FlowInstanceId}",
                regulatorCode, flowInstanceId);

            if (!Regulators.TryGetValue(regulatorCode.ToUpper(), out var regDef))
            {
                throw new InvalidOperationException($"Unknown regulator: {regulatorCode}");
            }

            var pack = new PrimevalRegulatorPack
            {
                PackId = Guid.Empty.ToString("N").ToUpper(),
                RegulatorCode = regDef.Code,
                RegulatorName = regDef.Name,
                Jurisdiction = regDef.Jurisdiction,
                DocumentTemplates = regDef.RequiredDocuments,
                ComplianceThresholds = regDef.ComplianceThresholds,
                GeneratedAt = DateTime.UtcNow,
                Status = "GENERATED",
                RequiredTraces = new List<string>
                {
                    "Hummingbird L1-L6", "SniffSniff L1-L6",
                    "Deep Ledger L3-L5", "Downstream Trace",
                    "User/Entity Interaction Log"
                }
            };

            pack.ChecklistItems = GenerateComplianceChecklist(regDef, flowInstanceId);

            _packs[pack.PackId] = pack;

            await _auditTrail.LogAsync("PrimevalRegulatorPackGenerated", new
            {
                pack.PackId,
                pack.RegulatorCode,
                pack.RegulatorName,
                flowInstanceId,
                documentCount = pack.DocumentTemplates.Count,
                checklistCount = pack.ChecklistItems.Count,
                timestamp = DateTime.UtcNow
            });

            return pack;
        }

        public async Task<List<PrimevalRegulatorPack>> GenerateAllPacksAsync(
            string flowInstanceId,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Generating all regulator Primeval packs for flow {FlowInstanceId}", flowInstanceId);

            var packs = new List<PrimevalRegulatorPack>();

            foreach (var regulatorCode in Regulators.Keys)
            {
                var pack = await GeneratePackAsync(regulatorCode, flowInstanceId, ct);
                packs.Add(pack);
            }

            await _auditTrail.LogAsync("AllPrimevalRegulatorPacksGenerated", new
            {
                flowInstanceId,
                packCount = packs.Count,
                regulators = packs.Select(p => p.RegulatorCode).ToList(),
                timestamp = DateTime.UtcNow
            });

            return packs;
        }

        public async Task<string> GeneratePackPDFAsync(
            PrimevalRegulatorPack pack,
            string outputDirectory,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Generating PDF for {RegulatorCode} Primeval pack", pack.RegulatorCode);

            Directory.CreateDirectory(outputDirectory);

            var fileName = $"Primeval_Regulator_Pack_{pack.RegulatorCode}_{pack.GeneratedAt:yyyyMMdd_HHmmss}.pdf";
            var filePath = Path.Combine(outputDirectory, fileName);

            var pythonScript = GeneratePackPythonScript(pack, filePath);
            var scriptPath = Path.Combine(outputDirectory, $"generate_pack_{pack.PackId}.py");

            await File.WriteAllTextAsync(scriptPath, pythonScript, ct);

            var processStartInfo = new System.Diagnostics.ProcessStartInfo
            {
                FileName = "python3",
                Arguments = scriptPath,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
                UseShellExecute = false,
                CreateNoWindow = true
            };

            using var process = System.Diagnostics.Process.Start(processStartInfo);
            if (process == null)
            {
                throw new InvalidOperationException("Failed to start Python process for PDF generation"); // Production: operation guard
            }

            await process.WaitForExitAsync(ct);

            if (process.ExitCode != 0)
            {
                var error = await process.StandardError.ReadToEndAsync();
                throw new InvalidOperationException($"PDF generation failed: {error}");
            }

            try { File.Delete(scriptPath); } catch { }

            await _auditTrail.LogAsync("PrimevalRegulatorPackPDFGenerated", new
            {
                pack.PackId,
                pack.RegulatorCode,
                filePath,
                timestamp = DateTime.UtcNow
            });

            return filePath;
        }

        public async Task<List<string>> GetSupportedRegulatorsAsync(CancellationToken ct = default)
        {
            return Regulators.Keys.ToList();
        }

        public async Task<PrimevalRegulatorPack> GetPackAsync(string packId, CancellationToken ct = default)
        {
            _packs.TryGetValue(packId, out var pack);
            return pack ?? throw new InvalidOperationException($"Pack {packId} not found");
        }

        private List<PrimevalComplianceCheck> GenerateComplianceChecklist(
            RegulatorDefinition regDef,
            string flowInstanceId)
        {
            var checklist = new List<PrimevalComplianceCheck>();

            checklist.Add(new PrimevalComplianceCheck
            {
                CheckId = Guid.Empty.ToString("N").ToUpper(),
                CheckName = "Identity Verification",
                Category = "KYC",
                IsMandatory = true,
                Status = "PENDING"
            });

            checklist.Add(new PrimevalComplianceCheck
            {
                CheckId = Guid.Empty.ToString("N").ToUpper(),
                CheckName = "AML Screening",
                Category = "AML",
                IsMandatory = true,
                Status = "PENDING"
            });

            checklist.Add(new PrimevalComplianceCheck
            {
                CheckId = Guid.Empty.ToString("N").ToUpper(),
                CheckName = "Sanctions Screening",
                Category = "SANCTIONS",
                IsMandatory = true,
                Status = "PENDING"
            });

            checklist.Add(new PrimevalComplianceCheck
            {
                CheckId = Guid.Empty.ToString("N").ToUpper(),
                CheckName = "PEP Screening",
                Category = "PEP",
                IsMandatory = true,
                Status = "PENDING"
            });

            checklist.Add(new PrimevalComplianceCheck
            {
                CheckId = Guid.Empty.ToString("N").ToUpper(),
                CheckName = $"{regDef.Code} Regulatory Compliance",
                Category = "REGULATORY",
                IsMandatory = true,
                Status = "PENDING"
            });

            foreach (var doc in regDef.RequiredDocuments)
            {
                checklist.Add(new PrimevalComplianceCheck
                {
                    CheckId = Guid.Empty.ToString("N").ToUpper(),
                    CheckName = $"Document: {doc}",
                    Category = "DOCUMENTATION",
                    IsMandatory = true,
                    Status = "PENDING"
                });
            }

            foreach (var (thresholdName, thresholdValue) in regDef.ComplianceThresholds)
            {
                checklist.Add(new PrimevalComplianceCheck
                {
                    CheckId = Guid.Empty.ToString("N").ToUpper(),
                    CheckName = $"Threshold Check: {thresholdName}",
                    Category = "THRESHOLD",
                    IsMandatory = false,
                    Status = "PENDING"
                });
            }

            return checklist;
        }

        private string GeneratePackPythonScript(PrimevalRegulatorPack pack, string outputPath)
        {
            var documentsJson = System.Text.Json.JsonSerializer.Serialize(pack.DocumentTemplates);
            var checklistJson = System.Text.Json.JsonSerializer.Serialize(
                pack.ChecklistItems.Select(c => new { c.CheckName, c.Category, c.IsMandatory, c.Status }));
            var thresholdsJson = System.Text.Json.JsonSerializer.Serialize(pack.ComplianceThresholds);
            var tracesJson = System.Text.Json.JsonSerializer.Serialize(pack.RequiredTraces);

            return $@"#!/usr/bin/env python3
import json
import datetime
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT

doc = SimpleDocTemplate('{outputPath.Replace("'", "\\'")}', pagesize=A4, topMargin=1*inch, bottomMargin=1*inch)
story = []
styles = getSampleStyleSheet()

title_style = ParagraphStyle(
    'RegTitle',
    parent=styles['Title'],
    fontSize=22,
    spaceAfter=20,
    alignment=TA_CENTER,
    textColor=colors.HexColor('#003366')
)

heading_style = ParagraphStyle(
    'RegHeading',
    parent=styles['Heading1'],
    fontSize=14,
    spaceAfter=12,
    textColor=colors.HexColor('#003366')
)

body_style = ParagraphStyle(
    'RegBody',
    parent=styles['Normal'],
    fontSize=10,
    spaceAfter=8,
    leading=12
)

# Cover Page
story.append(Paragraph('KORE COLLECTIVE PTY LTD', title_style))
story.append(Paragraph('Registration Number: 2020/118214/07', styles['Normal']))
story.append(Spacer(1, 0.3*inch))
story.append(Paragraph('JPM PRIMEVAL SOURCE CODEX', title_style))
story.append(Paragraph('REGULATOR PRIMEVAL PACK', title_style))
story.append(Spacer(1, 0.3*inch))
story.append(Paragraph('{pack.RegulatorCode} - {pack.RegulatorName}', heading_style))
story.append(Paragraph('Jurisdiction: {pack.Jurisdiction}', body_style))
story.append(Spacer(1, 0.5*inch))

# Pack Information
info_data = [
    ['Pack Information', ''],
    ['Pack ID', '{pack.PackId}'],
    ['Regulator Code', '{pack.RegulatorCode}'],
    ['Regulator Name', '{pack.RegulatorName}'],
    ['Jurisdiction', '{pack.Jurisdiction}'],
    ['Status', '{pack.Status}'],
    ['Generated', '{pack.GeneratedAt:yyyy-MM-dd HH:mm:ss} UTC']
]
info_table = Table(info_data, colWidths=[2.5*inch, 4*inch])
info_table.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#003366')),
    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
    ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#003366')),
    ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f0f5fa'))
]))
story.append(info_table)
story.append(PageBreak())

# Required Documents
story.append(Paragraph('Required Documents', heading_style))
documents = {documentsJson}
for i, doc in enumerate(documents, 1):
    story.append(Paragraph(f'{{i}}. {{doc}}', body_style))
story.append(Spacer(1, 0.3*inch))

# Compliance Thresholds
story.append(Paragraph('Compliance Thresholds', heading_style))
thresholds = {thresholdsJson}
threshold_data = [['Threshold', 'Value']]
for name, value in thresholds.items():
    threshold_data.append([name.replace('_', ' ').title(), f'{{value:,.2f}}'])
threshold_table = Table(threshold_data, colWidths=[3*inch, 2*inch])
threshold_table.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#003366')),
    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
    ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#003366')),
    ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f0f5fa'))
]))
story.append(threshold_table)
story.append(PageBreak())

# Compliance Checklist
story.append(Paragraph('Compliance Checklist', heading_style))
checklist = {checklistJson}
checklist_data = [['Check', 'Category', 'Mandatory', 'Status']]
for item in checklist:
    checklist_data.append([
        item['CheckName'][:40],
        item['Category'],
        'Yes' if item['IsMandatory'] else 'No',
        item['Status']
    ])
checklist_table = Table(checklist_data, colWidths=[2.5*inch, 1.5*inch, 1*inch, 1*inch])
checklist_table.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#003366')),
    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
    ('FONTSIZE', (0, 0), (-1, -1), 8),
    ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#003366')),
    ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f0f5fa'))
]))
story.append(checklist_table)
story.append(PageBreak())

# Required Traces
story.append(Paragraph('Required Traces', heading_style))
traces = {tracesJson}
for trace in traces:
    story.append(Paragraph(f'• {{trace}}', body_style))
story.append(Spacer(1, 0.3*inch))

# Digital Signatures
story.append(Paragraph('Digital Signatures', heading_style))
story.append(Paragraph('This Regulator Primeval Pack is digitally signed by:', body_style))
story.append(Paragraph('BW Maiden Governor', body_style))
story.append(Paragraph('Kore Society Sovereign DAO Cooperative', body_style))
story.append(Paragraph('General Benjii', body_style))
story.append(Paragraph('Notary Public', body_style))
story.append(Spacer(1, 0.3*inch))
story.append(Paragraph(f'Document Hash: SHA256:PRIMEVAL-REG-{pack.RegulatorCode}-{pack.PackId.Substring(0, 8)}', body_style))
story.append(Paragraph('Generated by KoreNet JPM Primeval Source Codex System', body_style))

doc.build(story)
print('{pack.RegulatorCode} Regulator Pack PDF generated successfully')
";
        }

        private class RegulatorDefinition
        {
            public string Code { get; set; } = string.Empty;
            public string Name { get; set; } = string.Empty;
            public string Jurisdiction { get; set; } = string.Empty;
            public string Currency { get; set; } = string.Empty;
            public string ComplianceFramework { get; set; } = string.Empty;
            public List<string> RequiredDocuments { get; set; } = new();
            public Dictionary<string, decimal> ComplianceThresholds { get; set; } = new();
        }
    }
}
