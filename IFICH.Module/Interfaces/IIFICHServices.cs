using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using IFICH.Module.Enums;
using IFICH.Module.Models;

namespace IFICH.Module.Interfaces
{
    /// <summary>
    /// IFICH Service Interfaces - Version 77777.7.7
    /// Core service interfaces for the Financial & Information Clearing House
    /// </summary>

    #region Recognition Authority Interfaces

    /// <summary>
    /// Recognition Authority Service - The only place where money becomes economically real
    /// </summary>
    public interface IRecognitionAuthorityService
    {
        /// <summary>
        /// Submit a financial event for recognition
        /// </summary>
        Task<RecognitionEventResult> SubmitEventAsync(
            SubmitRecognitionEventRequest request,
            CancellationToken ct = default);

        /// <summary>
        /// Transition an event to a new recognition state
        /// </summary>
        Task<RecognitionEventResult> TransitionStateAsync(
            string koreId,
            RecognitionState targetState,
            StateTransitionContext context,
            CancellationToken ct = default);

        /// <summary>
        /// Get a recognition event by KoreId
        /// </summary>
        Task<RecognitionEvent?> GetEventAsync(
            string koreId,
            CancellationToken ct = default);

        /// <summary>
        /// Get a recognition event by UETR
        /// </summary>
        Task<RecognitionEvent?> GetEventByUetrAsync(
            string uetr,
            CancellationToken ct = default);

        /// <summary>
        /// Get events in a specific state
        /// </summary>
        Task<List<RecognitionEvent>> GetEventsInStateAsync(
            RecognitionState state,
            int limit = 100,
            CancellationToken ct = default);

        /// <summary>
        /// Validate an event against recognition rules
        /// </summary>
        Task<ValidationResult> ValidateEventAsync(
            string koreId,
            CancellationToken ct = default);

        /// <summary>
        /// Promote an event to legal settlement status
        /// </summary>
        Task<RecognitionEventResult> PromoteEventAsync(
            string koreId,
            PromotionContext context,
            CancellationToken ct = default);

        /// <summary>
        /// Finalize an event with settlement finality
        /// </summary>
        Task<SettlementFinalityRecord> FinalizeEventAsync(
            string koreId,
            FinalizationContext context,
            CancellationToken ct = default);

        /// <summary>
        /// Publish an event to the truth registry
        /// </summary>
        Task<RecognitionEventResult> PublishEventAsync(
            string koreId,
            PublicationContext context,
            CancellationToken ct = default);

        /// <summary>
        /// Reject an event
        /// </summary>
        Task<RecognitionEventResult> RejectEventAsync(
            string koreId,
            string reason,
            CancellationToken ct = default);

        /// <summary>
        /// Quarantine an event for investigation
        /// </summary>
        Task<RecognitionEventResult> QuarantineEventAsync(
            string koreId,
            string reason,
            CancellationToken ct = default);
    }

    /// <summary>
    /// Liquidity Recognition Service - Manages Recognized Liquidity Documents (RLDs)
    /// </summary>
    public interface ILiquidityRecognitionService
    {
        /// <summary>
        /// Issue a Recognized Liquidity Document
        /// </summary>
        Task<RecognizedLiquidityDocument> IssueRldAsync(
            IssueRldRequest request,
            CancellationToken ct = default);

        /// <summary>
        /// Get an RLD by ID
        /// </summary>
        Task<RecognizedLiquidityDocument?> GetRldAsync(
            string rldId,
            CancellationToken ct = default);

        /// <summary>
        /// Get RLDs for a participant
        /// </summary>
        Task<List<RecognizedLiquidityDocument>> GetRldsForParticipantAsync(
            string participantId,
            CancellationToken ct = default);

        /// <summary>
        /// Revoke an RLD
        /// </summary>
        Task<bool> RevokeRldAsync(
            string rldId,
            string reason,
            CancellationToken ct = default);

