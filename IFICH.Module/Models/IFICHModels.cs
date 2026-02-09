using System;
using System.Collections.Generic;
using IFICH.Module.Enums;
using System.Security.Cryptography;

namespace IFICH.Module.Models
{
    /// <summary>
    /// IFICH Models - Version 7.7.7
    /// Core data models for the Financial & Information Clearing House
    /// </summary>

    #region Recognition Authority Models

    /// <summary>
    /// Recognition Event - A financial event submitted to IFICH for recognition
    /// </summary>
    public class RecognitionEvent
    {
        public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
        public string KoreId { get; set; } = string.Empty;
        public string? Uetr { get; set; }
        public string? Imad { get; set; }
        public string? Omad { get; set; }
        public IFICHEventType EventType { get; set; }
        public RecognitionState CurrentState { get; set; } = RecognitionState.SUBMITTED;
        public RecognitionState? PreviousState { get; set; }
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
        public DateTime SubmittedAt { get; set; } = DateTime.UtcNow;
        public DateTime? ValidatedAt { get; set; }
        public DateTime? AcknowledgedAt { get; set; }
        public DateTime? RecognizedAt { get; set; }
        public DateTime? PromotedAt { get; set; }
        public DateTime? FinalizedAt { get; set; }
        public DateTime? PublishedAt { get; set; }
        public string? RejectionReason { get; set; }
        public string? QuarantineReason { get; set; }
        public string StateChainHash { get; set; } = string.Empty;
        public string? PreviousStateChainHash { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public int StateVersion { get; set; } = 1;
        public List<RecognitionStateTransition> StateHistory { get; set; } = new();
        public Dictionary<string, string> Metadata { get; set; } = new();
        public string? EvidenceRegistryId { get; set; }
        public string? SettlementFinalityId { get; set; }
        public string? NettingBatchId { get; set; }
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime? UpdatedAt { get; set; }
        public string CreatedBy { get; set; } = "system";
        public string? UpdatedBy { get; set; }
    }

    /// <summary>
    /// Recognition State Transition - Record of a state change in the recognition process
    /// </summary>
    public class RecognitionStateTransition
    {
        public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
        public Guid RecognitionEventId { get; set; }
        public RecognitionState FromState { get; set; }
        public RecognitionState ToState { get; set; }
        public DateTime TransitionedAt { get; set; } = DateTime.UtcNow;
        public string TransitionHash { get; set; } = string.Empty;
        public string? PreviousTransitionHash { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public string Actor { get; set; } = "system";
        public string? Evidence { get; set; }
        public string? Reason { get; set; }
        public bool WithinSla { get; set; } = true;
        public TimeSpan? SlaOverage { get; set; }
    }

