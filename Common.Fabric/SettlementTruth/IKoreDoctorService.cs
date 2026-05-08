using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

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
}