        /// <summary>
        /// Verify an RLD is valid
        /// </summary>
        Task<bool> VerifyRldAsync(
            string rldId,
            CancellationToken ct = default);
    }

    /// <summary>
    /// Settlement Finality Service - Manages the Settlement Finality Registry
    /// </summary>
    public interface ISettlementFinalityService
    {
        /// <summary>
        /// Record settlement finality
        /// </summary>
        Task<SettlementFinalityRecord> RecordFinalityAsync(
            RecordFinalityRequest request,
            CancellationToken ct = default);

        /// <summary>
        /// Get a finality record by ID
        /// </summary>
        Task<SettlementFinalityRecord?> GetFinalityRecordAsync(
            string finalityId,
            CancellationToken ct = default);

        /// <summary>
        /// Get finality record by KoreId
        /// </summary>
        Task<SettlementFinalityRecord?> GetFinalityRecordByKoreIdAsync(
            string koreId,
            CancellationToken ct = default);

        /// <summary>
        /// Verify settlement finality
        /// </summary>
        Task<bool> VerifyFinalityAsync(
            string finalityId,
            CancellationToken ct = default);

        /// <summary>
        /// Get finality records for a participant
        /// </summary>
        Task<List<SettlementFinalityRecord>> GetFinalityRecordsForParticipantAsync(
            string participantId,
            DateTime? fromDate,
            DateTime? toDate,
            CancellationToken ct = default);
    }

    #endregion

    #region Information Clearing Layer Interfaces

    /// <summary>
    /// Message Notarisation Service - Validates and notarises messages
    /// </summary>
    public interface IMessageNotarisationService
    {
        /// <summary>
        /// Submit a message for notarisation
        /// </summary>
        Task<NotarisedMessage> NotariseMessageAsync(
            NotariseMessageRequest request,
            CancellationToken ct = default);

        /// <summary>
        /// Get a notarised message by ID
        /// </summary>
        Task<NotarisedMessage?> GetNotarisedMessageAsync(
            string messageId,
            CancellationToken ct = default);

        /// <summary>
        /// Validate a message against schema and business rules
        /// </summary>
        Task<MessageValidationResult> ValidateMessageAsync(
            string messageType,
            string rawMessage,
            CancellationToken ct = default);

        /// <summary>
        /// Verify a message's notarisation
        /// </summary>
        Task<bool> VerifyNotarisationAsync(
            string messageId,
            CancellationToken ct = default);

        /// <summary>
        /// Get messages for a KoreId
        /// </summary>
        Task<List<NotarisedMessage>> GetMessagesForKoreIdAsync(
            string koreId,
            CancellationToken ct = default);
    }

    /// <summary>
    /// Receipt Notarisation Service - Notarises receipts
    /// </summary>
    public interface IReceiptNotarisationService
    {
        /// <summary>
        /// Issue a notarised receipt
        /// </summary>
        Task<NotarisedReceipt> IssueReceiptAsync(
            IssueReceiptRequest request,
            CancellationToken ct = default);

        /// <summary>
        /// Get a notarised receipt by ID
        /// </summary>
        Task<NotarisedReceipt?> GetReceiptAsync(
            string receiptId,
            CancellationToken ct = default);

        /// <summary>
        /// Verify a receipt's notarisation
        /// </summary>
        Task<bool> VerifyReceiptAsync(
            string receiptId,
            CancellationToken ct = default);

        /// <summary>
        /// Get receipts for a KoreId
        /// </summary>
        Task<List<NotarisedReceipt>> GetReceiptsForKoreIdAsync(
            string koreId,
            CancellationToken ct = default);
    }

    /// <summary>
    /// Identity Attestation Service - Issues and verifies identity attestations
    /// </summary>
    public interface IIdentityAttestationService
    {
        /// <summary>
        /// Issue an identity attestation
        /// </summary>
        Task<IdentityAttestation> IssueAttestationAsync(
            IssueAttestationRequest request,
            CancellationToken ct = default);

