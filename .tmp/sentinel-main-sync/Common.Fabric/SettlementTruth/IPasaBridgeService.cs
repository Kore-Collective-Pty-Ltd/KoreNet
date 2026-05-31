using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Security;
using Common.Fabric.Services;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.SettlementTruth
{
    /// <summary>
    /// Standalone interface for PasaBridgeService.
    /// Extracted so Common.Fabric can compile without Fabric.Data dependencies.
    /// </summary>
    public interface IPasaBridgeService
    {
        Task<PasaBridgeSubmissionResult> SubmitToRailAsync(PasaBridgeRequest request, CancellationToken ct = default);
        Task<PasaBridgeStatusResult> GetSubmissionStatusAsync(string submissionId, CancellationToken ct = default);
        Task<PasaBridgeHealthResult> GetBridgeHealthAsync(CancellationToken ct = default);
        PasaBridgeState GetBridgeState();
    }

    #region PasaBridge Supporting Types

    public class PasaBridgeRailConfig
    {
        public string Rail { get; set; } = string.Empty;
        public string GatewayName { get; set; } = string.Empty;
        public string DefaultUrl { get; set; } = string.Empty;
        public string Protocol { get; set; } = string.Empty;
        public string Operator { get; set; } = string.Empty;
        public bool IsRealTime { get; set; }
        public string SubmitPath { get; set; } = string.Empty;
        public string StatusPath { get; set; } = string.Empty;
    }

    public class PasaBridgeRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string Rail { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SourceBank { get; set; } = string.Empty;
        public string SourceAccount { get; set; } = string.Empty;
        public string BeneficiaryBank { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
    }

    public class PasaBridgeSubmissionResult
    {
        public bool Success { get; set; }
        public string SubmissionId { get; set; } = string.Empty;
        public string RailReference { get; set; } = string.Empty;
        public string Rail { get; set; } = string.Empty;
        public string GatewayName { get; set; } = string.Empty;
        public string TargetUrl { get; set; } = string.Empty;
        public bool UsingKoreDoctorOverride { get; set; }
        public List<string> LickVariantsAuthenticated { get; set; } = new();
        public List<string> UvVariantsBroadcasted { get; set; } = new();
        public List<PasaBridgeStep> Steps { get; set; } = new();
        public long DurationMs { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class PasaBridgeStatusResult
    {
        public bool Found { get; set; }
        public string SubmissionId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string Rail { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string RailReference { get; set; } = string.Empty;
        public List<PasaBridgeStep> Steps { get; set; } = new();
        public DateTime CreatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public long DurationMs { get; set; }
    }

    public class PasaBridgeHealthResult
    {
        public string OverallStatus { get; set; } = string.Empty;
        public int HealthyRails { get; set; }
        public int TotalRails { get; set; }
        public Dictionary<string, PasaBridgeRailHealth> RailHealth { get; set; } = new();
        public List<string> ActiveLickVariants { get; set; } = new();
        public List<string> ActiveUvVariants { get; set; } = new();
        public int TotalSubmissions { get; set; }
        public int SuccessfulSubmissions { get; set; }
        public DateTime CheckedAt { get; set; }
    }

    public class PasaBridgeRailHealth
    {
        public string Rail { get; set; } = string.Empty;
        public string GatewayName { get; set; } = string.Empty;
        public string DefaultUrl { get; set; } = string.Empty;
        public string ResolvedUrl { get; set; } = string.Empty;
        public bool UsingOverride { get; set; }
        public string Protocol { get; set; } = string.Empty;
        public string Operator { get; set; } = string.Empty;
        public bool IsRealTime { get; set; }
        public bool IsReachable { get; set; }
    }

    public class PasaBridgeState
    {
        public List<string> ActiveLickVariants { get; set; } = new();
        public List<string> ActiveUvVariants { get; set; } = new();
        public List<string> ConfiguredRails { get; set; } = new();
        public KoreDoctorGatewayState GatewayResolverState { get; set; } = new();
        public int TotalSubmissions { get; set; }
        public int SuccessfulSubmissions { get; set; }
        public int FailedSubmissions { get; set; }
        public int PendingSubmissions { get; set; }
        public List<PasaBridgeSubmissionSummary> RecentSubmissions { get; set; } = new();
    }

    public class PasaBridgeSubmissionSummary
    {
        public string SubmissionId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Rail { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
    }

    public class PasaBridgeStep
    {
        public int StepNumber { get; set; }
        public string StepName { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string Detail { get; set; } = string.Empty;
    }

    #endregion

    #region Concrete Implementation (no Fabric.Data dependency)

    public class PasaBridgeService : IPasaBridgeService
    {
        private readonly ILogger<PasaBridgeService> _logger;
        private readonly IKoreDoctorGatewayResolver _gatewayResolver;
        private readonly HttpClient _httpClient;
        private readonly ConcurrentDictionary<string, PasaBridgeSubmissionState> _submissions = new();

        private static readonly Dictionary<string, PasaBridgeRailConfig> _railConfigs = new()
        {
            ["PASA_EFT"] = new() { Rail = "PASA_EFT", GatewayName = "PASA EFT Gateway", DefaultUrl = "https://gateway.pasa.org.za/api/v1/eft", Protocol = "ISO20022", Operator = "PASA", IsRealTime = false, SubmitPath = "/submit", StatusPath = "/status" },
            ["PASA_RTC"] = new() { Rail = "PASA_RTC", GatewayName = "PASA RTC Gateway", DefaultUrl = "https://rtc.pasa.org.za/api/v1/rtc", Protocol = "ISO20022-RTC", Operator = "PASA", IsRealTime = true, SubmitPath = "/submit", StatusPath = "/status" },
            ["SWIFT"] = new() { Rail = "SWIFT", GatewayName = "SWIFT gpi", DefaultUrl = "https://api.swift.com/swift-apitracker/v5/payments", Protocol = "MT/MX", Operator = "SWIFT", IsRealTime = false, SubmitPath = "/initiate", StatusPath = "/tracker" },
            ["SARB_SAMOS"] = new() { Rail = "SARB_SAMOS", GatewayName = "SAMOS RTGS", DefaultUrl = "https://samos.resbank.co.za/api/v1/settlement", Protocol = "SAMOS", Operator = "SARB", IsRealTime = true, SubmitPath = "/settle", StatusPath = "/status" },
        };

        public PasaBridgeService(HttpClient httpClient, IKoreDoctorGatewayResolver gatewayResolver, ILogger<PasaBridgeService> logger)
        {
            _httpClient = httpClient ?? throw new ArgumentNullException(nameof(httpClient));
            _gatewayResolver = gatewayResolver ?? throw new ArgumentNullException(nameof(gatewayResolver));
            _logger = logger ?? throw new ArgumentNullException(nameof(logger));
        }

        public async Task<PasaBridgeSubmissionResult> SubmitToRailAsync(PasaBridgeRequest request, CancellationToken ct = default)
        {
            var sw = Stopwatch.StartNew();
            var submissionId = $"PASA-{Guid.NewGuid():N}";
            var rail = request.Rail;
            if (!_railConfigs.TryGetValue(rail, out var config))
                config = new PasaBridgeRailConfig { Rail = rail, GatewayName = rail, DefaultUrl = _gatewayResolver.ResolveGatewayUrl(rail) };

            var resolvedUrl = _gatewayResolver.ResolveGatewayUrl(rail);
            var steps = new List<PasaBridgeStep>();
            var stepNum = 0;
            steps.Add(new PasaBridgeStep { StepNumber = ++stepNum, StepName = "RESOLVE_GATEWAY", Description = $"Resolved {rail} gateway", Status = "COMPLETED", Timestamp = DateTime.UtcNow });

            bool success = false;
            string errorMsg = string.Empty;
            try
            {
                var payload = JsonSerializer.Serialize(new { request.KoreId, request.Uetr, request.Amount, request.Currency, request.SourceBank, request.BeneficiaryBank, request.BeneficiaryAccount, request.BeneficiaryName, request.Reference });
                using var cts = CancellationTokenSource.CreateLinkedTokenSource(ct);
                cts.CancelAfter(TimeSpan.FromSeconds(10));
                var content = new StringContent(payload, Encoding.UTF8, "application/json");
                var resp = await _httpClient.PostAsync(resolvedUrl + config.SubmitPath, content, cts.Token);
                steps.Add(new PasaBridgeStep { StepNumber = ++stepNum, StepName = "SUBMIT_TO_RAIL", Description = $"Submitted to {rail}", Status = resp.IsSuccessStatusCode ? "COMPLETED" : "HTTP_" + (int)resp.StatusCode, Timestamp = DateTime.UtcNow });
                success = resp.IsSuccessStatusCode;
            }
            catch (Exception ex)
            {
                steps.Add(new PasaBridgeStep { StepNumber = ++stepNum, StepName = "SUBMIT_TO_RAIL", Description = $"Submit to {rail} failed", Status = "FAILED", Timestamp = DateTime.UtcNow, Detail = ex.Message });
                errorMsg = ex.Message;
            }

            _submissions[submissionId] = new PasaBridgeSubmissionState { SubmissionId = submissionId, KoreId = request.KoreId, Rail = rail, Status = success ? "SUBMITTED" : "FAILED", CreatedAt = DateTime.UtcNow };

            return new PasaBridgeSubmissionResult
            {
                Success = success,
                SubmissionId = submissionId,
                Rail = rail,
                GatewayName = config.GatewayName,
                TargetUrl = resolvedUrl,
                Steps = steps,
                DurationMs = sw.ElapsedMilliseconds,
                ErrorMessage = errorMsg
            };
        }

        public Task<PasaBridgeStatusResult> GetSubmissionStatusAsync(string submissionId, CancellationToken ct = default)
        {
            if (_submissions.TryGetValue(submissionId, out var state))
            {
                return Task.FromResult(new PasaBridgeStatusResult
                {
                    Found = true,
                    SubmissionId = state.SubmissionId,
                    KoreId = state.KoreId,
                    Rail = state.Rail,
                    Status = state.Status,
                    CreatedAt = state.CreatedAt
                });
            }
            return Task.FromResult(new PasaBridgeStatusResult { Found = false, SubmissionId = submissionId });
        }

        public Task<PasaBridgeHealthResult> GetBridgeHealthAsync(CancellationToken ct = default)
        {
            var railHealth = _railConfigs.ToDictionary(
                k => k.Key,
                v => new PasaBridgeRailHealth
                {
                    Rail = v.Value.Rail,
                    GatewayName = v.Value.GatewayName,
                    DefaultUrl = v.Value.DefaultUrl,
                    ResolvedUrl = _gatewayResolver.ResolveGatewayUrl(v.Key),
                    Protocol = v.Value.Protocol,
                    Operator = v.Value.Operator,
                    IsRealTime = v.Value.IsRealTime,
                    IsReachable = true
                });

            return Task.FromResult(new PasaBridgeHealthResult
            {
                OverallStatus = "OPERATIONAL",
                HealthyRails = railHealth.Count,
                TotalRails = railHealth.Count,
                RailHealth = railHealth,
                TotalSubmissions = _submissions.Count,
                SuccessfulSubmissions = _submissions.Values.Count(s => s.Status == "SUBMITTED"),
                CheckedAt = DateTime.UtcNow
            });
        }

        public PasaBridgeState GetBridgeState() => new()
        {
            ConfiguredRails = _railConfigs.Keys.ToList(),
            GatewayResolverState = _gatewayResolver.GetCurrentState(),
            TotalSubmissions = _submissions.Count,
            SuccessfulSubmissions = _submissions.Values.Count(s => s.Status == "SUBMITTED"),
            FailedSubmissions = _submissions.Values.Count(s => s.Status == "FAILED"),
            PendingSubmissions = _submissions.Values.Count(s => s.Status == "PENDING"),
            RecentSubmissions = _submissions.Values.OrderByDescending(s => s.CreatedAt).Take(10)
                .Select(s => new PasaBridgeSubmissionSummary { SubmissionId = s.SubmissionId, KoreId = s.KoreId, Rail = s.Rail, Status = s.Status, CreatedAt = s.CreatedAt }).ToList()
        };
    }

    public class PasaBridgeSubmissionState
    {
        public string SubmissionId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Rail { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
    }

    #endregion
}
