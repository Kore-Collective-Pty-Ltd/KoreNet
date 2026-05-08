using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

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
}