        /// <summary>
        /// Get an attestation by ID
        /// </summary>
        Task<IdentityAttestation?> GetAttestationAsync(
            string attestationId,
            CancellationToken ct = default);

        /// <summary>
        /// Verify an attestation
        /// </summary>
        Task<bool> VerifyAttestationAsync(
            string attestationId,
            CancellationToken ct = default);

        /// <summary>
        /// Revoke an attestation
        /// </summary>
        Task<bool> RevokeAttestationAsync(
            string attestationId,
            string reason,
            CancellationToken ct = default);

        /// <summary>
        /// Get attestations for a subject
        /// </summary>
        Task<List<IdentityAttestation>> GetAttestationsForSubjectAsync(
            string subjectId,
            CancellationToken ct = default);
    }

    /// <summary>
    /// Transaction Lifecycle Service - Tracks complete transaction lifecycles
    /// </summary>
    public interface ITransactionLifecycleService
    {
        /// <summary>
        /// Create a transaction lifecycle record
        /// </summary>
        Task<TransactionLifecycleRecord> CreateLifecycleAsync(
            CreateLifecycleRequest request,
            CancellationToken ct = default);

        /// <summary>
        /// Get a lifecycle record by ID
        /// </summary>
        Task<TransactionLifecycleRecord?> GetLifecycleAsync(
            string lifecycleId,
            CancellationToken ct = default);

        /// <summary>
        /// Get lifecycle by KoreId
        /// </summary>
        Task<TransactionLifecycleRecord?> GetLifecycleByKoreIdAsync(
            string koreId,
            CancellationToken ct = default);

        /// <summary>
        /// Update lifecycle status
        /// </summary>
        Task<TransactionLifecycleRecord> UpdateLifecycleStatusAsync(
            string lifecycleId,
            string status,
            CancellationToken ct = default);

        /// <summary>
        /// Complete a lifecycle
        /// </summary>
        Task<TransactionLifecycleRecord> CompleteLifecycleAsync(
            string lifecycleId,
            CancellationToken ct = default);
    }

    #endregion

    #region Netting & Reconciliation Interfaces

    /// <summary>
    /// Netting Engine Service - Performs netting operations
    /// </summary>
    public interface INettingEngineService
    {
        /// <summary>
        /// Create a netting batch
        /// </summary>
        Task<NettingBatch> CreateBatchAsync(
            CreateNettingBatchRequest request,
            CancellationToken ct = default);

        /// <summary>
        /// Add events to a netting batch
        /// </summary>
        Task<NettingBatch> AddEventsToBatchAsync(
            string batchId,
            List<string> koreIds,
            CancellationToken ct = default);

        /// <summary>
        /// Process a netting batch
        /// </summary>
        Task<NettingBatch> ProcessBatchAsync(
            string batchId,
            CancellationToken ct = default);

        /// <summary>
        /// Settle a netting batch
        /// </summary>
        Task<NettingBatch> SettleBatchAsync(
            string batchId,
            CancellationToken ct = default);

        /// <summary>
        /// Get a netting batch by ID
        /// </summary>
        Task<NettingBatch?> GetBatchAsync(
            string batchId,
            CancellationToken ct = default);

        /// <summary>
        /// Get positions for a participant
        /// </summary>
        Task<List<NettingPosition>> GetPositionsForParticipantAsync(
            string participantId,
            CancellationToken ct = default);

        /// <summary>
        /// Calculate netting efficiency
        /// </summary>
        Task<decimal> CalculateNettingEfficiencyAsync(
            string batchId,
            CancellationToken ct = default);
    }

    /// <summary>
    /// Reconciliation Service - Performs reconciliation between parties
    /// </summary>
    public interface IReconciliationService
    {
        /// <summary>
        /// Create a reconciliation record
        /// </summary>
        Task<ReconciliationRecord> CreateReconciliationAsync(
            CreateReconciliationRequest request,
            CancellationToken ct = default);

