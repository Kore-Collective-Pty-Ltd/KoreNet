using System;
using System.Collections.Generic;

namespace Fabric.Data.Services.SettlementAuthority
{
    /// <summary>
    /// Settlement Authority Models - Version 77777.7.7
    /// Input and result types for Settlement Authority Controller endpoints
    /// </summary>

    #region Input Models

    public class MT103Input
    {
        public string? EventId { get; set; }
        public string? UETR { get; set; }
        public string? TRN { get; set; }
        public string? SenderBIC { get; set; }
        public string? ReceiverBIC { get; set; }
        public string? OrderingCustomer { get; set; }
        public string? BeneficiaryCustomer { get; set; }
        public string? BeneficiaryAccount { get; set; }
        public decimal Amount { get; set; }
        public string? Currency { get; set; }
        public DateTime? ValueDate { get; set; }
        public string? RemittanceInfo { get; set; }
        public string? RawMessage { get; set; }
    }

    public class FedwireInput
    {
        public string? EventId { get; set; }
        public string? UETR { get; set; }
        public string? IMAD { get; set; }
        public string? OMAD { get; set; }
        public string? SenderABA { get; set; }
        public string? ReceiverABA { get; set; }
        public string? SenderReference { get; set; }
        public string? BeneficiaryAccount { get; set; }
        public string? BeneficiaryName { get; set; }
        public decimal Amount { get; set; }
        public string? Currency { get; set; }
        public DateTime? ValueDate { get; set; }
        public string? BusinessFunctionCode { get; set; }
        public string? RawMessage { get; set; }
    }

    public class SEPAInput
    {
        public string? EventId { get; set; }
        public string? UETR { get; set; }
        public string? EndToEndId { get; set; }
        public string? TxId { get; set; }
        public string? DebtorBIC { get; set; }
        public string? CreditorBIC { get; set; }
        public string? DebtorIBAN { get; set; }
        public string? CreditorIBAN { get; set; }
        public string? DebtorName { get; set; }
        public string? CreditorName { get; set; }
        public decimal Amount { get; set; }
        public string? Currency { get; set; }
        public DateTime? RequestedExecutionDate { get; set; }
        public string? RemittanceInfo { get; set; }
        public string? RawMessage { get; set; }
    }

    public class TARGET2Input
    {
        public string? EventId { get; set; }
        public string? UETR { get; set; }
        public string? InstructionId { get; set; }
        public string? SenderBIC { get; set; }
        public string? ReceiverBIC { get; set; }
        public string? SettlementMethod { get; set; }
        public decimal Amount { get; set; }
        public string? Currency { get; set; }
        public DateTime? InterbankSettlementDate { get; set; }
        public string? Priority { get; set; }
        public string? RawMessage { get; set; }
    }

    public class LedgerExposureInput
    {
        public string? EventId { get; set; }
        public string? KoreId { get; set; }
        public string? UETR { get; set; }
        public string? BankName { get; set; }
        public string? BankSwift { get; set; }
        public string? LedgerName { get; set; }
        public string? TrapState { get; set; }
        public string? HoldClassification { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public string? BankNarrative { get; set; }
        public string? KoreNetNarrative { get; set; }
    }

    public class EvidencePackRequest
    {
        public string? EventId { get; set; }
        public string? KoreId { get; set; }
        public string? UETR { get; set; }
        public string? PackType { get; set; }
        public string? TargetRegulator { get; set; }
        public string? Regulator { get; set; }
        public string? Jurisdiction { get; set; }
        public string? BankName { get; set; }
        public string? BankSwift { get; set; }
        public decimal Amount { get; set; }
        public string? Currency { get; set; }
        public bool IncludeTimeline { get; set; } = true;
        public bool IncludeAckProofs { get; set; } = true;
        public bool IncludePostingFailures { get; set; } = true;
        public bool IncludeExposureMap { get; set; } = true;
    }

    public class EscalationTriggerInput
    {
        public string? EventId { get; set; }
        public string? KoreId { get; set; }
        public string? UETR { get; set; }
        public string? EscalationType { get; set; }
        public string? TriggerType { get; set; }
        public string? Trigger { get; set; }
        public string? TriggerReason { get; set; }
        public string? BankName { get; set; }
        public string? BankSwift { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public int? SlaBreachMinutes { get; set; }
        public string? Priority { get; set; }
    }

    public class ForceReleaseNoticeRequest
    {
        public string? EventId { get; set; }
        public string? KoreId { get; set; }
        public string? UETR { get; set; }
        public string? NoticeType { get; set; }
        public string? BankName { get; set; }
        public string? TargetBank { get; set; }
        public string? TargetBankSwift { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public string? Jurisdiction { get; set; }
        public DateTime? Deadline { get; set; }
        public string? LegalBasis { get; set; }
        public string? AuthorizedBy { get; set; }
    }

    public class SubmissionRequest
    {
        public string? EventId { get; set; }
        public string? KoreId { get; set; }
        public string? UETR { get; set; }
        public string? EvidencePackId { get; set; }
        public string? PackId { get; set; }
        public string? TargetRegulator { get; set; }
        public string? Regulator { get; set; }
        public string? Jurisdiction { get; set; }
        public string? SubmissionType { get; set; }
        public string? Priority { get; set; }
        public string? ContactEmail { get; set; }
        public string? ContactPhone { get; set; }
        public string? Notes { get; set; }
    }

    #endregion

    #region Result Models

    public class DeterministicPostingResult
    {
        public string? OperationId { get; set; }
        public string? EventId { get; set; }
        public string? KoreId { get; set; }
        public bool Success { get; set; }
        public bool SettlementAsserted { get; set; }
        public string? PostingStatus { get; set; }
        public string? AssertionReference { get; set; }
        public DateTime? AssertedAt { get; set; }
        public string? SyntheticMt910Reference { get; set; }
        public string? PostingDemandReference { get; set; }
        public string? Message { get; set; }
        public string? Error { get; set; }
        public string? DemandId { get; set; }
    }

