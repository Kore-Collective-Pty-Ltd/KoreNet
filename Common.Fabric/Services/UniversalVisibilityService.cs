using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Models;

namespace Common.Fabric.Services
{
    /// <summary>
    /// </summary>
    public interface IUniversalVisibilityService
    {
        Task<VisibilityDashboardData> GetSystemDashboardAsync(CancellationToken ct = default);
        Task<EscrowVisibilityData> GetEscrowVisibilityAsync(string escrowId, CancellationToken ct = default);
        Task<SettlementTrackingData> TrackSettlementAsync(string settlementId, CancellationToken ct = default);
        Task<List<AlertData>> GetActiveAlertsAsync(AlertSeverity? severity = null, CancellationToken ct = default);
        Task<ComplianceVisibilityData> GetComplianceVisibilityAsync(CancellationToken ct = default);
        Task<TransactionFlowData> TraceTransactionFlowAsync(string transactionId, CancellationToken ct = default);
        Task<SystemHealthData> GetSystemHealthAsync(CancellationToken ct = default);
        Task BroadcastOperationAsync(string operation, Dictionary<string, object> parameters);
        Task<PasaRailValidationResult> ValidatePasaRailNodeDeskAsync(string transactionId, string apoState, CancellationToken ct = default);

    }

    public class UniversalVisibilityService : IUniversalVisibilityService
    {
    private static readonly string[] AllModes = new[] { "omnivision", "thermal", "xray", "quantum", "spectral", "deep", "surface", "forensic", "regulatory", "compliance", "sentinel", "guardian", "realtime", "historical", "predictive", "comparative", "differential", "holographic", "multidimensional", "crystalline" };
    public static IReadOnlyList<string> SupportedModes => AllModes;

        private readonly ILogger<UniversalVisibilityService> _logger;
        private readonly IAuditTrail _auditTrail;

        public UniversalVisibilityService(
            ILogger<UniversalVisibilityService> logger,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
        }

        public async Task<VisibilityDashboardData> GetSystemDashboardAsync(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Fetching universal visibility dashboard");

                var escrowMetrics = await GetEscrowMetricsAsync(ct);
                var settlementMetrics = await GetSettlementMetricsAsync(ct);
                var paymentMetrics = await GetPaymentMetricsAsync(ct);
                var systemHealth = await GetSystemHealthAsync(ct);
                var activeAlerts = await GetActiveAlertsAsync(null, ct);

                return new VisibilityDashboardData
                {
                    EscrowMetrics = escrowMetrics,
                    SettlementMetrics = settlementMetrics,
                    PaymentMetrics = paymentMetrics,
                    SystemHealth = systemHealth,
                    ActiveAlerts = activeAlerts,
                    RefreshedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to fetch visibility dashboard");
                throw;
            }
        }

        public async Task<EscrowVisibilityData> GetEscrowVisibilityAsync(
            string escrowId, 
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Fetching escrow visibility for {EscrowId}", escrowId);

                await _auditTrail.LogAsync("UniversalEscrowVisibilityAccessed", new { escrowId });

                using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
                var endpoint = Environment.GetEnvironmentVariable("VISIBILITY_API_ENDPOINT")
                    ?? throw new InvalidOperationException("VISIBILITY_API_ENDPOINT is not configured. Cannot retrieve escrow visibility without a real data source.");
                var response = await httpClient.GetAsync($"{endpoint}/escrow/{escrowId}", ct);
                response.EnsureSuccessStatusCode();
                var result = await response.Content.ReadFromJsonAsync<EscrowVisibilityData>(cancellationToken: ct);
                return result ?? throw new InvalidOperationException("GetEscrowVisibilityAsync returned null response");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to fetch escrow visibility for {EscrowId}", escrowId);
                throw;
            }
        }