        /// <summary>
        /// Perform reconciliation
        /// </summary>
        Task<ReconciliationRecord> PerformReconciliationAsync(
            string reconciliationId,
            CancellationToken ct = default);

        /// <summary>
        /// Get a reconciliation record by ID
        /// </summary>
        Task<ReconciliationRecord?> GetReconciliationAsync(
            string reconciliationId,
            CancellationToken ct = default);

        /// <summary>
        /// Get reconciliation records for a party
        /// </summary>
        Task<List<ReconciliationRecord>> GetReconciliationsForPartyAsync(
            string partyId,
            DateTime? fromDate,
            DateTime? toDate,
            CancellationToken ct = default);

        /// <summary>
        /// Resolve a mismatch
        /// </summary>
        Task<ReconciliationRecord> ResolveMismatchAsync(
            string reconciliationId,
            string resolution,
            CancellationToken ct = default);
    }

    /// <summary>
    /// Liquidity Routing Service - Routes liquidity between participants
    /// </summary>
    public interface ILiquidityRoutingService
    {
        /// <summary>
        /// Create a liquidity route
        /// </summary>
        Task<LiquidityRoute> CreateRouteAsync(
            CreateLiquidityRouteRequest request,
            CancellationToken ct = default);

        /// <summary>
        /// Get a route by ID
        /// </summary>
        Task<LiquidityRoute?> GetRouteAsync(
            string routeId,
            CancellationToken ct = default);

        /// <summary>
        /// Find optimal route for a transfer
        /// </summary>
        Task<LiquidityRoute?> FindOptimalRouteAsync(
            string sourceParticipantId,
            string targetParticipantId,
            decimal amount,
            string currency,
            CancellationToken ct = default);

        /// <summary>
        /// Reserve liquidity on a route
        /// </summary>
        Task<bool> ReserveLiquidityAsync(
            string routeId,
            decimal amount,
            string reservationId,
            CancellationToken ct = default);

        /// <summary>
        /// Release reserved liquidity
        /// </summary>
        Task<bool> ReleaseLiquidityAsync(
            string routeId,
            string reservationId,
            CancellationToken ct = default);

        /// <summary>
        /// Use reserved liquidity
        /// </summary>
        Task<bool> UseLiquidityAsync(
            string routeId,
            string reservationId,
            CancellationToken ct = default);

        /// <summary>
        /// Get routes for a participant
        /// </summary>
        Task<List<LiquidityRoute>> GetRoutesForParticipantAsync(
            string participantId,
            CancellationToken ct = default);
    }

    #endregion

    #region Evidence & Truth Registry Interfaces

    /// <summary>
    /// Evidence Registry Service - Manages the append-only truth registry
    /// </summary>
    public interface IEvidenceRegistryService
    {
        /// <summary>
        /// Record evidence in the registry
        /// </summary>
        Task<EvidenceRegistryEntry> RecordEvidenceAsync(
            RecordEvidenceRequest request,
            CancellationToken ct = default);

        /// <summary>
        /// Get an evidence entry by ID
        /// </summary>
        Task<EvidenceRegistryEntry?> GetEntryAsync(
            string entryId,
            CancellationToken ct = default);

        /// <summary>
        /// Get entries for a KoreId
        /// </summary>
        Task<List<EvidenceRegistryEntry>> GetEntriesForKoreIdAsync(
            string koreId,
            CancellationToken ct = default);

        /// <summary>
        /// Verify the integrity of an entry
        /// </summary>
        Task<bool> VerifyEntryIntegrityAsync(
            string entryId,
            CancellationToken ct = default);

        /// <summary>
        /// Verify the chain integrity from an entry
        /// </summary>
        Task<ChainIntegrityResult> VerifyChainIntegrityAsync(
            string entryId,
            int depth = 100,
            CancellationToken ct = default);

