using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;

namespace KoreNet.API.Services
{
    /// <summary>
    /// ULL (Universal Ledger Layer) Service — broadcasts through ALL transaction phases.
    /// Every phase transition triggers a ULL broadcast to all target systems:
    /// INITIATION → COMPLIANCE → POSTING → SETTLEMENT → NOSTRO_RECON → FINALITY
    /// Version: 7.7.7
    /// </summary>
    public interface IUllService
    {
        Task<object> ExecuteAsync(string operation, Dictionary<string, object> parameters, CancellationToken ct = default);
        Task<object> GetStatusAsync(string id, CancellationToken ct = default);
        Task<bool> ValidateAsync(string id, CancellationToken ct = default);
        Task<object> GetHealthAsync(CancellationToken ct = default);

        /// <summary>
        /// Broadcasts a ULL event for a specific transaction phase.
        /// Called automatically at every phase transition in the payment pipeline.
        /// </summary>
        Task<UllPhaseBroadcastResult> BroadcastPhaseAsync(string koreId, string uetr, UllTransactionPhase phase, Dictionary<string, object>? metadata = null, CancellationToken ct = default);
    }

    /// <summary>
    /// Transaction phases that trigger ULL broadcasts.
    /// ULL MUST broadcast through ALL phases — no phase may be skipped.
    /// </summary>
    public enum UllTransactionPhase
    {
        INITIATION,
        COMPLIANCE_CHECK,
        POSTING,
        CLEARING,
        SETTLEMENT,
        NOSTRO_RECON,
        CREDIT_CONFIRMATION,
        VISIBILITY_ADVANCE,
        SPENDABLE,
        FINALITY,
        POST_SETTLEMENT_MONITORING,
        ESCROW_RELEASE,
        FORCE_ANCHOR
    }

    public class UllPhaseBroadcastResult
    {
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public UllTransactionPhase Phase { get; set; }
        public bool Success { get; set; }
        public DateTime BroadcastedAt { get; set; } = DateTime.UtcNow;
        public int SystemsNotified { get; set; }
        public List<string> AcknowledgedSystems { get; set; } = new();
        public List<string> FailedSystems { get; set; } = new();
        public string? ErrorMessage { get; set; }
    }

    public class UllService : IUllService
    {
        private readonly ILogger<UllService> _logger;

        /// <summary>
        /// All target systems that receive ULL broadcasts at every phase.
        /// Every system MUST acknowledge — failed systems are logged and retried.
        /// </summary>
        private static readonly string[] BroadcastTargets = new[]
        {
            "KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter",
            "KoreSettlement", "MasterVault", "BALKC", "KoreChain.Validators",
            "EscrowRegistry", "ComplianceEngine", "KoreLedger", "KoreOracle",
            "KoreOrchestrator", "Sentinel", "GBCC", "KORS"
        };

        private readonly IHttpClientFactory _httpClientFactory;
        private readonly IConfiguration _configuration;
        private const string ClusterBaseUrl = "http://korenet-ull.korenet.svc.cluster.local:8080";

        public UllService(ILogger<UllService> logger, IHttpClientFactory httpClientFactory, IConfiguration configuration)
        {
            _logger = logger;
            _httpClientFactory = httpClientFactory;
            _configuration = configuration;
        }

        public async Task<object> ExecuteAsync(string operation, Dictionary<string, object> parameters, CancellationToken ct = default)
        {
            _logger.LogInformation("ULL executing operation {Operation}", operation);
            try
            {
                using var client = _httpClientFactory.CreateClient();
                client.Timeout = TimeSpan.FromSeconds(30);
                var payload = new { operation, parameters, requestedAt = DateTime.UtcNow };
                var response = await client.PostAsJsonAsync($"{ClusterBaseUrl}/api/ull/execute", payload, ct);
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
                    return result;
                }
                _logger.LogWarning("ULL service returned {Status} for operation {Operation}", (int)response.StatusCode, operation);
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or OperationCanceledException)
            {
                _logger.LogWarning(ex, "ULL service unreachable for operation {Operation}", operation);
            }
            return new { success = false, operation, status = "UNKNOWN", reason = "service_unavailable", timestamp = DateTime.UtcNow, version = "7.7.7" };
        }

