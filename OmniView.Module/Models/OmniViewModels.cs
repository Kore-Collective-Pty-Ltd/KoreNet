using System;
using System.Collections.Generic;

namespace OmniView.Module.Models
{
    public enum VisibilityState
    {
        Visible,
        Dependable,
        Available,
        Spendable,
        Hidden,
        Masked,
        Pending,
        Flagged
    }

    public enum HoldState
    {
        None,
        FraudPending,
        AmlHold,
        InternalReview,
        SettlementOnly,
        LedgerPremerge,
        TreasuryRestriction
    }

    public enum AlertSeverity
    {
        Info,
        Warning,
        Critical,
        Emergency
    }

    public enum TriggerType
    {
        VisibilityRepair,
        LedgerReconstruction,
        BeneficiarySync,
        ChainAnchor,
        OperatorAlert,
        OpsContactVerify
    }

    public enum RepairJobStatus
    {
        Pending,
        InProgress,
        Completed,
        Failed,
        RequiresManualIntervention
    }

    public class LedgerEvent
    {
        public string EventId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string UETR { get; set; } = string.Empty;
        public string PID { get; set; } = string.Empty;
        public string SSI { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string EscrowAddress { get; set; } = string.Empty;
        public string UllRid { get; set; } = string.Empty;
        public string SourceSystem { get; set; } = string.Empty;
        public string TargetSystem { get; set; } = string.Empty;
        public string EventType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public VisibilityState VisibilityState { get; set; }
        public HoldState HoldState { get; set; }
        public DateTime Timestamp { get; set; }
        public Dictionary<string, object> Metadata { get; set; } = new();
        public string BlockchainAnchor { get; set; } = string.Empty;
        public bool IsReconciled { get; set; }
        public string ReconciliationStatus { get; set; } = string.Empty;
    }

