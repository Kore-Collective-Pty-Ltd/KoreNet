using System;
using System.Collections.Generic;

namespace Fabric.Data.Services.SettlementAuthority
{
    // Type aliases and additional types for SettlementAuthorityController compatibility
    
    // DPE Types
    public class DeterministicPostingResult
    {
        public string? OperationId { get; set; }
        public string? EventId { get; set; }
        public bool Success { get; set; }
        public string? PostingStatus { get; set; }
        public string? Message { get; set; }
        public string? Error { get; set; }
        public bool SettlementAsserted { get; set; }
    }

    public class MT103Input
    {
        public string? EventId { get; set; }
        public string? UETR { get; set; }
        public string? TRN { get; set; }
        public string? SourceBank { get; set; }
        public string? SourceBankSwift { get; set; }
        public string? TargetBank { get; set; }
        public string? TargetBankSwift { get; set; }
        public decimal Amount { get; set; }
        public string? Currency { get; set; }
        public string? RawPayload { get; set; }
    }

    public class FedwireInput
    {
        public string? EventId { get; set; }
        public string? IMAD { get; set; }
        public string? OMAD { get; set; }
        public string? SourceBank { get; set; }
        public string? TargetBank { get; set; }
        public decimal Amount { get; set; }
        public string? Currency { get; set; }
        public string? RawPayload { get; set; }
    }

    public class SEPAInput
    {
        public string? EventId { get; set; }
        public string? UETR { get; set; }
        public string? EndToEndId { get; set; }
        public string? SourceBank { get; set; }
        public string? TargetBank { get; set; }
        public decimal Amount { get; set; }
        public string? Currency { get; set; }
        public string? RawPayload { get; set; }
    }

    public class TARGET2Input
    {
        public string? EventId { get; set; }
        public string? UETR { get; set; }
        public string? SourceBank { get; set; }
        public string? TargetBank { get; set; }
        public decimal Amount { get; set; }
        public string? Currency { get; set; }
        public string? RawPayload { get; set; }
    }

    // BLEM Types
    public class LedgerExposureInput
    {
        public string? EventId { get; set; }
        public string? KoreId { get; set; }
        public string? UETR { get; set; }
        public string? BankName { get; set; }
        public string? BankSwift { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public string? BankNarrative { get; set; }
        public string? KoreNetNarrative { get; set; }
    }

    public class LedgerExposureResult
    {
        public string? OperationId { get; set; }
        public string? ExposureId { get; set; }
        public string? EventId { get; set; }
        public bool Success { get; set; }
        public string? TrapState { get; set; }
        public string? HoldClassification { get; set; }
        public decimal? ContradictionIndex { get; set; }
        public string? Error { get; set; }
    }

    public class LedgerExposureReport
    {
        public string? ReportId { get; set; }
        public string? EventId { get; set; }
        public DateTime GeneratedAt { get; set; }
        public int TotalExposures { get; set; }
        public int ActiveExposures { get; set; }
        public Dictionary<string, int> TrapStateBreakdown { get; set; } = new();
        public decimal TotalExposedAmount { get; set; }
        public double AverageContradictionIndex { get; set; }
    }

    public class NarrativeContradictionResult
    {
        public string? OperationId { get; set; }
        public string? EventId { get; set; }
        public bool Success { get; set; }
        public decimal ContradictionIndex { get; set; }
        public string? ContradictionDetails { get; set; }
        public string? Error { get; set; }
    }

    // Evidence Pack Types
    public class EvidencePackRequest
    {
        public string? EventId { get; set; }
        public string? KoreId { get; set; }
        public string? Regulator { get; set; }
        public string? TargetRegulator { get; set; }
        public string? Jurisdiction { get; set; }
    }

    // Escalation Types
    public class EscalationTriggerInput
    {
        public string? EventId { get; set; }
        public string? KoreId { get; set; }
        public string? UETR { get; set; }
        public string? BankName { get; set; }
        public string? Trigger { get; set; }
        public string? TriggerType { get; set; }
        public string? TriggerDescription { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
    }

    public class EscalationSummary
    {
        public DateTime GeneratedAt { get; set; }
        public int TotalEscalations { get; set; }
        public int ActiveEscalations { get; set; }
        public int ResolvedEscalations { get; set; }
        public int PendingHumanGate { get; set; }
        public Dictionary<int, int> TierBreakdown { get; set; } = new();
        public Dictionary<string, int> BankBreakdown { get; set; } = new();
        public int BreachingSlaCount { get; set; }
        public decimal TotalAmount { get; set; }
        public string? Error { get; set; }
    }

    // Settlement Assertion Types
    public class SettlementAssertionSummary
    {
        public DateTime GeneratedAt { get; set; }
        public int TotalAssertions { get; set; }
        public int WithdrawalReadyCount { get; set; }
        public int SlaBreachedCount { get; set; }
        public decimal TotalAmountAsserted { get; set; }
        public Dictionary<string, int> AssertionsByType { get; set; } = new();
        public string? Error { get; set; }
    }

    // Force Release Notice Types
    public class ForceReleaseNoticeRequest
    {
        public string? EventId { get; set; }
        public string? BankName { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public int? DeadlineHours { get; set; }
    }

    public class ForceReleaseNoticeResult
    {
        public string? OperationId { get; set; }
        public string? NoticeId { get; set; }
        public bool Success { get; set; }
        public string? BankName { get; set; }
        public DateTime? Deadline { get; set; }
        public string? Message { get; set; }
        public string? Error { get; set; }
    }

    public class ForceReleaseNoticeSummary
    {
        public DateTime GeneratedAt { get; set; }
        public int TotalNotices { get; set; }
        public int PendingNotices { get; set; }
        public int DeliveredNotices { get; set; }
        public int OverdueNotices { get; set; }
        public Dictionary<string, int> BankBreakdown { get; set; } = new();
        public decimal TotalAmount { get; set; }
        public string? Error { get; set; }
    }

    // Regulator Submission Types
    public class SubmissionRequest
    {
        public string? EventId { get; set; }
        public string? PackId { get; set; }
        public string? Regulator { get; set; }
        public string? TargetRegulator { get; set; }
        public string? Jurisdiction { get; set; }
    }

    public class SubmissionPolicySummary
    {
        public DateTime GeneratedAt { get; set; }
        public Dictionary<string, string> RegulatorPolicies { get; set; } = new();
        public int TotalCases { get; set; }
        public int PendingApproval { get; set; }
        public int Submitted { get; set; }
        public int Acknowledged { get; set; }
        public string? Error { get; set; }
    }
}
