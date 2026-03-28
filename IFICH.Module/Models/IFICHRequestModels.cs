using System;
using System.Collections.Generic;
using IFICH.Module.Enums;

namespace IFICH.Module.Models
{
    /// <summary>
    /// IFICH Request Models - Version 77777.7.7
    /// Request and result types for IFICH service operations
    /// </summary>

    #region Recognition Authority Request Models

    public class SubmitRecognitionEventRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string? Uetr { get; set; }
        public string? Imad { get; set; }
        public string? Omad { get; set; }
        public IFICHEventType EventType { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string SourceParticipantId { get; set; } = string.Empty;
        public ParticipantType SourceParticipantType { get; set; }
        public string TargetParticipantId { get; set; } = string.Empty;
        public ParticipantType TargetParticipantType { get; set; }
        public string? SourceAccount { get; set; }
        public string? TargetAccount { get; set; }
        public string? SourceBankSwift { get; set; }
        public string? TargetBankSwift { get; set; }
        public string SubmittedBy { get; set; } = "system";
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class StateTransitionContext
    {
        public string Actor { get; set; } = "system";
        public string? Evidence { get; set; }
        public string? Reason { get; set; }
        public string? Reference { get; set; }
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class PromotionContext
    {
        public string Actor { get; set; } = "system";
        public string? LegalBasis { get; set; }
        public string? SettlementSystem { get; set; }
        public string? Reference { get; set; }
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class FinalizationContext
    {
        public string Actor { get; set; } = "system";
        public string? NettingBatchId { get; set; }
        public string? SettlementReference { get; set; }
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class PublicationContext
    {
        public string Actor { get; set; } = "system";
        public bool AnchorToBlockchain { get; set; } = true;
        public string? AnchorChain { get; set; } = "KoreChain";
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class RecognitionEventResult
    {
        public bool Success { get; set; }
        public RecognitionEvent? Event { get; set; }
        public RecognitionState? PreviousState { get; set; }
        public RecognitionState? NewState { get; set; }
        public string? LickSignature { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
        public DateTime ProcessedAt { get; set; } = DateTime.UtcNow;
    }

    public class ValidationResult
    {
        public bool IsValid { get; set; }
        public List<string> Errors { get; set; } = new();
        public List<string> Warnings { get; set; } = new();
        public DateTime ValidatedAt { get; set; } = DateTime.UtcNow;
    }

    public class IssueRldRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string ParticipantId { get; set; } = string.Empty;
        public ParticipantType ParticipantType { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string LiquidityType { get; set; } = string.Empty;
        public DateTime? ExpiresAt { get; set; }
        public string? SourceEventId { get; set; }
        public string IssuedBy { get; set; } = "system";
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class RecordFinalityRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string? Uetr { get; set; }
        public Guid RecognitionEventId { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string DebtorParticipantId { get; set; } = string.Empty;
        public string CreditorParticipantId { get; set; } = string.Empty;
        public string? NettingBatchId { get; set; }
        public string RecordedBy { get; set; } = "system";
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    #endregion

    #region Information Clearing Layer Request Models

    public class NotariseMessageRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string MessageType { get; set; } = string.Empty;
        public string MessageFormat { get; set; } = string.Empty;
        public string RawMessage { get; set; } = string.Empty;
        public string SenderParticipantId { get; set; } = string.Empty;
        public string ReceiverParticipantId { get; set; } = string.Empty;
        public string? RelatedKoreId { get; set; }
        public string NotarisedBy { get; set; } = "system";
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class MessageValidationResult
    {
        public bool IsValid { get; set; }
        public string MessageType { get; set; } = string.Empty;
        public List<string> Errors { get; set; } = new();
        public List<string> Warnings { get; set; } = new();
        public Dictionary<string, object> ParsedFields { get; set; } = new();
        public DateTime ValidatedAt { get; set; } = DateTime.UtcNow;
    }

    public class IssueReceiptRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string ReceiptType { get; set; } = string.Empty;
        public Guid? RelatedMessageId { get; set; }
        public Guid? RelatedEventId { get; set; }
        public string IssuerParticipantId { get; set; } = string.Empty;
        public string RecipientParticipantId { get; set; } = string.Empty;
        public string IssuedBy { get; set; } = "system";
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class IssueAttestationRequest
    {
        public string SubjectId { get; set; } = string.Empty;
        public string SubjectType { get; set; } = string.Empty;
        public string AttestationType { get; set; } = string.Empty;
        public string IssuerParticipantId { get; set; } = string.Empty;
        public DateTime? ExpiresAt { get; set; }
        public Dictionary<string, object> Claims { get; set; } = new();
        public string IssuedBy { get; set; } = "system";
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class CreateLifecycleRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string? Uetr { get; set; }
        public Guid RecognitionEventId { get; set; }
        public string CreatedBy { get; set; } = "system";
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    #endregion

    #region Netting & Reconciliation Request Models

    public class CreateNettingBatchRequest
    {
        public NettingType NettingType { get; set; }
        public string Currency { get; set; } = "USD";
        public List<string> KoreIds { get; set; } = new();
        public string CreatedBy { get; set; } = "system";
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class CreateReconciliationRequest
    {
        public string Party1Id { get; set; } = string.Empty;
        public string Party2Id { get; set; } = string.Empty;
        public string Currency { get; set; } = "USD";
        public DateTime? FromDate { get; set; }
        public DateTime? ToDate { get; set; }
        public string CreatedBy { get; set; } = "system";
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class CreateLiquidityRouteRequest
    {
        public string SourceParticipantId { get; set; } = string.Empty;
        public string TargetParticipantId { get; set; } = string.Empty;
        public string Currency { get; set; } = "USD";
        public decimal InitialLiquidity { get; set; }
        public int Priority { get; set; } = 1;
        public string CreatedBy { get; set; } = "system";
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    #endregion

    #region Evidence & Truth Registry Request Models

    public class RecordEvidenceRequest
    {
        public EvidenceType EvidenceType { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public string EvidencePayload { get; set; } = string.Empty;
        public string RecordedBy { get; set; } = "IFICH";
        public bool AnchorImmediately { get; set; } = false;
        public string? AnchorChain { get; set; }
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class ChainIntegrityResult
    {
        public bool IsValid { get; set; }
        public long FromSequence { get; set; }
        public long ToSequence { get; set; }
        public int EntriesVerified { get; set; }
        public List<string> BrokenLinks { get; set; } = new();
        public DateTime VerifiedAt { get; set; } = DateTime.UtcNow;
    }

    public class AnchorResult
    {
        public bool Success { get; set; }
        public string AnchorHash { get; set; } = string.Empty;
        public string AnchorChain { get; set; } = string.Empty;
        public string? TransactionId { get; set; }
        public int EntriesAnchored { get; set; }
        public DateTime AnchoredAt { get; set; } = DateTime.UtcNow;
        public string? ErrorMessage { get; set; }
    }

    public class SubmitLegalReplayRequest
    {
        public string RequestorId { get; set; } = string.Empty;
        public string RequestorType { get; set; } = string.Empty;
        public string? KoreId { get; set; }
        public string? Uetr { get; set; }
        public DateTime? FromDate { get; set; }
        public DateTime? ToDate { get; set; }
        public List<EvidenceType> EvidenceTypes { get; set; } = new();
        public string Purpose { get; set; } = string.Empty;
        public string? LegalBasis { get; set; }
        public string? CourtReference { get; set; }
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class LegalReplayResult
    {
        public bool Success { get; set; }
        public string RequestId { get; set; } = string.Empty;
        public List<EvidenceRegistryEntry> Entries { get; set; } = new();
        public int TotalEntries { get; set; }
        public DateTime ProcessedAt { get; set; } = DateTime.UtcNow;
        public string? ErrorMessage { get; set; }
    }

    public class ExportForCourtRequest
    {
        public string CourtReference { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = string.Empty;
        public string CertifiedBy { get; set; } = string.Empty;
        public string CertificationStatement { get; set; } = string.Empty;
        public string ExportFormat { get; set; } = "PDF";
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    #endregion

    #region Capital & Risk Interface Request Models

    public class CapitalImpactResult
    {
        public string ParticipantId { get; set; } = string.Empty;
        public decimal CurrentCapital { get; set; }
        public decimal ProjectedCapital { get; set; }
        public decimal Impact { get; set; }
        public decimal CurrentRatio { get; set; }
        public decimal ProjectedRatio { get; set; }
        public bool WouldBreachMinimum { get; set; }
        public DateTime CalculatedAt { get; set; } = DateTime.UtcNow;
    }

    public class RiskLimitCheckResult
    {
        public bool WithinLimits { get; set; }
        public List<RiskLimitBreach> Breaches { get; set; } = new();
        public DateTime CheckedAt { get; set; } = DateTime.UtcNow;
    }

    public class RiskLimitBreach
    {
        public RiskCategory Category { get; set; }
        public string LimitName { get; set; } = string.Empty;
        public decimal Limit { get; set; }
        public decimal CurrentValue { get; set; }
        public decimal ProjectedValue { get; set; }
        public decimal BreachAmount { get; set; }
    }

    public class IssueGuaranteeRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string GuarantorId { get; set; } = string.Empty;
        public ParticipantType GuarantorType { get; set; }
        public string BeneficiaryId { get; set; } = string.Empty;
        public ParticipantType BeneficiaryType { get; set; }
        public decimal GuaranteeAmount { get; set; }
        public string Currency { get; set; } = "USD";
        public string GuaranteeType { get; set; } = string.Empty;
        public DateTime? ExpiresAt { get; set; }
        public string IssuedBy { get; set; } = "system";
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    #endregion

    #region Violation & Enforcement Request Models

    public class RecordViolationRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public IFICHViolationType ViolationType { get; set; }
        public string ViolatorParticipantId { get; set; } = string.Empty;
        public ParticipantType ViolatorType { get; set; }
        public string Description { get; set; } = string.Empty;
        public string Evidence { get; set; } = string.Empty;
        public EscalationTier InitialTier { get; set; } = EscalationTier.OBSERVATION;
        public string RecordedBy { get; set; } = "system";
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class RegisterParticipantRequest
    {
        public string Name { get; set; } = string.Empty;
        public ParticipantType ParticipantType { get; set; }
        public string? SwiftCode { get; set; }
        public string? LegalEntityIdentifier { get; set; }
        public string Country { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = string.Empty;
        public string RegisteredBy { get; set; } = "system";
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    #endregion
}
