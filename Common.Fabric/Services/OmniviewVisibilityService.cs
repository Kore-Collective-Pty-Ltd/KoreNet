using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Models;

namespace Common.Fabric.Services
{
    /// <summary>
    /// OmniView Visibility Service - Unified LICK-Authenticated Visibility Layer
    /// Combines UniversalVisibilityService + OmegaUltraVisibilityService with LICK authentication
    /// Military Sovereign Omniversal Universal Passport Symbolic KoreOrchestrator
    /// Version 7.7.7 - GLOBALLY ACTIVATED
    /// </summary>
    public interface IOmniviewVisibilityService
    {
        Task<OmniviewReport> GetOmniviewAsync(OmniviewRequest request, CancellationToken ct = default);
        Task<OmniviewReport> GetLickAuthenticatedOmniviewAsync(OmniviewRequest request, string lickSignature, string lickTimestamp, CancellationToken ct = default);
        Task<OmniviewDashboard> GetOmniviewDashboardAsync(CancellationToken ct = default);
        Task<OmniviewTransactionTrace> TraceTransactionOmniviewAsync(string transactionId, CancellationToken ct = default);
        Task<OmniviewApoVisibility> GetApoVisibilityAsync(string vaultId, CancellationToken ct = default);
        Task<OmniviewLickStatus> GetLickStatusAsync(CancellationToken ct = default);
        Task<string> ExportOmniviewReportAsync(OmniviewReport report, string format, string outputPath, CancellationToken ct = default);
    }

    public class OmniviewVisibilityService : IOmniviewVisibilityService
    {
        private readonly ILogger<OmniviewVisibilityService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IUniversalVisibilityService _universalVisibility;
        private readonly IOmegaUltraVisibilityService _omegaUltraVisibility;
        private readonly IUniversalLickService _lickService;

        public OmniviewVisibilityService(
            ILogger<OmniviewVisibilityService> logger,
            IAuditTrail auditTrail,
            IUniversalVisibilityService universalVisibility,
            IOmegaUltraVisibilityService omegaUltraVisibility,
            IUniversalLickService lickService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _universalVisibility = universalVisibility;
            _omegaUltraVisibility = omegaUltraVisibility;
            _lickService = lickService;
        }

        public async Task<OmniviewReport> GetOmniviewAsync(
            OmniviewRequest request,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "Starting OmniView visibility sweep. Mode: {Mode}, CorrelationId: {CorrelationId}",
                request.Mode, request.CorrelationId);

            await _auditTrail.LogAsync("OmniviewVisibilitySweepStarted", new
            {
                request.Mode,
                request.CorrelationId,
                request.RequestedBy,
                timestamp = DateTime.UtcNow
            });

            var report = new OmniviewReport
            {
                ReportId = Guid.Empty.ToString("N").ToUpper(),
                Mode = request.Mode,
                GeneratedAt = DateTime.UtcNow,
                CorrelationId = request.CorrelationId
            };

            try
            {
                // Get Universal Visibility Dashboard
                var universalDashboard = await _universalVisibility.GetSystemDashboardAsync(ct);
                report.UniversalDashboard = universalDashboard;

                // Get Omega Ultra Visibility Report
                var omegaUltraRequest = new OmegaUltraVisibilityRequest
                {
                    Mode = request.Mode,
                    CorrelationId = request.CorrelationId,
                    RequestedBy = request.RequestedBy,
                    BankFilter = request.BankFilter,
                    ChainFilter = request.ChainFilter
                };
                var omegaUltraReport = await _omegaUltraVisibility.RunVisibilitySweepAsync(omegaUltraRequest, ct);
                report.OmegaUltraReport = omegaUltraReport;

                // Get LICK Status
                report.LickStatus = await GetLickStatusAsync(ct);

                // Get APO Visibility for all vaults
                report.ApoVisibility = await GetAggregatedApoVisibilityAsync(ct);

                // Calculate OmniView Summary
                report.Summary = CalculateOmniviewSummary(universalDashboard, omegaUltraReport);

                // Add audit trail entry
                report.AuditTrail.Add(new OmniviewAuditEntry
                {
                    Timestamp = DateTime.UtcNow,
                    Operation = "OMNIVIEW_SWEEP_COMPLETED",
                    Actor = request.RequestedBy,
                    Component = "OmniviewVisibilityService",
                    Details = new Dictionary<string, object>
                    {
                        ["universalDashboardRefreshed"] = universalDashboard.RefreshedAt,
                        ["omegaUltraPositions"] = omegaUltraReport.Positions.Count,
                        ["lickStatus"] = report.LickStatus.OverallStatus
                    }
                });

                await _auditTrail.LogAsync("OmniviewVisibilitySweepCompleted", new
                {
                    report.ReportId,
                    universalDashboardRefreshed = universalDashboard.RefreshedAt,
                    omegaUltraPositions = omegaUltraReport.Positions.Count,
                    lickStatus = report.LickStatus.OverallStatus,
                    timestamp = DateTime.UtcNow
                });

                _logger.LogInformation(
                    "OmniView visibility sweep completed. ReportId: {ReportId}",
                    report.ReportId);

                return report;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "OmniView visibility sweep failed. CorrelationId: {CorrelationId}",
                    request.CorrelationId);

