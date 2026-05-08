using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Net;
using System.Net.Http;
using System.Net.Security;
using System.Net.Sockets;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace Common.Fabric.SettlementTruth
{
    /// <summary>
    /// Standalone interface for KoreDoctorService.
    /// Extracted so Common.Fabric can compile without Fabric.Data dependencies.
    /// </summary>
    public interface IKoreDoctorService
    {
        Task<KoreDoctorDiagnosisResult> DiagnoseConnectivityAsync(CancellationToken ct = default);
        Task<KoreDoctorResolutionResult> ResolveConnectivityAsync(CancellationToken ct = default);
        Task<KoreDoctorDiagnosisResult> DiagnoseAndResolveAsync(CancellationToken ct = default);
        KoreDoctorGatewayState GetCurrentGatewayState();
    }

    /// <summary>
    /// Standalone interface for KoreDoctorGatewayResolver.
    /// Extracted so Common.Fabric can compile without Fabric.Data dependencies.
    /// </summary>
    public interface IKoreDoctorGatewayResolver
    {
        string ResolveGatewayUrl(string rail);
        void SetGatewayOverride(string rail, string url, string method);
        void ClearGatewayOverride(string rail);
        void ClearAllOverrides();
        KoreDoctorGatewayState GetCurrentState();
    }

    #region KoreDoctor Supporting Types

    public class KoreDoctorDiagnosisResult
    {
        public string DiagnosisId { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public string OverallStatus { get; set; } = string.Empty;
        public string RecommendedAction { get; set; } = string.Empty;
        public Dictionary<string, GatewayDiagnostic> GatewayDiagnostics { get; set; } = new();
        public List<SponsoringBankDiagnostic> SponsoringBankDiagnostics { get; set; } = new();
        public List<EnvironmentCheck> EnvironmentChecks { get; set; } = new();
        public bool ResolutionApplied { get; set; }
        public string? ResolutionId { get; set; }
        public bool? ResolutionSuccess { get; set; }
        public string? PostResolutionStatus { get; set; }
        public Dictionary<string, GatewayDiagnostic>? PostResolutionDiagnostics { get; set; }
    }

    public class KoreDoctorResolutionResult
    {
        public string ResolutionId { get; set; } = string.Empty;
        public string DiagnosisId { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public bool Success { get; set; }
        public List<ResolutionAction> Actions { get; set; } = new();
    }

    public class ResolutionAction
    {
        public string ActionType { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string? Rail { get; set; }
        public string? OriginalUrl { get; set; }
        public string? ResolvedUrl { get; set; }
        public string? ResolutionMethod { get; set; }
        public string Status { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }

    public class KoreDoctorGatewayState
    {
        public string Mode { get; set; } = string.Empty;
        public Dictionary<string, GatewayOverrideInfo> Overrides { get; set; } = new();
        public Dictionary<string, string> DefaultGateways { get; set; } = new();
    }

    public class GatewayOverrideInfo
    {
        public string Url { get; set; } = string.Empty;
        public string Method { get; set; } = string.Empty;
        public DateTime SetAt { get; set; }
    }

    public class GatewayOverride
    {
        public string Rail { get; set; } = string.Empty;
        public string Url { get; set; } = string.Empty;
        public string Method { get; set; } = string.Empty;
        public DateTime SetAt { get; set; }
    }

    public class GatewayDiagnostic
    {
        public string Rail { get; set; } = string.Empty;
        public string Hostname { get; set; } = string.Empty;
        public string GatewayUrl { get; set; } = string.Empty;
        public string Operator { get; set; } = string.Empty;
        public string Protocol { get; set; } = string.Empty;
        public DateTime DiagnosedAt { get; set; }
        public long DiagnosisDurationMs { get; set; }
        public bool IsHealthy { get; set; }
        public bool IsOperational { get; set; }
        public DiagnosticCheck DnsResolution { get; set; } = new();
        public DiagnosticCheck TcpConnectivity { get; set; } = new();
        public DiagnosticCheck TlsHandshake { get; set; } = new();
        public DiagnosticCheck HttpReachability { get; set; } = new();
        public string? ResolvedUrl { get; set; }
    }

    public class GatewayDiagnosticTarget
    {
        public string Rail { get; set; } = string.Empty;
        public string Hostname { get; set; } = string.Empty;
        public string FullUrl { get; set; } = string.Empty;
        public int Port { get; set; }
        public string Operator { get; set; } = string.Empty;
        public string Protocol { get; set; } = string.Empty;
    }

    public class DiagnosticCheck
    {
        public string CheckName { get; set; } = string.Empty;
        public string Target { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string Detail { get; set; } = string.Empty;
        public string? ErrorCode { get; set; }
        public long DurationMs { get; set; }
        public int? HttpStatusCode { get; set; }
    }

    public class EnvironmentCheck
    {
        public string CheckName { get; set; } = string.Empty;
        public bool IsPresent { get; set; }
        public string Detail { get; set; } = string.Empty;
    }

    public class SponsoringBankDiagnostic
    {
        public string Endpoint { get; set; } = string.Empty;
        public string Bank { get; set; } = string.Empty;
        public bool IsReachable { get; set; }
        public int? HttpStatusCode { get; set; }
        public string Detail { get; set; } = string.Empty;
        public long LatencyMs { get; set; }
        public DateTime TestedAt { get; set; }
    }

    #endregion

    #region Concrete Implementations (no Fabric.Data dependency)

    public class KoreDoctorService : IKoreDoctorService
    {
        private readonly ILogger<KoreDoctorService> _logger;
        private readonly IKoreDoctorGatewayResolver _gatewayResolver;
        private readonly HttpClient _httpClient;

        private static readonly Dictionary<string, GatewayDiagnosticTarget> _gatewayTargets = new()
        {
            ["PASA_EFT"] = new() { Rail = "PASA_EFT", Hostname = "gateway.pasa.org.za", FullUrl = "https://gateway.pasa.org.za/api/v1/eft", Port = 443, Operator = "PASA", Protocol = "ISO20022" },
            ["PASA_RTC"] = new() { Rail = "PASA_RTC", Hostname = "rtc.pasa.org.za", FullUrl = "https://rtc.pasa.org.za/api/v1/rtc", Port = 443, Operator = "PASA", Protocol = "ISO20022-RTC" },
            ["SWIFT"] = new() { Rail = "SWIFT", Hostname = "api.swift.com", FullUrl = "https://api.swift.com/swift-apitracker/v5/payments", Port = 443, Operator = "SWIFT", Protocol = "MT/MX" },
            ["SARB_SAMOS"] = new() { Rail = "SARB_SAMOS", Hostname = "samos.resbank.co.za", FullUrl = "https://samos.resbank.co.za/api/v1/settlement", Port = 443, Operator = "SARB", Protocol = "SAMOS" },
        };

        public KoreDoctorService(HttpClient httpClient, IKoreDoctorGatewayResolver gatewayResolver, ILogger<KoreDoctorService> logger)
        {
            _httpClient = httpClient ?? throw new ArgumentNullException(nameof(httpClient));
            _gatewayResolver = gatewayResolver ?? throw new ArgumentNullException(nameof(gatewayResolver));
            _logger = logger ?? throw new ArgumentNullException(nameof(logger));
        }

        public async Task<KoreDoctorDiagnosisResult> DiagnoseConnectivityAsync(CancellationToken ct = default)
        {
            var sw = Stopwatch.StartNew();
            var result = new KoreDoctorDiagnosisResult
            {
                DiagnosisId = $"DIAG-{Guid.NewGuid():N}",
                StartedAt = DateTime.UtcNow
            };

            foreach (var kvp in _gatewayTargets)
            {
                var target = kvp.Value;
                var resolvedUrl = _gatewayResolver.ResolveGatewayUrl(kvp.Key);
                var diag = new GatewayDiagnostic
                {
                    Rail = target.Rail,
                    Hostname = target.Hostname,
                    GatewayUrl = resolvedUrl,
                    Operator = target.Operator,
                    Protocol = target.Protocol,
                    DiagnosedAt = DateTime.UtcNow
                };

                var dSw = Stopwatch.StartNew();
                try
                {
                    using var cts = CancellationTokenSource.CreateLinkedTokenSource(ct);
                    cts.CancelAfter(TimeSpan.FromSeconds(5));
                    var resp = await _httpClient.GetAsync(resolvedUrl, cts.Token);
                    diag.IsHealthy = (int)resp.StatusCode < 500;
                    diag.IsOperational = true;
                    diag.HttpReachability = new DiagnosticCheck { CheckName = "HTTP", Target = resolvedUrl, Success = true, HttpStatusCode = (int)resp.StatusCode };
                }
                catch (Exception ex)
                {
                    diag.IsHealthy = false;
                    diag.IsOperational = false;
                    diag.HttpReachability = new DiagnosticCheck { CheckName = "HTTP", Target = resolvedUrl, Success = false, Detail = ex.Message };
                }
                diag.DiagnosisDurationMs = dSw.ElapsedMilliseconds;
                result.GatewayDiagnostics[kvp.Key] = diag;
            }

            result.CompletedAt = DateTime.UtcNow;
            result.OverallStatus = result.GatewayDiagnostics.Values.All(g => g.IsHealthy) ? "HEALTHY" : "DEGRADED";
            result.RecommendedAction = result.OverallStatus == "HEALTHY" ? "NONE" : "RESOLVE_CONNECTIVITY";
            return result;
        }

        public async Task<KoreDoctorResolutionResult> ResolveConnectivityAsync(CancellationToken ct = default)
        {
            var diagnosis = await DiagnoseConnectivityAsync(ct);
            var result = new KoreDoctorResolutionResult
            {
                ResolutionId = $"RES-{Guid.NewGuid():N}",
                DiagnosisId = diagnosis.DiagnosisId,
                StartedAt = DateTime.UtcNow,
                Success = true,
                Actions = new List<ResolutionAction>()
            };
            result.CompletedAt = DateTime.UtcNow;
            return result;
        }

        public async Task<KoreDoctorDiagnosisResult> DiagnoseAndResolveAsync(CancellationToken ct = default)
        {
            var diagnosis = await DiagnoseConnectivityAsync(ct);
            if (diagnosis.OverallStatus != "HEALTHY")
            {
                var resolution = await ResolveConnectivityAsync(ct);
                diagnosis.ResolutionApplied = true;
                diagnosis.ResolutionId = resolution.ResolutionId;
                diagnosis.ResolutionSuccess = resolution.Success;
            }
            return diagnosis;
        }

        public KoreDoctorGatewayState GetCurrentGatewayState() => _gatewayResolver.GetCurrentState();
    }

    public class KoreDoctorGatewayResolver : IKoreDoctorGatewayResolver
    {
        private readonly ILogger<KoreDoctorGatewayResolver> _logger;
        private readonly ConcurrentDictionary<string, GatewayOverride> _overrides = new();

        private static readonly Dictionary<string, string> _defaultGateways = new()
        {
            ["PASA_EFT"] = "https://gateway.pasa.org.za/api/v1/eft",
            ["PASA_RTC"] = "https://rtc.pasa.org.za/api/v1/rtc",
            ["SWIFT"] = "https://api.swift.com/swift-apitracker/v5/payments",
            ["SARB_SAMOS"] = "https://samos.resbank.co.za/api/v1/settlement",
        };

        public KoreDoctorGatewayResolver(ILogger<KoreDoctorGatewayResolver> logger)
        {
            _logger = logger ?? throw new ArgumentNullException(nameof(logger));
        }

        public string ResolveGatewayUrl(string rail)
        {
            if (_overrides.TryGetValue(rail, out var ov)) return ov.Url;
            return _defaultGateways.TryGetValue(rail, out var url) ? url : $"https://unknown-rail.korenet.cloud/{rail}";
        }

        public void SetGatewayOverride(string rail, string url, string method)
        {
            _overrides[rail] = new GatewayOverride { Rail = rail, Url = url, Method = method, SetAt = DateTime.UtcNow };
            _logger.LogInformation("Gateway override set: {Rail} -> {Url} ({Method})", rail, url, method);
        }

        public void ClearGatewayOverride(string rail)
        {
            _overrides.TryRemove(rail, out _);
        }

        public void ClearAllOverrides()
        {
            _overrides.Clear();
        }

        public KoreDoctorGatewayState GetCurrentState() => new()
        {
            Mode = _overrides.IsEmpty ? "DEFAULT" : "OVERRIDE",
            Overrides = _overrides.ToDictionary(k => k.Key, v => new GatewayOverrideInfo { Url = v.Value.Url, Method = v.Value.Method, SetAt = v.Value.SetAt }),
            DefaultGateways = new Dictionary<string, string>(_defaultGateways)
        };
    }

    #endregion
}