        public async Task<SettlementTrackingData> TrackSettlementAsync(
            string settlementId, 
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Tracking settlement {SettlementId}", settlementId);

                await _auditTrail.LogAsync("UniversalSettlementTracked", new { settlementId });

                using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
                var endpoint = Environment.GetEnvironmentVariable("VISIBILITY_API_ENDPOINT")
                    ?? throw new InvalidOperationException("VISIBILITY_API_ENDPOINT is not configured. Cannot retrieve settlement tracking without a real data source.");
                var response = await httpClient.GetAsync($"{endpoint}/settlement/{settlementId}/track", ct);
                response.EnsureSuccessStatusCode();
                var result = await response.Content.ReadFromJsonAsync<SettlementTrackingData>(cancellationToken: ct);
                return result ?? throw new InvalidOperationException("TrackSettlementAsync returned null response");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to track settlement {SettlementId}", settlementId);
                throw;
            }
        }

        public async Task<List<AlertData>> GetActiveAlertsAsync(
            AlertSeverity? severity = null, 
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Fetching active alerts with severity filter: {Severity}", severity?.ToString() ?? "ALL");

                using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
                var endpoint = Environment.GetEnvironmentVariable("VISIBILITY_API_ENDPOINT")
                    ?? throw new InvalidOperationException("VISIBILITY_API_ENDPOINT is not configured. Cannot retrieve active alerts without a real data source.");
                var url = severity.HasValue
                    ? $"{endpoint}/alerts?severity={severity.Value}"
                    : $"{endpoint}/alerts";
                var response = await httpClient.GetAsync(url, ct);
                response.EnsureSuccessStatusCode();
                var result = await response.Content.ReadFromJsonAsync<List<AlertData>>(cancellationToken: ct);
                return result ?? throw new InvalidOperationException("GetActiveAlertsAsync returned null response");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to fetch active alerts");
                throw;
            }
        }

        public async Task<ComplianceVisibilityData> GetComplianceVisibilityAsync(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Fetching compliance visibility data");

                var complianceEndpoint = Environment.GetEnvironmentVariable("COMPLIANCE_API_ENDPOINT")
                    ?? throw new InvalidOperationException("COMPLIANCE_API_ENDPOINT is not configured. Cannot return compliance visibility without a real data source.");

                using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
                var response = await httpClient.GetAsync($"{complianceEndpoint}/visibility/summary", ct);
                response.EnsureSuccessStatusCode();

                var result = await response.Content.ReadFromJsonAsync<ComplianceVisibilityData>(cancellationToken: ct);
                return result ?? throw new InvalidOperationException("Empty compliance visibility response from compliance API");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to fetch compliance visibility");
                throw;
            }
        }

        public async Task<TransactionFlowData> TraceTransactionFlowAsync(
            string transactionId, 
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Tracing transaction flow for {TransactionId}", transactionId);

                await _auditTrail.LogAsync("UniversalTransactionFlowTraced", new { transactionId });

                using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
                var endpoint = Environment.GetEnvironmentVariable("VISIBILITY_API_ENDPOINT")
                    ?? throw new InvalidOperationException("VISIBILITY_API_ENDPOINT is not configured. Cannot retrieve transaction flow without a real data source.");
                var response = await httpClient.GetAsync($"{endpoint}/transaction/{transactionId}/flow", ct);
                response.EnsureSuccessStatusCode();
                var result = await response.Content.ReadFromJsonAsync<TransactionFlowData>(cancellationToken: ct);
                return result ?? throw new InvalidOperationException("TraceTransactionFlowAsync returned null response");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to trace transaction flow for {TransactionId}", transactionId);
                throw;
            }
        }

        public async Task<SystemHealthData> GetSystemHealthAsync(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Fetching system health data");

                using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
                var endpoint = Environment.GetEnvironmentVariable("VISIBILITY_API_ENDPOINT")
                    ?? throw new InvalidOperationException("VISIBILITY_API_ENDPOINT is not configured. Cannot retrieve system health without a real data source.");
                var response = await httpClient.GetAsync($"{endpoint}/health", ct);
                response.EnsureSuccessStatusCode();
                var result = await response.Content.ReadFromJsonAsync<SystemHealthData>(cancellationToken: ct);
                return result ?? throw new InvalidOperationException("GetSystemHealthAsync returned null response");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to fetch system health");
                throw;
            }
        }

        public async Task BroadcastOperationAsync(string operation, Dictionary<string, object> parameters)
        {
            _logger.LogInformation($"Broadcasting operation: {operation}");
            await _auditTrail.LogAsync("OperationBroadcast", new
            {
                operation,
                parameters,
                timestamp = DateTime.UtcNow
            });
        }

        private async Task<EscrowMetrics> GetEscrowMetricsAsync(CancellationToken ct)
        {
            using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
            var endpoint = Environment.GetEnvironmentVariable("VISIBILITY_API_ENDPOINT")
                ?? throw new InvalidOperationException("VISIBILITY_API_ENDPOINT is not configured. Cannot retrieve escrow metrics without a real data source.");
            var response = await httpClient.GetAsync($"{endpoint}/metrics/escrow", ct);
            response.EnsureSuccessStatusCode();
            var result = await response.Content.ReadFromJsonAsync<EscrowMetrics>(cancellationToken: ct);
            return result ?? throw new InvalidOperationException("GetEscrowMetricsAsync returned null response");
        }

        private async Task<SettlementMetrics> GetSettlementMetricsAsync(CancellationToken ct)
        {
            using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
            var endpoint = Environment.GetEnvironmentVariable("VISIBILITY_API_ENDPOINT")
                ?? throw new InvalidOperationException("VISIBILITY_API_ENDPOINT is not configured. Cannot retrieve settlement metrics without a real data source.");
            var response = await httpClient.GetAsync($"{endpoint}/metrics/settlement", ct);
            response.EnsureSuccessStatusCode();
            var result = await response.Content.ReadFromJsonAsync<SettlementMetrics>(cancellationToken: ct);
            return result ?? throw new InvalidOperationException("GetSettlementMetricsAsync returned null response");
        }

        private async Task<PaymentMetrics> GetPaymentMetricsAsync(CancellationToken ct)
        {
            using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
            var endpoint = Environment.GetEnvironmentVariable("VISIBILITY_API_ENDPOINT")
                ?? throw new InvalidOperationException("VISIBILITY_API_ENDPOINT is not configured. Cannot retrieve payment metrics without a real data source.");
            var response = await httpClient.GetAsync($"{endpoint}/metrics/payment", ct);
            response.EnsureSuccessStatusCode();
            var result = await response.Content.ReadFromJsonAsync<PaymentMetrics>(cancellationToken: ct);
            return result ?? throw new InvalidOperationException("GetPaymentMetricsAsync returned null response");
        }

        public async Task<PasaRailValidationResult> ValidatePasaRailNodeDeskAsync(
            string transactionId,
            string apoState,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Validating PASA rail node desk crossing for {TransactionId} at APO state {ApoState}",
                transactionId, apoState);

            var pasaCrossed = false;
            var nodeDeskValidated = false;

            try
            {
                var pasaStatus = await CheckPasaRailStatusAsync(transactionId, ct);
                pasaCrossed = pasaStatus == "CROSSED";
                nodeDeskValidated = pasaCrossed && await ValidateNodeDeskAsync(transactionId, ct);

                if (!pasaCrossed)
                {
                    _logger.LogWarning("PASA rail has NOT crossed for {TransactionId} - blocking APO state transition from {ApoState}",
                        transactionId, apoState);
                }

                if (!nodeDeskValidated)
                {
                    _logger.LogWarning("Node desk validation failed for {TransactionId} - funds must NOT be marked as credited/posted/available",
                        transactionId);
                }

                await _auditTrail.LogAsync("PasaRailNodeDeskValidation", new
                {
                    transactionId,
                    apoState,
                    pasaCrossed,
                    nodeDeskValidated,
                    allowStateTransition = pasaCrossed && nodeDeskValidated,
                    timestamp = DateTime.UtcNow
                });

                return new PasaRailValidationResult
                {
                    TransactionId = transactionId,
                    PasaCrossed = pasaCrossed,
                    NodeDeskValidated = nodeDeskValidated,
                    AllowStateTransition = pasaCrossed && nodeDeskValidated,
                    CurrentApoState = apoState,
                    ValidatedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "PASA rail validation failed for {TransactionId}", transactionId);
                throw;
            }
        }

        private async Task<string> CheckPasaRailStatusAsync(string transactionId, CancellationToken ct)
        {
            using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
            var endpoint = Environment.GetEnvironmentVariable("VISIBILITY_API_ENDPOINT")
                ?? throw new InvalidOperationException("VISIBILITY_API_ENDPOINT is not configured. Cannot check PASA rail status without a real data source.");
            var response = await httpClient.GetAsync($"{endpoint}/pasa/{transactionId}/status", ct);
            response.EnsureSuccessStatusCode();
            var result = await response.Content.ReadFromJsonAsync<string>(cancellationToken: ct);
            return result ?? throw new InvalidOperationException("CheckPasaRailStatusAsync returned null response");
        }

        private async Task<bool> ValidateNodeDeskAsync(string transactionId, CancellationToken ct)
        {
            using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
            var endpoint = Environment.GetEnvironmentVariable("VISIBILITY_API_ENDPOINT")
                ?? throw new InvalidOperationException("VISIBILITY_API_ENDPOINT is not configured. Cannot validate node desk without a real data source.");
            var response = await httpClient.GetAsync($"{endpoint}/nodedesk/{transactionId}/validate", ct);
            response.EnsureSuccessStatusCode();
            var result = await response.Content.ReadFromJsonAsync<bool>(cancellationToken: ct);
            return result;
        }
    }

    public class VisibilityDashboardData
    {
        public EscrowMetrics EscrowMetrics { get; set; } = new();
        public SettlementMetrics SettlementMetrics { get; set; } = new();
        public PaymentMetrics PaymentMetrics { get; set; } = new();
        public SystemHealthData SystemHealth { get; set; } = new();
        public List<AlertData> ActiveAlerts { get; set; } = new();
        public DateTime RefreshedAt { get; set; }
    }

    public class EscrowMetrics
    {
        public int TotalActiveEscrows { get; set; }
        public decimal TotalEscrowValue { get; set; }
        public int EscrowsAwaitingRelease { get; set; }
        public int EscrowsInDispute { get; set; }
        public TimeSpan AverageEscrowDuration { get; set; }
    }

    public class SettlementMetrics
    {
        public int TotalSettlementsToday { get; set; }
        public decimal TotalSettlementValueToday { get; set; }
        public TimeSpan AverageSettlementTime { get; set; }
        public double SuccessRate { get; set; }
        public int PendingSettlements { get; set; }
    }

    public class PaymentMetrics
    {
        public int TotalPaymentsToday { get; set; }
        public decimal TotalPaymentValueToday { get; set; }
        public TimeSpan AveragePaymentTime { get; set; }
        public double SuccessRate { get; set; }
        public int PendingPayments { get; set; }
    }

    public class EscrowVisibilityData
    {
        public string EscrowId { get; set; } = string.Empty;
        public string State { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Depositor { get; set; } = string.Empty;
        public string Beneficiary { get; set; } = string.Empty;
        public string Agent { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public List<VisibilityEscrowCondition> ReleaseConditions { get; set; } = new();
        public List<EscrowEvent> Timeline { get; set; } = new();
        public string ComplianceStatus { get; set; } = string.Empty;
        public List<string> BlockchainAnchors { get; set; } = new();
    }

    public class VisibilityEscrowCondition
    {
        public string ConditionId { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
    }

    public class EscrowEvent
    {
        public DateTime Timestamp { get; set; }
        public string Event { get; set; } = string.Empty;
        public string Actor { get; set; } = string.Empty;
    }

    public class SettlementTrackingData
    {
        public string SettlementId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string CurrentPhase { get; set; } = string.Empty;
        public List<SettlementPhase> Phases { get; set; } = new();
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SourceAccount { get; set; } = string.Empty;
        public string DestinationAccount { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public Dictionary<string, string> ULLBroadcastTargets { get; set; } = new();
        public DateTime StartedAt { get; set; }
        public DateTime? EstimatedCompletionAt { get; set; }
    }

    public class SettlementPhase
    {
        public string Phase { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime? StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
    }

    public class AlertData
    {
        public string AlertId { get; set; } = string.Empty;
        public AlertSeverity Severity { get; set; }
        public string Title { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public string Component { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public bool IsResolved { get; set; }
    }

    public enum AlertSeverity
    {
        Info,
        Warning,
        Critical
    }

    public class ComplianceVisibilityData
    {
        public double OverallComplianceScore { get; set; }
        public List<ComplianceCheck> ComplianceChecks { get; set; } = new();
        public List<string> RecentViolations { get; set; } = new();
        public DateTime NextAuditDate { get; set; }
        public string CertificationStatus { get; set; } = string.Empty;
        public List<string> RegulatoryJurisdictions { get; set; } = new();
    }


    public class TransactionFlowData
    {
        public string TransactionId { get; set; } = string.Empty;
        public List<TransactionFlowStep> FlowSteps { get; set; } = new();
        public TimeSpan TotalDuration { get; set; }
        public string CurrentStatus { get; set; } = string.Empty;
        public string CurrentApoState { get; set; } = string.Empty;
    }

    public class TransactionFlowStep
    {
        public string Step { get; set; } = string.Empty;
        public string Component { get; set; } = string.Empty;
        public DateTime? Timestamp { get; set; }
        public string Status { get; set; } = string.Empty;
    }

    public class SystemHealthData
    {
        public string OverallHealth { get; set; } = string.Empty;
        public Dictionary<string, ComponentHealth> ComponentHealth { get; set; } = new();
        public int ActiveConnections { get; set; }
        public int ThroughputPerSecond { get; set; }
        public double AverageLatencyMs { get; set; }
        public DateTime LastUpdated { get; set; }
    }

    public class ComponentHealth
    {
        public string Status { get; set; } = string.Empty;
        public double Uptime { get; set; }
        public DateTime LastChecked { get; set; }
    }

    public class PasaRailValidationResult
    {
        public string TransactionId { get; set; } = string.Empty;
        public bool PasaCrossed { get; set; }
        public bool NodeDeskValidated { get; set; }
        public bool AllowStateTransition { get; set; }
        public string CurrentApoState { get; set; } = string.Empty;
        public string? ErrorMessage { get; set; }
        public DateTime ValidatedAt { get; set; }
    }

}