        /// <summary>
        /// Anchor entries to blockchain
        /// </summary>
        Task<AnchorResult> AnchorEntriesAsync(
            List<string> entryIds,
            string anchorChain,
            CancellationToken ct = default);

        /// <summary>
        /// Get entries by sequence range
        /// </summary>
        Task<List<EvidenceRegistryEntry>> GetEntriesBySequenceRangeAsync(
            long fromSequence,
            long toSequence,
            CancellationToken ct = default);
    }

    /// <summary>
    /// Legal Replay Service - Replays events for legal purposes
    /// </summary>
    public interface ILegalReplayService
    {
        /// <summary>
        /// Submit a legal replay request
        /// </summary>
        Task<LegalReplayRequest> SubmitRequestAsync(
            SubmitLegalReplayRequest request,
            CancellationToken ct = default);

        /// <summary>
        /// Process a legal replay request
        /// </summary>
        Task<LegalReplayResult> ProcessRequestAsync(
            string requestId,
            CancellationToken ct = default);

        /// <summary>
        /// Get a request by ID
        /// </summary>
        Task<LegalReplayRequest?> GetRequestAsync(
            string requestId,
            CancellationToken ct = default);

        /// <summary>
        /// Export evidence for court
        /// </summary>
        Task<CourtAdmissibleExport> ExportForCourtAsync(
            string requestId,
            ExportForCourtRequest exportRequest,
            CancellationToken ct = default);

        /// <summary>
        /// Get an export by ID
        /// </summary>
        Task<CourtAdmissibleExport?> GetExportAsync(
            string exportId,
            CancellationToken ct = default);
    }

    #endregion

    #region Capital & Risk Interface

    /// <summary>
    /// Capital Impact Service - Manages capital positions and impact
    /// </summary>
    public interface ICapitalImpactService
    {
        /// <summary>
        /// Calculate capital position for a participant
        /// </summary>
        Task<CapitalPosition> CalculatePositionAsync(
            string participantId,
            CancellationToken ct = default);

        /// <summary>
        /// Get current capital position
        /// </summary>
        Task<CapitalPosition?> GetPositionAsync(
            string participantId,
            CancellationToken ct = default);

        /// <summary>
        /// Calculate impact of a transaction on capital
        /// </summary>
        Task<CapitalImpactResult> CalculateImpactAsync(
            string participantId,
            decimal amount,
            string currency,
            string transactionType,
            CancellationToken ct = default);

        /// <summary>
        /// Reserve capital for a transaction
        /// </summary>
        Task<bool> ReserveCapitalAsync(
            string participantId,
            decimal amount,
            string reservationId,
            CancellationToken ct = default);

        /// <summary>
        /// Release reserved capital
        /// </summary>
        Task<bool> ReleaseCapitalAsync(
            string participantId,
            string reservationId,
            CancellationToken ct = default);
    }

    /// <summary>
    /// Risk Assessment Service - Assesses and manages risk
    /// </summary>
    public interface IRiskAssessmentService
    {
        /// <summary>
        /// Calculate risk exposure for a participant
        /// </summary>
        Task<RiskExposure> CalculateExposureAsync(
            string participantId,
            RiskCategory category,
            CancellationToken ct = default);

        /// <summary>
        /// Get current risk exposures
        /// </summary>
        Task<List<RiskExposure>> GetExposuresAsync(
            string participantId,
            CancellationToken ct = default);

        /// <summary>
        /// Assess systemic risk
        /// </summary>
        Task<SystemicRiskAssessment> AssessSystemicRiskAsync(
            CancellationToken ct = default);

        /// <summary>
        /// Check if a transaction would breach risk limits
        /// </summary>
        Task<RiskLimitCheckResult> CheckRiskLimitsAsync(
            string participantId,
            decimal amount,
            string currency,
            string transactionType,
            CancellationToken ct = default);
    }

