using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Services.SAReconciliation
{
    public interface ISAPaymentsReconciliationService
    {
        Task<SAPortfolioExtractionResult> ExtractPortfolioAsync(SAPortfolioExtractionRequest request, CancellationToken ct = default);
        Task<SAReconciliationLayerResult> RunReconciliationLayerAsync(SAReconciliationLayerRequest request, CancellationToken ct = default);
        Task<SAVisibilityEnforcementResult> EnforceVisibilityAsync(SAVisibilityEnforcementRequest request, CancellationToken ct = default);
        Task<SAComplianceClarificationResult> ClarifyComplianceAsync(SAComplianceClarificationRequest request, CancellationToken ct = default);
        Task<SAEvidencePackResult> GenerateEvidencePackAsync(SAEvidencePackRequest request, CancellationToken ct = default);
        Task<SAFullReconciliationResult> RunFullReconciliationAsync(SAFullReconciliationRequest request, CancellationToken ct = default);
    }

    public enum SARailType
    {
        EFT,
        RTC,
        SAMOS,
        SWIFT_MT103,
        ISO20022,
        BANKSERV,
        CROSS_BORDER_INBOUND,
        CROSS_BORDER_OUTBOUND
    }

    public enum SAVisibilityState
    {
        NOT_VISIBLE,
        VISIBLE,
        DEPENDABLE,
        AVAILABLE,
        SPENDABLE
    }

    public enum SATransactionClassification
    {
        SPENDABLE,
        VALID_COMPLIANCE_HOLD,
        REVERSED,
        REJECTED,
        UNDER_DOCUMENTED_REGULATORY_REVIEW,
        UNCLASSIFIED
    }

    public enum SASettlementStatus
    {
        PENDING,
        SETTLED,
        FAILED,
        REVERSED,
        REJECTED,
        UNKNOWN
    }

    public class SAPortfolioExtractionRequest
    {
        public DateTime? FromDate { get; set; }
        public DateTime? ToDate { get; set; }
        public List<SARailType>? RailTypes { get; set; }
        public List<string>? Banks { get; set; }
        public List<SAVisibilityState>? VisibilityStates { get; set; }
        public string? CorrelationId { get; set; }
        public string RequestedBy { get; set; } = string.Empty;
    }

    public class SAPortfolioExtractionResult
    {
        public string ExtractionId { get; set; } = string.Empty;
        public DateTime ExtractedAt { get; set; }
        public int TotalSAPaymentsProcessed { get; set; }
        public Dictionary<string, int> CountByVisibilityState { get; set; } = new();
        public Dictionary<string, int> CountByComplianceHold { get; set; } = new();
        public Dictionary<string, int> CountBySuspenseGL { get; set; } = new();
        public Dictionary<string, int> CountByReturnReversal { get; set; } = new();
        public Dictionary<string, int> CountByRailType { get; set; } = new();
        public Dictionary<string, int> CountByBank { get; set; } = new();
        public Dictionary<string, int> CountBySettlementStatus { get; set; } = new();
        public List<SATransactionSummary> Transactions { get; set; } = new();
        public bool Success { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    public class SATransactionSummary
    {
        public string TransactionId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public SARailType RailType { get; set; }
        public string Bank { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public SAVisibilityState VisibilityState { get; set; }
        public SASettlementStatus SettlementStatus { get; set; }
        public SATransactionClassification Classification { get; set; }
        public string? ComplianceHoldType { get; set; }
        public bool IsInSuspense { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? SettledAt { get; set; }
        public DateTime? PostedAt { get; set; }
    }

    public class SAReconciliationLayerRequest
    {
        public string? ExtractionId { get; set; }
        public List<string>? TransactionIds { get; set; }
        public bool ReconcileAll { get; set; }
        public string? CorrelationId { get; set; }
        public string RequestedBy { get; set; } = string.Empty;
    }

    public class SAReconciliationLayerResult
    {
        public string ReconciliationId { get; set; } = string.Empty;
        public DateTime ReconciledAt { get; set; }
        public int TotalProcessed { get; set; }
        public int SettlementConfirmed { get; set; }
        public int SettlementFailed { get; set; }
        public int CorePostingVerified { get; set; }
        public int CorePostingFailed { get; set; }
        public int ComplianceFlagged { get; set; }
        public int ComplianceCleared { get; set; }
        public int ChannelSynced { get; set; }
        public int ChannelDesynced { get; set; }
        public List<SAReconciliationItem> Items { get; set; } = new();
        public bool Success { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    public class SAReconciliationItem
    {
        public string TransactionId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public bool SettlementReconciled { get; set; }
        public string SettlementStatus { get; set; } = string.Empty;
        public bool CorePostingVerified { get; set; }
        public string CorePostingStatus { get; set; } = string.Empty;
        public bool ComplianceCleared { get; set; }
        public string ComplianceStatus { get; set; } = string.Empty;
        public List<string> ComplianceFlags { get; set; } = new();
        public bool ChannelSynced { get; set; }
        public string ChannelSyncStatus { get; set; } = string.Empty;
        public string RecommendedAction { get; set; } = string.Empty;
        public DateTime ReconciledAt { get; set; }
    }

    public class SAVisibilityEnforcementRequest
    {
        public string? ReconciliationId { get; set; }
        public List<string>? TransactionIds { get; set; }
        public bool EnforceAll { get; set; }
        public string? CorrelationId { get; set; }
        public string RequestedBy { get; set; } = string.Empty;
    }

    public class SAVisibilityEnforcementResult
    {
        public string EnforcementId { get; set; } = string.Empty;
        public DateTime EnforcedAt { get; set; }
        public int TotalProcessed { get; set; }
        public int TransitionedToVisible { get; set; }
        public int TransitionedToDependable { get; set; }
        public int TransitionedToAvailable { get; set; }
        public int TransitionedToSpendable { get; set; }
        public int PostingCasesOpened { get; set; }
        public int BlockedByComplianceHold { get; set; }
        public List<SAVisibilityEnforcementItem> Items { get; set; } = new();
        public bool Success { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    public class SAVisibilityEnforcementItem
    {
        public string TransactionId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public SAVisibilityState PreviousState { get; set; }
        public SAVisibilityState NewState { get; set; }
        public string Action { get; set; } = string.Empty;
        public string? PostingCaseId { get; set; }
        public string? PostingSLADeadline { get; set; }
        public string? BlockReason { get; set; }
        public DateTime EnforcedAt { get; set; }
    }

    public class SAComplianceClarificationRequest
    {
        public List<string>? TransactionIds { get; set; }
        public bool ClarifyAll { get; set; }
        public string? CorrelationId { get; set; }
        public string RequestedBy { get; set; } = string.Empty;
    }

    public class SAComplianceClarificationResult
    {
        public string ClarificationId { get; set; } = string.Empty;
        public DateTime ClarifiedAt { get; set; }
        public int TotalProcessed { get; set; }
        public int HoldsDocumented { get; set; }
        public int HoldsWithoutBasis { get; set; }
        public List<SAComplianceHoldDetail> Holds { get; set; } = new();
        public bool Success { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    public class SAComplianceHoldDetail
    {
        public string TransactionId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string HoldType { get; set; } = string.Empty;
        public string TriggerSource { get; set; } = string.Empty;
        public string Owner { get; set; } = string.Empty;
        public string ExpectedResolutionSLA { get; set; } = string.Empty;
        public string RegulatoryBasis { get; set; } = string.Empty;
        public bool HasDocumentedBasis { get; set; }
        public DateTime HoldPlacedAt { get; set; }
        public DateTime? ExpectedReleaseAt { get; set; }
        public string Status { get; set; } = string.Empty;
    }

    public class SAEvidencePackRequest
    {
        public string? ReconciliationId { get; set; }
        public string? EnforcementId { get; set; }
        public string? CorrelationId { get; set; }
        public string RequestedBy { get; set; } = string.Empty;
    }

    public class SAEvidencePackResult
    {
        public string EvidencePackId { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public SAPortfolioReconciliationReport PortfolioReport { get; set; } = new();
        public SAVisibilityCompletionSummary VisibilitySummary { get; set; } = new();
        public List<SABlockerClassification> BlockerTable { get; set; } = new();
        public List<SASuspenseAccountProof> SuspenseProofs { get; set; } = new();
        public List<SAEscalationMatrixEntry> EscalationMatrix { get; set; } = new();
        public SAFinalPortfolioMetrics FinalMetrics { get; set; } = new();
        public string EvidenceHash { get; set; } = string.Empty;
        public bool Success { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    public class SAPortfolioReconciliationReport
    {
        public Dictionary<string, SABankReconciliationSummary> PerBankSummary { get; set; } = new();
        public Dictionary<string, SARailReconciliationSummary> PerRailSummary { get; set; } = new();
        public int TotalTransactions { get; set; }
        public int ReconciledCount { get; set; }
        public int UnreconciledCount { get; set; }
        public decimal TotalValueZAR { get; set; }
        public DateTime GeneratedAt { get; set; }
    }

    public class SABankReconciliationSummary
    {
        public string BankName { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public int TotalTransactions { get; set; }
        public int Settled { get; set; }
        public int Posted { get; set; }
        public int Spendable { get; set; }
        public int Held { get; set; }
        public int Unreconciled { get; set; }
        public decimal TotalValueZAR { get; set; }
    }

    public class SARailReconciliationSummary
    {
        public string RailType { get; set; } = string.Empty;
        public int TotalTransactions { get; set; }
        public int Settled { get; set; }
        public int Posted { get; set; }
        public int Spendable { get; set; }
        public int Failed { get; set; }
        public decimal TotalValueZAR { get; set; }
    }

    public class SAVisibilityCompletionSummary
    {
        public int TotalTransactions { get; set; }
        public int NotVisible { get; set; }
        public int Visible { get; set; }
        public int Dependable { get; set; }
        public int Available { get; set; }
        public int Spendable { get; set; }
        public int ComplianceHeld { get; set; }
        public double CompletionPercentage { get; set; }
    }

    public class SABlockerClassification
    {
        public string TransactionId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string BlockerType { get; set; } = string.Empty;
        public string BlockerDescription { get; set; } = string.Empty;
        public string ResolutionPath { get; set; } = string.Empty;
        public string Owner { get; set; } = string.Empty;
        public string SLA { get; set; } = string.Empty;
    }

    public class SASuspenseAccountProof
    {
        public string TransactionId { get; set; } = string.Empty;
        public string SuspenseGLAccount { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public DateTime ParkedAt { get; set; }
        public string Reason { get; set; } = string.Empty;
        public string EvidenceRef { get; set; } = string.Empty;
    }

    public class SAEscalationMatrixEntry
    {
        public string TransactionId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string IncidentId { get; set; } = string.Empty;
        public string Bank { get; set; } = string.Empty;
        public string Owner { get; set; } = string.Empty;
        public string SLA { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string SettlementTimestamp { get; set; } = string.Empty;
        public string EscalationTier { get; set; } = string.Empty;
        public DateTime EscalatedAt { get; set; }
    }

    public class SAFinalPortfolioMetrics
    {
        public int TotalTransactions { get; set; }
        public int Spendable { get; set; }
        public int ValidComplianceHold { get; set; }
        public int Reversed { get; set; }
        public int Rejected { get; set; }
        public int UnderDocumentedReview { get; set; }
        public int Unclassified { get; set; }
        public double ClassificationCompletionPercentage { get; set; }
        public bool ZeroUnknownState { get; set; }
    }

    public class SAFullReconciliationRequest
    {
        public DateTime? FromDate { get; set; }
        public DateTime? ToDate { get; set; }
        public List<SARailType>? RailTypes { get; set; }
        public List<string>? Banks { get; set; }
        public string? CorrelationId { get; set; }
        public string RequestedBy { get; set; } = string.Empty;
    }

    public class SAFullReconciliationResult
    {
        public string DirectiveId { get; set; } = string.Empty;
        public DateTime ExecutedAt { get; set; }
        public SAPortfolioExtractionResult PortfolioExtraction { get; set; } = new();
        public SAReconciliationLayerResult ReconciliationLayer { get; set; } = new();
        public SAVisibilityEnforcementResult VisibilityEnforcement { get; set; } = new();
        public SAComplianceClarificationResult ComplianceClarification { get; set; } = new();
        public SAEvidencePackResult EvidencePack { get; set; } = new();
        public bool AllPhasesSucceeded { get; set; }
        public string LickSignature { get; set; } = string.Empty;
    }
}
