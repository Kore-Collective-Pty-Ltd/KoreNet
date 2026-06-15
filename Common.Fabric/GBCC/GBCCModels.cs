using System;
using System.Collections.Generic;

namespace Common.Fabric.GBCC
{
    public enum OpsControlMode
    {
        STANDARD,
        EXCLUSIVE,
        SHARED,
        EMERGENCY
    }

    public enum OpsLatchState
    {
        IDLE,
        OPS_LATCH_PENDING,
        OPS_LATCH_ACTIVE,
        OPS_LATCH_RELEASED,
        OPS_LATCH_TIMEOUT,
        MANUAL_CREDIT_EXECUTED
    }

    public enum ACKValidationResult
    {
        VALID,
        INVALID_FORMAT,
        INVALID_DOMAIN,
        SPF_FAILED,
        DKIM_FAILED,
        DMARC_FAILED,
        DOMAIN_NOT_WHITELISTED
    }

    public class GBCCSystemControlConfig
    {
        public string OpsController { get; set; } = "GBCC";
        public string OpsAuthority { get; set; } = "GLOBAL_BANKING_COMMAND_CENTRE";
        public string OpsMailbox { get; set; } = "acbops@korenet.cloud";
        public OpsControlMode ControlMode { get; set; } = OpsControlMode.EXCLUSIVE;
        public bool DisableHumanOpsOverrides { get; set; } = true;
        public DateTime EffectiveFrom { get; set; } = DateTime.UtcNow;
        public string ActivatedBy { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public bool IsActive { get; set; } = true;
    }

    public class SentinelRuleBinding
    {
        public string RuleId { get; set; } = string.Empty;
        public string RuleName { get; set; } = string.Empty;
        public string Scope { get; set; } = "GLOBAL";
        public List<string> AppliesTo { get; set; } = new();
        public bool EffectiveImmediately { get; set; } = true;
        public bool RequireBankAckViaWhitelistedDomains { get; set; } = true;
        public DateTime BoundAt { get; set; } = DateTime.UtcNow;
        public string BoundBy { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public bool IsActive { get; set; } = true;
    }

