using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.Common.Enums;

namespace Common.Fabric.Services.PostSettlement
{
    public interface IPaymentClassificationService
    {
        Task<PaymentClassificationResult> ClassifyPaymentAsync(Guid paymentId, CancellationToken ct = default);
        Task<PaymentClassificationResult> ClassifyPaymentAsync(PaymentClassificationContext context, CancellationToken ct = default);
        Task<PaymentState> DetermineStateAsync(PaymentClassificationContext context, CancellationToken ct = default);
        Task<VisibilityState> DetermineVisibilityStateAsync(PaymentClassificationContext context, CancellationToken ct = default);
        Task<bool> ShouldFreezePaymentAsync(PaymentState state, CancellationToken ct = default);
        Task<FreezeReason> GetFreezeReasonAsync(PaymentState state, CancellationToken ct = default);
    }

    public class PaymentClassificationContext
    {
        public Guid PaymentId { get; set; }
        public Guid KoreId { get; set; }
        public PaymentState CurrentState { get; set; }
        public VisibilityState CurrentVisibilityState { get; set; }
        public bool IsFrozen { get; set; }
        public PaymentRail Rail { get; set; }
        public DateTime? SubmittedAt { get; set; }
        public DateTime? LastAckAt { get; set; }
        public List<BankAckInfo> BankAcks { get; set; } = new();
        public List<SettlementConfirmationInfo> SettlementConfirmations { get; set; } = new();
        public PostingVisibilityInfo? PostingVisibility { get; set; }
        public TimeSpan AckSlaThreshold { get; set; } = TimeSpan.FromHours(4);
    }

    public class BankAckInfo
    {
        public Guid Id { get; set; }
        public BankRole BankRole { get; set; }
        public AckStatus AckStatus { get; set; }
        public DateTime AckAt { get; set; }
        public string? AckRef { get; set; }
    }

    public class SettlementConfirmationInfo
    {
        public Guid Id { get; set; }
        public ClearingSystem ClearingSystem { get; set; }
        public KoreNet.Common.Enums.SettlementStatus Status { get; set; }
        public DateTime ConfirmedAt { get; set; }
        public string? ClearingRef { get; set; }
    }

    public class PostingVisibilityInfo
    {
        public Guid Id { get; set; }
        public bool IsCustomerVisible { get; set; }
        public bool AvailableBalanceIndicated { get; set; }
        public string? HoldCode { get; set; }
        public string? HoldReason { get; set; }
        public DateTime LastCheckedAt { get; set; }
    }

    public class PaymentClassificationResult
    {
        public bool Success { get; set; }
        public Guid PaymentId { get; set; }
        public PaymentState PreviousState { get; set; }
        public PaymentState NewState { get; set; }
        public VisibilityState PreviousVisibilityState { get; set; }
        public VisibilityState NewVisibilityState { get; set; }
        public bool StateChanged { get; set; }
        public bool ShouldFreeze { get; set; }
        public FreezeReason? FreezeReason { get; set; }
        public bool ShouldArmTrigger { get; set; }
        public SentinelTriggerType? TriggerTypeToArm { get; set; }
        public string? ClassificationReason { get; set; }
        public List<Guid> EvidenceIds { get; set; } = new();
        public DateTime ClassifiedAt { get; set; } = DateTime.UtcNow;
        public string? ErrorMessage { get; set; }
    }
}
