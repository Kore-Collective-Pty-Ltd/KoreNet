using System;
using System.Collections.Generic;

namespace Common.Fabric.GBCC
{
    /// <summary>
    /// GBCC Operational Authority Mode - Controls the operational state of GBCC
    /// </summary>
    public enum GBCCOperationalMode
    {
        OBSERVE,
        ARMED,
        FULL_OPERATIONAL_AUTHORITY,
        EMERGENCY_OVERRIDE
    }

    /// <summary>
    /// Authority Level for Sentinel-bound execution
    /// </summary>
    public enum AuthorityLevel
    {
        STANDARD,
        ELEVATED,
        TREASURY_EXECUTION,
        SOVEREIGN_TREASURY_EXECUTION
    }

    /// <summary>
    /// Transaction visibility states for APO pipeline
    /// </summary>
    public enum TransactionVisibilityState
    {
        INVISIBLE,
        VISIBLE,
        VISIBLE_NOT_SPENDABLE,
        DEPENDABLE,
        AVAILABLE,
        SPENDABLE,
        SETTLED
    }

    /// <summary>
    /// Escalation tier for Treasury Ops Escalation Bus
    /// </summary>
    public enum EscalationTier
    {
        INTERNAL_KORE_TREASURY_OPS,
        CORRESPONDENT_BANK_OPS,
        LOCAL_BANK_TREASURY_OPS,
        REGULATORY_AUTHORITY
    }

    /// <summary>
    /// Trigger conditions for auto-arming GBCC
    /// </summary>
    public class GBCCArmingTrigger
    {
        public string TriggerName { get; set; } = "GBCC_FULL_AUTH_ARM";
        public string Version { get; set; } = "1.0";
        public string Scope { get; set; } = "GLOBAL";
        public string ActivationMode { get; set; } = "AUTOMATIC";
        public GBCCArmingConditions Conditions { get; set; } = new();
        public List<GBCCArmingAction> Actions { get; set; } = new();
        public GBCCAuditRequirements Audit { get; set; } = new();
    }

    public class GBCCArmingConditions
    {
        public List<string> AnyOf { get; set; } = new()
        {
            "transaction_status == VISIBLE_NOT_SPENDABLE",
            "posting_confirmed == true AND settlement_pending == true",
            "certificate_issued == true AND funds_not_callable == true",
            "elapsed_time_minutes > 30 AND transaction_state != SETTLED"
        };
    }

    public class GBCCArmingAction
    {
        public string Action { get; set; } = string.Empty;
        public string Payload { get; set; } = string.Empty;
        public AuthorityLevel AuthorityLevel { get; set; } = AuthorityLevel.STANDARD;
        public List<string> Targets { get; set; } = new();
        public string Message { get; set; } = string.Empty;
    }

    public class GBCCAuditRequirements
    {
        public bool LickRequired { get; set; } = true;
        public bool UvRequired { get; set; } = true;
        public bool Omnivision { get; set; } = true;
    }

    #region Treasury Ops Escalation Bus (TOEB)