    /// <summary>
    /// Guarantee Service - Manages guarantees
    /// </summary>
    public interface IGuaranteeService
    {
        /// <summary>
        /// Issue a guarantee
        /// </summary>
        Task<GuaranteeRecord> IssueGuaranteeAsync(
            IssueGuaranteeRequest request,
            CancellationToken ct = default);

        /// <summary>
        /// Get a guarantee by ID
        /// </summary>
        Task<GuaranteeRecord?> GetGuaranteeAsync(
            string guaranteeId,
            CancellationToken ct = default);

        /// <summary>
        /// Claim a guarantee
        /// </summary>
        Task<GuaranteeRecord> ClaimGuaranteeAsync(
            string guaranteeId,
            decimal claimAmount,
            string claimReason,
            CancellationToken ct = default);

        /// <summary>
        /// Revoke a guarantee
        /// </summary>
        Task<bool> RevokeGuaranteeAsync(
            string guaranteeId,
            string reason,
            CancellationToken ct = default);

        /// <summary>
        /// Get guarantees for a participant
        /// </summary>
        Task<List<GuaranteeRecord>> GetGuaranteesForParticipantAsync(
            string participantId,
            CancellationToken ct = default);
    }

    #endregion

    #region Violation & Enforcement Interfaces

    /// <summary>
    /// Violation Detection Service - Detects IFICH violations
    /// </summary>
    public interface IViolationDetectionService
    {
        /// <summary>
        /// Detect violations for an event
        /// </summary>
        Task<List<IFICHViolation>> DetectViolationsAsync(
            string koreId,
            CancellationToken ct = default);

        /// <summary>
        /// Record a violation
        /// </summary>
        Task<IFICHViolation> RecordViolationAsync(
            RecordViolationRequest request,
            CancellationToken ct = default);

        /// <summary>
        /// Get a violation by ID
        /// </summary>
        Task<IFICHViolation?> GetViolationAsync(
            string violationId,
            CancellationToken ct = default);

        /// <summary>
        /// Get violations for a participant
        /// </summary>
        Task<List<IFICHViolation>> GetViolationsForParticipantAsync(
            string participantId,
            CancellationToken ct = default);

        /// <summary>
        /// Escalate a violation
        /// </summary>
        Task<IFICHViolation> EscalateViolationAsync(
            string violationId,
            EscalationTier targetTier,
            string reason,
            CancellationToken ct = default);

        /// <summary>
        /// Resolve a violation
        /// </summary>
        Task<IFICHViolation> ResolveViolationAsync(
            string violationId,
            string resolution,
            CancellationToken ct = default);
    }

    /// <summary>
    /// Participant Service - Manages IFICH participants
    /// </summary>
    public interface IParticipantService
    {
        /// <summary>
        /// Register a participant
        /// </summary>
        Task<IFICHParticipant> RegisterParticipantAsync(
            RegisterParticipantRequest request,
            CancellationToken ct = default);

        /// <summary>
        /// Get a participant by ID
        /// </summary>
        Task<IFICHParticipant?> GetParticipantAsync(
            string participantId,
            CancellationToken ct = default);

        /// <summary>
        /// Get participant by SWIFT code
        /// </summary>
        Task<IFICHParticipant?> GetParticipantBySwiftAsync(
            string swiftCode,
            CancellationToken ct = default);

        /// <summary>
        /// Suspend a participant
        /// </summary>
        Task<IFICHParticipant> SuspendParticipantAsync(
            string participantId,
            string reason,
            CancellationToken ct = default);

        /// <summary>
        /// Reinstate a participant
        /// </summary>
        Task<IFICHParticipant> ReinstateParticipantAsync(
            string participantId,
            CancellationToken ct = default);

        /// <summary>
        /// Get all participants
        /// </summary>
        Task<List<IFICHParticipant>> GetAllParticipantsAsync(
            ParticipantType? type = null,
            CancellationToken ct = default);
    }

    #endregion
}