    /// <summary>
    /// Recognized Liquidity Document (RLD) - Proof of recognized liquidity
    /// </summary>
    public class RecognizedLiquidityDocument
    {
        public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
        public string RldId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string ParticipantId { get; set; } = string.Empty;
        public ParticipantType ParticipantType { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string LiquidityType { get; set; } = string.Empty;
        public DateTime RecognizedAt { get; set; } = DateTime.UtcNow;
        public DateTime? ExpiresAt { get; set; }
        public bool IsActive { get; set; } = true;
        public string RecognitionHash { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public string? SourceEventId { get; set; }
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    /// <summary>
    /// Settlement Finality Record - Final settlement record in the registry
    /// </summary>
    public class SettlementFinalityRecord
    {
        public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
        public string FinalityId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string? Uetr { get; set; }
        public Guid RecognitionEventId { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string DebtorParticipantId { get; set; } = string.Empty;
        public string CreditorParticipantId { get; set; } = string.Empty;
        public DateTime FinalizedAt { get; set; } = DateTime.UtcNow;
        public string FinalityHash { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public bool IsIrrevocable { get; set; } = true;
        public string? NettingBatchId { get; set; }
        public string? EvidenceRegistryId { get; set; }
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    #endregion

    #region Information Clearing Layer Models

    /// <summary>
    /// Notarised Message - A message that has been validated and notarised by IFICH
    /// </summary>
    public class NotarisedMessage
    {
        public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
        public string MessageId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string MessageType { get; set; } = string.Empty;
        public string MessageFormat { get; set; } = string.Empty;
        public string RawMessage { get; set; } = string.Empty;
        public string MessageHash { get; set; } = string.Empty;
        public string SenderParticipantId { get; set; } = string.Empty;
        public string ReceiverParticipantId { get; set; } = string.Empty;
        public DateTime ReceivedAt { get; set; } = DateTime.UtcNow;
        public DateTime? ValidatedAt { get; set; }
        public DateTime NotarisedAt { get; set; } = DateTime.UtcNow;
        public bool IsValid { get; set; }
        public List<string> ValidationErrors { get; set; } = new();
        public string NotarisationHash { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public string? RelatedKoreId { get; set; }
        public string? EvidenceRegistryId { get; set; }
        public Dictionary<string, string> Metadata { get; set; } = new();
        public string? PreviousMessageHash { get; set; }
        public string ChainHash { get; set; } = string.Empty;
        public string NotarisedBy { get; set; } = "IFICH";
    }

    /// <summary>
    /// Notarised Receipt - A receipt that has been notarised by IFICH
    /// </summary>
    public class NotarisedReceipt
    {
        public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
        public string ReceiptId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string ReceiptType { get; set; } = string.Empty;
        public Guid? RelatedMessageId { get; set; }
        public Guid? RelatedEventId { get; set; }
        public string IssuerParticipantId { get; set; } = string.Empty;
        public string RecipientParticipantId { get; set; } = string.Empty;
        public DateTime IssuedAt { get; set; } = DateTime.UtcNow;
        public DateTime NotarisedAt { get; set; } = DateTime.UtcNow;
        public string ReceiptHash { get; set; } = string.Empty;
        public string NotarisationHash { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public string? EvidenceRegistryId { get; set; }
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    /// <summary>
    /// Identity Attestation - An identity attestation issued by IFICH
    /// </summary>
    public class IdentityAttestation
    {
        public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
        public string AttestationId { get; set; } = string.Empty;
        public string SubjectId { get; set; } = string.Empty;
        public string SubjectType { get; set; } = string.Empty;
        public string AttestationType { get; set; } = string.Empty;
        public string IssuerParticipantId { get; set; } = string.Empty;
        public DateTime IssuedAt { get; set; } = DateTime.UtcNow;
        public DateTime? ExpiresAt { get; set; }
        public bool IsActive { get; set; } = true;
        public string AttestationHash { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public string? EvidenceRegistryId { get; set; }
        public Dictionary<string, object> Claims { get; set; } = new();
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    /// <summary>
    /// Transaction Lifecycle Record - Complete lifecycle of a transaction
    /// </summary>
    public class TransactionLifecycleRecord
    {
        public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
        public string LifecycleId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string? Uetr { get; set; }
        public Guid RecognitionEventId { get; set; }
        public List<Guid> MessageIds { get; set; } = new();
        public List<Guid> ReceiptIds { get; set; } = new();
        public List<Guid> StateTransitionIds { get; set; } = new();
        public DateTime StartedAt { get; set; } = DateTime.UtcNow;
        public DateTime? CompletedAt { get; set; }
        public string CurrentStatus { get; set; } = "IN_PROGRESS";
        public string LifecycleHash { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public string? EvidenceRegistryId { get; set; }
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    #endregion

    #region Netting & Reconciliation Models

    /// <summary>
    /// Netting Batch - A batch of transactions to be netted
    /// </summary>
    public class NettingBatch
    {
        public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
        public string BatchId { get; set; } = string.Empty;
        public NettingType NettingType { get; set; }
        public string Currency { get; set; } = "USD";
        public List<Guid> RecognitionEventIds { get; set; } = new();
        public List<NettingPosition> Positions { get; set; } = new();
        public decimal GrossAmount { get; set; }
        public decimal NetAmount { get; set; }
        public decimal NettingEfficiency { get; set; }
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime? ProcessedAt { get; set; }
        public DateTime? SettledAt { get; set; }
        public string Status { get; set; } = "PENDING";
        public string BatchHash { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public string? EvidenceRegistryId { get; set; }
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    /// <summary>
    /// Netting Position - A participant's position in a netting batch
    /// </summary>
    public class NettingPosition
    {
        public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
        public Guid NettingBatchId { get; set; }
        public string ParticipantId { get; set; } = string.Empty;
        public ParticipantType ParticipantType { get; set; }
        public decimal GrossDebit { get; set; }
        public decimal GrossCredit { get; set; }
        public decimal NetPosition { get; set; }
        public bool IsNetDebtor { get; set; }
        public string PositionHash { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
    }

    /// <summary>
    /// Reconciliation Record - A reconciliation between parties
    /// </summary>
    public class ReconciliationRecord
    {
        public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
        public string ReconciliationId { get; set; } = string.Empty;
        public string Party1Id { get; set; } = string.Empty;
        public string Party2Id { get; set; } = string.Empty;
        public string Currency { get; set; } = "USD";
        public decimal Party1Balance { get; set; }
        public decimal Party2Balance { get; set; }
        public decimal Difference { get; set; }
        public bool IsReconciled { get; set; }
        public string? MismatchReason { get; set; }
        public DateTime ReconciledAt { get; set; } = DateTime.UtcNow;
        public string ReconciliationHash { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public string? EvidenceRegistryId { get; set; }
        public List<ReconciliationItem> Items { get; set; } = new();
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    /// <summary>
    /// Reconciliation Item - An individual item in a reconciliation
    /// </summary>
    public class ReconciliationItem
    {
        public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
        public Guid ReconciliationRecordId { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public decimal Party1Amount { get; set; }
        public decimal Party2Amount { get; set; }
        public decimal Difference { get; set; }
        public bool IsMatched { get; set; }
        public string? MismatchReason { get; set; }
    }

    /// <summary>
    /// Liquidity Route - A route for liquidity between participants
    /// </summary>
    public class LiquidityRoute
    {
        public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
        public string RouteId { get; set; } = string.Empty;
        public string SourceParticipantId { get; set; } = string.Empty;
        public string TargetParticipantId { get; set; } = string.Empty;
        public string Currency { get; set; } = "USD";
        public decimal AvailableLiquidity { get; set; }
        public decimal ReservedLiquidity { get; set; }
        public decimal UsedLiquidity { get; set; }
        public bool IsActive { get; set; } = true;
        public int Priority { get; set; } = 1;
        public string RouteHash { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime? UpdatedAt { get; set; }
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    #endregion

    #region Evidence & Truth Registry Models

    /// <summary>
    /// Evidence Registry Entry - An entry in the append-only truth registry
    /// </summary>
    public class EvidenceRegistryEntry
    {
        public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
        public string EntryId { get; set; } = string.Empty;
        public long SequenceNumber { get; set; }
        public EvidenceType EvidenceType { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public string EvidenceHash { get; set; } = string.Empty;
        public string? PreviousEntryHash { get; set; }
        public string ChainHash { get; set; } = string.Empty;
        public string EvidencePayload { get; set; } = string.Empty;
        public DateTime RecordedAt { get; set; } = DateTime.UtcNow;
        public string RecordedBy { get; set; } = "IFICH";
        public string LickSignature { get; set; } = string.Empty;
        public bool IsAnchored { get; set; }
        public string? AnchorHash { get; set; }
        public string? AnchorChain { get; set; }
        public DateTime? AnchoredAt { get; set; }
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    /// <summary>
    /// Legal Replay Request - A request to replay events for legal purposes
    /// </summary>
    public class LegalReplayRequest
    {
        public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
        public string RequestId { get; set; } = string.Empty;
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
        public DateTime RequestedAt { get; set; } = DateTime.UtcNow;
        public DateTime SubmittedAt { get; set; } = DateTime.UtcNow;
        public DateTime? ProcessedAt { get; set; }
        public string Status { get; set; } = "PENDING";
        public string RequestHash { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public Dictionary<string, string> Metadata { get; set; } = new();
        public int EntriesFound { get; set; }
        public string? ExportId { get; set; }
    }

    /// <summary>
    /// Court Admissible Export - An export of evidence for court proceedings
    /// </summary>
    public class CourtAdmissibleExport
    {
        public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
        public string ExportId { get; set; } = string.Empty;
        public Guid LegalReplayRequestId { get; set; }
        public string CourtReference { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = string.Empty;
        public List<Guid> EvidenceEntryIds { get; set; } = new();
        public int TotalEntries { get; set; }
        public DateTime ExportedAt { get; set; } = DateTime.UtcNow;
        public string ExportHash { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public string? ExportPath { get; set; }
        public long? ExportSizeBytes { get; set; }
        public string CertificationStatement { get; set; } = string.Empty;
        public string CertifiedBy { get; set; } = string.Empty;
        public DateTime CertifiedAt { get; set; } = DateTime.UtcNow;
        public Dictionary<string, string> Metadata { get; set; } = new();
        public string ExportFormat { get; set; } = "PDF";
        public string ExportContent { get; set; } = string.Empty;
    }

    #endregion

    #region Capital & Risk Interface Models

    /// <summary>
    /// Capital Position - A participant's capital position
    /// </summary>
    public class CapitalPosition
    {
        public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
        public string PositionId { get; set; } = string.Empty;
        public string ParticipantId { get; set; } = string.Empty;
        public ParticipantType ParticipantType { get; set; }
        public string Currency { get; set; } = "USD";
        public decimal TotalCapital { get; set; }
        public decimal AvailableCapital { get; set; }
        public decimal ReservedCapital { get; set; }
        public decimal RiskWeightedAssets { get; set; }
        public decimal CapitalRatio { get; set; }
        public decimal MinimumCapitalRequirement { get; set; }
        public bool MeetsRequirement { get; set; }
        public DateTime CalculatedAt { get; set; } = DateTime.UtcNow;
        public string PositionHash { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public Dictionary<string, string> Metadata { get; set; } = new();
        public decimal Tier1Capital { get; set; }
        public decimal Tier2Capital { get; set; }
        public decimal MinimumCapitalRatio { get; set; }
        public decimal CapitalBuffer { get; set; }
    }

    /// <summary>
    /// Risk Exposure - A risk exposure record
    /// </summary>
    public class RiskExposure
    {
        public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
        public string ExposureId { get; set; } = string.Empty;
        public string ParticipantId { get; set; } = string.Empty;
        public ParticipantType ParticipantType { get; set; }
        public RiskCategory RiskCategory { get; set; }
        public RiskCategory Category { get; set; }
        public string Currency { get; set; } = "USD";
        public decimal GrossExposure { get; set; }
        public decimal NetExposure { get; set; }
        public decimal CollateralValue { get; set; }
        public decimal CollateralHeld { get; set; }
        public decimal UncollateralisedExposure { get; set; }
        public string? CounterpartyId { get; set; }
        public DateTime CalculatedAt { get; set; } = DateTime.UtcNow;
        public DateTime? ExpiresAt { get; set; }
        public string ExposureHash { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public Dictionary<string, string> Metadata { get; set; } = new();
        public decimal ExposureLimit { get; set; }
        public decimal UtilizationRate { get; set; }
    }

    /// <summary>
    /// Guarantee Record - A guarantee issued or claimed
    /// </summary>
    public class GuaranteeRecord
    {
        public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
        public string GuaranteeId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string GuarantorId { get; set; } = string.Empty;
        public ParticipantType GuarantorType { get; set; }
        public string BeneficiaryId { get; set; } = string.Empty;
        public ParticipantType BeneficiaryType { get; set; }
        public decimal GuaranteeAmount { get; set; }
        public string Currency { get; set; } = "USD";
        public string GuaranteeType { get; set; } = string.Empty;
        public GuaranteeStatus Status { get; set; } = GuaranteeStatus.ACTIVE;
        public DateTime IssuedAt { get; set; } = DateTime.UtcNow;
        public DateTime? ExpiresAt { get; set; }
        public bool IsActive { get; set; } = true;
        public bool IsClaimed { get; set; }
        public DateTime? ClaimedAt { get; set; }
        public decimal? ClaimedAmount { get; set; }
        public string? ClaimReason { get; set; }
        public string GuaranteeHash { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public string? EvidenceRegistryId { get; set; }
        public Dictionary<string, string> Metadata { get; set; } = new();
        public DateTime? RevokedAt { get; set; }
        public string? RevocationReason { get; set; }
    }

    /// <summary>
    /// Systemic Risk Assessment - Assessment of systemic risk
    /// </summary>
    public class SystemicRiskAssessment
    {
        public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
        public string AssessmentId { get; set; } = string.Empty;
        public DateTime AssessedAt { get; set; } = DateTime.UtcNow;
        public decimal SystemicRiskScore { get; set; }
        public decimal ConcentrationRisk { get; set; }
        public decimal InterconnectednessRisk { get; set; }
        public decimal LiquidityRisk { get; set; }
        public decimal OperationalRisk { get; set; }
        public string RiskLevel { get; set; } = "NORMAL";
        public List<string> HighRiskParticipants { get; set; } = new();
        public List<string> Recommendations { get; set; } = new();
        public string AssessmentHash { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public Dictionary<string, string> Metadata { get; set; } = new();
        public decimal TotalSystemExposure { get; set; }
        public decimal SystemicRiskLimit { get; set; }
        public decimal UtilizationRate { get; set; }
        public int ParticipantCount { get; set; }
        public List<string> ConcentrationRisks { get; set; } = new();
    }

    #endregion

    #region Violation & Enforcement Models

    /// <summary>
    /// IFICH Violation - A violation detected by IFICH
    /// </summary>
    public class IFICHViolation
    {
        public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
        public string ViolationId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public IFICHViolationType ViolationType { get; set; }
        public string ViolatorParticipantId { get; set; } = string.Empty;
        public ParticipantType ViolatorType { get; set; }
        public string Description { get; set; } = string.Empty;
        public string Evidence { get; set; } = string.Empty;
        public EscalationTier EscalationTier { get; set; } = EscalationTier.OBSERVATION;
        public DateTime DetectedAt { get; set; } = DateTime.UtcNow;
        public DateTime? ResolvedAt { get; set; }
        public string Status { get; set; } = "OPEN";
        public string? Resolution { get; set; }
        public string ViolationHash { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public string? EvidenceRegistryId { get; set; }
        public List<ViolationEscalation> Escalations { get; set; } = new();
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    /// <summary>
    /// Violation Escalation - An escalation of a violation
    /// </summary>
    public class ViolationEscalation
    {
        public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
        public Guid ViolationId { get; set; }
        public EscalationTier FromTier { get; set; }
        public EscalationTier ToTier { get; set; }
        public DateTime EscalatedAt { get; set; } = DateTime.UtcNow;
        public string Reason { get; set; } = string.Empty;
        public string EscalatedBy { get; set; } = "system";
        public bool RequiresHumanGate { get; set; }
        public string? HumanGateApprover { get; set; }
        public DateTime? HumanGateApprovedAt { get; set; }
        public string EscalationHash { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
    }

    #endregion

    #region Participant Models

    /// <summary>
    /// IFICH Participant - A participant in the IFICH system
    /// </summary>
    public class IFICHParticipant
    {
        public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
        public string ParticipantId { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public ParticipantType ParticipantType { get; set; }
        public string? SwiftCode { get; set; }
        public string? LegalEntityIdentifier { get; set; }
        public string Country { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = string.Empty;
        public bool IsActive { get; set; } = true;
        public bool IsSuspended { get; set; }
        public string? SuspensionReason { get; set; }
        public DateTime OnboardedAt { get; set; } = DateTime.UtcNow;
        public DateTime? SuspendedAt { get; set; }
        public string ParticipantHash { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    #endregion
}