    public class LedgerExposureResult
    {
        public string? OperationId { get; set; }
        public string? ExposureId { get; set; }
        public string? EventId { get; set; }
        public string? KoreId { get; set; }
        public bool Success { get; set; }
        public string? TrapState { get; set; }
        public string? HoldClassification { get; set; }
        public string? InferredLedgerName { get; set; }
        public decimal? NarrativeContradictionIndex { get; set; }
        public bool IsExposureActive { get; set; }
        public string? Message { get; set; }
        public string? Error { get; set; }
    }

    public class LedgerExposureReport
    {
        public DateTime GeneratedAt { get; set; }
        public int TotalExposures { get; set; }
        public int ActiveExposures { get; set; }
        public int ResolvedExposures { get; set; }
        public decimal TotalExposedAmount { get; set; }
        public string? Currency { get; set; }
        public List<LedgerExposureSummaryItem> ExposuresByBank { get; set; } = new();
        public List<LedgerExposureSummaryItem> ExposuresByTrapState { get; set; } = new();
        public string? Error { get; set; }
    }

    public class LedgerExposureSummaryItem
    {
        public string? Category { get; set; }
        public int Count { get; set; }
        public decimal TotalAmount { get; set; }
    }

    public class NarrativeContradictionResult
    {
        public string? OperationId { get; set; }
        public string? EventId { get; set; }
        public string? KoreId { get; set; }
        public bool ContradictionDetected { get; set; }
        public decimal ContradictionIndex { get; set; }
        public string? BankNarrative { get; set; }
        public string? KoreNetNarrative { get; set; }
        public string? ContradictionDetails { get; set; }
        public string? RecommendedAction { get; set; }
        public string? Error { get; set; }
    }

    public class EscalationSummary
    {
        public DateTime GeneratedAt { get; set; }
        public int TotalEscalations { get; set; }
        public int ActiveEscalations { get; set; }
        public int PendingHumanGate { get; set; }
        public int ResolvedEscalations { get; set; }
        public int Tier1Count { get; set; }
        public int Tier2Count { get; set; }
        public int Tier3Count { get; set; }
        public decimal TotalEscalatedAmount { get; set; }
        public string? Currency { get; set; }
        public List<EscalationSummaryItem> EscalationsByBank { get; set; } = new();
        public List<EscalationSummaryItem> EscalationsByType { get; set; } = new();
        public string? Error { get; set; }
    }

    public class EscalationSummaryItem
    {
        public string? Category { get; set; }
        public int Count { get; set; }
        public decimal TotalAmount { get; set; }
    }

    public class SettlementAssertionSummary
    {
        public DateTime GeneratedAt { get; set; }
        public int TotalAssertions { get; set; }
        public int WithdrawalReadyCount { get; set; }
        public int PendingCount { get; set; }
        public int SlaBreachedCount { get; set; }
        public decimal TotalAssertedAmount { get; set; }
        public decimal WithdrawalReadyAmount { get; set; }
        public string? Currency { get; set; }
        public List<AssertionSummaryItem> AssertionsByType { get; set; } = new();
        public List<AssertionSummaryItem> AssertionsByBank { get; set; } = new();
        public string? Error { get; set; }
    }

    public class AssertionSummaryItem
    {
        public string? Category { get; set; }
        public int Count { get; set; }
        public decimal TotalAmount { get; set; }
    }

    public class ForceReleaseNoticeResult
    {
        public string? OperationId { get; set; }
        public string? NoticeId { get; set; }
        public string? EventId { get; set; }
        public string? KoreId { get; set; }
        public bool Success { get; set; }
        public string? NoticeStatus { get; set; }
        public string? NoticeReference { get; set; }
        public DateTime? IssuedAt { get; set; }
        public DateTime? Deadline { get; set; }
        public string? PdfPath { get; set; }
        public string? Message { get; set; }
        public string? Error { get; set; }
    }

    public class ForceReleaseNoticeSummary
    {
        public DateTime GeneratedAt { get; set; }
        public int TotalNotices { get; set; }
        public int IssuedCount { get; set; }
        public int AcknowledgedCount { get; set; }
        public int ExpiredCount { get; set; }
        public int ComplianceAchievedCount { get; set; }
        public decimal TotalNoticeAmount { get; set; }
        public string? Currency { get; set; }
        public List<NoticeSummaryItem> NoticesByBank { get; set; } = new();
        public List<NoticeSummaryItem> NoticesByStatus { get; set; } = new();
        public string? Error { get; set; }
    }

    public class NoticeSummaryItem
    {
        public string? Category { get; set; }
        public int Count { get; set; }
        public decimal TotalAmount { get; set; }
    }

    public class SubmissionPolicySummary
    {
        public DateTime GeneratedAt { get; set; }
        public int TotalPolicies { get; set; }
        public int AutoSubmissionEnabled { get; set; }
        public int ManualApprovalRequired { get; set; }
        public int PendingSubmissions { get; set; }
        public int SubmittedCases { get; set; }
        public int AcknowledgedCases { get; set; }
        public int ResolvedCases { get; set; }
        public List<SubmissionPolicyItem> PoliciesByRegulator { get; set; } = new();
        public List<SubmissionPolicyItem> PoliciesByJurisdiction { get; set; } = new();
        public string? Error { get; set; }
    }

    public class SubmissionPolicyItem
    {
        public string? Category { get; set; }
        public int Count { get; set; }
        public bool AutoSubmissionEnabled { get; set; }
    }

    #endregion
}