    public class VaultEvent
    {
        public string EventId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string VaultType { get; set; } = string.Empty;
        public string EventType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string SourceAccount { get; set; } = string.Empty;
        public string DestinationAccount { get; set; } = string.Empty;
        public string TransactionReference { get; set; } = string.Empty;
        public VisibilityState VisibilityState { get; set; }
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class BankEvent
    {
        public string EventId { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string AccountName { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string EventType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string TransactionReference { get; set; } = string.Empty;
        public string MT103Reference { get; set; } = string.Empty;
        public string PACS008Reference { get; set; } = string.Empty;
        public VisibilityState VisibilityState { get; set; }
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class KoreChainEvent
    {
        public string EventId { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public string BlockNumber { get; set; } = string.Empty;
        public string ChainId { get; set; } = string.Empty;
        public string EventType { get; set; } = string.Empty;
        public string ContractAddress { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string AnchorHash { get; set; } = string.Empty;
        public bool IsConfirmed { get; set; }
        public int Confirmations { get; set; }
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class WebhookEvent
    {
        public string EventId { get; set; } = string.Empty;
        public string WebhookSource { get; set; } = string.Empty;
        public string Endpoint { get; set; } = string.Empty;
        public string Method { get; set; } = string.Empty;
        public string Payload { get; set; } = string.Empty;
        public int StatusCode { get; set; }
        public DateTime Timestamp { get; set; }
        public string ResponseBody { get; set; } = string.Empty;
        public bool IsProcessed { get; set; }
        public string ProcessingStatus { get; set; } = string.Empty;
        public Dictionary<string, string> Headers { get; set; } = new();
    }

    public class Beneficiary
    {
        public string BeneficiaryId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string AccountName { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string IBAN { get; set; } = string.Empty;
        public string Country { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public string Email { get; set; } = string.Empty;
        public string Phone { get; set; } = string.Empty;
        public string Address { get; set; } = string.Empty;
        public bool IsVerified { get; set; }
        public bool IsSyncedWithKoreId { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime LastUpdatedAt { get; set; }
        public List<string> TransactionIds { get; set; } = new();
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class VaultBankTrace
    {
        public string TraceId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public List<VaultEvent> VaultEvents { get; set; } = new();
        public List<BankEvent> BankEvents { get; set; } = new();
        public List<MissingPosting> MissingPostings { get; set; } = new();
        public bool IsReconciled { get; set; }
        public string ReconciliationStatus { get; set; } = string.Empty;
        public DateTime TraceStartTime { get; set; }
        public DateTime TraceEndTime { get; set; }
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class MissingPosting
    {
        public string PostingId { get; set; } = string.Empty;
        public string ExpectedSource { get; set; } = string.Empty;
        public string ExpectedTarget { get; set; } = string.Empty;
        public decimal ExpectedAmount { get; set; }
        public string ExpectedCurrency { get; set; } = string.Empty;
        public DateTime ExpectedTimestamp { get; set; }
        public string Reason { get; set; } = string.Empty;
        public string CorrectionSuggestion { get; set; } = string.Empty;
        public RepairJobStatus RepairStatus { get; set; }
        public string RepairJobId { get; set; } = string.Empty;
    }

    public class KRPTTrigger
    {
        public string TriggerId { get; set; } = string.Empty;
        public TriggerType TriggerType { get; set; }
        public string Name { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public bool IsEnabled { get; set; }
        public string CronExpression { get; set; } = string.Empty;
        public DateTime? LastExecutedAt { get; set; }
        public DateTime NextExecutionAt { get; set; }
        public string ExecutionStatus { get; set; } = string.Empty;
        public Dictionary<string, object> Parameters { get; set; } = new();
        public List<string> TargetSystems { get; set; } = new();
    }

    public class OperatorAlert
    {
        public string AlertId { get; set; } = string.Empty;
        public AlertSeverity Severity { get; set; }
        public string Title { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public string Component { get; set; } = string.Empty;
        public string AffectedEntity { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public bool IsAcknowledged { get; set; }
        public string AcknowledgedBy { get; set; } = string.Empty;
        public DateTime? AcknowledgedAt { get; set; }
        public bool IsResolved { get; set; }
        public string ResolvedBy { get; set; } = string.Empty;
        public DateTime? ResolvedAt { get; set; }
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class RepairJob
    {
        public string JobId { get; set; } = string.Empty;
        public string JobType { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public RepairJobStatus Status { get; set; }
        public string TargetEntity { get; set; } = string.Empty;
        public string TargetSystem { get; set; } = string.Empty;
        public Dictionary<string, object> Parameters { get; set; } = new();
        public DateTime CreatedAt { get; set; }
        public DateTime? StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string Result { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public List<string> AuditTrail { get; set; } = new();
    }

    public class BankOfficerLetter
    {
        public string LetterId { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string OfficerName { get; set; } = string.Empty;
        public string OfficerTitle { get; set; } = string.Empty;
        public string Subject { get; set; } = string.Empty;
        public string Body { get; set; } = string.Empty;
        public List<string> Attachments { get; set; } = new();
        public DateTime GeneratedAt { get; set; }
        public string GeneratedBy { get; set; } = string.Empty;
        public bool IsSent { get; set; }
        public DateTime? SentAt { get; set; }
        public string Status { get; set; } = string.Empty;
    }

    public class VisibilityDashboard
    {
        public string DashboardId { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public SystemHealthSummary SystemHealth { get; set; } = new();
        public VaultVisibilitySummary VaultVisibility { get; set; } = new();
        public BankVisibilitySummary BankVisibility { get; set; } = new();
        public LedgerVisibilitySummary LedgerVisibility { get; set; } = new();
        public WebhookVisibilitySummary WebhookVisibility { get; set; } = new();
        public List<OperatorAlert> ActiveAlerts { get; set; } = new();
        public List<KRPTTrigger> ActiveTriggers { get; set; } = new();
        public List<RepairJob> PendingRepairJobs { get; set; } = new();
    }

    public class SystemHealthSummary
    {
        public string OverallStatus { get; set; } = string.Empty;
        public Dictionary<string, ComponentHealth> Components { get; set; } = new();
        public int TotalActiveConnections { get; set; }
        public double ThroughputPerSecond { get; set; }
        public double AverageLatencyMs { get; set; }
        public DateTime LastUpdated { get; set; }
        public int HealthyComponents { get; set; }
        public int DegradedComponents { get; set; }
        public int UnhealthyComponents { get; set; }
    }

    public class ComponentHealth
    {
        public string ComponentName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public double Uptime { get; set; }
        public DateTime LastChecked { get; set; }
        public string Version { get; set; } = string.Empty;
        public Dictionary<string, object> Metrics { get; set; } = new();
    }

    public class VaultVisibilitySummary
    {
        public int TotalVaults { get; set; }
        public int ActiveVaults { get; set; }
        public int VaultsWithIssues { get; set; }
        public decimal TotalBalance { get; set; }
        public Dictionary<string, int> VaultsByType { get; set; } = new();
        public Dictionary<string, int> VaultsByStatus { get; set; } = new();
        public List<VaultVisibilityDetail> VaultDetails { get; set; } = new();
    }

    public class VaultVisibilityDetail
    {
        public string VaultId { get; set; } = string.Empty;
        public string VaultType { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public decimal Balance { get; set; }
        public string Currency { get; set; } = string.Empty;
        public int PendingTransactions { get; set; }
        public bool HasIssues { get; set; }
        public List<string> Issues { get; set; } = new();
    }

    public class BankVisibilitySummary
    {
        public int TotalConnectedBanks { get; set; }
        public int ActiveConnections { get; set; }
        public int ConnectionsWithIssues { get; set; }
        public Dictionary<string, BankConnectionDetail> BankConnections { get; set; } = new();
    }

    public class BankConnectionDetail
    {
        public string BankCode { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string ConnectionStatus { get; set; } = string.Empty;
        public DateTime LastActivityAt { get; set; }
        public int PendingTransactions { get; set; }
        public int FailedTransactions { get; set; }
        public double SuccessRate { get; set; }
        public List<string> Issues { get; set; } = new();
    }

    public class LedgerVisibilitySummary
    {
        public int TotalLedgerEntries { get; set; }
        public int ReconciledEntries { get; set; }
        public int UnreconciledEntries { get; set; }
        public int FlaggedEntries { get; set; }
        public decimal TotalDebitAmount { get; set; }
        public decimal TotalCreditAmount { get; set; }
        public Dictionary<string, int> EntriesByState { get; set; } = new();
    }

    public class WebhookVisibilitySummary
    {
        public int TotalWebhooksReceived { get; set; }
        public int ProcessedWebhooks { get; set; }
        public int FailedWebhooks { get; set; }
        public int PendingWebhooks { get; set; }
        public Dictionary<string, int> WebhooksBySource { get; set; } = new();
        public Dictionary<string, int> WebhooksByStatus { get; set; } = new();
    }

    public class ChainAnchorResult
    {
        public string AnchorId { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public string BlockNumber { get; set; } = string.Empty;
        public string ChainId { get; set; } = string.Empty;
        public string AnchoredData { get; set; } = string.Empty;
        public string AnchorHash { get; set; } = string.Empty;
        public DateTime AnchoredAt { get; set; }
        public bool IsConfirmed { get; set; }
        public int Confirmations { get; set; }
        public string Status { get; set; } = string.Empty;
    }

    public class OmniViewReport
    {
        public string ReportId { get; set; } = string.Empty;
        public string ReportType { get; set; } = string.Empty;
        public string Title { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public string GeneratedBy { get; set; } = string.Empty;
        public DateTime PeriodStart { get; set; }
        public DateTime PeriodEnd { get; set; }
        public VisibilityDashboard Dashboard { get; set; } = new();
        public List<Beneficiary> Beneficiaries { get; set; } = new();
        public List<VaultBankTrace> Traces { get; set; } = new();
        public List<ChainAnchorResult> ChainAnchors { get; set; } = new();
        public List<RepairJob> RepairJobs { get; set; } = new();
        public List<MissingPosting> MissingPostings { get; set; } = new();
        public Dictionary<string, object> Metadata { get; set; } = new();
        public byte[]? PdfContent { get; set; }
        public string JsonContent { get; set; } = string.Empty;
    }

    public class VisibilityReconstructionResult
    {
        public string ReconstructionId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public int TotalEventsProcessed { get; set; }
        public int EventsReconciled { get; set; }
        public int EventsFlagged { get; set; }
        public int MissingPostingsIdentified { get; set; }
        public int CorrectionsSuggested { get; set; }
        public List<MissingPosting> MissingPostings { get; set; } = new();
        public List<string> CorrectionSuggestions { get; set; } = new();
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class BeneficiaryIntelligenceResult
    {
        public string ResultId { get; set; } = string.Empty;
        public int TotalBeneficiariesExtracted { get; set; }
        public int DuplicatesRemoved { get; set; }
        public int SyncedWithKoreId { get; set; }
        public int FailedToSync { get; set; }
        public List<Beneficiary> Beneficiaries { get; set; } = new();
        public List<string> SyncErrors { get; set; } = new();
        public DateTime ProcessedAt { get; set; }
    }

    #region OPS-CONTACT-VERIFY Models

    /// <summary>
    /// Represents an operational contact in the Ops Contact Register.
    /// Used for treasury transaction verification and settlement visibility escalation.
    /// </summary>
    public class OpsContact
    {
        public string ContactId { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string Email { get; set; } = string.Empty;
        public string Phone { get; set; } = string.Empty;
        public string Role { get; set; } = string.Empty;
        public string Department { get; set; } = string.Empty;
        public string Institution { get; set; } = string.Empty;
        public string InstitutionCode { get; set; } = string.Empty;
        public OpsContactType ContactType { get; set; }
        public OpsContactStatus Status { get; set; }
        public int EscalationLevel { get; set; }
        public bool IsPrimary { get; set; }
        public bool IsAvailable { get; set; }
        public DateTime? LastVerifiedAt { get; set; }
        public DateTime? LastContactedAt { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? UpdatedAt { get; set; }
        public string? Notes { get; set; }
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public enum OpsContactType
    {
        TreasuryOps,
        SettlementOps,
        ComplianceOps,
        TechnicalOps,
        EscalationManager,
        SeniorManager,
        Executive
    }

    public enum OpsContactStatus
    {
        Active,
        Inactive,
        Stale,
        Unverified,
        PendingVerification
    }

    /// <summary>
    /// Request model for OPS-CONTACT-VERIFY trigger execution.
    /// </summary>
    public class OpsContactVerifyRequest
    {
        public string? TransactionId { get; set; }
        public string? VaultId { get; set; }
        public string? InstitutionCode { get; set; }
        public OpsContactVerifyCondition Condition { get; set; }
        public string? OperatorId { get; set; }
        public string? OperatorName { get; set; }
        public bool TriggerDiscovery { get; set; } = true;
        public bool NotifyOperator { get; set; } = true;
        public int StaleThresholdDays { get; set; } = 30;
    }

    public enum OpsContactVerifyCondition
    {
        TreasuryTransactionInitiated,
        SettlementVisibilityDelayDetected,
        ManualVerificationRequested,
        ScheduledVerification
    }

    /// <summary>
    /// Result of OPS-CONTACT-VERIFY trigger execution.
    /// </summary>
    public class OpsContactVerifyResult
    {
        public string VerificationId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public OpsContactVerifyCondition Condition { get; set; }
        public string? TransactionId { get; set; }
        public string? VaultId { get; set; }
        public string? InstitutionCode { get; set; }
        public OpsContactRegisterStatus RegisterStatus { get; set; }
        public List<OpsContact> Contacts { get; set; } = new();
        public List<OpsContact> StaleContacts { get; set; } = new();
        public List<OpsContact> MissingContacts { get; set; } = new();
        public bool DiscoveryTriggered { get; set; }
        public OpsContactDiscoveryResult? DiscoveryResult { get; set; }
        public OpsContactNotification? OperatorNotification { get; set; }
        public string? ErrorMessage { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration => CompletedAt - StartedAt;
    }

    public enum OpsContactRegisterStatus
    {
        Complete,
        PartiallyComplete,
        Missing,
        Stale,
        RequiresDiscovery
    }

    /// <summary>
    /// Result of Devin Ops Contact Discovery process.
    /// </summary>
    public class OpsContactDiscoveryResult
    {
        public string DiscoveryId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string InstitutionCode { get; set; } = string.Empty;
        public string InstitutionName { get; set; } = string.Empty;
        public List<OpsContact> DiscoveredContacts { get; set; } = new();
        public List<OpsContact> UpdatedContacts { get; set; } = new();
        public int TotalDiscovered { get; set; }
        public int TotalUpdated { get; set; }
        public string DiscoveryMethod { get; set; } = string.Empty;
        public string? ErrorMessage { get; set; }
        public DateTime DiscoveredAt { get; set; }
    }

    /// <summary>
    /// Notification sent to operator with current status, escalation path, and time-to-resolution estimate.
    /// </summary>
    public class OpsContactNotification
    {
        public string NotificationId { get; set; } = string.Empty;
        public string OperatorId { get; set; } = string.Empty;
        public string OperatorName { get; set; } = string.Empty;
        public OpsContactNotificationType NotificationType { get; set; }
        public string Subject { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public OpsContactCurrentStatus CurrentStatus { get; set; } = new();
        public OpsContactEscalationPath EscalationPath { get; set; } = new();
        public TimeSpan EstimatedTimeToResolution { get; set; }
        public AlertSeverity Severity { get; set; }
        public bool IsSent { get; set; }
        public DateTime? SentAt { get; set; }
        public List<string> NotificationChannels { get; set; } = new();
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public enum OpsContactNotificationType
    {
        RegisterMissing,
        RegisterStale,
        DiscoveryInitiated,
        DiscoveryCompleted,
        EscalationRequired,
        VerificationComplete
    }

    /// <summary>
    /// Current status information for operator notification.
    /// </summary>
    public class OpsContactCurrentStatus
    {
        public string StatusCode { get; set; } = string.Empty;
        public string StatusDescription { get; set; } = string.Empty;
        public OpsContactRegisterStatus RegisterStatus { get; set; }
        public int TotalContacts { get; set; }
        public int ActiveContacts { get; set; }
        public int StaleContacts { get; set; }
        public int MissingContacts { get; set; }
        public DateTime? LastVerificationAt { get; set; }
        public string? PendingAction { get; set; }
    }

    /// <summary>
    /// Escalation path information for operator notification.
    /// </summary>
    public class OpsContactEscalationPath
    {
        public List<OpsContactEscalationLevel> Levels { get; set; } = new();
        public int CurrentLevel { get; set; }
        public int MaxLevel { get; set; }
        public TimeSpan EscalationInterval { get; set; }
        public string? NextEscalationContact { get; set; }
        public DateTime? NextEscalationAt { get; set; }
    }

    /// <summary>
    /// Individual escalation level in the escalation path.
    /// </summary>
    public class OpsContactEscalationLevel
    {
        public int Level { get; set; }
        public string LevelName { get; set; } = string.Empty;
        public List<OpsContact> Contacts { get; set; } = new();
        public TimeSpan ResponseTimeout { get; set; }
        public bool IsActive { get; set; }
        public bool IsCompleted { get; set; }
        public DateTime? ActivatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
    }

    #endregion
}
