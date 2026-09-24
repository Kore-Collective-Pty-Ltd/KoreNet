using System;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Services.TreasuryCryptoPurchase
{
    public interface IComplianceService
    {
        Task<ComplianceCheckResult> CheckComplianceAsync(
            ComplianceCheckRequest request,
            CancellationToken ct = default);

        Task<KycCheckResult> CheckKycAsync(
            string koreId,
            CancellationToken ct = default);

        Task<AmlCheckResult> CheckAmlAsync(
            string koreId,
            decimal amountUsd,
            string? memo,
            CancellationToken ct = default);

        Task<SanctionsCheckResult> CheckSanctionsAsync(
            string walletAddress,
            string? memo,
            CancellationToken ct = default);

        Task<TravelRuleCheckResult> CheckTravelRuleAsync(
            string koreId,
            string walletAddress,
            decimal amountUsd,
            CancellationToken ct = default);

        Task<LimitCheckResult> CheckLimitsAsync(
            string koreId,
            decimal amountUsd,
            CancellationToken ct = default);
    }

    public class KycCheckResult
    {
        public bool Verified { get; set; }
        public string? KycLevel { get; set; }
        public DateTime? VerifiedAt { get; set; }
        public string? FailureReason { get; set; }
    }

    public class AmlCheckResult
    {
        public bool Cleared { get; set; }
        public string? RiskScore { get; set; }
        public string? FailureReason { get; set; }
        public DateTime CheckedAt { get; set; }
    }

    public class SanctionsCheckResult
    {
        public bool Cleared { get; set; }
        public bool OnSanctionsList { get; set; }
        public string? MatchedList { get; set; }
        public string? FailureReason { get; set; }
        public DateTime CheckedAt { get; set; }
    }

    public class TravelRuleCheckResult
    {
        public bool Compliant { get; set; }
        public bool RequiresVaspInfo { get; set; }
        public string? VaspName { get; set; }
        public string? FailureReason { get; set; }
        public DateTime CheckedAt { get; set; }
    }

    public class LimitCheckResult
    {
        public bool WithinLimits { get; set; }
        public decimal DailyLimit { get; set; }
        public decimal DailyUsed { get; set; }
        public decimal TransactionLimit { get; set; }
        public string? FailureReason { get; set; }
    }
}
