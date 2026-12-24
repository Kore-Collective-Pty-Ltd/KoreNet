using System;
using System.Collections.Generic;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Compliance;
using global::Common.Fabric.Services;

namespace KoreNet.API.Services
{
    public interface IComplianceTraceReportService
    {
        Task<ComplianceTraceReport> GenerateUserMigrationTraceAsync(string migrationId, string userId, CancellationToken ct = default);
        Task<string> ExportTraceReportAsync(ComplianceTraceReport report, string format = "PDF", CancellationToken ct = default);
    }

    public class ComplianceTraceReportService : IComplianceTraceReportService
    {
        private readonly ILogger<ComplianceTraceReportService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly IRegulatoryComplianceService _regulatoryCompliance;
        private readonly global::Common.Fabric.KoreChain.IKoreChainClient _koreChainClient;

        public ComplianceTraceReportService(
            ILogger<ComplianceTraceReportService> logger,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService,
            IRegulatoryComplianceService regulatoryCompliance,
            global::Common.Fabric.KoreChain.IKoreChainClient koreChainClient)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _regulatoryCompliance = regulatoryCompliance;
            _koreChainClient = koreChainClient;
        }

        public async Task<ComplianceTraceReport> GenerateUserMigrationTraceAsync(string migrationId, string userId, CancellationToken ct = default)
        {
            _logger.LogInformation("Generating compliance trace report for migration {MigrationId}", migrationId);

            var reportId = _koreIdService.GenerateEntityKoreId();
            var timestamp = DateTime.UtcNow;

            var report = new ComplianceTraceReport
            {
                ReportId = reportId,
                MigrationId = migrationId,
                UserId = userId,
                GeneratedAt = timestamp,
                ReportType = "USER_MIGRATION_COMPLIANCE",
                RegulatoryFramework = "FATF, OFAC, Basel III/IV, GDPR, KYC/AML",
                Sections = new List<ComplianceReportSection>()
            };

            report.Sections.Add(new ComplianceReportSection
            {
                SectionName = "Executive Summary",
                Content = GenerateExecutiveSummary(migrationId, userId, timestamp)
            });

            report.Sections.Add(new ComplianceReportSection
            {
                SectionName = "KYC/AML Validation",
                Content = await GenerateKycAmlSectionAsync(userId, ct)
            });

            report.Sections.Add(new ComplianceReportSection
            {
                SectionName = "OFAC Sanctions Screening",
                Content = GenerateOfacScreeningSection(userId)
            });

            report.Sections.Add(new ComplianceReportSection
            {
                SectionName = "Audit Trail",
                Content = GenerateAuditTrailSection(migrationId, userId)
            });

            report.Sections.Add(new ComplianceReportSection
            {
                SectionName = "Regulatory Compliance Certificate",
                Content = _regulatoryCompliance.GetCertificateSection()
            });

            report.Sections.Add(new ComplianceReportSection
            {
                SectionName = "Digital Signatures and Blockchain Anchoring",
                Content = await GenerateBlockchainAnchoringSectionAsync(reportId, timestamp, ct)
            });

            await _auditTrail.LogComplianceEventAsync("TRACE_REPORT_GENERATED", new
            {
                reportId,
                migrationId,
                userId,
                sectionsCount = report.Sections.Count,
                timestamp
            });

            return report;
        }

        public async Task<string> ExportTraceReportAsync(ComplianceTraceReport report, string format = "PDF", CancellationToken ct = default)
        {
            _logger.LogInformation("Exporting trace report {ReportId} to {Format}", report.ReportId, format);

            string exportedContent;
            switch (format.ToUpper())
            {
                case "PDF":
                    exportedContent = await ExportToPdfAsync(report, ct);
                    break;
                case "JSON":
                    exportedContent = ExportToJson(report);
                    break;
                case "TXT":
                    exportedContent = ExportToText(report);
                    break;
                default:
                    _logger.LogWarning("Unsupported export format {Format}, defaulting to JSON", format);
                    exportedContent = ExportToJson(report);
                    break;
            }

            await _auditTrail.LogAsync("TRACE_REPORT_EXPORTED", new
            {
                reportId = report.ReportId,
                format,
                contentLength = exportedContent.Length
            });

            return exportedContent;
        }