    public class AutoOpsLatchOnReleaseRule
    {
        public string RuleId { get; set; } = "AUTO_OPS_LATCH_ON_RELEASE_V1";
        public string Scope { get; set; } = "GLOBAL";
        public List<string> AppliesTo { get; set; } = new() { "ALL_BANKS", "ALL_TREASURY_ACCOUNTS", "ALL_CURRENCIES" };
        public bool EffectiveImmediately { get; set; } = true;
        public bool RequireBankAckViaWhitelistedDomains { get; set; } = true;
        public int SLATimeoutMinutes { get; set; } = 120;
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class AutoManualCreditFallbackRule
    {
        public string RuleId { get; set; } = "AUTO_MANUAL_CREDIT_FALLBACK_V1";
        public bool Enabled { get; set; } = true;
        public OpsLatchState RequiredState { get; set; } = OpsLatchState.OPS_LATCH_PENDING;
        public int NoBankAckThresholdMinutes { get; set; } = 120;
        public string RequiredAuditState { get; set; } = "FINAL";
        public string RequiredRiskState { get; set; } = "APPROVED";
        public string Authority { get; set; } = "SENTINEL_EXECUTION_RIGHT";
        public string PostingMethod { get; set; } = "MANUAL_CREDIT";
        public string ValueDate { get; set; } = "T+0";
        public string ExecutionNote { get; set; } = "Executed due to bank ops SLA breach after GBCC handover";
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class OpsMailboxConfig
    {
        public string MailboxAddress { get; set; } = "acbops@korenet.cloud";
        public bool IsAuthoritative { get; set; } = true;
        public bool AutoReceiptEnabled { get; set; } = true;
        public string AutoReceiptTemplate { get; set; } = "Received by GBCC Ops – Reference {GBCC_REF}";
        public bool SLAClockOnReceipt { get; set; } = true;
        public bool LogInboundMetadata { get; set; } = true;
        public List<string> MetadataFields { get; set; } = new() { "sender", "domain", "timestamp", "auth_results" };
        public DateTime ActivatedAt { get; set; } = DateTime.UtcNow;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class BankACKIngressConfig
    {
        public bool EnforceDomainWhitelist { get; set; } = true;
        public bool RequireSPFPass { get; set; } = true;
        public bool RequireDKIMPass { get; set; } = true;
        public bool RequireDMARCPass { get; set; } = true;
        public string RequiredACKFormat { get; set; } = "ACK|{DEMAND_ID}|{TX_REF}|{STATE}|{METHOD}|{BANK_TICKET_REF}";
        public bool RejectNonConforming { get; set; } = true;
        public bool LogRejections { get; set; } = true;
        public List<string> WhitelistedBankDomains { get; set; } = new();
        public DateTime ConfiguredAt { get; set; } = DateTime.UtcNow;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class WhitelistedBankDomain
    {
        public string Domain { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public bool IsActive { get; set; } = true;
        public DateTime AddedAt { get; set; } = DateTime.UtcNow;
        public string AddedBy { get; set; } = string.Empty;
    }

    public class BankACKMessage
    {
        public string MessageId { get; set; } = string.Empty;
        public string DemandId { get; set; } = string.Empty;
        public string TransactionRef { get; set; } = string.Empty;
        public string State { get; set; } = string.Empty;
        public string Method { get; set; } = string.Empty;
        public string BankTicketRef { get; set; } = string.Empty;
        public string SenderDomain { get; set; } = string.Empty;
        public string SenderEmail { get; set; } = string.Empty;
        public bool SPFPass { get; set; }
        public bool DKIMPass { get; set; }
        public bool DMARCPass { get; set; }
        public ACKValidationResult ValidationResult { get; set; }
        public DateTime ReceivedAt { get; set; } = DateTime.UtcNow;
        public string RawContent { get; set; } = string.Empty;
    }

    public class LICKIntegrationConfig
    {
        public bool SignGBCCCustodyAcceptance { get; set; } = true;
        public bool SignExecutionDemands { get; set; } = true;
        public bool SignBankACKReceipts { get; set; } = true;
        public bool SignSLABreachArtifacts { get; set; } = true;
        public bool AllowFabricateBankACKs { get; set; } = false;
        public string LickTier { get; set; } = "Sovereign";
        public DateTime ConfiguredAt { get; set; } = DateTime.UtcNow;
    }

    public class GBCCDailyReport
    {
        public string ReportId { get; set; } = string.Empty;
        public string Title { get; set; } = "GBCC Treasury Operations – SLA Breach Extract";
        public DateTime ReportDate { get; set; }
        public DateTime ScheduledTime { get; set; }
        public List<OpsLatchPendingItem> OpsLatchPendingItems { get; set; } = new();
        public List<SLABreachItem> SLABreaches { get; set; } = new();
        public string LickSignature { get; set; } = string.Empty;
        public bool IsImmutable { get; set; } = true;
        public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
    }

    public class OpsLatchPendingItem
    {
        public string ItemId { get; set; } = string.Empty;
        public string DemandId { get; set; } = string.Empty;
        public string TransactionRef { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public OpsLatchState State { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? LastACKAttempt { get; set; }
        public int ACKAttemptCount { get; set; }
        public TimeSpan PendingDuration { get; set; }
    }

    public class SLABreachItem
    {
        public string BreachId { get; set; } = string.Empty;
        public string DemandId { get; set; } = string.Empty;
        public string TransactionRef { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public int SLAThresholdMinutes { get; set; }
        public int ActualMinutes { get; set; }
        public string BreachReason { get; set; } = string.Empty;
        public DateTime BreachedAt { get; set; }
        public bool FallbackExecuted { get; set; }
        public string FallbackMethod { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class GBCCNotification
    {
        public string NotificationId { get; set; } = string.Empty;
        public string NotificationType { get; set; } = string.Empty;
        public string Recipient { get; set; } = string.Empty;
        public string Subject { get; set; } = string.Empty;
        public string Body { get; set; } = string.Empty;
        public bool IsInternal { get; set; }
        public bool AutoSend { get; set; }
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime? SentAt { get; set; }
        public string LickSignature { get; set; } = string.Empty;
    }

    public class GBCCHandoverRequest
    {
        public string RequestId { get; set; } = string.Empty;
        public string RequestedBy { get; set; } = string.Empty;
        public DateTime RequestedAt { get; set; } = DateTime.UtcNow;
        public bool EnableSystemControl { get; set; } = true;
        public bool BindSentinelRules { get; set; } = true;
        public bool EnableFallback { get; set; } = true;
        public bool ConfigureOpsMailbox { get; set; } = true;
        public bool HardenACKIngress { get; set; } = true;
        public bool ConfigureLICKIntegration { get; set; } = true;
        public bool EnableReporting { get; set; } = true;
        public bool SendNotifications { get; set; } = true;
        public List<WhitelistedBankDomain> BankDomains { get; set; } = new();
    }

    public class GBCCHandoverResult
    {
        public string HandoverId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration { get; set; }
        public GBCCSystemControlConfig SystemControlConfig { get; set; } = new();
        public List<SentinelRuleBinding> ActiveSentinelRules { get; set; } = new();
        public AutoManualCreditFallbackRule FallbackConfig { get; set; } = new();
        public OpsMailboxConfig OpsMailboxConfig { get; set; } = new();
        public BankACKIngressConfig ACKIngressConfig { get; set; } = new();
        public LICKIntegrationConfig LICKConfig { get; set; } = new();
        public GBCCDailyReport? InitialReport { get; set; }
        public List<GBCCNotification> Notifications { get; set; } = new();
        public GBCCVerificationSummary VerificationSummary { get; set; } = new();
        public List<string> Errors { get; set; } = new();
        public string LickSignature { get; set; } = string.Empty;
    }

    public class GBCCVerificationSummary
    {
        public string OpsController { get; set; } = string.Empty;
        public string OpsAuthority { get; set; } = string.Empty;
        public OpsControlMode ControlMode { get; set; }
        public List<string> ActiveSentinelRules { get; set; } = new();
        public string FallbackStatus { get; set; } = string.Empty;
        public string OpsMailboxStatus { get; set; } = string.Empty;
        public string ACKIngressStatus { get; set; } = string.Empty;
        public DateTime TimestampUTC { get; set; } = DateTime.UtcNow;
        public bool AllSystemsOperational { get; set; }
        public string LickSignature { get; set; } = string.Empty;
    }

    public class GBCCRevokeRequest
    {
        public string RequestId { get; set; } = string.Empty;
        public string RequestedBy { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public DateTime RequestedAt { get; set; } = DateTime.UtcNow;
        public bool RevokeSystemControl { get; set; } = true;
        public bool UnbindSentinelRules { get; set; } = true;
        public bool DisableFallback { get; set; } = true;
        public bool DeactivateOpsMailbox { get; set; } = true;
        public bool RelaxACKIngress { get; set; } = true;
    }

    public class GBCCRevokeResult
    {
        public string RevokeId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public DateTime RevokedAt { get; set; }
        public string RevokedBy { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public GBCCVerificationSummary PreviousState { get; set; } = new();
        public GBCCVerificationSummary CurrentState { get; set; } = new();
        public string LickSignature { get; set; } = string.Empty;
        public List<string> Errors { get; set; } = new();
    }

    public class ExecutionDemand
    {
        public string DemandId { get; set; } = string.Empty;
        public string TransactionRef { get; set; } = string.Empty;
        public string UETR { get; set; } = string.Empty;
        public string SourceVaultId { get; set; } = string.Empty;
        public string DestinationBankCode { get; set; } = string.Empty;
        public string DestinationAccountNumber { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string ValueDate { get; set; } = string.Empty;
        public OpsLatchState State { get; set; } = OpsLatchState.IDLE;
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime? SLADeadline { get; set; }
        public string IssuedUnderAuthority { get; set; } = "GBCC";
        public string LickSignature { get; set; } = string.Empty;
    }

    public class GBCCOpsReference
    {
        public string ReferenceId { get; set; } = string.Empty;
        public string Prefix { get; set; } = "GBCC-REF";
        public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
        public string AssociatedDemandId { get; set; } = string.Empty;
        public string AssociatedTransactionRef { get; set; } = string.Empty;

        public static string Generate()
        {
            return $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}";
        }
    }

    #region GBCC Final Handover Completion Models

    public enum HandoverState
    {
        PENDING,
        ACCEPTED,
        REJECTED,
        LOCKED
    }

    public enum SentinelMode
    {
        OBSERVE,
        EXECUTE_WITH_HUMAN_ACK,
        FULL_AUTONOMOUS,
        EMERGENCY_OVERRIDE
    }

    public enum KRPTTierState
    {
        INACTIVE,
        MONITOR_ONLY,
        ARMED,
        ACTIVE
    }

    public enum TierState
    {
        INACTIVE,
        AGGREGATION_COMPLETE,
        PROMOTION_COMPLETE,
        ACTIVATED,
        OPERATIONAL,
        READ_ONLY,
        LOCKED
    }

    public class HandoverAcceptanceMarker
    {
        public string HandoverId { get; set; } = "GBCC-HANDOVER-ACTIVE";
        public HandoverState HandoverState { get; set; } = HandoverState.ACCEPTED;
        public string AcceptedByRole { get; set; } = "TREASURY_OPS";
        public string SourceSystem { get; set; } = "GBCC";
        public List<string> TiersInScope { get; set; } = new() { "C", "B", "A" };
        public DateTime EffectiveTimestamp { get; set; } = DateTime.UtcNow;
        public ResponsibilityTransfer ResponsibilityTransfer { get; set; } = new();
        public List<string> AuthorityScope { get; set; } = new()
        {
            "settlement_visibility",
            "bank_ops_engagement",
            "downstream_execution",
            "exception_management"
        };
        public string LickSignature { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public string CreatedBy { get; set; } = string.Empty;
    }

    public class ResponsibilityTransfer
    {
        public string From { get; set; } = "SYSTEM_MANAGED_EXECUTION";
        public string To { get; set; } = "TREASURY_OPS_AND_GLOBAL_OPS";
    }

    public class SentinelKRPTPosture
    {
        public string PostureId { get; set; } = string.Empty;
        public SentinelMode SentinelMode { get; set; } = SentinelMode.EXECUTE_WITH_HUMAN_ACK;
        public List<string> KRPTTiersArmed { get; set; } = new() { "A" };
        public List<string> KRPTTiersMonitorOnly { get; set; } = new() { "B", "C" };
        public List<string> AllowedActions { get; set; } = new()
        {
            "bank_exception_escalation",
            "visibility_reconciliation",
            "ops_notification_dispatch"
        };
        public List<string> BlockedActions { get; set; } = new()
        {
            "funds_force_post",
            "manual_credit_without_treasury_ack"
        };
        public DateTime EffectiveFrom { get; set; } = DateTime.UtcNow;
        public List<string> BroadcastTargets { get; set; } = new()
        {
            "sentinel-ops@korenet.cloud",
            "gbcc-ops@korenet.cloud",
            "treasury-oversight@korenet.cloud"
        };
        public string LickSignature { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    }

    public class GBCCTierAOperationalCertificate
    {
        public string CertificateId { get; set; } = string.Empty;
        public string CertificateType { get; set; } = "GBCC_TIER_A_OPERATIONAL_HANDOVER";
        public string CertificateStatus { get; set; } = "ACTIVE";
        public List<string> TiersCovered { get; set; } = new() { "A" };
        public Dictionary<string, decimal> Totals { get; set; } = new()
        {
            { "USD", 97622364864.90m },
            { "ZAR", 295801740000.00m },
            { "EUR", 61640000000.00m }
        };
        public Dictionary<string, decimal> BankLevelTotals { get; set; } = new()
        {
            { "JPMORGAN_CHASE", 159262364864.90m },
            { "ABSA_GROUP", 295801740000.00m }
        };
        public List<string> AuthoritativeUse { get; set; } = new()
        {
            "treasury_ops",
            "bank_ops_confirmation",
            "audit_reference",
            "settlement_visibility"
        };
        public bool Immutability { get; set; } = true;
        public string ReferenceHash { get; set; } = string.Empty;
        public List<string> StorageLocations { get; set; } = new()
        {
            "GBCC_LEDGER",
            "SENTINEL_REFERENCE_STORE",
            "TREASURY_AUDIT_INDEX"
        };
        public DateTime IssuedAt { get; set; } = DateTime.UtcNow;
        public string IssuedBy { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class GBCCTierStateRecord
    {
        public string TierId { get; set; } = string.Empty;
        public string TierName { get; set; } = string.Empty;
        public TierState State { get; set; } = TierState.INACTIVE;
        public bool IsReadOnly { get; set; } = false;
        public DateTime StateChangedAt { get; set; } = DateTime.UtcNow;
        public string StateChangedBy { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class GBCCHandoverCompletionNotice
    {
        public string NoticeId { get; set; } = string.Empty;
        public string NoticeType { get; set; } = "HANDOVER_COMPLETION";
        public string Subject { get; set; } = "GBCC Final Handover Completion Notice";
        public string Message { get; set; } = "GBCC Tiers C, B, and A are formally handed over. " +
            "Tier A is operational and authoritative. " +
            "Treasury Ops now owns execution and downstream engagement. " +
            "Sentinel armed in EXECUTE_WITH_HUMAN_ACK mode.";
        public List<string> TiersHandedOver { get; set; } = new() { "C", "B", "A" };
        public string OperationalTier { get; set; } = "A";
        public string OwnershipTransferredTo { get; set; } = "TREASURY_OPS";
        public SentinelMode SentinelPosture { get; set; } = SentinelMode.EXECUTE_WITH_HUMAN_ACK;
        public List<string> Recipients { get; set; } = new()
        {
            "sentinel-ops@korenet.cloud",
            "gbcc-ops@korenet.cloud",
            "treasury-oversight@korenet.cloud",
            "global-treasury@korenet.cloud"
        };
        public DateTime IssuedAt { get; set; } = DateTime.UtcNow;
        public string IssuedBy { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class GBCCFinalHandoverRequest
    {
        public string RequestId { get; set; } = string.Empty;
        public string RequestedBy { get; set; } = string.Empty;
        public DateTime RequestedAt { get; set; } = DateTime.UtcNow;
        public bool GenerateHAM { get; set; } = true;
        public bool DeclareSentinelPosture { get; set; } = true;
        public bool IssueTierACertificate { get; set; } = true;
        public bool BroadcastCompletionNotice { get; set; } = true;
        public bool LockPriorTierStates { get; set; } = true;
    }

    public class GBCCFinalHandoverResult
    {
        public string HandoverCompletionId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration { get; set; }
        public HandoverAcceptanceMarker? HAM { get; set; }
        public SentinelKRPTPosture? SentinelPosture { get; set; }
        public GBCCTierAOperationalCertificate? TierACertificate { get; set; }
        public GBCCHandoverCompletionNotice? CompletionNotice { get; set; }
        public List<GBCCTierStateRecord> TierStates { get; set; } = new();
        public List<string> BroadcastsSent { get; set; } = new();
        public List<string> Errors { get; set; } = new();
        public string LickSignature { get; set; } = string.Empty;
        public string ImmutableReferenceHash { get; set; } = string.Empty;
    }

    #endregion
}