    /// <summary>
    /// Treasury Ops Escalation Bus - Routes stuck/pending transactions to appropriate ops teams
    /// </summary>
    public class TreasuryOpsEscalationBusConfig
    {
        public string BusId { get; set; } = string.Empty;
        public bool Enabled { get; set; } = true;
        public List<EscalationRoute> Routes { get; set; } = new();
        public EscalationAuditConfig AuditConfig { get; set; } = new();
        public DateTime ActivatedAt { get; set; } = DateTime.UtcNow;
        public string ActivatedBy { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class EscalationRoute
    {
        public string RouteId { get; set; } = string.Empty;
        public EscalationTier Tier { get; set; }
        public string TargetTeam { get; set; } = string.Empty;
        public string TargetEmail { get; set; } = string.Empty;
        public string TargetPhone { get; set; } = string.Empty;
        public int SlaMinutes { get; set; } = 120;
        public List<string> TransactionTypes { get; set; } = new();
        public bool IsActive { get; set; } = true;
    }

    public class EscalationAuditConfig
    {
        public bool TimestampedLogging { get; set; } = true;
        public bool ImmutableAuditTrail { get; set; } = true;
        public string AuditStorageLocation { get; set; } = "KORENET_AUDIT_LEDGER";
        public bool RequireLickSignature { get; set; } = true;
    }

    public class EscalationRequest
    {
        public string RequestId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string UETR { get; set; } = string.Empty;
        public string TransactionType { get; set; } = string.Empty;
        public TransactionVisibilityState CurrentState { get; set; }
        public string FailureReason { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SourceVaultId { get; set; } = string.Empty;
        public string DestinationAccountNumber { get; set; } = string.Empty;
        public string DestinationBankCode { get; set; } = string.Empty;
        public DateTime TransactionInitiatedAt { get; set; }
        public int ElapsedMinutes { get; set; }
        public EscalationTier RequestedTier { get; set; }
        public string RequestedBy { get; set; } = string.Empty;
        public DateTime RequestedAt { get; set; } = DateTime.UtcNow;
    }

    public class EscalationResult
    {
        public string EscalationId { get; set; } = string.Empty;
        public string RequestId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public EscalationTier EscalatedTo { get; set; }
        public string TargetTeam { get; set; } = string.Empty;
        public string TicketReference { get; set; } = string.Empty;
        public DateTime EscalatedAt { get; set; } = DateTime.UtcNow;
        public DateTime SlaDeadline { get; set; }
        public string AuditLogId { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public List<string> Errors { get; set; } = new();
    }

    #endregion

    #region Forced Posting Authority (FPA)

    /// <summary>
    /// Forced Posting Authority - Allows manual credit confirmation and ledger override
    /// </summary>
    public class ForcedPostingAuthorityConfig
    {
        public string AuthorityId { get; set; } = string.Empty;
        public bool Armed { get; set; } = true;
        public AuthorityLevel Level { get; set; } = AuthorityLevel.SOVEREIGN_TREASURY_EXECUTION;
        public FPACapabilities Capabilities { get; set; } = new();
        public FPAGovernance Governance { get; set; } = new();
        public DateTime ArmedAt { get; set; } = DateTime.UtcNow;
        public string ArmedBy { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class FPACapabilities
    {
        public bool ManualCreditConfirmation { get; set; } = true;
        public bool IntrabankJournalRequest { get; set; } = true;
        public bool LedgerOverrideReview { get; set; } = true;
        public bool AutoCreditWithoutReview { get; set; } = false; // Human-in-loop required
    }

    public class FPAGovernance
    {
        public bool RequireHumanInLoop { get; set; } = true;
        public int MinimumApprovers { get; set; } = 2;
        public List<string> AuthorizedApprovers { get; set; } = new();
        public bool RequireLickSignature { get; set; } = true;
        public bool RequireUVAuthentication { get; set; } = true;
    }

    public class ManualCreditConfirmationRequest
    {
        public string RequestId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string UETR { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryBankCode { get; set; } = string.Empty;
        public string ValueDate { get; set; } = string.Empty;
        public string Justification { get; set; } = string.Empty;
        public string RequestedBy { get; set; } = string.Empty;
        public DateTime RequestedAt { get; set; } = DateTime.UtcNow;
        public List<string> SupportingDocuments { get; set; } = new();
    }

    public class ManualCreditConfirmationResult
    {
        public string ConfirmationId { get; set; } = string.Empty;
        public string RequestId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string Status { get; set; } = string.Empty;
        public string CreditReference { get; set; } = string.Empty;
        public DateTime ConfirmedAt { get; set; }
        public string ConfirmedBy { get; set; } = string.Empty;
        public string LedgerEntryId { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public List<string> Errors { get; set; } = new();
    }

    public class LedgerOverrideRequest
    {
        public string RequestId { get; set; } = string.Empty;
        public string LedgerType { get; set; } = string.Empty;
        public string EntryId { get; set; } = string.Empty;
        public string OverrideType { get; set; } = string.Empty;
        public string CurrentValue { get; set; } = string.Empty;
        public string NewValue { get; set; } = string.Empty;
        public string Justification { get; set; } = string.Empty;
        public string RequestedBy { get; set; } = string.Empty;
        public DateTime RequestedAt { get; set; } = DateTime.UtcNow;
        public bool RequiresReview { get; set; } = true;
    }

    public class LedgerOverrideResult
    {
        public string OverrideId { get; set; } = string.Empty;
        public string RequestId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string Status { get; set; } = string.Empty;
        public string ReviewStatus { get; set; } = string.Empty;
        public string ReviewedBy { get; set; } = string.Empty;
        public DateTime ReviewedAt { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public List<string> Errors { get; set; } = new();
    }

    #endregion

    #region Downstream Visibility Monitor (DVM)

    /// <summary>
    /// Downstream Visibility Monitor - Tracks fund visibility across ledgers
    /// </summary>
    public class DownstreamVisibilityMonitorConfig
    {
        public string MonitorId { get; set; } = string.Empty;
        public bool Active { get; set; } = true;
        public List<VisibilityCheckpoint> Checkpoints { get; set; } = new();
        public DVMAlertConfig AlertConfig { get; set; } = new();
        public DateTime ActivatedAt { get; set; } = DateTime.UtcNow;
        public string ActivatedBy { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class VisibilityCheckpoint
    {
        public string CheckpointId { get; set; } = string.Empty;
        public string CheckpointName { get; set; } = string.Empty;
        public string CheckpointType { get; set; } = string.Empty; // TREASURY_LEDGER, RM_VIEW, BENEFICIARY_UI
        public string Endpoint { get; set; } = string.Empty;
        public int TimeoutSeconds { get; set; } = 30;
        public bool IsActive { get; set; } = true;
    }

    public class DVMAlertConfig
    {
        public bool AlertOnVisibilityBreak { get; set; } = true;
        public List<string> AlertTargets { get; set; } = new() { "GBCC", "Sentinel" };
        public int AlertThresholdMinutes { get; set; } = 5;
        public bool EmitToOmniVision { get; set; } = true;
    }

    public class VisibilityTraceRequest
    {
        public string TraceId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string UETR { get; set; } = string.Empty;
        public List<string> CheckpointsToTrace { get; set; } = new();
        public string RequestedBy { get; set; } = string.Empty;
        public DateTime RequestedAt { get; set; } = DateTime.UtcNow;
    }

    public class VisibilityTraceResult
    {
        public string TraceId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public bool AllCheckpointsVisible { get; set; }
        public List<CheckpointVisibilityStatus> CheckpointStatuses { get; set; } = new();
        public string FailurePoint { get; set; } = string.Empty;
        public string FailureReason { get; set; } = string.Empty;
        public bool AlertEmitted { get; set; }
        public DateTime TracedAt { get; set; } = DateTime.UtcNow;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class CheckpointVisibilityStatus
    {
        public string CheckpointId { get; set; } = string.Empty;
        public string CheckpointName { get; set; } = string.Empty;
        public bool IsVisible { get; set; }
        public TransactionVisibilityState State { get; set; }
        public DateTime CheckedAt { get; set; }
        public int LatencyMs { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
        public string? Details { get; set; }
    }

    #endregion

    #region Correspondent Bank Trace Orchestrator

    /// <summary>
    /// Correspondent Bank Trace Orchestrator - SWIFT gpi and UETR correlation
    /// </summary>
    public class CorrespondentBankTraceOrchestratorConfig
    {
        public string OrchestratorId { get; set; } = string.Empty;
        public string Mode { get; set; } = "FULL"; // BASIC, STANDARD, FULL
        public bool MultiHopTracingEnabled { get; set; } = true;
        public List<TraceCapability> Capabilities { get; set; } = new();
        public DateTime ActivatedAt { get; set; } = DateTime.UtcNow;
        public string ActivatedBy { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class TraceCapability
    {
        public string CapabilityId { get; set; } = string.Empty;
        public string CapabilityName { get; set; } = string.Empty;
        public bool Enabled { get; set; } = true;
    }

    public class CorrespondentTraceRequest
    {
        public string TraceRequestId { get; set; } = string.Empty;
        public string UETR { get; set; } = string.Empty;
        public string TransactionReference { get; set; } = string.Empty;
        public string OriginatorBIC { get; set; } = string.Empty;
        public string BeneficiaryBIC { get; set; } = string.Empty;
        public List<string> IntermediaryBICs { get; set; } = new();
        public bool IncludeGpiTrace { get; set; } = true;
        public bool IncludeLedgerPositions { get; set; } = true;
        public string RequestedBy { get; set; } = string.Empty;
        public DateTime RequestedAt { get; set; } = DateTime.UtcNow;
    }

    public class CorrespondentTraceResult
    {
        public string TraceResultId { get; set; } = string.Empty;
        public string TraceRequestId { get; set; } = string.Empty;
        public string UETR { get; set; } = string.Empty;
        public bool Success { get; set; }
        public SwiftGpiTraceInfo GpiTrace { get; set; } = new();
        public List<CorrespondentHop> Hops { get; set; } = new();
        public List<LedgerPositionConfirmation> LedgerPositions { get; set; } = new();
        public string OverallStatus { get; set; } = string.Empty;
        public DateTime TracedAt { get; set; } = DateTime.UtcNow;
        public string LickSignature { get; set; } = string.Empty;
        public List<string> Errors { get; set; } = new();
    }

    public class SwiftGpiTraceInfo
    {
        public string UETR { get; set; } = string.Empty;
        public string TransactionStatus { get; set; } = string.Empty;
        public string StatusReason { get; set; } = string.Empty;
        public DateTime InitiationTime { get; set; }
        public DateTime? CompletionTime { get; set; }
        public string ConfirmationReference { get; set; } = string.Empty;
        public decimal ChargesAmount { get; set; }
        public string ChargesCurrency { get; set; } = string.Empty;
        public decimal ExchangeRate { get; set; }
    }

    public class CorrespondentHop
    {
        public int HopNumber { get; set; }
        public string InstitutionBIC { get; set; } = string.Empty;
        public string InstitutionName { get; set; } = string.Empty;
        public string Role { get; set; } = string.Empty; // ORIGINATOR, CORRESPONDENT, BENEFICIARY
        public string Status { get; set; } = string.Empty;
        public DateTime? ReceivedAt { get; set; }
        public DateTime? ForwardedAt { get; set; }
        public string InternalReference { get; set; } = string.Empty;
    }

    public class LedgerPositionConfirmation
    {
        public string InstitutionBIC { get; set; } = string.Empty;
        public string LedgerType { get; set; } = string.Empty;
        public string PositionStatus { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime ConfirmedAt { get; set; }
        public string ConfirmationReference { get; set; } = string.Empty;
    }

    #endregion

    #region Sentinel-Bound Authority Mode

    /// <summary>
    /// Sentinel-Bound Authority Mode - Binds live execution authority to Sentinel
    /// </summary>
    public class SentinelBoundAuthorityConfig
    {
        public string BindingId { get; set; } = string.Empty;
        public bool Bound { get; set; } = true;
        public AuthorityLevel AuthorityLevel { get; set; } = AuthorityLevel.SOVEREIGN_TREASURY_EXECUTION;
        public SentinelCapabilities Capabilities { get; set; } = new();
        public SentinelActionLogging ActionLogging { get; set; } = new();
        public DateTime BoundAt { get; set; } = DateTime.UtcNow;
        public string BoundBy { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class SentinelCapabilities
    {
        public bool AuthorizeOpsEscalations { get; set; } = true;
        public bool ExecuteTreasuryInstructions { get; set; } = true;
        public bool TriggerLastMileSettlement { get; set; } = true;
        public bool OverridePendingStates { get; set; } = true;
        public bool ForceVisibilityUpdate { get; set; } = true;
    }

    public class SentinelActionLogging
    {
        public bool LogAllActions { get; set; } = true;
        public bool RequireSignature { get; set; } = true;
        public bool RequireHash { get; set; } = true;
        public string HashAlgorithm { get; set; } = "SHA256";
        public string SignatureAlgorithm { get; set; } = "HMAC-SHA256";
    }

    public class SentinelExecutionRequest
    {
        public string RequestId { get; set; } = string.Empty;
        public string ActionType { get; set; } = string.Empty;
        public string TargetTransactionId { get; set; } = string.Empty;
        public string UETR { get; set; } = string.Empty;
        public Dictionary<string, object> Parameters { get; set; } = new();
        public string RequestedBy { get; set; } = string.Empty;
        public DateTime RequestedAt { get; set; } = DateTime.UtcNow;
        public string AuthorizationToken { get; set; } = string.Empty;
    }

    public class SentinelExecutionResult
    {
        public string ExecutionId { get; set; } = string.Empty;
        public string RequestId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string ActionType { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public Dictionary<string, object> ResultData { get; set; } = new();
        public DateTime ExecutedAt { get; set; } = DateTime.UtcNow;
        public string ActionSignature { get; set; } = string.Empty;
        public string ActionHash { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public List<string> Errors { get; set; } = new();
    }

    #endregion

    #region Ops Contact Resolver

    /// <summary>
    /// Ops Contact Resolver - Resolves and caches treasury ops contacts
    /// </summary>
    public class OpsContactResolverConfig
    {
        public string ResolverId { get; set; } = string.Empty;
        public bool Enabled { get; set; } = true;
        public int CacheTTLMinutes { get; set; } = 60;
        public List<ContactCategory> Categories { get; set; } = new();
        public DateTime ActivatedAt { get; set; } = DateTime.UtcNow;
        public string ActivatedBy { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class ContactCategory
    {
        public string CategoryId { get; set; } = string.Empty;
        public string CategoryName { get; set; } = string.Empty;
        public List<OpsContact> Contacts { get; set; } = new();
    }

    public class OpsContact
    {
        public string ContactId { get; set; } = string.Empty;
        public string InstitutionName { get; set; } = string.Empty;
        public string InstitutionBIC { get; set; } = string.Empty;
        public string Department { get; set; } = string.Empty;
        public string ContactName { get; set; } = string.Empty;
        public string ContactEmail { get; set; } = string.Empty;
        public string ContactPhone { get; set; } = string.Empty;
        public string Region { get; set; } = string.Empty;
        public string Timezone { get; set; } = string.Empty;
        public List<string> EscalationTypes { get; set; } = new();
        public bool IsVerified { get; set; }
        public DateTime LastVerifiedAt { get; set; }
        public DateTime CachedAt { get; set; } = DateTime.UtcNow;
    }

    public class ContactResolutionRequest
    {
        public string RequestId { get; set; } = string.Empty;
        public string InstitutionBIC { get; set; } = string.Empty;
        public string EscalationType { get; set; } = string.Empty;
        public string Region { get; set; } = string.Empty;
        public bool ForceRefresh { get; set; } = false;
        public string RequestedBy { get; set; } = string.Empty;
        public DateTime RequestedAt { get; set; } = DateTime.UtcNow;
    }

    public class ContactResolutionResult
    {
        public string ResolutionId { get; set; } = string.Empty;
        public string RequestId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public List<OpsContact> ResolvedContacts { get; set; } = new();
        public bool FromCache { get; set; }
        public DateTime ResolvedAt { get; set; } = DateTime.UtcNow;
        public string LickSignature { get; set; } = string.Empty;
        public List<string> Errors { get; set; } = new();
    }

    #endregion

    #region Certificate-to-Cash Verifier

    /// <summary>
    /// Certificate-to-Cash Verifier - Links certificates with spend authority
    /// </summary>
    public class CertificateToCashVerifierConfig
    {
        public string VerifierId { get; set; } = string.Empty;
        public bool Enabled { get; set; } = true;
        public List<CertificateType> SupportedCertificates { get; set; } = new();
        public C2CVerificationRules Rules { get; set; } = new();
        public DateTime ActivatedAt { get; set; } = DateTime.UtcNow;
        public string ActivatedBy { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class CertificateType
    {
        public string TypeId { get; set; } = string.Empty;
        public string TypeName { get; set; } = string.Empty;
        public bool RequiresLedgerEntry { get; set; } = true;
        public bool RequiresSpendAuthority { get; set; } = true;
    }

    public class C2CVerificationRules
    {
        public bool BlockFalseCallableStates { get; set; } = true;
        public bool RequireLedgerMatch { get; set; } = true;
        public bool RequireSpendAuthorityMatch { get; set; } = true;
        public bool EmitAlertOnMismatch { get; set; } = true;
    }

    public class CertificateVerificationRequest
    {
        public string RequestId { get; set; } = string.Empty;
        public string CertificateId { get; set; } = string.Empty;
        public string CertificateType { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public decimal CertificateAmount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string RequestedBy { get; set; } = string.Empty;
        public DateTime RequestedAt { get; set; } = DateTime.UtcNow;
    }

    public class CertificateVerificationResult
    {
        public string VerificationId { get; set; } = string.Empty;
        public string RequestId { get; set; } = string.Empty;
        public string CertificateId { get; set; } = string.Empty;
        public bool CertificateValid { get; set; }
        public bool LedgerEntryExists { get; set; }
        public bool SpendAuthorityGranted { get; set; }
        public bool FundsCallable { get; set; }
        public string FailureReason { get; set; } = string.Empty;
        public LedgerEntryInfo LedgerEntry { get; set; } = new();
        public SpendAuthorityInfo SpendAuthority { get; set; } = new();
        public DateTime VerifiedAt { get; set; } = DateTime.UtcNow;
        public string LickSignature { get; set; } = string.Empty;
        public List<string> Errors { get; set; } = new();
    }

    public class LedgerEntryInfo
    {
        public string EntryId { get; set; } = string.Empty;
        public string LedgerType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime PostedAt { get; set; }
    }

    public class SpendAuthorityInfo
    {
        public string AuthorityId { get; set; } = string.Empty;
        public bool IsGranted { get; set; }
        public string GrantedBy { get; set; } = string.Empty;
        public DateTime GrantedAt { get; set; }
        public DateTime? ExpiresAt { get; set; }
        public decimal AuthorizedAmount { get; set; }
        public string Currency { get; set; } = string.Empty;
    }

    #endregion

    #region GBCC Operational Authority Activation

    /// <summary>
    /// Request to activate GBCC Full Operational Authority
    /// </summary>
    public class GBCCOperationalAuthorityRequest
    {
        public string RequestId { get; set; } = string.Empty;
        public string RequestedBy { get; set; } = string.Empty;
        public DateTime RequestedAt { get; set; } = DateTime.UtcNow;
        public string Scope { get; set; } = "GLOBAL";
        public List<string> Regions { get; set; } = new() { "ALL" };
        public List<string> Banks { get; set; } = new() { "ALL" };
        public List<string> Ledgers { get; set; } = new() { "ALL" };
        
        // Feature flags
        public bool EnableTOEB { get; set; } = true;
        public bool ArmFPA { get; set; } = true;
        public bool ActivateDVM { get; set; } = true;
        public bool EnableCBTO { get; set; } = true;
        public bool EnableSentinelAuthority { get; set; } = true;
        public bool ActivateOpsContactResolver { get; set; } = true;
        public bool EnableC2CVerifier { get; set; } = true;
        
        // Governance
        public bool ApplyUVAuthentication { get; set; } = true;
        public bool ApplyLICKSignature { get; set; } = true;
        public bool ApplyOmniVisionLogging { get; set; } = true;
        
        // Constraints
        public bool ProductionOnly { get; set; } = true;
        public bool NoSandbox { get; set; } = true;
        public bool NoSimulation { get; set; } = true;
        public bool AuthorityOnly { get; set; } = true; // No balance modifications
    }

    /// <summary>
    /// Result of GBCC Full Operational Authority activation
    /// </summary>
    public class GBCCOperationalAuthorityResult
    {
        public string ActivationId { get; set; } = string.Empty;
        public string RequestId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public GBCCOperationalMode Mode { get; set; }
        public DateTime ActivatedAt { get; set; } = DateTime.UtcNow;
        public string ActivatedBy { get; set; } = string.Empty;
        
        // Component statuses
        public TreasuryOpsEscalationBusConfig TOEBConfig { get; set; } = new();
        public ForcedPostingAuthorityConfig FPAConfig { get; set; } = new();
        public DownstreamVisibilityMonitorConfig DVMConfig { get; set; } = new();
        public CorrespondentBankTraceOrchestratorConfig CBTOConfig { get; set; } = new();
        public SentinelBoundAuthorityConfig SentinelConfig { get; set; } = new();
        public OpsContactResolverConfig OpsContactConfig { get; set; } = new();
        public CertificateToCashVerifierConfig C2CConfig { get; set; } = new();
        
        // Governance verification
        public bool UVAuthenticationApplied { get; set; }
        public bool LICKSignatureApplied { get; set; }
        public bool OmniVisionLoggingApplied { get; set; }
        
        // Confirmation
        public string ConfirmationArtifact { get; set; } = "GBCC OPERATIONAL AUTHORITY ENABLED";
        public string ConfirmationHash { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        
        // Broadcast targets
        public List<string> BroadcastTargets { get; set; } = new() { "GBCC", "Sentinel", "Treasury Ops" };
        public bool BroadcastSent { get; set; }
        
        public List<string> Errors { get; set; } = new();
    }

    #endregion
}