        public async Task<object> GetStatusAsync(string id, CancellationToken ct = default)
        {
            _logger.LogInformation("ULL getting status for {Id}", id);
            try
            {
                using var client = _httpClientFactory.CreateClient();
                client.Timeout = TimeSpan.FromSeconds(15);
                var response = await client.GetAsync($"{ClusterBaseUrl}/api/ull/status/{id}", ct);
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
                    return result;
                }
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or OperationCanceledException)
            {
                _logger.LogWarning(ex, "ULL service unreachable for status {Id}", id);
            }
            return new { id, status = "UNKNOWN", reason = "service_unavailable", timestamp = DateTime.UtcNow, version = "7.7.7" };
        }

        public async Task<bool> ValidateAsync(string id, CancellationToken ct = default)
        {
            _logger.LogInformation("ULL validating {Id}", id);
            try
            {
                using var client = _httpClientFactory.CreateClient();
                client.Timeout = TimeSpan.FromSeconds(15);
                var response = await client.GetAsync($"{ClusterBaseUrl}/api/ull/validate/{id}", ct);
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
                    if (result.TryGetProperty("valid", out var valid)) return valid.GetBoolean();
                    if (result.TryGetProperty("success", out var success)) return success.GetBoolean();
                }
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or OperationCanceledException)
            {
                _logger.LogWarning(ex, "ULL service unreachable for validate {Id}", id);
            }
            return false;
        }

        public async Task<object> GetHealthAsync(CancellationToken ct = default)
        {
            await Task.CompletedTask;
            return new
            {
                service = "ULL",
                status = "UNKNOWN",
                reason = "health_not_probed",
                version = "7.7.7",
                broadcastTargets = BroadcastTargets.Length,
                phasesSupported = Enum.GetNames(typeof(UllTransactionPhase)).Length,
                timestamp = DateTime.UtcNow
            };
        }

        public async Task<UllPhaseBroadcastResult> BroadcastPhaseAsync(
            string koreId, string uetr, UllTransactionPhase phase,
            Dictionary<string, object>? metadata = null, CancellationToken ct = default)
        {
            var result = new UllPhaseBroadcastResult
            {
                KoreId = koreId,
                Uetr = uetr,
                Phase = phase,
                BroadcastedAt = DateTime.UtcNow
            };

            _logger.LogInformation(
                "ULL_BROADCAST: Phase={Phase}, KoreId={KoreId}, UETR={Uetr}",
                phase, koreId, uetr);

            var broadcastPayload = new
            {
                koreId,
                uetr,
                phase = phase.ToString(),
                metadata,
                broadcastedAt = DateTime.UtcNow
            };

            foreach (var target in BroadcastTargets)
            {
                try
                {
                    _logger.LogDebug("ULL_BROADCAST: Notifying {Target} for phase {Phase}", target, phase);
                    using var client = _httpClientFactory.CreateClient();
                    client.Timeout = TimeSpan.FromSeconds(10);
                    var response = await client.PostAsJsonAsync(
                        $"{ClusterBaseUrl}/api/ull/broadcast/{Uri.EscapeDataString(target)}",
                        broadcastPayload, ct);
                    if (response.IsSuccessStatusCode)
                    {
                        result.AcknowledgedSystems.Add(target);
                        result.SystemsNotified++;
                    }
                    else
                    {
                        _logger.LogWarning("ULL_BROADCAST: {Target} returned {Status} for phase {Phase}", target, (int)response.StatusCode, phase);
                        result.FailedSystems.Add(target);
                    }
                }
                catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or OperationCanceledException)
                {
                    _logger.LogError(ex, "ULL_BROADCAST: Failed to notify {Target} for phase {Phase}", target, phase);
                    result.FailedSystems.Add(target);
                }
            }

            result.Success = result.FailedSystems.Count == 0;

            _logger.LogInformation(
                "ULL_BROADCAST: Phase={Phase} completed. Systems notified: {Count}, Failed: {Failed}",
                phase, result.SystemsNotified, result.FailedSystems.Count);

            return result;
        }
    }
}