        private string GenerateExecutiveSummary(string migrationId, string userId, DateTime timestamp)
        {
            return $@"
═══════════════════════════════════════════════════════════════════
                    USER MIGRATION COMPLIANCE REPORT
═══════════════════════════════════════════════════════════════════

Migration ID: {migrationId}
User ID: {userId}
Report Generated: {timestamp:yyyy-MM-dd HH:mm:ss UTC}

This report provides a comprehensive trace of the sandbox-to-production
user migration process, including all regulatory compliance validations,
KYC/AML checks, OFAC sanctions screening, and audit trail documentation.

COMPLIANCE FRAMEWORK:
  • Financial Action Task Force (FATF) - Travel Rule
  • Office of Foreign Assets Control (OFAC) - Sanctions Screening
  • Basel III/IV - Capital and Liquidity Requirements
  • Know Your Customer (KYC) / Anti-Money Laundering (AML)
  • General Data Protection Regulation (GDPR)

MIGRATION STATUS: see audit trail for actual events
COMPLIANCE STATUS: PENDING - validations listed below record what was requested, not what was verified
REGULATORY APPROVAL: NOT GRANTED - no regulatory body has reviewed this report

═══════════════════════════════════════════════════════════════════
";
        }

        private async Task<string> GenerateKycAmlSectionAsync(string userId, CancellationToken ct)
        {
            return $@"
KYC/AML VALIDATION DETAILS
──────────────────────────

No external KYC/AML screening provider is integrated on this path.
Each check below is recorded as NOT PERFORMED rather than passed.

User Identity Verification: NOT PERFORMED
Document Verification: NOT PERFORMED
Biometric Validation: NOT PERFORMED
Address Verification: NOT PERFORMED
PEP Screening: NOT PERFORMED
Adverse Media Check: NOT PERFORMED

Risk Classification: UNASSESSED
Report Generated: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss UTC}
Certificate ID: {_koreIdService.GenerateEntityKoreId()}

═══════════════════════════════════════════════════════════════════
";
        }

        private string GenerateOfacScreeningSection(string userId)
        {
            return $@"
OFAC SANCTIONS SCREENING
────────────────────────

No sanctions-list screening provider is integrated on this path.
A result cannot be asserted - the screening has NOT been performed.

Screening Lists (would be checked by a real provider):
  • OFAC Specially Designated Nationals (SDN)
  • OFAC Consolidated Sanctions
  • UN Security Council Sanctions
  • EU Sanctions
  • UK HM Treasury Sanctions

SCREENING RESULTS: NOT PERFORMED - no provider integrated
Clearance Status: NOT CLEARED

═══════════════════════════════════════════════════════════════════
";
        }

        private string GenerateAuditTrailSection(string migrationId, string userId)
        {
            return $@"
AUDIT TRAIL
───────────

Actual migration lifecycle events are recorded in the platform audit
trail (IAuditTrail) under the migration id, not embedded here. This
section previously listed a fixed sequence of events - those entries
were illustrative and did not correspond to recorded activity.

To verify the real event history, query the audit trail for events
tagged with migration {migrationId} and user {userId}.

═══════════════════════════════════════════════════════════════════
";
        }

        private async Task<string> GenerateBlockchainAnchoringSectionAsync(string reportId, DateTime timestamp, CancellationToken ct)
        {
            // Attempt a REAL KoreChain anchor. If the chain call fails or returns no
            // anchor hash, the report must say so - a local digest is not chain evidence.
            var documentDigest = GenerateDocumentDigest(reportId, timestamp);
            string anchorHash = string.Empty;
            string txId = string.Empty;
            string network = string.Empty;
            string anchoringStatus;

            try
            {
                var result = await _koreChainClient.AnchorTamperLockAsync(
                    new global::Common.Fabric.KoreChain.AnchorRequest(
                        Uetr: $"UETR-{reportId}",
                        Pid: $"PID-REPORT-{reportId}",
                        KoreId: reportId,
                        Artifacts: new List<(string Type, string Uri, string Hash)>
                        {
                            ("compliance_report", $"report://{reportId}", documentDigest)
                        }),
                    ct);

                if (!string.IsNullOrEmpty(result.AnchorHash))
                {
                    anchorHash = result.AnchorHash;
                    txId = result.TxId;
                    network = result.Network;
                    anchoringStatus = "ANCHORED";
                }
                else
                {
                    anchoringStatus = "NOT ANCHORED - KoreChain returned no anchor hash";
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "KoreChain anchoring failed for report {ReportId}", reportId);
                anchoringStatus = $"NOT ANCHORED - KoreChain unavailable: {ex.Message}";
            }

            return $@"
═══════════════════════════════════════════════════════════════════
                    BLOCKCHAIN ANCHORING
═══════════════════════════════════════════════════════════════════

Anchoring Status: {anchoringStatus}
Anchor Hash: {(string.IsNullOrEmpty(anchorHash) ? "none" : anchorHash)}
Transaction ID: {(string.IsNullOrEmpty(txId) ? "none" : txId)}
Network: {(string.IsNullOrEmpty(network) ? "n/a" : network)}
Report ID: {reportId}
Report Document Digest (local SHA-256): {documentDigest}
Timestamp: {timestamp:yyyy-MM-dd HH:mm:ss UTC}

{(anchorHash.Length > 0
    ? "This report has been anchored to the KoreChain blockchain at generation time."
    : "This report has NOT been anchored to any blockchain. The document digest above is a local integrity checksum only and is not proof of chain existence.")}

═══════════════════════════════════════════════════════════════════
";
        }

        private async Task<string> ExportToPdfAsync(ComplianceTraceReport report, CancellationToken ct)
        {
            var sb = new StringBuilder();
            
            sb.AppendLine("═══════════════════════════════════════════════════════════════════");
            sb.AppendLine($"                COMPLIANCE TRACE REPORT - {report.ReportType}");
            sb.AppendLine("═══════════════════════════════════════════════════════════════════");
            sb.AppendLine();
            sb.AppendLine($"Report ID: {report.ReportId}");
            sb.AppendLine($"Migration ID: {report.MigrationId}");
            sb.AppendLine($"User ID: {report.UserId}");
            sb.AppendLine($"Generated: {report.GeneratedAt:yyyy-MM-dd HH:mm:ss UTC}");
            sb.AppendLine($"Regulatory Framework: {report.RegulatoryFramework}");
            sb.AppendLine();

            foreach (var section in report.Sections)
            {
                sb.AppendLine(section.Content);
                sb.AppendLine();
            }

            return sb.ToString();
        }

        private string ExportToJson(ComplianceTraceReport report)
        {
            return System.Text.Json.JsonSerializer.Serialize(report, new System.Text.Json.JsonSerializerOptions
            {
                WriteIndented = true
            });
        }

        private string ExportToText(ComplianceTraceReport report)
        {
            var sb = new StringBuilder();
            
            foreach (var section in report.Sections)
            {
                sb.AppendLine($"=== {section.SectionName} ===");
                sb.AppendLine(section.Content);
                sb.AppendLine();
            }

            return sb.ToString();
        }

        private string GenerateDocumentDigest(string reportId, DateTime timestamp)
        {
            var combined = $"{reportId}:{timestamp.Ticks}";
            using var sha256 = System.Security.Cryptography.SHA256.Create();
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(combined));
            return "0x" + BitConverter.ToString(hash).Replace("-", "").ToLower();
        }
    }

    public class ComplianceTraceReport
    {
        public string ReportId { get; set; } = string.Empty;
        public string MigrationId { get; set; } = string.Empty;
        public string UserId { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public string ReportType { get; set; } = string.Empty;
        public string RegulatoryFramework { get; set; } = string.Empty;
        public List<ComplianceReportSection> Sections { get; set; } = new();
    }

    public class ComplianceReportSection
    {
        public string SectionName { get; set; } = string.Empty;
        public string Content { get; set; } = string.Empty;
    }
}