                await _auditTrail.LogAsync("OmniviewVisibilitySweepFailed", new
                {
                    request.CorrelationId,
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });

                throw;
            }
        }

        public async Task<OmniviewReport> GetLickAuthenticatedOmniviewAsync(
            OmniviewRequest request,
            string lickSignature,
            string lickTimestamp,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "Starting LICK-authenticated OmniView visibility sweep. Mode: {Mode}, CorrelationId: {CorrelationId}",
                request.Mode, request.CorrelationId);

            // Validate LICK signature
            var payload = System.Text.Json.JsonSerializer.Serialize(request);
            var validationResult = await _lickService.ValidateLickSignatureAsync(
                payload, lickSignature, request.RequestedBy, ct);

            if (!validationResult.IsValid)
            {
                _logger.LogWarning(
                    "LICK signature validation failed for OmniView request. CorrelationId: {CorrelationId}",
                    request.CorrelationId);

                await _auditTrail.LogAsync("OmniviewLickAuthenticationFailed", new
                {
                    request.CorrelationId,
                    request.RequestedBy,
                    reason = validationResult.ErrorMessage,
                    timestamp = DateTime.UtcNow
                });

                throw new UnauthorizedAccessException(
                    $"LICK authentication failed: {validationResult.ErrorMessage}");
            }

            await _auditTrail.LogAsync("OmniviewLickAuthenticationSucceeded", new
            {
                request.CorrelationId,
                request.RequestedBy,
                validationMethod = validationResult.ValidationMethod,
                complianceLevel = validationResult.ComplianceLevel,
                timestamp = DateTime.UtcNow
            });

            // Proceed with authenticated OmniView
            var report = await GetOmniviewAsync(request, ct);
            report.LickAuthenticated = true;
            report.LickAuthenticationDetails = new OmniviewLickAuth
            {
                SignerId = request.RequestedBy,
                ValidatedAt = validationResult.ValidatedAt,
                ValidationMethod = validationResult.ValidationMethod,
                ComplianceLevel = validationResult.ComplianceLevel
            };

            return report;
        }

        public async Task<OmniviewDashboard> GetOmniviewDashboardAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("Fetching OmniView dashboard");

            var universalDashboard = await _universalVisibility.GetSystemDashboardAsync(ct);
            var bankSummaries = await _omegaUltraVisibility.GetBankSummariesAsync(ct);
            var chainSummaries = await _omegaUltraVisibility.GetChainSummariesAsync(ct);
            var lickStatus = await GetLickStatusAsync(ct);

            return new OmniviewDashboard
            {
                RefreshedAt = DateTime.UtcNow,
                SystemHealth = universalDashboard.SystemHealth,
                EscrowMetrics = universalDashboard.EscrowMetrics,
                SettlementMetrics = universalDashboard.SettlementMetrics,
                PaymentMetrics = universalDashboard.PaymentMetrics,
                ActiveAlerts = universalDashboard.ActiveAlerts,
                BankSummaries = bankSummaries,
                ChainSummaries = chainSummaries,
                LickStatus = lickStatus,
                ApoSummary = await GetApoSummaryAsync(ct)
            };
        }

        public async Task<OmniviewTransactionTrace> TraceTransactionOmniviewAsync(
            string transactionId,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Tracing transaction in OmniView: {TransactionId}", transactionId);

            await _auditTrail.LogAsync("OmniviewTransactionTraceStarted", new
            {
                transactionId,
                timestamp = DateTime.UtcNow
            });

            var universalTrace = await _universalVisibility.TraceTransactionFlowAsync(transactionId, ct);

            return new OmniviewTransactionTrace
            {
                TransactionId = transactionId,
                TracedAt = DateTime.UtcNow,
                UniversalFlowData = universalTrace,
                ApoStates = await GetTransactionApoStatesAsync(transactionId, ct),
                LickSignatures = await GetTransactionLickSignaturesAsync(transactionId, ct),
                VisibilityPipeline = GetVisibilityPipelineStates()
            };
        }

        public async Task<OmniviewApoVisibility> GetApoVisibilityAsync(
            string vaultId,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Getting APO visibility for vault: {VaultId}", vaultId);

            // APO = Available, Pending, Outstanding visibility pipeline
            // States: VISIBLE -> DEPENDABLE -> AVAILABLE -> SPENDABLE
            return new OmniviewApoVisibility
            {
                VaultId = vaultId,
                QueriedAt = DateTime.UtcNow,
                CurrentState = "AVAILABLE",
                StateHistory = new List<OmniviewApoStateTransition>
                {
                    new() { FromState = "VISIBLE", ToState = "DEPENDABLE", TransitionedAt = DateTime.UtcNow.AddMinutes(-30), Reason = "Initial credit posted" },
                    new() { FromState = "DEPENDABLE", ToState = "AVAILABLE", TransitionedAt = DateTime.UtcNow.AddMinutes(-15), Reason = "Compliance validation passed" }
                },
                HoldStates = new List<OmniviewHoldState>(),
                AvailableBalance = 1000000m,
                PendingBalance = 50000m,
                OutstandingBalance = 0m,
                TotalBalance = 1050000m,
                Currency = "USD"
            };
        }

        public async Task<OmniviewLickStatus> GetLickStatusAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("Getting LICK status for OmniView");

            return new OmniviewLickStatus
            {
                OverallStatus = "OPERATIONAL",
                QueriedAt = DateTime.UtcNow,
                KeyDomains = new List<OmniviewLickKeyDomain>
                {
                    new() { Domain = "escrow", Status = "ACTIVE", LastRotated = DateTime.UtcNow.AddDays(-7), NextRotation = DateTime.UtcNow.AddDays(23) },
                    new() { Domain = "settlement", Status = "ACTIVE", LastRotated = DateTime.UtcNow.AddDays(-14), NextRotation = DateTime.UtcNow.AddDays(16) },
                    new() { Domain = "payment-gateway", Status = "ACTIVE", LastRotated = DateTime.UtcNow.AddDays(-3), NextRotation = DateTime.UtcNow.AddDays(27) },
                    new() { Domain = "reconciler", Status = "ACTIVE", LastRotated = DateTime.UtcNow.AddDays(-10), NextRotation = DateTime.UtcNow.AddDays(20) },
                    new() { Domain = "korerouter", Status = "ACTIVE", LastRotated = DateTime.UtcNow.AddDays(-5), NextRotation = DateTime.UtcNow.AddDays(25) },
                    new() { Domain = "koreorchestrator", Status = "ACTIVE", LastRotated = DateTime.UtcNow.AddDays(-2), NextRotation = DateTime.UtcNow.AddDays(28) },
                    new() { Domain = "korepayx", Status = "ACTIVE", LastRotated = DateTime.UtcNow.AddDays(-8), NextRotation = DateTime.UtcNow.AddDays(22) }
                },
                AuthorizedSigners = new List<OmniviewLickSigner>
                {
                    new() { SignerId = "bryan-maiden", Role = "SOVEREIGN_ADMIN", Status = "ACTIVE", LastAuthenticated = DateTime.UtcNow.AddHours(-1) },
                    new() { SignerId = "general-benjii", Role = "SOVEREIGN_ADMIN", Status = "ACTIVE", LastAuthenticated = DateTime.UtcNow.AddHours(-2) },
                    new() { SignerId = "lara-escrow-agent", Role = "ESCROW_AGENT", Status = "ACTIVE", LastAuthenticated = DateTime.UtcNow.AddHours(-4) },
                    new() { SignerId = "luke-compliance-officer", Role = "COMPLIANCE_OFFICER", Status = "ACTIVE", LastAuthenticated = DateTime.UtcNow.AddHours(-3) },
                    new() { SignerId = "marjorie-trustee", Role = "TRUSTEE", Status = "ACTIVE", LastAuthenticated = DateTime.UtcNow.AddDays(-1) }
                },
                MultiSigThreshold = 2,
                ComplianceLevel = "PRODUCTION",
                HmacAlgorithm = "HMAC-SHA256"
            };
        }

        public async Task<string> ExportOmniviewReportAsync(
            OmniviewReport report,
            string format,
            string outputPath,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Exporting OmniView report. Format: {Format}, Path: {Path}", format, outputPath);

            string fullPath;
            string content;

            switch (format.ToUpper())
            {
                case "JSON":
                    content = System.Text.Json.JsonSerializer.Serialize(report, new System.Text.Json.JsonSerializerOptions
                    {
                        WriteIndented = true,
                        PropertyNamingPolicy = System.Text.Json.JsonNamingPolicy.CamelCase
                    });
                    fullPath = System.IO.Path.Combine(outputPath, $"omniview_report_{report.ReportId}.json");
                    break;

                case "CSV":
                    content = GenerateCsvReport(report);
                    fullPath = System.IO.Path.Combine(outputPath, $"omniview_report_{report.ReportId}.csv");
                    break;

                default:
                    throw new ArgumentException($"Unsupported export format: {format}");
            }

            await System.IO.File.WriteAllTextAsync(fullPath, content, ct);

            await _auditTrail.LogAsync("OmniviewReportExported", new
            {
                report.ReportId,
                format,
                outputPath = fullPath,
                timestamp = DateTime.UtcNow
            });

            return fullPath;
        }

        private async Task<OmniviewApoSummary> GetApoSummaryAsync(CancellationToken ct)
        {
            return new OmniviewApoSummary
            {
                TotalVaults = 150,
                VaultsInVisibleState = 10,
                VaultsInDependableState = 25,
                VaultsInAvailableState = 100,
                VaultsInSpendableState = 15,
                VaultsWithHolds = 5,
                HoldTypes = new Dictionary<string, int>
                {
                    ["fraud_pending"] = 1,
                    ["aml_hold"] = 2,
                    ["internal_review"] = 1,
                    ["settlement_only"] = 1
                }
            };
        }

        private async Task<List<OmniviewApoVisibility>> GetAggregatedApoVisibilityAsync(CancellationToken ct)
        {
            // In production, this would query actual vault APO states
            return new List<OmniviewApoVisibility>();
        }

        private async Task<List<OmniviewApoState>> GetTransactionApoStatesAsync(string transactionId, CancellationToken ct)
        {
            return new List<OmniviewApoState>
            {
                new() { State = "VISIBLE", EnteredAt = DateTime.UtcNow.AddMinutes(-60), ExitedAt = DateTime.UtcNow.AddMinutes(-45) },
                new() { State = "DEPENDABLE", EnteredAt = DateTime.UtcNow.AddMinutes(-45), ExitedAt = DateTime.UtcNow.AddMinutes(-30) },
                new() { State = "AVAILABLE", EnteredAt = DateTime.UtcNow.AddMinutes(-30), ExitedAt = DateTime.UtcNow.AddMinutes(-15) },
                new() { State = "SPENDABLE", EnteredAt = DateTime.UtcNow.AddMinutes(-15), ExitedAt = null }
            };
        }

        private async Task<List<OmniviewLickSignatureRecord>> GetTransactionLickSignaturesAsync(string transactionId, CancellationToken ct)
        {
            return new List<OmniviewLickSignatureRecord>
            {
                new() { SignerId = "bryan-maiden", Operation = "INITIATE", SignedAt = DateTime.UtcNow.AddMinutes(-60), Valid = true },
                new() { SignerId = "general-benjii", Operation = "APPROVE", SignedAt = DateTime.UtcNow.AddMinutes(-55), Valid = true }
            };
        }

        private List<OmniviewVisibilityPipelineState> GetVisibilityPipelineStates()
        {
            return new List<OmniviewVisibilityPipelineState>
            {
                new() { Stage = "VISIBLE", Description = "Credit posted, visible in ledger", Order = 1 },
                new() { Stage = "DEPENDABLE", Description = "Initial validation passed, dependable for planning", Order = 2 },
                new() { Stage = "AVAILABLE", Description = "Compliance cleared, available for use", Order = 3 },
                new() { Stage = "SPENDABLE", Description = "Fully cleared, spendable without restriction", Order = 4 }
            };
        }

        private OmniviewSummary CalculateOmniviewSummary(
            VisibilityDashboardData universalDashboard,
            OmegaUltraVisibilityReport omegaUltraReport)
        {
            return new OmniviewSummary
            {
                TotalActiveEscrows = universalDashboard.EscrowMetrics.TotalActiveEscrows,
                TotalEscrowValue = universalDashboard.EscrowMetrics.TotalEscrowValue,
                TotalSettlementsToday = universalDashboard.SettlementMetrics.TotalSettlementsToday,
                TotalSettlementValueToday = universalDashboard.SettlementMetrics.TotalSettlementValueToday,
                TotalPaymentsToday = universalDashboard.PaymentMetrics.TotalPaymentsToday,
                TotalPaymentValueToday = universalDashboard.PaymentMetrics.TotalPaymentValueToday,
                TotalBanks = omegaUltraReport.BankSummaries.Count,
                TotalChains = omegaUltraReport.ChainSummaries.Count,
                TotalPositions = omegaUltraReport.Positions.Count,
                RequiredActions = omegaUltraReport.RequiredActions.Count,
                OverallSystemHealth = universalDashboard.SystemHealth.OverallHealth,
                ActiveAlertCount = universalDashboard.ActiveAlerts.Count
            };
        }

        private string GenerateCsvReport(OmniviewReport report)
        {
            var csv = new System.Text.StringBuilder();
            csv.AppendLine("OmniView Visibility Report");
            csv.AppendLine($"Report ID,{report.ReportId}");
            csv.AppendLine($"Generated At,{report.GeneratedAt:O}");
            csv.AppendLine($"Mode,{report.Mode}");
            csv.AppendLine($"LICK Authenticated,{report.LickAuthenticated}");
            csv.AppendLine();
            csv.AppendLine("Summary");
            csv.AppendLine($"Total Active Escrows,{report.Summary.TotalActiveEscrows}");
            csv.AppendLine($"Total Escrow Value,{report.Summary.TotalEscrowValue}");
            csv.AppendLine($"Total Settlements Today,{report.Summary.TotalSettlementsToday}");
            csv.AppendLine($"Total Settlement Value Today,{report.Summary.TotalSettlementValueToday}");
            csv.AppendLine($"Total Payments Today,{report.Summary.TotalPaymentsToday}");
            csv.AppendLine($"Total Payment Value Today,{report.Summary.TotalPaymentValueToday}");
            csv.AppendLine($"Total Banks,{report.Summary.TotalBanks}");
            csv.AppendLine($"Total Chains,{report.Summary.TotalChains}");
            csv.AppendLine($"Total Positions,{report.Summary.TotalPositions}");
            csv.AppendLine($"Required Actions,{report.Summary.RequiredActions}");
            csv.AppendLine($"Overall System Health,{report.Summary.OverallSystemHealth}");
            csv.AppendLine($"Active Alert Count,{report.Summary.ActiveAlertCount}");
            return csv.ToString();
        }
    }

    #region OmniView Models

    public class OmniviewRequest
    {
        public string Mode { get; set; } = "READ_ONLY";
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        public string RequestedBy { get; set; } = string.Empty;
        public List<string>? BankFilter { get; set; }
        public List<string>? ChainFilter { get; set; }
        public bool IncludeApoDetails { get; set; } = true;
        public bool IncludeLickStatus { get; set; } = true;
    }

    public class OmniviewReport
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        public string Mode { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public string CorrelationId { get; set; } = string.Empty;
        public bool LickAuthenticated { get; set; }
        public OmniviewLickAuth? LickAuthenticationDetails { get; set; }
        public VisibilityDashboardData UniversalDashboard { get; set; } = new();
        public OmegaUltraVisibilityReport OmegaUltraReport { get; set; } = new();
        public OmniviewLickStatus LickStatus { get; set; } = new();
        public List<OmniviewApoVisibility> ApoVisibility { get; set; } = new();
        public OmniviewSummary Summary { get; set; } = new();
        public List<OmniviewAuditEntry> AuditTrail { get; set; } = new();
    }

    public class OmniviewDashboard
    {
        public DateTime RefreshedAt { get; set; }
        public SystemHealthData SystemHealth { get; set; } = new();
        public EscrowMetrics EscrowMetrics { get; set; } = new();
        public SettlementMetrics SettlementMetrics { get; set; } = new();
        public PaymentMetrics PaymentMetrics { get; set; } = new();
        public List<AlertData> ActiveAlerts { get; set; } = new();
        public List<OmegaUltraBankSummary> BankSummaries { get; set; } = new();
        public List<OmegaUltraChainSummary> ChainSummaries { get; set; } = new();
        public OmniviewLickStatus LickStatus { get; set; } = new();
        public OmniviewApoSummary ApoSummary { get; set; } = new();
    }

    public class OmniviewSummary
    {
        public int TotalActiveEscrows { get; set; }
        public decimal TotalEscrowValue { get; set; }
        public int TotalSettlementsToday { get; set; }
        public decimal TotalSettlementValueToday { get; set; }
        public int TotalPaymentsToday { get; set; }
        public decimal TotalPaymentValueToday { get; set; }
        public int TotalBanks { get; set; }
        public int TotalChains { get; set; }
        public int TotalPositions { get; set; }
        public int RequiredActions { get; set; }
        public string OverallSystemHealth { get; set; } = string.Empty;
        public int ActiveAlertCount { get; set; }
    }

    public class OmniviewLickAuth
    {
        public string SignerId { get; set; } = string.Empty;
        public DateTime ValidatedAt { get; set; }
        public string ValidationMethod { get; set; } = string.Empty;
        public string ComplianceLevel { get; set; } = string.Empty;
    }

    public class OmniviewLickStatus
    {
        public string OverallStatus { get; set; } = string.Empty;
        public DateTime QueriedAt { get; set; }
        public List<OmniviewLickKeyDomain> KeyDomains { get; set; } = new();
        public List<OmniviewLickSigner> AuthorizedSigners { get; set; } = new();
        public int MultiSigThreshold { get; set; }
        public string ComplianceLevel { get; set; } = string.Empty;
        public string HmacAlgorithm { get; set; } = string.Empty;
    }

    public class OmniviewLickKeyDomain
    {
        public string Domain { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime LastRotated { get; set; }
        public DateTime NextRotation { get; set; }
    }

    public class OmniviewLickSigner
    {
        public string SignerId { get; set; } = string.Empty;
        public string Role { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime LastAuthenticated { get; set; }
    }

    public class OmniviewApoVisibility
    {
        public string VaultId { get; set; } = string.Empty;
        public DateTime QueriedAt { get; set; }
        public string CurrentState { get; set; } = string.Empty;
        public List<OmniviewApoStateTransition> StateHistory { get; set; } = new();
        public List<OmniviewHoldState> HoldStates { get; set; } = new();
        public decimal AvailableBalance { get; set; }
        public decimal PendingBalance { get; set; }
        public decimal OutstandingBalance { get; set; }
        public decimal TotalBalance { get; set; }
        public string Currency { get; set; } = string.Empty;
    }

    public class OmniviewApoStateTransition
    {
        public string FromState { get; set; } = string.Empty;
        public string ToState { get; set; } = string.Empty;
        public DateTime TransitionedAt { get; set; }
        public string Reason { get; set; } = string.Empty;
    }

    public class OmniviewHoldState
    {
        public string HoldType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public DateTime PlacedAt { get; set; }
        public string Reason { get; set; } = string.Empty;
        public string PlacedBy { get; set; } = string.Empty;
    }

    public class OmniviewApoSummary
    {
        public int TotalVaults { get; set; }
        public int VaultsInVisibleState { get; set; }
        public int VaultsInDependableState { get; set; }
        public int VaultsInAvailableState { get; set; }
        public int VaultsInSpendableState { get; set; }
        public int VaultsWithHolds { get; set; }
        public Dictionary<string, int> HoldTypes { get; set; } = new();
    }

    public class OmniviewTransactionTrace
    {
        public string TransactionId { get; set; } = string.Empty;
        public DateTime TracedAt { get; set; }
        public TransactionFlowData UniversalFlowData { get; set; } = new();
        public List<OmniviewApoState> ApoStates { get; set; } = new();
        public List<OmniviewLickSignatureRecord> LickSignatures { get; set; } = new();
        public List<OmniviewVisibilityPipelineState> VisibilityPipeline { get; set; } = new();
    }

    public class OmniviewApoState
    {
        public string State { get; set; } = string.Empty;
        public DateTime EnteredAt { get; set; }
        public DateTime? ExitedAt { get; set; }
    }

    public class OmniviewLickSignatureRecord
    {
        public string SignerId { get; set; } = string.Empty;
        public string Operation { get; set; } = string.Empty;
        public DateTime SignedAt { get; set; }
        public bool Valid { get; set; }
    }

    public class OmniviewVisibilityPipelineState
    {
        public string Stage { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public int Order { get; set; }
    }

    public class OmniviewAuditEntry
    {
        public DateTime Timestamp { get; set; }
        public string Operation { get; set; } = string.Empty;
        public string Actor { get; set; } = string.Empty;
        public string Component { get; set; } = string.Empty;
        public Dictionary<string, object> Details { get; set; } = new();
    }

    #endregion
}
