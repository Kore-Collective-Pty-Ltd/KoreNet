// ════════════════════════════════════════════════════════════════════════════
// Sentinel module family — EF Core persistence entities, migrated from the
// per-project Npgsql/PostgreSQL private schemas into the shared Fabric store
// (SQL Server, schema "sentinel").
//
// Namespaces are preserved verbatim from the source projects
// (Sentinel.Core.Models, Sentinel.Module.Entities, Sentinel.LedgerFinality.Entities,
//  Sentinel.Escalation.Module.Data.Entities, Sentinel.Inbound.Module.Data.Entities,
//  KoreNet.Sentinel.Worker.Models) so consumers across the family — including
//  out-of-scope test and host projects — resolve the same type names unchanged.
// No entity names collide inside the shared model because the original
// namespaces act as the discriminator.
//
// Provider port applied during the move:
//   jsonb / text        -> nvarchar(max)
//   bytea               -> varbinary(max)
//   numeric(p,s)        -> decimal(p,s)
//   sentinel_internal   -> sentinel schema
// ════════════════════════════════════════════════════════════════════════════
using System;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using System.Security.Cryptography;
using KoreNet.Sentinel.Contracts.Enums;
using Microsoft.EntityFrameworkCore;
using Sentinel.Module.Enums;
using Sentinel.LedgerFinality.Enums;


// ── Sentinel.Core (Sentinel.Core.Data.SentinelDbContext) ──────────────────
namespace Sentinel.Core.Models
{
public class VaultAccount
{
    public Guid Id { get; set; } = Guid.TryParse(Environment.GetEnvironmentVariable("DEMO_VAULT_ID"), out var vaultId) ? vaultId : Guid.TryParse(Environment.GetEnvironmentVariable("FALLBACK_VAULT_ID"), out var fallbackVaultId) ? fallbackVaultId : new Guid("11111111-2222-3333-4444-555555555555");
    public string Name { get; set; } = string.Empty;
    public string Type { get; set; } = string.Empty;
    public string Address { get; set; } = string.Empty;
    public decimal Balance { get; set; }
    public string Owner { get; set; } = string.Empty;
    public List<string> WhitelistedRoutes { get; set; } = new();
    public bool IsRingfenced { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}

public class MultisigApproval
{
    public Guid Id { get; set; } = Guid.TryParse(Environment.GetEnvironmentVariable("DEMO_MULTISIG_ID"), out var multisigId) ? multisigId : Guid.TryParse(Environment.GetEnvironmentVariable("FALLBACK_MULTISIG_ID"), out var fallbackMultisigId) ? fallbackMultisigId : new Guid("33333333-4444-5555-6666-777777777777");
    public Guid TransactionId { get; set; }
    public List<string> RequiredApprovers { get; set; } = new() { "Bryan", "GeneralBenjii", "Lara", "Luke" };
    public List<string> ReceivedApprovals { get; set; } = new();
    public int RequiredApprovalCount { get; set; } = 2;
    public string TransactionType { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public bool IsApproved => ReceivedApprovals.Count >= RequiredApprovalCount;
    public string Field52Reference { get; set; } = string.Empty;
    public string Field50Reference { get; set; } = string.Empty;
}

public class FamilyDirectorEntity
{
    public Guid Id { get; set; } = Guid.TryParse(Environment.GetEnvironmentVariable("DEMO_ENTITY_ID"), out var entityId) ? entityId : Guid.TryParse(Environment.GetEnvironmentVariable("FALLBACK_ENTITY_ID"), out var fallbackEntityId) ? fallbackEntityId : new Guid("44444444-5555-6666-7777-888888888888");
    public string Name { get; set; } = string.Empty;
    public string Relationship { get; set; } = string.Empty;
    public List<string> MonitoredAccounts { get; set; } = new();
    public List<string> AlertTriggers { get; set; } = new();
    public bool IsSuspicious { get; set; }
    public DateTime LastActivity { get; set; }
}

public class VaultPairing
{
    public Guid Id { get; set; }
    public string VaultId { get; set; } = string.Empty;
    public string ExternalAccountId { get; set; } = string.Empty;
    public string WalletAddress { get; set; } = string.Empty;
    public string Provider { get; set; } = string.Empty;
    public bool IsActive { get; set; }
    public DateTime CreatedAt { get; set; }
}

public class Bond
{
    public Guid Id { get; set; }
    public string Type { get; set; } = string.Empty;
    public decimal Value { get; set; }
    public DateTime MaturityDate { get; set; }
    public bool IsActive { get; set; }
    public string Beneficiary { get; set; } = string.Empty;
    public string Guarantor { get; set; } = string.Empty;
}

public class UserIdentity
{
    public Guid Id { get; set; }
    public string Username { get; set; } = string.Empty;
    public string Email { get; set; } = string.Empty;
    public List<string> Roles { get; set; } = new();
    public Dictionary<string, object> Claims { get; set; } = new();
    public bool IsActive { get; set; } = true;
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}

public class AccessPermission
{
    public Guid Id { get; set; }
    public string Resource { get; set; } = string.Empty;
    public string Action { get; set; } = string.Empty;
    public string Role { get; set; } = string.Empty;
    public bool IsGranted { get; set; } = true;
}

public class KCSASasginIntegration
{
    public Guid Id { get; set; }
    public string FilePath { get; set; } = string.Empty;
    public decimal AvailableBalance { get; set; }
    public DateTime LastSync { get; set; }
    public bool IsLegitimized { get; set; } = true;
}

public class EmergencyPaymentRequest
{
    public Guid Id { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public string Destination { get; set; } = string.Empty;
    public string DestinationAccount { get; set; } = string.Empty;
    public string EmergencyReason { get; set; } = string.Empty;
    public string EmergencyCode { get; set; } = string.Empty;
    public string RequestedBy { get; set; } = string.Empty;
    public List<string> EmergencyApprovers { get; set; } = new() { "Bryan", "GeneralBenjii" };
    public List<string> ReceivedApprovals { get; set; } = new();
    public int RequiredEmergencyApprovals { get; set; } = 2;
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public DateTime ExpiresAt { get; set; } = DateTime.UtcNow.AddHours(2);
    public bool IsApproved => ReceivedApprovals.Count >= RequiredEmergencyApprovals;
    public bool IsExpired => DateTime.UtcNow > ExpiresAt;
    public string Status { get; set; } = "pending";
}

public class ProductionTraceRecord
{
    public Guid Id { get; set; }
    public string TraceId { get; set; } = string.Empty;
    public string MT103Reference { get; set; } = string.Empty;
    public string TransactionId { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string TraceResult { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public DateTime TracedAt { get; set; } = DateTime.UtcNow;
    public string RequestedBy { get; set; } = string.Empty;
    public bool IsProduction { get; set; } = true;
}

public enum SentinelOperatorStatus
{
    Active,
    Disabled,
    PendingApproval,
    Revoked
}

public enum SentinelOperatorType
{
    Human,
    ServicePrincipal,
    AppRegistration,
    SystemAccount
}

public class SentinelOperator
{
    public Guid Id { get; set; }
    public string KoreId { get; set; } = string.Empty;
    public string OperatorName { get; set; } = string.Empty;
    public string Email { get; set; } = string.Empty;
    public SentinelOperatorType OperatorType { get; set; } = SentinelOperatorType.Human;
    public SentinelOperatorStatus Status { get; set; } = SentinelOperatorStatus.PendingApproval;
    public List<string> Roles { get; set; } = new();
    public List<string> AssociatedKoreIdentities { get; set; } = new();
    public string ServicePrincipalId { get; set; } = string.Empty;
    public string AppRegistrationId { get; set; } = string.Empty;
    public bool IsAllowedOperator { get; set; } = false;
    public bool RequiresCeoApproval { get; set; } = true;
    public string ApprovedBy { get; set; } = string.Empty;
    public DateTime? ApprovedAt { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public DateTime? LastActiveAt { get; set; }
    public DateTime? DisabledAt { get; set; }
    public string DisabledBy { get; set; } = string.Empty;
    public string DisabledReason { get; set; } = string.Empty;
}

public enum AuditSentinelOperatorAction
{
    Created,
    Approved,
    Disabled,
    RoleRevoked,
    ApiKeyRevoked,
    AccessTokenRevoked,
    KrptActionReviewed,
    Reactivated
}

public class AuditSentinelOperator
{
    public Guid Id { get; set; }
    public string KoreId { get; set; } = string.Empty;
    public Guid OperatorId { get; set; }
    public string OperatorName { get; set; } = string.Empty;
    public AuditSentinelOperatorAction Action { get; set; }
    public string ActionDetails { get; set; } = string.Empty;
    public string PerformedBy { get; set; } = string.Empty;
    public string PerformedByKoreId { get; set; } = string.Empty;
    public DateTime PerformedAt { get; set; } = DateTime.UtcNow;
    public string PreviousStatus { get; set; } = string.Empty;
    public string NewStatus { get; set; } = string.Empty;
    public List<string> RevokedRoles { get; set; } = new();
    public List<string> RevokedApiKeys { get; set; } = new();
    public List<string> RevokedAccessTokens { get; set; } = new();
    public string KrptActionId { get; set; } = string.Empty;
    public string KrptActionSummary { get; set; } = string.Empty;
    public bool AnomalyDetected { get; set; } = false;
    public string AnomalyDetails { get; set; } = string.Empty;
    public string IpAddress { get; set; } = string.Empty;
    public string UserAgent { get; set; } = string.Empty;
}

public class SuspiciousActivity
{
    public Guid Id { get; set; }
    public Guid EntityId { get; set; }
    public string ActivityType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string RiskLevel { get; set; } = string.Empty;
    public DateTime DetectedAt { get; set; } = DateTime.UtcNow;
    public string Status { get; set; } = string.Empty;
}

public class ApiKey
{
    public Guid Id { get; set; }
    public string KeyId { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
    public string KeyValue { get; set; } = string.Empty;
    public string KeyHash { get; set; } = string.Empty;
    public string Module { get; set; } = string.Empty;
    public string KeyPreview { get; set; } = string.Empty;
    public DateTime CreatedDate { get; set; } = DateTime.UtcNow;
    public DateTime? ExpiryDate { get; set; }
    public DateTime? ExpiresAt { get; set; }
    public List<string> Permissions { get; set; } = new();
    public bool IsActive { get; set; } = true;
    public string CreatedBy { get; set; } = string.Empty;
    public Guid CreatedBy_Guid { get; set; }
    public string Environment { get; set; } = "production";
    public int UsageCount { get; set; } = 0;
    public DateTime? LastUsed { get; set; }
    public DateTime CreatedAt => CreatedDate;
}

}

namespace Sentinel.Core.Services
{
public class AlertDefinition
{
    public Guid Id { get; set; }
    public string Name { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string AlertType { get; set; } = string.Empty;
    public List<string> Conditions { get; set; } = new();
    public List<string> Actions { get; set; } = new();
    public string Severity { get; set; } = string.Empty;
    public bool IsActive { get; set; } = true;
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}

public class TriggerDefinition
{
    public Guid Id { get; set; }
    public string Name { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string TriggerType { get; set; } = string.Empty;
    public List<string> Conditions { get; set; } = new();
    public List<string> Actions { get; set; } = new();
    public bool IsActive { get; set; } = true;
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}

public class AlertExecution
{
    public Guid Id { get; set; }
    public Guid AlertId { get; set; }
    public DateTime ExecutedAt { get; set; } = DateTime.UtcNow;
    public string Context { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
}

public class TriggerExecution
{
    public Guid Id { get; set; }
    public Guid TriggerId { get; set; }
    public DateTime ExecutedAt { get; set; } = DateTime.UtcNow;
    public string Context { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string TriggerName { get; set; } = string.Empty;
    public string TriggeredBy { get; set; } = string.Empty;
}

public class WatchlistEntity
{
    public Guid Id { get; set; }
    public string Name { get; set; } = string.Empty;
    public string EntityType { get; set; } = string.Empty;
    public string Identifier { get; set; } = string.Empty;
    public string RiskLevel { get; set; } = string.Empty;
    public string Reason { get; set; } = string.Empty;
    public bool IsActive { get; set; } = true;
    public DateTime AddedAt { get; set; } = DateTime.UtcNow;
}

public class RemediationExecution
{
    public Guid Id { get; set; }
    public Guid EntityId { get; set; }
    public string ActionType { get; set; } = string.Empty;
    public DateTime ExecutedAt { get; set; } = DateTime.UtcNow;
    public string ExecutedBy { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
}
}

// ── Sentinel.Module (Sentinel.Module.Data.SentinelDbContext) ──────────────
namespace Sentinel.Module.Enums
{

/// <summary>
/// Canonical transaction states for the Sentinel system.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum TransactionState
{
    /// <summary>Transaction created but not yet submitted</summary>
    CREATED = 0,
    
    /// <summary>Transaction submitted to provider/bank</summary>
    SUBMITTED = 1,
    
    /// <summary>Bank/provider acknowledged receipt</summary>
    BANK_ACCEPTED = 2,
    
    /// <summary>Transaction is in clearing process</summary>
    IN_CLEARING = 3,
    
    /// <summary>Beneficiary account credited</summary>
    CREDITED = 4,
    
    /// <summary>Transaction fully settled and confirmed on statement</summary>
    FINAL = 5,
    
    /// <summary>Transaction rejected by bank/provider</summary>
    REJECTED = 6,
    
    /// <summary>Transaction returned after initial acceptance</summary>
    RETURNED = 7,
    
    /// <summary>Transaction failed due to error</summary>
    FAILED = 8,
    
    /// <summary>Transaction cancelled before completion</summary>
    CANCELLED = 9,
    
    /// <summary>Transaction pending manual review</summary>
    PENDING_REVIEW = 10,
    
    /// <summary>Transaction escalated for investigation</summary>
    ESCALATED = 11,
    
    /// <summary>Transaction frozen by compliance</summary>
    FROZEN = 12
}

/// <summary>
/// Types of evidence that can be observed for a transaction.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum EvidenceType
{
    /// <summary>Bank acknowledgment of receipt</summary>
    BANK_ACK = 0,
    
    /// <summary>Provider acknowledgment (Wise, Stripe, etc.)</summary>
    PROVIDER_ACK = 1,
    
    /// <summary>SWIFT GPI acknowledgment</summary>
    SWIFT_GPI_ACK = 2,
    
    /// <summary>MT910 credit advice</summary>
    MT910 = 3,
    
    /// <summary>MT950 statement</summary>
    MT950 = 4,
    
    /// <summary>CAMT.053 bank-to-customer statement</summary>
    CAMT053 = 5,
    
    /// <summary>CAMT.054 bank-to-customer debit/credit notification</summary>
    CAMT054 = 6,
    
    /// <summary>Provider credit acknowledgment</summary>
    PROVIDER_CREDIT_ACK = 7,
    
    /// <summary>Provider settlement acknowledgment</summary>
    PROVIDER_SETTLED_ACK = 8,
    
    /// <summary>Fedwire confirmation</summary>
    FEDWIRE_CONFIRM = 9,
    
    /// <summary>SEPA credit transfer confirmation</summary>
    SEPA_SCT_CONFIRM = 10,
    
    /// <summary>RTGS confirmation</summary>
    RTGS_CONFIRM = 11,
    
    /// <summary>Manual credit confirmation by ops</summary>
    MANUAL_CREDIT_CONFIRM = 12,
    
    /// <summary>Timeout breach evidence (system-generated)</summary>
    TIMEOUT_BREACH = 13,
    
    /// <summary>Rejection notice</summary>
    REJECTION_NOTICE = 14,
    
    /// <summary>Return notice</summary>
    RETURN_NOTICE = 15,
    
    /// <summary>Compliance hold notice</summary>
    COMPLIANCE_HOLD = 16,
    
    /// <summary>Bank statement line item</summary>
    STATEMENT_LINE = 17,
    
    /// <summary>Trace response from bank</summary>
    TRACE_RESPONSE = 18,
    
    /// <summary>UMA payment confirmation</summary>
    UMA_CONFIRM = 19,
    
    /// <summary>Paystack confirmation</summary>
    PAYSTACK_CONFIRM = 20,
    
    /// <summary>Stripe confirmation</summary>
    STRIPE_CONFIRM = 21
}

/// <summary>
/// Sources from which evidence can originate.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum EvidenceSource
{
    /// <summary>SWIFT network</summary>
    SWIFT = 0,
    
    /// <summary>Bank direct feed</summary>
    BANK_FEED = 1,
    
    /// <summary>Wise API</summary>
    WISE = 2,
    
    /// <summary>Stripe API</summary>
    STRIPE = 3,
    
    /// <summary>Paystack API</summary>
    PAYSTACK = 4,
    
    /// <summary>UMA protocol</summary>
    UMA = 5,
    
    /// <summary>Fedwire network</summary>
    FEDWIRE = 6,
    
    /// <summary>SEPA network</summary>
    SEPA = 7,
    
    /// <summary>RTGS network</summary>
    RTGS = 8,
    
    /// <summary>Manual entry by operator</summary>
    MANUAL = 9,
    
    /// <summary>System-generated (e.g., timeout)</summary>
    SYSTEM = 10,
    
    /// <summary>Webhook callback</summary>
    WEBHOOK = 11,
    
    /// <summary>Email parser</summary>
    EMAIL = 12,
    
    /// <summary>File upload</summary>
    FILE_UPLOAD = 13,
    
    /// <summary>API polling</summary>
    API_POLL = 14,
    
    /// <summary>gRPC stream</summary>
    GRPC_STREAM = 15
}

/// <summary>
/// Types of events emitted by the Sentinel system.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum SentinelEventType
{
    /// <summary>Transaction created</summary>
    TRANSACTION_CREATED = 0,
    
    /// <summary>Transaction state changed</summary>
    STATE_CHANGED = 1,
    
    /// <summary>Evidence received</summary>
    EVIDENCE_RECEIVED = 2,
    
    /// <summary>Expected evidence missing</summary>
    EVIDENCE_MISSING = 3,
    
    /// <summary>SLA breach detected</summary>
    SLA_BREACH = 4,
    
    /// <summary>Escalation triggered</summary>
    ESCALATION_TRIGGERED = 5,
    
    /// <summary>Escalation tier changed</summary>
    ESCALATION_TIER_CHANGED = 6,
    
    /// <summary>Incident pack generated</summary>
    INCIDENT_PACK_GENERATED = 7,
    
    /// <summary>Trace request sent</summary>
    TRACE_REQUEST_SENT = 8,
    
    /// <summary>Bank escalation initiated</summary>
    BANK_ESCALATION = 9,
    
    /// <summary>Provider escalation initiated</summary>
    PROVIDER_ESCALATION = 10,
    
    /// <summary>Ops review requested</summary>
    OPS_REVIEW_REQUESTED = 11,
    
    /// <summary>Transaction frozen</summary>
    TRANSACTION_FROZEN = 12,
    
    /// <summary>Transaction unfrozen</summary>
    TRANSACTION_UNFROZEN = 13,
    
    /// <summary>Manual intervention recorded</summary>
    MANUAL_INTERVENTION = 14,
    
    /// <summary>Divergence detected (Transcendental)</summary>
    DIVERGENCE_DETECTED = 15,
    
    /// <summary>Pattern identified (Transcendental)</summary>
    PATTERN_IDENTIFIED = 16,
    
    /// <summary>Transaction finalized</summary>
    TRANSACTION_FINALIZED = 17,
    
    /// <summary>Timeout evidence created</summary>
    TIMEOUT_EVIDENCE_CREATED = 18
}

/// <summary>
/// Severity levels for Sentinel events and escalations.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum Severity
{
    /// <summary>Informational only</summary>
    INFO = 0,
    
    /// <summary>Low severity - monitor</summary>
    LOW = 1,
    
    /// <summary>Medium severity - attention needed</summary>
    MEDIUM = 2,
    
    /// <summary>High severity - action required</summary>
    HIGH = 3,
    
    /// <summary>Critical severity - immediate action required</summary>
    CRITICAL = 4
}

/// <summary>
/// Payment rail types supported by the Sentinel system.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum RailType
{
    /// <summary>SWIFT network</summary>
    SWIFT = 0,
    
    /// <summary>Fedwire (US)</summary>
    FEDWIRE = 1,
    
    /// <summary>SEPA (EU)</summary>
    SEPA = 2,
    
    /// <summary>Wise transfer</summary>
    WISE = 3,
    
    /// <summary>UMA protocol</summary>
    UMA = 4,
    
    /// <summary>Stripe payment</summary>
    STRIPE = 5,
    
    /// <summary>Paystack payment</summary>
    PAYSTACK = 6,
    
    /// <summary>RTGS (Real-Time Gross Settlement)</summary>
    RTGS = 7,
    
    /// <summary>ACH (US)</summary>
    ACH = 8,
    
    /// <summary>BACS (UK)</summary>
    BACS = 9,
    
    /// <summary>CHAPS (UK)</summary>
    CHAPS = 10,
    
    /// <summary>Internal transfer</summary>
    INTERNAL = 11
}

/// <summary>
/// Direction of a transaction.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum TransactionDirection
{
    /// <summary>Incoming payment</summary>
    IN = 0,
    
    /// <summary>Outgoing payment</summary>
    OUT = 1
}

/// <summary>
/// Status of expected evidence.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum ExpectedEvidenceStatus
{
    /// <summary>Evidence expected but not yet due</summary>
    PENDING = 0,
    
    /// <summary>Evidence received</summary>
    OBSERVED = 1,
    
    /// <summary>Evidence not received by deadline</summary>
    MISSED = 2,
    
    /// <summary>Evidence no longer expected (e.g., transaction cancelled)</summary>
    CANCELLED = 3
}

/// <summary>
/// Types of escalation tasks.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum EscalationTaskType
{
    /// <summary>Request trace from bank/provider</summary>
    TRACE_REQUEST = 0,
    
    /// <summary>Escalate to bank</summary>
    BANK_ESCALATION = 1,
    
    /// <summary>Escalate to provider</summary>
    PROVIDER_ESCALATION = 2,
    
    /// <summary>Request ops review</summary>
    OPS_REVIEW = 3,
    
    /// <summary>Generate incident pack</summary>
    GENERATE_INCIDENT_PACK = 4,
    
    /// <summary>Send notification</summary>
    SEND_NOTIFICATION = 5,
    
    /// <summary>Compliance review</summary>
    COMPLIANCE_REVIEW = 6,
    
    /// <summary>Executive escalation</summary>
    EXECUTIVE_ESCALATION = 7,
    
    /// <summary>Regulatory notification preparation</summary>
    REGULATORY_PREP = 8
}

/// <summary>
/// Status of an escalation task.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum EscalationTaskStatus
{
    /// <summary>Task created but not started</summary>
    PENDING = 0,
    
    /// <summary>Task in progress</summary>
    IN_PROGRESS = 1,
    
    /// <summary>Task completed successfully</summary>
    COMPLETED = 2,
    
    /// <summary>Task failed</summary>
    FAILED = 3,
    
    /// <summary>Task cancelled</summary>
    CANCELLED = 4,
    
    /// <summary>Task awaiting human approval</summary>
    AWAITING_APPROVAL = 5
}
}

namespace Sentinel.Module.Entities
{


/// <summary>
/// INTERNAL ONLY - Transcendental Readiness
/// Records divergence between intended and observed transaction states.
/// NOT EXPOSED via API or UI.
/// </summary>
[Table("divergence_record", Schema = "sentinel")]
[Index(nameof(TransactionId))]
[Index(nameof(DetectedAt))]
[Index(nameof(IntendedState))]
[Index(nameof(ObservedState))]
[Index(nameof(RailType))]
public class DivergenceRecord
{
    /// <summary>Primary key (immutable GUID)</summary>
    [Key]
    [Column("id")]
    public Guid Id { get; set; }

    /// <summary>Reference to the transaction</summary>
    [Required]
    [Column("transaction_id")]
    public Guid TransactionId { get; set; }

    /// <summary>KoreId for the transaction (denormalized)</summary>
    [Required]
    [Column("kore_id")]
    [MaxLength(100)]
    public string KoreId { get; set; } = string.Empty;

    /// <summary>The state the transaction should be in based on evidence</summary>
    [Required]
    [Column("intended_state")]
    public TransactionState IntendedState { get; set; }

    /// <summary>The state the transaction is actually in</summary>
    [Required]
    [Column("observed_state")]
    public TransactionState ObservedState { get; set; }

    /// <summary>When the divergence was detected</summary>
    [Required]
    [Column("detected_at")]
    public DateTime DetectedAt { get; set; }

    /// <summary>Duration of the divergence in seconds</summary>
    [Column("duration_seconds")]
    public long? DurationSeconds { get; set; }

    /// <summary>When the divergence was resolved (if resolved)</summary>
    [Column("resolved_at")]
    public DateTime? ResolvedAt { get; set; }

    /// <summary>Whether the divergence is still active</summary>
    [Column("is_active")]
    public bool IsActive { get; set; } = true;

    /// <summary>Rail type of the transaction</summary>
    [Required]
    [Column("rail_type")]
    public RailType RailType { get; set; }

    /// <summary>Counterparty (bank/provider)</summary>
    [Column("counterparty")]
    [MaxLength(255)]
    public string? Counterparty { get; set; }

    /// <summary>Amount band (e.g., "0-10K", "10K-100K", "100K-1M", "1M+")</summary>
    [Column("amount_band")]
    [MaxLength(50)]
    public string? AmountBand { get; set; }

    /// <summary>Transaction amount</summary>
    [Column("amount")]
    [Precision(20, 4)]
    public decimal? Amount { get; set; }

    /// <summary>Currency</summary>
    [Column("currency")]
    [MaxLength(3)]
    public string? Currency { get; set; }

    /// <summary>Root cause analysis (if determined)</summary>
    [Column("root_cause")]
    [MaxLength(1000)]
    public string? RootCause { get; set; }

    /// <summary>Correlation ID for tracing</summary>
    [Required]
    [Column("correlation_id")]
    public Guid CorrelationId { get; set; }

    /// <summary>Additional metadata as JSON</summary>
    [Column("metadata_json", TypeName = "nvarchar(max)")]
    public string? MetadataJson { get; set; }

    /// <summary>Record creation timestamp</summary>
    [Required]
    [Column("created_at")]
    public DateTime CreatedAt { get; set; }

    /// <summary>Last update timestamp</summary>
    [Column("updated_at")]
    public DateTime? UpdatedAt { get; set; }

    /// <summary>Navigation property to transaction</summary>
    [ForeignKey(nameof(TransactionId))]
    public virtual SentinelTransaction? Transaction { get; set; }
}



/// <summary>
/// Tracks escalation tasks for transactions.
/// Tasks are created when SLA breaches occur or manual escalation is triggered.
/// </summary>
[Table("escalation_task", Schema = "sentinel")]
[Index(nameof(TransactionId))]
[Index(nameof(TaskType))]
[Index(nameof(Status))]
[Index(nameof(Severity))]
[Index(nameof(CreatedAt))]
[Index(nameof(DueByUtc))]
public class EscalationTask
{
    /// <summary>Primary key (immutable GUID)</summary>
    [Key]
    [Column("id")]
    public Guid Id { get; set; }

    /// <summary>Reference to the transaction</summary>
    [Required]
    [Column("transaction_id")]
    public Guid TransactionId { get; set; }

    /// <summary>Type of escalation task</summary>
    [Required]
    [Column("task_type")]
    public EscalationTaskType TaskType { get; set; }

    /// <summary>Current status of the task</summary>
    [Required]
    [Column("status")]
    public EscalationTaskStatus Status { get; set; } = EscalationTaskStatus.PENDING;

    /// <summary>Severity of the escalation</summary>
    [Required]
    [Column("severity")]
    public Severity Severity { get; set; }

    /// <summary>Escalation tier (0-5)</summary>
    [Required]
    [Column("escalation_tier")]
    public int EscalationTier { get; set; }

    /// <summary>Task description</summary>
    [Required]
    [Column("description")]
    [MaxLength(2000)]
    public string Description { get; set; } = string.Empty;

    /// <summary>When the task is due</summary>
    [Column("due_by_utc")]
    public DateTime? DueByUtc { get; set; }

    /// <summary>Assigned owner (ops team, bank, provider)</summary>
    [Column("assigned_to")]
    [MaxLength(255)]
    public string? AssignedTo { get; set; }

    /// <summary>Target entity for escalation (bank name, provider name)</summary>
    [Column("target_entity")]
    [MaxLength(255)]
    public string? TargetEntity { get; set; }

    /// <summary>Target contact email</summary>
    [Column("target_contact_email")]
    [MaxLength(255)]
    public string? TargetContactEmail { get; set; }

    /// <summary>Reference to the triggering evidence</summary>
    [Column("trigger_evidence_id")]
    public Guid? TriggerEvidenceId { get; set; }

    /// <summary>Reference to the triggering expected evidence (SLA breach)</summary>
    [Column("trigger_expected_evidence_id")]
    public Guid? TriggerExpectedEvidenceId { get; set; }

    /// <summary>Reference to generated incident pack if applicable</summary>
    [Column("incident_pack_id")]
    public Guid? IncidentPackId { get; set; }

    /// <summary>When the task was started</summary>
    [Column("started_at")]
    public DateTime? StartedAt { get; set; }

    /// <summary>When the task was completed</summary>
    [Column("completed_at")]
    public DateTime? CompletedAt { get; set; }

    /// <summary>Completion notes</summary>
    [Column("completion_notes")]
    [MaxLength(2000)]
    public string? CompletionNotes { get; set; }

    /// <summary>Failure reason if task failed</summary>
    [Column("failure_reason")]
    [MaxLength(1000)]
    public string? FailureReason { get; set; }

    /// <summary>Number of retry attempts</summary>
    [Column("retry_count")]
    public int RetryCount { get; set; } = 0;

    /// <summary>Maximum retry attempts allowed</summary>
    [Column("max_retries")]
    public int MaxRetries { get; set; } = 3;

    /// <summary>Whether human approval is required</summary>
    [Column("requires_approval")]
    public bool RequiresApproval { get; set; } = false;

    /// <summary>Who approved the task (if approval required)</summary>
    [Column("approved_by")]
    [MaxLength(255)]
    public string? ApprovedBy { get; set; }

    /// <summary>When the task was approved</summary>
    [Column("approved_at")]
    public DateTime? ApprovedAt { get; set; }

    /// <summary>Correlation ID for tracing</summary>
    [Required]
    [Column("correlation_id")]
    public Guid CorrelationId { get; set; }

    /// <summary>Additional metadata as JSON</summary>
    [Column("metadata_json", TypeName = "nvarchar(max)")]
    public string? MetadataJson { get; set; }

    /// <summary>Record creation timestamp</summary>
    [Required]
    [Column("created_at")]
    public DateTime CreatedAt { get; set; }

    /// <summary>Last update timestamp</summary>
    [Column("updated_at")]
    public DateTime? UpdatedAt { get; set; }

    /// <summary>Navigation property to transaction</summary>
    [ForeignKey(nameof(TransactionId))]
    public virtual SentinelTransaction? Transaction { get; set; }

    /// <summary>Navigation property to trigger evidence</summary>
    [ForeignKey(nameof(TriggerEvidenceId))]
    public virtual ExternalObservation? TriggerEvidence { get; set; }

    /// <summary>Navigation property to trigger expected evidence</summary>
    [ForeignKey(nameof(TriggerExpectedEvidenceId))]
    public virtual ExpectedEvidence? TriggerExpectedEvidence { get; set; }

    /// <summary>Navigation property to incident pack</summary>
    [ForeignKey(nameof(IncidentPackId))]
    public virtual IncidentPack? IncidentPack { get; set; }
}



/// <summary>
/// Tracks expected evidence for a transaction based on rail type and SLA profiles.
/// Used by the SLA engine to detect missing evidence and trigger escalations.
/// </summary>
[Table("expected_evidence", Schema = "sentinel")]
[Index(nameof(TransactionId))]
[Index(nameof(EvidenceType))]
[Index(nameof(Status))]
[Index(nameof(DueByUtc))]
[Index(nameof(TransactionId), nameof(EvidenceType), IsUnique = true, Name = "IX_expected_evidence_txn_type")]
public class ExpectedEvidence
{
    /// <summary>Primary key (immutable GUID)</summary>
    [Key]
    [Column("id")]
    public Guid Id { get; set; }

    /// <summary>Reference to the transaction</summary>
    [Required]
    [Column("transaction_id")]
    public Guid TransactionId { get; set; }

    /// <summary>Type of evidence expected</summary>
    [Required]
    [Column("evidence_type")]
    public EvidenceType EvidenceType { get; set; }

    /// <summary>Current status of the expected evidence</summary>
    [Required]
    [Column("status")]
    public ExpectedEvidenceStatus Status { get; set; } = ExpectedEvidenceStatus.PENDING;

    /// <summary>When the evidence is due (SLA deadline)</summary>
    [Required]
    [Column("due_by_utc")]
    public DateTime DueByUtc { get; set; }

    /// <summary>SLA duration in minutes from transaction creation</summary>
    [Required]
    [Column("sla_minutes")]
    public int SlaMinutes { get; set; }

    /// <summary>Rail type this expectation is based on</summary>
    [Required]
    [Column("rail_type")]
    public RailType RailType { get; set; }

    /// <summary>SLA profile name used</summary>
    [Required]
    [Column("sla_profile")]
    [MaxLength(100)]
    public string SlaProfile { get; set; } = "DEFAULT";

    /// <summary>Reference to the observed evidence if received</summary>
    [Column("observed_evidence_id")]
    public Guid? ObservedEvidenceId { get; set; }

    /// <summary>When the evidence was observed (if received)</summary>
    [Column("observed_at")]
    public DateTime? ObservedAt { get; set; }

    /// <summary>When the status was last updated</summary>
    [Column("status_updated_at")]
    public DateTime? StatusUpdatedAt { get; set; }

    /// <summary>Whether a timeout breach has been recorded</summary>
    [Column("timeout_breach_recorded")]
    public bool TimeoutBreachRecorded { get; set; } = false;

    /// <summary>Reference to timeout breach evidence if created</summary>
    [Column("timeout_breach_evidence_id")]
    public Guid? TimeoutBreachEvidenceId { get; set; }

    /// <summary>When the timeout breach was recorded</summary>
    [Column("timeout_breach_at")]
    public DateTime? TimeoutBreachAt { get; set; }

    /// <summary>Correlation ID for tracing</summary>
    [Required]
    [Column("correlation_id")]
    public Guid CorrelationId { get; set; }

    /// <summary>Additional metadata as JSON</summary>
    [Column("metadata_json", TypeName = "nvarchar(max)")]
    public string? MetadataJson { get; set; }

    /// <summary>Record creation timestamp</summary>
    [Required]
    [Column("created_at")]
    public DateTime CreatedAt { get; set; }

    /// <summary>Last update timestamp</summary>
    [Column("updated_at")]
    public DateTime? UpdatedAt { get; set; }

    /// <summary>Navigation property to transaction</summary>
    [ForeignKey(nameof(TransactionId))]
    public virtual SentinelTransaction? Transaction { get; set; }

    /// <summary>Navigation property to observed evidence</summary>
    [ForeignKey(nameof(ObservedEvidenceId))]
    public virtual ExternalObservation? ObservedEvidence { get; set; }

    /// <summary>Navigation property to timeout breach evidence</summary>
    [ForeignKey(nameof(TimeoutBreachEvidenceId))]
    public virtual ExternalObservation? TimeoutBreachEvidence { get; set; }
}



/// <summary>
/// Append-only record of external observations (evidence).
/// Stores raw evidence with hash for integrity verification.
/// Parsing is optional - presence + timestamp + hash is mandatory.
/// </summary>
[Table("external_observation", Schema = "sentinel")]
[Index(nameof(TransactionId))]
[Index(nameof(EvidenceType))]
[Index(nameof(Source))]
[Index(nameof(ObservedAt))]
[Index(nameof(PayloadHash))]
[Index(nameof(TransactionId), nameof(EvidenceType), nameof(PayloadHash), IsUnique = true, Name = "IX_external_observation_dedup")]
public class ExternalObservation
{
    /// <summary>Primary key (immutable GUID)</summary>
    [Key]
    [Column("id")]
    public Guid Id { get; set; }

    /// <summary>Reference to the transaction</summary>
    [Required]
    [Column("transaction_id")]
    public Guid TransactionId { get; set; }

    /// <summary>Type of evidence</summary>
    [Required]
    [Column("evidence_type")]
    public EvidenceType EvidenceType { get; set; }

    /// <summary>Source of the evidence</summary>
    [Required]
    [Column("source")]
    public EvidenceSource Source { get; set; }

    /// <summary>Timestamp when evidence was observed (immutable)</summary>
    [Required]
    [Column("observed_at")]
    public DateTime ObservedAt { get; set; }

    /// <summary>Timestamp when evidence was received by Sentinel</summary>
    [Required]
    [Column("received_at")]
    public DateTime ReceivedAt { get; set; }

    /// <summary>SHA-256 hash of the raw payload (mandatory)</summary>
    [Required]
    [Column("payload_hash")]
    [MaxLength(64)]
    public string PayloadHash { get; set; } = string.Empty;

    /// <summary>Raw payload (encrypted at rest)</summary>
    [Column("raw_payload", TypeName = "varbinary(max)")]
    public byte[]? RawPayload { get; set; }

    /// <summary>Content type of the payload (e.g., application/json, text/xml)</summary>
    [Column("content_type")]
    [MaxLength(100)]
    public string? ContentType { get; set; }

    /// <summary>Size of the raw payload in bytes</summary>
    [Column("payload_size_bytes")]
    public long PayloadSizeBytes { get; set; }

    /// <summary>External reference from the evidence (e.g., message ID, ACK ID)</summary>
    [Column("external_reference")]
    [MaxLength(255)]
    public string? ExternalReference { get; set; }

    /// <summary>Whether the payload has been parsed</summary>
    [Column("is_parsed")]
    public bool IsParsed { get; set; } = false;

    /// <summary>Parsed data as JSON (optional, non-binding)</summary>
    [Column("parsed_data_json", TypeName = "nvarchar(max)")]
    public string? ParsedDataJson { get; set; }

    /// <summary>Parse error if parsing failed</summary>
    [Column("parse_error")]
    [MaxLength(1000)]
    public string? ParseError { get; set; }

    /// <summary>Whether this evidence qualifies for state transition</summary>
    [Column("qualifies_for_transition")]
    public bool QualifiesForTransition { get; set; } = false;

    /// <summary>Correlation ID for tracing</summary>
    [Required]
    [Column("correlation_id")]
    public Guid CorrelationId { get; set; }

    /// <summary>Source IP address if from webhook/API</summary>
    [Column("source_ip")]
    [MaxLength(45)]
    public string? SourceIp { get; set; }

    /// <summary>User agent if from webhook/API</summary>
    [Column("user_agent")]
    [MaxLength(500)]
    public string? UserAgent { get; set; }

    /// <summary>Whether this is a system-generated evidence (e.g., timeout)</summary>
    [Column("is_system_generated")]
    public bool IsSystemGenerated { get; set; } = false;

    /// <summary>Additional metadata as JSON</summary>
    [Column("metadata_json", TypeName = "nvarchar(max)")]
    public string? MetadataJson { get; set; }

    /// <summary>Record creation timestamp</summary>
    [Required]
    [Column("created_at")]
    public DateTime CreatedAt { get; set; }

    /// <summary>Navigation property to transaction</summary>
    [ForeignKey(nameof(TransactionId))]
    public virtual SentinelTransaction? Transaction { get; set; }
}



/// <summary>
/// Stores generated incident packs for RM-proof documentation.
/// Contains both JSON and PDF artifacts for bank escalations.
/// </summary>
[Table("incident_pack", Schema = "sentinel")]
[Index(nameof(TransactionId))]
[Index(nameof(PackType))]
[Index(nameof(GeneratedAt))]
[Index(nameof(PackHash))]
public class IncidentPack
{
    /// <summary>Primary key (immutable GUID)</summary>
    [Key]
    [Column("id")]
    public Guid Id { get; set; }

    /// <summary>Reference to the transaction</summary>
    [Required]
    [Column("transaction_id")]
    public Guid TransactionId { get; set; }

    /// <summary>Type of incident pack</summary>
    [Required]
    [Column("pack_type")]
    [MaxLength(50)]
    public string PackType { get; set; } = "STANDARD";

    /// <summary>Escalation tier this pack was generated for</summary>
    [Required]
    [Column("escalation_tier")]
    public int EscalationTier { get; set; }

    /// <summary>When the pack was generated</summary>
    [Required]
    [Column("generated_at")]
    public DateTime GeneratedAt { get; set; }

    /// <summary>SHA-256 hash of the pack contents</summary>
    [Required]
    [Column("pack_hash")]
    [MaxLength(64)]
    public string PackHash { get; set; } = string.Empty;

    /// <summary>JSON content of the pack (schema-validated)</summary>
    [Required]
    [Column("json_content", TypeName = "nvarchar(max)")]
    public string JsonContent { get; set; } = "{}";

    /// <summary>PDF content of the pack (binary)</summary>
    [Column("pdf_content", TypeName = "varbinary(max)")]
    public byte[]? PdfContent { get; set; }

    /// <summary>Size of PDF in bytes</summary>
    [Column("pdf_size_bytes")]
    public long? PdfSizeBytes { get; set; }

    /// <summary>Blob storage path for PDF if stored externally</summary>
    [Column("pdf_blob_path")]
    [MaxLength(500)]
    public string? PdfBlobPath { get; set; }

    /// <summary>Transaction summary included in pack</summary>
    [Required]
    [Column("transaction_summary")]
    [MaxLength(4000)]
    public string TransactionSummary { get; set; } = string.Empty;

    /// <summary>State timeline JSON</summary>
    [Required]
    [Column("state_timeline_json", TypeName = "nvarchar(max)")]
    public string StateTimelineJson { get; set; } = "[]";

    /// <summary>Expected vs observed evidence table JSON</summary>
    [Required]
    [Column("evidence_table_json", TypeName = "nvarchar(max)")]
    public string EvidenceTableJson { get; set; } = "[]";

    /// <summary>Missing evidence list JSON</summary>
    [Required]
    [Column("missing_evidence_json", TypeName = "nvarchar(max)")]
    public string MissingEvidenceJson { get; set; } = "[]";

    /// <summary>Factual ask statement (no accusations, no jargon)</summary>
    [Required]
    [Column("factual_ask")]
    [MaxLength(2000)]
    public string FactualAsk { get; set; } = "Please confirm receipt or advise missing reference.";

    /// <summary>Target bank/provider for the pack</summary>
    [Column("target_entity")]
    [MaxLength(255)]
    public string? TargetEntity { get; set; }

    /// <summary>Target contact email</summary>
    [Column("target_contact_email")]
    [MaxLength(255)]
    public string? TargetContactEmail { get; set; }

    /// <summary>Whether the pack has been sent</summary>
    [Column("is_sent")]
    public bool IsSent { get; set; } = false;

    /// <summary>When the pack was sent</summary>
    [Column("sent_at")]
    public DateTime? SentAt { get; set; }

    /// <summary>Who sent the pack</summary>
    [Column("sent_by")]
    [MaxLength(255)]
    public string? SentBy { get; set; }

    /// <summary>Correlation ID for tracing</summary>
    [Required]
    [Column("correlation_id")]
    public Guid CorrelationId { get; set; }

    /// <summary>Additional metadata as JSON</summary>
    [Column("metadata_json", TypeName = "nvarchar(max)")]
    public string? MetadataJson { get; set; }

    /// <summary>Record creation timestamp</summary>
    [Required]
    [Column("created_at")]
    public DateTime CreatedAt { get; set; }

    /// <summary>Navigation property to transaction</summary>
    [ForeignKey(nameof(TransactionId))]
    public virtual SentinelTransaction? Transaction { get; set; }
}



/// <summary>
/// INTERNAL ONLY - Transcendental Readiness
/// Tracks patterns of delays and issues by rail type, counterparty, and amount band.
/// NOT EXPOSED via API or UI.
/// </summary>
[Table("pattern_tracker", Schema = "sentinel")]
[Index(nameof(RailType))]
[Index(nameof(Counterparty))]
[Index(nameof(AmountBand))]
[Index(nameof(PatternType))]
[Index(nameof(LastOccurrenceAt))]
[Index(nameof(RailType), nameof(Counterparty), nameof(AmountBand), nameof(PatternType), IsUnique = true, Name = "IX_pattern_tracker_composite")]
public class PatternTracker
{
    /// <summary>Primary key (immutable GUID)</summary>
    [Key]
    [Column("id")]
    public Guid Id { get; set; }

    /// <summary>Rail type for this pattern</summary>
    [Required]
    [Column("rail_type")]
    public RailType RailType { get; set; }

    /// <summary>Counterparty (bank/provider) - can be "ALL" for aggregate</summary>
    [Required]
    [Column("counterparty")]
    [MaxLength(255)]
    public string Counterparty { get; set; } = "ALL";

    /// <summary>Amount band (e.g., "0-10K", "10K-100K", "100K-1M", "1M+", "ALL")</summary>
    [Required]
    [Column("amount_band")]
    [MaxLength(50)]
    public string AmountBand { get; set; } = "ALL";

    /// <summary>Type of pattern being tracked</summary>
    [Required]
    [Column("pattern_type")]
    [MaxLength(100)]
    public string PatternType { get; set; } = string.Empty;

    /// <summary>Total occurrences of this pattern</summary>
    [Required]
    [Column("occurrence_count")]
    public long OccurrenceCount { get; set; } = 0;

    /// <summary>Occurrences in the last 24 hours</summary>
    [Column("occurrences_24h")]
    public int Occurrences24h { get; set; } = 0;

    /// <summary>Occurrences in the last 7 days</summary>
    [Column("occurrences_7d")]
    public int Occurrences7d { get; set; } = 0;

    /// <summary>Occurrences in the last 30 days</summary>
    [Column("occurrences_30d")]
    public int Occurrences30d { get; set; } = 0;

    /// <summary>Average delay in seconds (for delay patterns)</summary>
    [Column("avg_delay_seconds")]
    public double? AvgDelaySeconds { get; set; }

    /// <summary>Maximum delay in seconds (for delay patterns)</summary>
    [Column("max_delay_seconds")]
    public long? MaxDelaySeconds { get; set; }

    /// <summary>Minimum delay in seconds (for delay patterns)</summary>
    [Column("min_delay_seconds")]
    public long? MinDelaySeconds { get; set; }

    /// <summary>Standard deviation of delay (for delay patterns)</summary>
    [Column("stddev_delay_seconds")]
    public double? StddevDelaySeconds { get; set; }

    /// <summary>Delay frequency (occurrences per day)</summary>
    [Column("delay_frequency")]
    public double? DelayFrequency { get; set; }

    /// <summary>First occurrence of this pattern</summary>
    [Required]
    [Column("first_occurrence_at")]
    public DateTime FirstOccurrenceAt { get; set; }

    /// <summary>Last occurrence of this pattern</summary>
    [Required]
    [Column("last_occurrence_at")]
    public DateTime LastOccurrenceAt { get; set; }

    /// <summary>Whether this pattern is currently flagged for attention</summary>
    [Column("is_flagged")]
    public bool IsFlagged { get; set; } = false;

    /// <summary>Flag reason if flagged</summary>
    [Column("flag_reason")]
    [MaxLength(500)]
    public string? FlagReason { get; set; }

    /// <summary>When the pattern was flagged</summary>
    [Column("flagged_at")]
    public DateTime? FlaggedAt { get; set; }

    /// <summary>Threshold for flagging (e.g., occurrences per day)</summary>
    [Column("flag_threshold")]
    public double? FlagThreshold { get; set; }

    /// <summary>Sample transaction IDs for this pattern (JSON array)</summary>
    [Column("sample_transaction_ids_json", TypeName = "nvarchar(max)")]
    public string? SampleTransactionIdsJson { get; set; }

    /// <summary>Trend direction (-1 = decreasing, 0 = stable, 1 = increasing)</summary>
    [Column("trend_direction")]
    public int TrendDirection { get; set; } = 0;

    /// <summary>Trend percentage change over last 7 days</summary>
    [Column("trend_percentage_7d")]
    public double? TrendPercentage7d { get; set; }

    /// <summary>Additional statistics as JSON</summary>
    [Column("statistics_json", TypeName = "nvarchar(max)")]
    public string? StatisticsJson { get; set; }

    /// <summary>Additional metadata as JSON</summary>
    [Column("metadata_json", TypeName = "nvarchar(max)")]
    public string? MetadataJson { get; set; }

    /// <summary>Record creation timestamp</summary>
    [Required]
    [Column("created_at")]
    public DateTime CreatedAt { get; set; }

    /// <summary>Last update timestamp</summary>
    [Column("updated_at")]
    public DateTime? UpdatedAt { get; set; }
}

/// <summary>
/// Common pattern types for tracking.
/// </summary>
public static class PatternTypes
{
    public const string SLA_BREACH = "SLA_BREACH";
    public const string EVIDENCE_DELAY = "EVIDENCE_DELAY";
    public const string STATE_DIVERGENCE = "STATE_DIVERGENCE";
    public const string REJECTION = "REJECTION";
    public const string RETURN = "RETURN";
    public const string ESCALATION = "ESCALATION";
    public const string TIMEOUT = "TIMEOUT";
    public const string MANUAL_INTERVENTION = "MANUAL_INTERVENTION";
}



/// <summary>
/// Append-only record of Sentinel system events.
/// Provides complete audit trail of all system activities.
/// </summary>
[Table("sentinel_event", Schema = "sentinel")]
[Index(nameof(TransactionId))]
[Index(nameof(EventType))]
[Index(nameof(Severity))]
[Index(nameof(OccurredAt))]
[Index(nameof(CorrelationId))]
public class SentinelEvent
{
    /// <summary>Primary key (immutable GUID)</summary>
    [Key]
    [Column("id")]
    public Guid Id { get; set; }

    /// <summary>Reference to the transaction (optional for system-wide events)</summary>
    [Column("transaction_id")]
    public Guid? TransactionId { get; set; }

    /// <summary>Type of event</summary>
    [Required]
    [Column("event_type")]
    public SentinelEventType EventType { get; set; }

    /// <summary>Severity of the event</summary>
    [Required]
    [Column("severity")]
    public Severity Severity { get; set; }

    /// <summary>Timestamp when event occurred</summary>
    [Required]
    [Column("occurred_at")]
    public DateTime OccurredAt { get; set; }

    /// <summary>Event description</summary>
    [Required]
    [Column("description")]
    [MaxLength(2000)]
    public string Description { get; set; } = string.Empty;

    /// <summary>Actor that caused the event (system/module/user)</summary>
    [Required]
    [Column("actor")]
    [MaxLength(255)]
    public string Actor { get; set; } = "SYSTEM";

    /// <summary>Correlation ID for tracing</summary>
    [Required]
    [Column("correlation_id")]
    public Guid CorrelationId { get; set; }

    /// <summary>Reference to related evidence if applicable</summary>
    [Column("evidence_id")]
    public Guid? EvidenceId { get; set; }

    /// <summary>Reference to related state transition if applicable</summary>
    [Column("state_transition_id")]
    public Guid? StateTransitionId { get; set; }

    /// <summary>Reference to related escalation task if applicable</summary>
    [Column("escalation_task_id")]
    public Guid? EscalationTaskId { get; set; }

    /// <summary>KoreId for the transaction (denormalized for querying)</summary>
    [Column("kore_id")]
    [MaxLength(100)]
    public string? KoreId { get; set; }

    /// <summary>Previous state if this is a state change event</summary>
    [Column("previous_state")]
    public TransactionState? PreviousState { get; set; }

    /// <summary>New state if this is a state change event</summary>
    [Column("new_state")]
    public TransactionState? NewState { get; set; }

    /// <summary>Escalation tier if this is an escalation event</summary>
    [Column("escalation_tier")]
    public int? EscalationTier { get; set; }

    /// <summary>SHA-256 hash of the event record for integrity</summary>
    [Required]
    [Column("event_hash")]
    [MaxLength(64)]
    public string EventHash { get; set; } = string.Empty;

    /// <summary>Additional event data as JSON</summary>
    [Column("event_data_json", TypeName = "nvarchar(max)")]
    public string? EventDataJson { get; set; }

    /// <summary>Additional metadata as JSON</summary>
    [Column("metadata_json", TypeName = "nvarchar(max)")]
    public string? MetadataJson { get; set; }

    /// <summary>Record creation timestamp</summary>
    [Required]
    [Column("created_at")]
    public DateTime CreatedAt { get; set; }

    /// <summary>Navigation property to transaction</summary>
    [ForeignKey(nameof(TransactionId))]
    public virtual SentinelTransaction? Transaction { get; set; }

    /// <summary>Navigation property to evidence</summary>
    [ForeignKey(nameof(EvidenceId))]
    public virtual ExternalObservation? Evidence { get; set; }

    /// <summary>Navigation property to state transition</summary>
    [ForeignKey(nameof(StateTransitionId))]
    public virtual TransactionStateTransition? StateTransition { get; set; }
}



/// <summary>
/// Core transaction entity for the Sentinel monitoring system.
/// Implements immutable transaction tracking with optimistic concurrency.
/// </summary>
[Table("sentinel_transaction", Schema = "sentinel")]
[Index(nameof(KoreId), IsUnique = true)]
[Index(nameof(ExternalPrimaryReference))]
[Index(nameof(CurrentState))]
[Index(nameof(RailType))]
[Index(nameof(CreatedAt))]
[Index(nameof(Direction))]
public class SentinelTransaction
{
    /// <summary>Primary key (immutable GUID)</summary>
    [Key]
    [Column("id")]
    public Guid Id { get; set; }

    /// <summary>KoreNet transaction identifier (immutable, unique)</summary>
    [Required]
    [Column("kore_id")]
    [MaxLength(100)]
    public string KoreId { get; set; } = string.Empty;

    /// <summary>Transaction amount</summary>
    [Required]
    [Column("amount")]
    [Precision(20, 4)]
    public decimal Amount { get; set; }

    /// <summary>Currency code (ISO 4217)</summary>
    [Required]
    [Column("currency")]
    [MaxLength(3)]
    public string Currency { get; set; } = "USD";

    /// <summary>Payment rail type</summary>
    [Required]
    [Column("rail_type")]
    public RailType RailType { get; set; }

    /// <summary>Transaction direction (IN/OUT)</summary>
    [Required]
    [Column("direction")]
    public TransactionDirection Direction { get; set; }

    /// <summary>External primary reference (UETR / Bank Ref / Provider Ref)</summary>
    [Column("external_primary_reference")]
    [MaxLength(255)]
    public string? ExternalPrimaryReference { get; set; }

    /// <summary>SWIFT UETR if applicable</summary>
    [Column("uetr")]
    public Guid? Uetr { get; set; }

    /// <summary>Bank reference number</summary>
    [Column("bank_reference")]
    [MaxLength(100)]
    public string? BankReference { get; set; }

    /// <summary>Provider reference (Wise, Stripe, etc.)</summary>
    [Column("provider_reference")]
    [MaxLength(100)]
    public string? ProviderReference { get; set; }

    /// <summary>Current transaction state</summary>
    [Required]
    [Column("current_state")]
    public TransactionState CurrentState { get; set; } = TransactionState.CREATED;

    /// <summary>State version for optimistic concurrency</summary>
    [Required]
    [Column("state_version")]
    public int StateVersion { get; set; } = 1;

    /// <summary>Source vault ID</summary>
    [Column("source_vault_id")]
    [MaxLength(100)]
    public string? SourceVaultId { get; set; }

    /// <summary>Target vault ID</summary>
    [Column("target_vault_id")]
    [MaxLength(100)]
    public string? TargetVaultId { get; set; }

    /// <summary>Sender institution (bank/provider)</summary>
    [Column("sender_institution")]
    [MaxLength(255)]
    public string? SenderInstitution { get; set; }

    /// <summary>Sender BIC/SWIFT code</summary>
    [Column("sender_bic")]
    [MaxLength(11)]
    public string? SenderBic { get; set; }

    /// <summary>Receiver institution (bank/provider)</summary>
    [Column("receiver_institution")]
    [MaxLength(255)]
    public string? ReceiverInstitution { get; set; }

    /// <summary>Receiver BIC/SWIFT code</summary>
    [Column("receiver_bic")]
    [MaxLength(11)]
    public string? ReceiverBic { get; set; }

    /// <summary>Beneficiary name</summary>
    [Column("beneficiary_name")]
    [MaxLength(255)]
    public string? BeneficiaryName { get; set; }

    /// <summary>Beneficiary account (masked)</summary>
    [Column("beneficiary_account")]
    [MaxLength(100)]
    public string? BeneficiaryAccount { get; set; }

    /// <summary>Originator name</summary>
    [Column("originator_name")]
    [MaxLength(255)]
    public string? OriginatorName { get; set; }

    /// <summary>Originator account (masked)</summary>
    [Column("originator_account")]
    [MaxLength(100)]
    public string? OriginatorAccount { get; set; }

    /// <summary>Counterparty identifier (bank/provider)</summary>
    [Column("counterparty")]
    [MaxLength(255)]
    public string? Counterparty { get; set; }

    /// <summary>Value date</summary>
    [Column("value_date")]
    public DateTime? ValueDate { get; set; }

    /// <summary>Remittance information</summary>
    [Column("remittance_info")]
    [MaxLength(1000)]
    public string? RemittanceInfo { get; set; }

    /// <summary>Correlation ID for tracing</summary>
    [Column("correlation_id")]
    public Guid CorrelationId { get; set; }

    /// <summary>Current escalation tier (0-5)</summary>
    [Column("escalation_tier")]
    public int EscalationTier { get; set; } = 0;

    /// <summary>Whether transaction is frozen</summary>
    [Column("is_frozen")]
    public bool IsFrozen { get; set; } = false;

    /// <summary>Freeze reason if frozen</summary>
    [Column("freeze_reason")]
    [MaxLength(500)]
    public string? FreezeReason { get; set; }

    /// <summary>Timestamp when frozen</summary>
    [Column("frozen_at")]
    public DateTime? FrozenAt { get; set; }

    /// <summary>Additional metadata as JSON</summary>
    [Column("metadata_json", TypeName = "nvarchar(max)")]
    public string? MetadataJson { get; set; }

    /// <summary>Record creation timestamp</summary>
    [Required]
    [Column("created_at")]
    public DateTime CreatedAt { get; set; }

    /// <summary>Last update timestamp</summary>
    [Column("updated_at")]
    public DateTime? UpdatedAt { get; set; }

    /// <summary>Row version for optimistic concurrency</summary>
    [Column("row_version")]
    [Timestamp]
    public byte[]? RowVersion { get; set; }

    /// <summary>Navigation property to state transitions</summary>
    public virtual ICollection<TransactionStateTransition> StateTransitions { get; set; } = new List<TransactionStateTransition>();

    /// <summary>Navigation property to external observations</summary>
    public virtual ICollection<ExternalObservation> ExternalObservations { get; set; } = new List<ExternalObservation>();

    /// <summary>Navigation property to sentinel events</summary>
    public virtual ICollection<SentinelEvent> SentinelEvents { get; set; } = new List<SentinelEvent>();

    /// <summary>Navigation property to expected evidence</summary>
    public virtual ICollection<ExpectedEvidence> ExpectedEvidences { get; set; } = new List<ExpectedEvidence>();

    /// <summary>Navigation property to escalation tasks</summary>
    public virtual ICollection<EscalationTask> EscalationTasks { get; set; } = new List<EscalationTask>();
}



/// <summary>
/// Append-only record of transaction state transitions.
/// Every state change creates a new immutable record with evidence reference.
/// </summary>
[Table("transaction_state_transition", Schema = "sentinel")]
[Index(nameof(TransactionId))]
[Index(nameof(TransitionedAt))]
[Index(nameof(ToState))]
[Index(nameof(EvidenceId))]
[Index(nameof(CorrelationId))]
public class TransactionStateTransition
{
    /// <summary>Primary key (immutable GUID)</summary>
    [Key]
    [Column("id")]
    public Guid Id { get; set; }

    /// <summary>Reference to the transaction</summary>
    [Required]
    [Column("transaction_id")]
    public Guid TransactionId { get; set; }

    /// <summary>State before the transition</summary>
    [Required]
    [Column("from_state")]
    public TransactionState FromState { get; set; }

    /// <summary>State after the transition</summary>
    [Required]
    [Column("to_state")]
    public TransactionState ToState { get; set; }

    /// <summary>State version after this transition</summary>
    [Required]
    [Column("state_version")]
    public int StateVersion { get; set; }

    /// <summary>Reference to the evidence that triggered this transition (required unless timeout)</summary>
    [Column("evidence_id")]
    public Guid? EvidenceId { get; set; }

    /// <summary>Reference to timeout evidence if this was a timeout-triggered transition</summary>
    [Column("timeout_evidence_id")]
    public Guid? TimeoutEvidenceId { get; set; }

    /// <summary>Trigger that caused this transition</summary>
    [Required]
    [Column("trigger")]
    [MaxLength(100)]
    public string Trigger { get; set; } = string.Empty;

    /// <summary>Actor that caused the transition (system/module/user)</summary>
    [Required]
    [Column("actor")]
    [MaxLength(255)]
    public string Actor { get; set; } = "SYSTEM";

    /// <summary>Timestamp of the transition (immutable)</summary>
    [Required]
    [Column("transitioned_at")]
    public DateTime TransitionedAt { get; set; }

    /// <summary>Correlation ID for tracing</summary>
    [Required]
    [Column("correlation_id")]
    public Guid CorrelationId { get; set; }

    /// <summary>Reason for the transition</summary>
    [Column("reason")]
    [MaxLength(1000)]
    public string? Reason { get; set; }

    /// <summary>SHA-256 hash of the transition record for integrity</summary>
    [Required]
    [Column("record_hash")]
    [MaxLength(64)]
    public string RecordHash { get; set; } = string.Empty;

    /// <summary>Hash of the previous transition record (chain integrity)</summary>
    [Column("previous_record_hash")]
    [MaxLength(64)]
    public string? PreviousRecordHash { get; set; }

    /// <summary>Additional metadata as JSON</summary>
    [Column("metadata_json", TypeName = "nvarchar(max)")]
    public string? MetadataJson { get; set; }

    /// <summary>Record creation timestamp</summary>
    [Required]
    [Column("created_at")]
    public DateTime CreatedAt { get; set; }

    /// <summary>Navigation property to transaction</summary>
    [ForeignKey(nameof(TransactionId))]
    public virtual SentinelTransaction? Transaction { get; set; }

    /// <summary>Navigation property to evidence</summary>
    [ForeignKey(nameof(EvidenceId))]
    public virtual ExternalObservation? Evidence { get; set; }

    /// <summary>Navigation property to timeout evidence</summary>
    [ForeignKey(nameof(TimeoutEvidenceId))]
    public virtual ExternalObservation? TimeoutEvidence { get; set; }
}

}

// ── Sentinel.LedgerFinality (Sentinel.LedgerFinality.Data.LedgerFinalityDbContext) ──
namespace Sentinel.LedgerFinality.Enums
{

/// <summary>
/// Canonical Ledger State Machine states for the Ledger Finality Enforcement System.
/// Implements the mandatory state progression: INITIATED → ACKNOWLEDGED → SETTLED → POSTED → AVAILABLE → SPENDABLE
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum LedgerState
{
    /// <summary>Transaction initiated but not yet acknowledged by any party</summary>
    INITIATED = 0,
    
    /// <summary>Transaction acknowledged by receiving institution</summary>
    ACKNOWLEDGED = 1,
    
    /// <summary>Transaction settled through clearing system</summary>
    SETTLED = 2,
    
    /// <summary>Funds posted to beneficiary account ledger</summary>
    POSTED = 3,
    
    /// <summary>Funds available in beneficiary account</summary>
    AVAILABLE = 4,
    
    /// <summary>Funds spendable by beneficiary (final state)</summary>
    SPENDABLE = 5,
    
    /// <summary>Transaction failed - terminal state</summary>
    FAILED = 6,
    
    /// <summary>Transaction rejected - terminal state</summary>
    REJECTED = 7,
    
    /// <summary>Transaction returned after settlement - terminal state</summary>
    RETURNED = 8,
    
    /// <summary>Transaction frozen by compliance/regulatory action</summary>
    FROZEN = 9,
    
    /// <summary>Transaction in violation state - requires escalation</summary>
    VIOLATION = 10
}

/// <summary>
/// Posting attestation status from banks/institutions.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum PostingAttestationStatus
{
    /// <summary>Attestation pending - no response received</summary>
    PENDING = 0,
    
    /// <summary>Bank confirmed funds posted and available</summary>
    CONFIRMED = 1,
    
    /// <summary>Bank explicitly refused to post</summary>
    REFUSED = 2,
    
    /// <summary>Bank silent beyond SLA - treated as refusal</summary>
    SILENT = 3,
    
    /// <summary>Attestation expired without response</summary>
    EXPIRED = 4
}

/// <summary>
/// Types of ledger state violations.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum LedgerViolationType
{
    /// <summary>SETTLED → POSTED transition exceeded SLA</summary>
    SETTLED_TO_POSTED_SLA_BREACH = 0,
    
    /// <summary>POSTED → AVAILABLE transition failed</summary>
    POSTED_TO_AVAILABLE_FAILURE = 1,
    
    /// <summary>AVAILABLE → SPENDABLE transition failed</summary>
    AVAILABLE_TO_SPENDABLE_FAILURE = 2,
    
    /// <summary>Posting attestation missing after SLA</summary>
    ATTESTATION_MISSING = 3,
    
    /// <summary>Posting attestation explicitly refused</summary>
    ATTESTATION_REFUSED = 4,
    
    /// <summary>Spendability test failed</summary>
    SPENDABILITY_WITHHELD = 5,
    
    /// <summary>Bank narrative drift detected</summary>
    NARRATIVE_DRIFT = 6,
    
    /// <summary>Pattern exposure detected across multiple transactions</summary>
    PATTERN_EXPOSURE = 7,
    
    /// <summary>Invariant rule violation</summary>
    INVARIANT_VIOLATION = 8,

    /// <summary>POSTED but not spendable with no legal hold (enforcement switch 1)</summary>
    POSTED_NOT_SPENDABLE_NO_HOLD = 9,

    /// <summary>Destination not credited within SLA (enforcement switch 2)</summary>
    DESTINATION_NOT_CREDITED = 10
}

/// <summary>
/// Spendability test types for Phase 7.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum SpendabilityTestType
{
    /// <summary>Micro-debit test (small amount withdrawal)</summary>
    MICRO_DEBIT = 0,
    
    /// <summary>Internal transfer test</summary>
    INTERNAL_TRANSFER = 1,
    
    
    CARD_AUTH_SIMULATION = 2,
    
    
    WITHDRAWAL_SIMULATION = 3,
    
    /// <summary>Balance inquiry verification</summary>
    BALANCE_INQUIRY = 4
}

/// <summary>
/// Spendability test result status.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum SpendabilityTestResult
{
    /// <summary>Test pending execution</summary>
    PENDING = 0,
    
    /// <summary>Test passed - funds are spendable</summary>
    PASSED = 1,
    
    /// <summary>Test failed - funds not spendable</summary>
    FAILED = 2,
    
    /// <summary>Test timed out</summary>
    TIMEOUT = 3,
    
    /// <summary>Test skipped (not applicable)</summary>
    SKIPPED = 4
}

/// <summary>
/// Regulator bundle status for Phase 4.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum RegulatorBundleStatus
{
    /// <summary>Bundle being compiled</summary>
    COMPILING = 0,
    
    /// <summary>Bundle ready for submission</summary>
    READY = 1,
    
    /// <summary>Bundle submitted to regulator</summary>
    SUBMITTED = 2,
    
    /// <summary>Bundle acknowledged by regulator</summary>
    ACKNOWLEDGED = 3,
    
    /// <summary>Bundle under review</summary>
    UNDER_REVIEW = 4,
    
    /// <summary>Bundle action taken</summary>
    ACTION_TAKEN = 5
}

/// <summary>
/// Sentinel auto-execution action types for Phase 9.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum SentinelAutoAction
{
    /// <summary>Generate regulator evidence bundle</summary>
    GENERATE_REGULATOR_BUNDLE = 0,
    
    /// <summary>Dispatch bank notice</summary>
    DISPATCH_BANK_NOTICE = 1,
    
    /// <summary>Trigger treasury offset/recall</summary>
    TRIGGER_TREASURY_OFFSET = 2,
    
    /// <summary>Elevate counterparty risk score</summary>
    ELEVATE_COUNTERPARTY_RISK = 3,
    
    /// <summary>Notify designated Sentinel operator</summary>
    NOTIFY_SENTINEL_OPERATOR = 4,
    
    /// <summary>Log immutable audit trail</summary>
    LOG_AUDIT_TRAIL = 5,
    
    /// <summary>Freeze replay actions</summary>
    FREEZE_REPLAY_ACTIONS = 6,
    
    /// <summary>Assemble regulatory pack</summary>
    ASSEMBLE_REGULATORY_PACK = 7,

    /// <summary>Generate evidence pack for enforcement switch violation</summary>
    GENERATE_EVIDENCE_PACK = 8,

    /// <summary>Publish structured event to Service Bus</summary>
    PUBLISH_SERVICE_BUS_EVENT = 9
}

/// <summary>
/// Pattern types for cross-bank correlation (Phase 8).
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum PatternType
{
    /// <summary>Systematic delay pattern</summary>
    SYSTEMATIC_DELAY = 0,
    
    /// <summary>Selective posting pattern</summary>
    SELECTIVE_POSTING = 1,
    
    /// <summary>Corridor-specific delays</summary>
    CORRIDOR_DELAY = 2,
    
    /// <summary>Account type discrimination</summary>
    ACCOUNT_TYPE_DISCRIMINATION = 3,
    
    /// <summary>Amount threshold delays</summary>
    AMOUNT_THRESHOLD_DELAY = 4,
    
    /// <summary>Time-of-day delays</summary>
    TIME_OF_DAY_DELAY = 5,
    
    /// <summary>Narrative manipulation</summary>
    NARRATIVE_MANIPULATION = 6
}

/// <summary>
/// Replay settlement mode for Phase 6.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum ReplayMode
{
    /// <summary>Full replay with fund movement</summary>
    FULL = 0,
    
    /// <summary>Reconciliation only - no fund movement</summary>
    RECONCILIATION_ONLY = 1,
    
    /// <summary>Ledger sync only</summary>
    LEDGER_SYNC = 2,
    
    /// <summary>Evidence collection only</summary>
    EVIDENCE_COLLECTION = 3
}

/// <summary>
/// Hard SLA action types for Phase 3.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum HardSlaAction
{
    /// <summary>Pre-notice to bank and internal</summary>
    PRE_NOTICE = 0,
    
    /// <summary>Regulator event bundle auto-generated</summary>
    REGULATOR_BUNDLE = 1,
    
    /// <summary>Treasury recall/offset instruction prepared</summary>
    TREASURY_RECALL = 2,
    
    /// <summary>Escalation to next tier</summary>
    ESCALATE = 3,
    
    /// <summary>Freeze transaction</summary>
    FREEZE = 4
}

/// <summary>
/// Narrative lock status for Phase 5.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum NarrativeLockStatus
{
    /// <summary>No narrative received yet</summary>
    AWAITING = 0,
    
    /// <summary>First narrative captured and locked</summary>
    LOCKED = 1,
    
    /// <summary>Narrative drift detected</summary>
    DRIFT_DETECTED = 2,
    
    /// <summary>Credibility breach event triggered</summary>
    CREDIBILITY_BREACH = 3
}
}

namespace Sentinel.LedgerFinality.Entities
{


/// <summary>
/// Core entity tracking ledger finality state for a transaction.
/// Implements the canonical state machine: INITIATED → ACKNOWLEDGED → SETTLED → POSTED → AVAILABLE → SPENDABLE
/// </summary>
public class LedgerFinalityTransaction
{
    public Guid Id { get; set; } = CreateSecureGuid();
    private static Guid CreateSecureGuid() { var b = new byte[16]; RandomNumberGenerator.Fill(b); return new Guid(b); }
    
    /// <summary>KoreID for the transaction</summary>
    public required string KoreId { get; set; }
    
    /// <summary>SWIFT UETR (Unique End-to-End Transaction Reference)</summary>
    public string? Uetr { get; set; }
    
    /// <summary>Fedwire IMAD (Input Message Accountability Data)</summary>
    public string? Imad { get; set; }
    
    /// <summary>Fedwire OMAD (Output Message Accountability Data)</summary>
    public string? Omad { get; set; }
    
    /// <summary>Current ledger state</summary>
    public LedgerState CurrentState { get; set; } = LedgerState.INITIATED;
    
    /// <summary>Previous ledger state (for audit)</summary>
    public LedgerState? PreviousState { get; set; }
    
    /// <summary>State version for optimistic concurrency</summary>
    public int StateVersion { get; set; } = 1;
    
    /// <summary>Transaction amount in minor units</summary>
    public long AmountMinorUnits { get; set; }
    
    /// <summary>Currency code (ISO 4217)</summary>
    public required string Currency { get; set; }
    
    /// <summary>Sending bank BIC/SWIFT code</summary>
    public required string SenderBankCode { get; set; }
    
    /// <summary>Receiving bank BIC/SWIFT code</summary>
    public required string ReceiverBankCode { get; set; }
    
    /// <summary>Payment corridor (e.g., US-ZA, EU-UK)</summary>
    public required string Corridor { get; set; }
    
    /// <summary>Account type (TRUST, TREASURY, IOLTA, SOVEREIGN, STANDARD)</summary>
    public required string AccountType { get; set; }
    
    /// <summary>Payment rail type (SWIFT, FEDWIRE, SEPA, RTGS, etc.)</summary>
    public required string RailType { get; set; }
    
    /// <summary>Transaction initiated timestamp (UTC)</summary>
    public DateTime InitiatedAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>Transaction acknowledged timestamp (UTC)</summary>
    public DateTime? AcknowledgedAt { get; set; }
    
    /// <summary>Transaction settled timestamp (UTC)</summary>
    public DateTime? SettledAt { get; set; }
    
    /// <summary>Transaction posted timestamp (UTC)</summary>
    public DateTime? PostedAt { get; set; }
    
    /// <summary>Transaction available timestamp (UTC)</summary>
    public DateTime? AvailableAt { get; set; }
    
    /// <summary>Transaction spendable timestamp (UTC)</summary>
    public DateTime? SpendableAt { get; set; }
    
    /// <summary>Is transaction in violation state</summary>
    public bool IsInViolation { get; set; }
    
    /// <summary>Current violation type if any</summary>
    public LedgerViolationType? ViolationType { get; set; }
    
    /// <summary>Violation detected timestamp</summary>
    public DateTime? ViolationDetectedAt { get; set; }
    
    /// <summary>Is transaction frozen</summary>
    public bool IsFrozen { get; set; }
    
    /// <summary>Freeze reason if frozen</summary>
    public string? FreezeReason { get; set; }
    
    /// <summary>Current escalation tier (0-5)</summary>
    public int EscalationTier { get; set; }
    
    /// <summary>LICK signature for current state</summary>
    public string? LickSignature { get; set; }
    
    /// <summary>LICK signature timestamp</summary>
    public DateTime? LickSignedAt { get; set; }
    
    /// <summary>Hash of all state transitions for integrity</summary>
    public string? StateChainHash { get; set; }
    
    /// <summary>Created timestamp</summary>
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>Last updated timestamp</summary>
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
    
    // Navigation properties
    public ICollection<LedgerStateTransition> StateTransitions { get; set; } = new List<LedgerStateTransition>();
    public ICollection<PostingAttestation> PostingAttestations { get; set; } = new List<PostingAttestation>();
    public ICollection<SpendabilityTest> SpendabilityTests { get; set; } = new List<SpendabilityTest>();
    public ICollection<NarrativeLock> NarrativeLocks { get; set; } = new List<NarrativeLock>();
    public ICollection<LedgerViolationEvent> ViolationEvents { get; set; } = new List<LedgerViolationEvent>();
    public ICollection<RegulatorBundle> RegulatorBundles { get; set; } = new List<RegulatorBundle>();
    public ICollection<SentinelAutoActionLog> AutoActionLogs { get; set; } = new List<SentinelAutoActionLog>();
}

/// <summary>
/// Records each state transition with full audit trail.
/// </summary>
public class LedgerStateTransition
{
    public Guid Id { get; set; } = CreateSecureGuid();
    private static Guid CreateSecureGuid() { var b = new byte[16]; RandomNumberGenerator.Fill(b); return new Guid(b); }
    
    public Guid TransactionId { get; set; }
    
    /// <summary>State before transition</summary>
    public LedgerState FromState { get; set; }
    
    /// <summary>State after transition</summary>
    public LedgerState ToState { get; set; }
    
    /// <summary>Transition timestamp (UTC)</summary>
    public DateTime TransitionedAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>Evidence that triggered this transition</summary>
    public string? TriggerEvidence { get; set; }
    
    /// <summary>Evidence type (BANK_ACK, SWIFT_GPI, MT910, etc.)</summary>
    public string? EvidenceType { get; set; }
    
    /// <summary>LICK signature for this transition</summary>
    public required string LickSignature { get; set; }
    
    /// <summary>KoreID for audit</summary>
    public required string KoreId { get; set; }
    
    /// <summary>UETR/IMAD/OMAD reference</summary>
    public string? TransactionReference { get; set; }
    
    /// <summary>SHA256 hash of transition record</summary>
    public required string TransitionHash { get; set; }
    
    /// <summary>Previous transition hash (chain)</summary>
    public string? PreviousTransitionHash { get; set; }
    
    /// <summary>SLA deadline for next transition</summary>
    public DateTime? NextTransitionSlaDeadline { get; set; }
    
    /// <summary>Was this transition within SLA</summary>
    public bool WithinSla { get; set; } = true;
    
    /// <summary>Transition metadata JSON</summary>
    public string? MetadataJson { get; set; }
    
    // Navigation
    public LedgerFinalityTransaction? Transaction { get; set; }
}



/// <summary>
/// Records ledger state violations - these are events, not issues.
/// Violations trigger automatic escalation without human intervention.
/// </summary>
public class LedgerViolationEvent
{
    public Guid Id { get; set; } = CreateSecureGuid();
    private static Guid CreateSecureGuid() { var b = new byte[16]; RandomNumberGenerator.Fill(b); return new Guid(b); }
    
    public Guid TransactionId { get; set; }
    
    /// <summary>Type of violation</summary>
    public LedgerViolationType ViolationType { get; set; }
    
    /// <summary>Violation code for categorization</summary>
    public required string ViolationCode { get; set; }
    
    /// <summary>Human-readable violation description</summary>
    public required string Description { get; set; }
    
    /// <summary>Violation severity (1-5, 5 being most severe)</summary>
    public int Severity { get; set; }
    
    /// <summary>Expected state at time of violation</summary>
    public LedgerState? ExpectedState { get; set; }
    
    /// <summary>Actual state at time of violation</summary>
    public LedgerState? ActualState { get; set; }
    
    /// <summary>SLA that was breached (if applicable)</summary>
    public string? BreachedSla { get; set; }
    
    /// <summary>SLA deadline that was missed</summary>
    public DateTime? SlaDeadline { get; set; }
    
    /// <summary>How much time past SLA deadline</summary>
    public TimeSpan? SlaOverage { get; set; }
    
    /// <summary>Bank responsible for violation (if applicable)</summary>
    public string? ResponsibleBankCode { get; set; }
    
    /// <summary>Violation detected timestamp</summary>
    public DateTime DetectedAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>Has this violation been acknowledged</summary>
    public bool IsAcknowledged { get; set; }
    
    /// <summary>Acknowledged by (if acknowledged)</summary>
    public string? AcknowledgedBy { get; set; }
    
    /// <summary>Acknowledged timestamp</summary>
    public DateTime? AcknowledgedAt { get; set; }
    
    /// <summary>Has this violation triggered auto-escalation</summary>
    public bool HasTriggeredAutoEscalation { get; set; }
    
    /// <summary>Auto-escalation triggered timestamp</summary>
    public DateTime? AutoEscalationTriggeredAt { get; set; }
    
    /// <summary>Escalation tier at time of violation</summary>
    public int EscalationTierAtViolation { get; set; }
    
    /// <summary>Has regulator bundle been generated</summary>
    public bool HasRegulatorBundle { get; set; }
    
    /// <summary>Regulator bundle ID if generated</summary>
    public Guid? RegulatorBundleId { get; set; }
    
    /// <summary>Evidence JSON supporting the violation</summary>
    public string? EvidenceJson { get; set; }
    
    /// <summary>LICK signature for violation record</summary>
    public string? LickSignature { get; set; }
    
    /// <summary>SHA256 hash of violation record</summary>
    public required string RecordHash { get; set; }
    
    /// <summary>Is this violation resolved</summary>
    public bool IsResolved { get; set; }
    
    /// <summary>Resolution description</summary>
    public string? ResolutionDescription { get; set; }
    
    /// <summary>Resolved timestamp</summary>
    public DateTime? ResolvedAt { get; set; }
    
    /// <summary>Created timestamp</summary>
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    
    // Navigation
    public LedgerFinalityTransaction? Transaction { get; set; }
    public RegulatorBundle? RegulatorBundle { get; set; }
}

/// <summary>
/// Phase 4: Regulator Event Bundle
/// Auto-compiled evidence pack for regulatory submission when SLA is breached.
/// </summary>
public class RegulatorBundle
{
    public Guid Id { get; set; } = CreateSecureGuid();
    private static Guid CreateSecureGuid() { var b = new byte[16]; RandomNumberGenerator.Fill(b); return new Guid(b); }
    
    public Guid TransactionId { get; set; }
    
    /// <summary>Bundle status</summary>
    public RegulatorBundleStatus Status { get; set; } = RegulatorBundleStatus.COMPILING;
    
    /// <summary>Target regulator code (e.g., FCA, SEC, SARB)</summary>
    public required string RegulatorCode { get; set; }
    
    /// <summary>Target regulator name</summary>
    public required string RegulatorName { get; set; }
    
    /// <summary>Target bank code (bank being reported)</summary>
    public required string TargetBankCode { get; set; }
    
    /// <summary>Target bank name</summary>
    public required string TargetBankName { get; set; }
    
    /// <summary>Bundle reference number</summary>
    public required string BundleReference { get; set; }
    
    /// <summary>Legal framing statement</summary>
    public required string LegalFraming { get; set; }
    
    /// <summary>Section 1: Full transaction timeline JSON</summary>
    public string? TransactionTimelineJson { get; set; }
    
    /// <summary>Section 2: Settlement proof (UETR/IMAD/OMAD)</summary>
    public string? SettlementProofJson { get; set; }
    
    /// <summary>Section 3: Bank acknowledgements</summary>
    public string? BankAcknowledgementsJson { get; set; }
    
    /// <summary>Section 4: Missing ledger step highlighted</summary>
    public string? MissingLedgerStepJson { get; set; }
    
    /// <summary>Section 5: Posting attestation history</summary>
    public string? PostingAttestationHistoryJson { get; set; }
    
    /// <summary>Section 6: Spendability test results</summary>
    public string? SpendabilityTestResultsJson { get; set; }
    
    /// <summary>Section 7: Narrative lock history</summary>
    public string? NarrativeLockHistoryJson { get; set; }
    
    /// <summary>Section 8: Pattern correlation data</summary>
    public string? PatternCorrelationJson { get; set; }
    
    /// <summary>Complete bundle as canonical JSON</summary>
    public string? CanonicalJson { get; set; }
    
    /// <summary>Signed PDF content (base64)</summary>
    public string? SignedPdfBase64 { get; set; }
    
    /// <summary>PDF hash for verification</summary>
    public string? PdfHash { get; set; }
    
    /// <summary>Bundle compilation started timestamp</summary>
    public DateTime CompilationStartedAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>Bundle compilation completed timestamp</summary>
    public DateTime? CompilationCompletedAt { get; set; }
    
    /// <summary>Bundle submitted timestamp</summary>
    public DateTime? SubmittedAt { get; set; }
    
    /// <summary>Submission reference from regulator</summary>
    public string? SubmissionReference { get; set; }
    
    /// <summary>Regulator acknowledgement timestamp</summary>
    public DateTime? AcknowledgedAt { get; set; }
    
    /// <summary>Regulator acknowledgement reference</summary>
    public string? AcknowledgementReference { get; set; }
    
    /// <summary>Auto-submission hook URL</summary>
    public string? AutoSubmissionHookUrl { get; set; }
    
    /// <summary>Has auto-submission been attempted</summary>
    public bool AutoSubmissionAttempted { get; set; }
    
    /// <summary>Auto-submission result</summary>
    public string? AutoSubmissionResult { get; set; }
    
    /// <summary>LICK signature for bundle</summary>
    public string? LickSignature { get; set; }
    
    /// <summary>SHA256 hash of bundle</summary>
    public required string BundleHash { get; set; }
    
    /// <summary>Created timestamp</summary>
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>Updated timestamp</summary>
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
    
    // Navigation
    public LedgerFinalityTransaction? Transaction { get; set; }
    public ICollection<LedgerViolationEvent> ViolationEvents { get; set; } = new List<LedgerViolationEvent>();
}

/// <summary>
/// Phase 9: Sentinel Auto-Execution Action Log
/// Records all automatic actions taken by Sentinel without human approval.
/// </summary>
public class SentinelAutoActionLog
{
    public Guid Id { get; set; } = CreateSecureGuid();
    private static Guid CreateSecureGuid() { var b = new byte[16]; RandomNumberGenerator.Fill(b); return new Guid(b); }
    
    public Guid TransactionId { get; set; }
    
    /// <summary>Type of auto-action executed</summary>
    public SentinelAutoAction ActionType { get; set; }
    
    /// <summary>Action code for categorization</summary>
    public required string ActionCode { get; set; }
    
    /// <summary>Human-readable action description</summary>
    public required string Description { get; set; }
    
    /// <summary>Trigger that caused this action</summary>
    public required string TriggerType { get; set; }
    
    /// <summary>Trigger event ID</summary>
    public Guid? TriggerEventId { get; set; }
    
    /// <summary>Action initiated timestamp</summary>
    public DateTime InitiatedAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>Action completed timestamp</summary>
    public DateTime? CompletedAt { get; set; }
    
    /// <summary>Was action successful</summary>
    public bool IsSuccessful { get; set; }
    
    /// <summary>Failure reason if not successful</summary>
    public string? FailureReason { get; set; }
    
    /// <summary>Target entity (bank, regulator, etc.)</summary>
    public string? TargetEntity { get; set; }
    
    /// <summary>Target contact email</summary>
    public string? TargetContactEmail { get; set; }
    
    /// <summary>Action payload JSON</summary>
    public string? ActionPayloadJson { get; set; }
    
    /// <summary>Action result JSON</summary>
    public string? ActionResultJson { get; set; }
    
    /// <summary>Was human notified of this action</summary>
    public bool HumanNotified { get; set; }
    
    /// <summary>Human notification timestamp</summary>
    public DateTime? HumanNotifiedAt { get; set; }
    
    /// <summary>Sentinel operator who was notified</summary>
    public string? NotifiedOperator { get; set; }
    
    /// <summary>Is this action irreversible</summary>
    public bool IsIrreversible { get; set; } = true;
    
    /// <summary>LICK signature for action record</summary>
    public string? LickSignature { get; set; }
    
    /// <summary>SHA256 hash of action record</summary>
    public required string RecordHash { get; set; }
    
    /// <summary>Created timestamp</summary>
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    
    // Navigation
    public LedgerFinalityTransaction? Transaction { get; set; }
}



/// <summary>
/// Phase 8: Cross-Bank Pattern Correlation
/// Tracks patterns across banks, corridors, account types, and delay patterns.
/// </summary>
public class PatternTracker
{
    public Guid Id { get; set; } = CreateSecureGuid();
    private static Guid CreateSecureGuid() { var b = new byte[16]; RandomNumberGenerator.Fill(b); return new Guid(b); }
    
    /// <summary>Pattern type being tracked</summary>
    public PatternType PatternType { get; set; }
    
    /// <summary>Pattern code for categorization</summary>
    public required string PatternCode { get; set; }
    
    /// <summary>Human-readable pattern description</summary>
    public required string Description { get; set; }
    
    /// <summary>Bank code (if bank-specific pattern)</summary>
    public string? BankCode { get; set; }
    
    /// <summary>Bank name</summary>
    public string? BankName { get; set; }
    
    /// <summary>Corridor (if corridor-specific pattern)</summary>
    public string? Corridor { get; set; }
    
    /// <summary>Account type (TRUST, TREASURY, IOLTA, SOVEREIGN, STANDARD)</summary>
    public string? AccountType { get; set; }
    
    /// <summary>Currency (if currency-specific pattern)</summary>
    public string? Currency { get; set; }
    
    /// <summary>Amount threshold (if amount-specific pattern)</summary>
    public long? AmountThresholdMinorUnits { get; set; }
    
    /// <summary>Time of day range start (if time-specific pattern)</summary>
    public TimeSpan? TimeOfDayStart { get; set; }
    
    /// <summary>Time of day range end</summary>
    public TimeSpan? TimeOfDayEnd { get; set; }
    
    /// <summary>Number of occurrences detected</summary>
    public int OccurrenceCount { get; set; }
    
    /// <summary>First occurrence timestamp</summary>
    public DateTime FirstOccurrenceAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>Last occurrence timestamp</summary>
    public DateTime LastOccurrenceAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>Average delay in minutes (for delay patterns)</summary>
    public double? AverageDelayMinutes { get; set; }
    
    /// <summary>Maximum delay in minutes</summary>
    public double? MaxDelayMinutes { get; set; }
    
    /// <summary>Minimum delay in minutes</summary>
    public double? MinDelayMinutes { get; set; }
    
    /// <summary>Pattern confidence score (0-100)</summary>
    public int ConfidenceScore { get; set; }
    
    /// <summary>Has this pattern been exposed to regulators</summary>
    public bool IsExposed { get; set; }
    
    /// <summary>Exposure timestamp</summary>
    public DateTime? ExposedAt { get; set; }
    
    /// <summary>Regulator bundle ID if exposed</summary>
    public Guid? RegulatorBundleId { get; set; }
    
    /// <summary>Risk weight assigned to this pattern (1-10)</summary>
    public int RiskWeight { get; set; }
    
    /// <summary>Has this pattern triggered counterparty risk elevation</summary>
    public bool HasElevatedRisk { get; set; }
    
    /// <summary>Risk elevation timestamp</summary>
    public DateTime? RiskElevatedAt { get; set; }
    
    /// <summary>Transaction IDs contributing to this pattern (JSON array)</summary>
    public string? ContributingTransactionIdsJson { get; set; }
    
    /// <summary>Pattern analysis data (JSON)</summary>
    public string? AnalysisDataJson { get; set; }
    
    /// <summary>LICK signature for pattern record</summary>
    public string? LickSignature { get; set; }
    
    /// <summary>SHA256 hash of pattern record</summary>
    public required string RecordHash { get; set; }
    
    /// <summary>Is this pattern active</summary>
    public bool IsActive { get; set; } = true;
    
    /// <summary>Created timestamp</summary>
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>Updated timestamp</summary>
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Phase 8: Pattern Exposure Report
/// Generated report exposing systemic behavior patterns.
/// </summary>
public class PatternExposureReport
{
    public Guid Id { get; set; } = CreateSecureGuid();
    private static Guid CreateSecureGuid() { var b = new byte[16]; RandomNumberGenerator.Fill(b); return new Guid(b); }
    
    /// <summary>Report reference number</summary>
    public required string ReportReference { get; set; }
    
    /// <summary>Report title</summary>
    public required string Title { get; set; }
    
    /// <summary>Report period start</summary>
    public DateTime PeriodStart { get; set; }
    
    /// <summary>Report period end</summary>
    public DateTime PeriodEnd { get; set; }
    
    /// <summary>Target bank code (if bank-specific report)</summary>
    public string? TargetBankCode { get; set; }
    
    /// <summary>Target bank name</summary>
    public string? TargetBankName { get; set; }
    
    /// <summary>Target corridor (if corridor-specific report)</summary>
    public string? TargetCorridor { get; set; }
    
    /// <summary>Number of patterns included</summary>
    public int PatternCount { get; set; }
    
    /// <summary>Total transactions analyzed</summary>
    public int TotalTransactionsAnalyzed { get; set; }
    
    /// <summary>Total violations detected</summary>
    public int TotalViolationsDetected { get; set; }
    
    /// <summary>Overall risk score (0-100)</summary>
    public int OverallRiskScore { get; set; }
    
    /// <summary>Executive summary</summary>
    public required string ExecutiveSummary { get; set; }
    
    /// <summary>Pattern details JSON</summary>
    public string? PatternDetailsJson { get; set; }
    
    /// <summary>Statistical analysis JSON</summary>
    public string? StatisticalAnalysisJson { get; set; }
    
    /// <summary>Recommendations JSON</summary>
    public string? RecommendationsJson { get; set; }
    
    /// <summary>Report generated timestamp</summary>
    public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>Report PDF content (base64)</summary>
    public string? PdfBase64 { get; set; }
    
    /// <summary>PDF hash for verification</summary>
    public string? PdfHash { get; set; }
    
    /// <summary>Has report been submitted to regulator</summary>
    public bool IsSubmittedToRegulator { get; set; }
    
    /// <summary>Submission timestamp</summary>
    public DateTime? SubmittedAt { get; set; }
    
    /// <summary>Regulator acknowledgement reference</summary>
    public string? RegulatorAckReference { get; set; }
    
    /// <summary>LICK signature for report</summary>
    public string? LickSignature { get; set; }
    
    /// <summary>SHA256 hash of report</summary>
    public required string ReportHash { get; set; }
    
    /// <summary>Created timestamp</summary>
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Phase 3: Hard SLA Clock Entry
/// Tracks irreversible SLA deadlines and consequences.
/// </summary>
public class HardSlaClockEntry
{
    public Guid Id { get; set; } = CreateSecureGuid();
    private static Guid CreateSecureGuid() { var b = new byte[16]; RandomNumberGenerator.Fill(b); return new Guid(b); }
    
    public Guid TransactionId { get; set; }
    
    /// <summary>SLA tier (T+X, T+Y, T+Z)</summary>
    public required string SlaTier { get; set; }
    
    /// <summary>SLA action type</summary>
    public HardSlaAction ActionType { get; set; }
    
    /// <summary>SLA deadline timestamp (UTC)</summary>
    public DateTime Deadline { get; set; }
    
    /// <summary>Hours from settlement to deadline</summary>
    public int HoursFromSettlement { get; set; }
    
    /// <summary>Has deadline been reached</summary>
    public bool DeadlineReached { get; set; }
    
    /// <summary>Deadline reached timestamp</summary>
    public DateTime? DeadlineReachedAt { get; set; }
    
    /// <summary>Has action been executed</summary>
    public bool ActionExecuted { get; set; }
    
    /// <summary>Action executed timestamp</summary>
    public DateTime? ActionExecutedAt { get; set; }
    
    /// <summary>Action result</summary>
    public string? ActionResult { get; set; }
    
    /// <summary>Is this SLA entry active</summary>
    public bool IsActive { get; set; } = true;
    
    /// <summary>Was this SLA met (transaction progressed before deadline)</summary>
    public bool SlaMet { get; set; }
    
    /// <summary>SLA met timestamp</summary>
    public DateTime? SlaMetAt { get; set; }
    
    /// <summary>Target entity for action (bank, regulator, treasury)</summary>
    public string? TargetEntity { get; set; }
    
    /// <summary>Target contact email</summary>
    public string? TargetContactEmail { get; set; }
    
    /// <summary>Notice content (for PRE_NOTICE actions)</summary>
    public string? NoticeContent { get; set; }
    
    /// <summary>Notice sent timestamp</summary>
    public DateTime? NoticeSentAt { get; set; }
    
    /// <summary>Regulator bundle ID (for REGULATOR_BUNDLE actions)</summary>
    public Guid? RegulatorBundleId { get; set; }
    
    /// <summary>Treasury instruction ID (for TREASURY_RECALL actions)</summary>
    public string? TreasuryInstructionId { get; set; }
    
    /// <summary>LICK signature for SLA entry</summary>
    public string? LickSignature { get; set; }
    
    /// <summary>SHA256 hash of SLA entry</summary>
    public required string RecordHash { get; set; }
    
    /// <summary>Created timestamp</summary>
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>Updated timestamp</summary>
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
    
    // Navigation
    public LedgerFinalityTransaction? Transaction { get; set; }
}

/// <summary>
/// Phase 6: Replay Settlement Record
/// Tracks forced reconciliation and replay settlement operations.
/// </summary>
public class ReplaySettlementRecord
{
    public Guid Id { get; set; } = CreateSecureGuid();
    private static Guid CreateSecureGuid() { var b = new byte[16]; RandomNumberGenerator.Fill(b); return new Guid(b); }
    
    public Guid TransactionId { get; set; }
    
    /// <summary>Replay mode</summary>
    public ReplayMode Mode { get; set; }
    
    /// <summary>Replay reference number</summary>
    public required string ReplayReference { get; set; }
    
    /// <summary>Settlement proof (UETR/IMAD/OMAD)</summary>
    public required string SettlementProof { get; set; }
    
    /// <summary>Settlement proof type</summary>
    public required string SettlementProofType { get; set; }
    
    /// <summary>Replay initiated timestamp</summary>
    public DateTime InitiatedAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>Replay completed timestamp</summary>
    public DateTime? CompletedAt { get; set; }
    
    /// <summary>Was replay successful</summary>
    public bool IsSuccessful { get; set; }
    
    /// <summary>Failure reason if not successful</summary>
    public string? FailureReason { get; set; }
    
    /// <summary>Suspense ledger reconciled</summary>
    public bool SuspenseLedgerReconciled { get; set; }
    
    /// <summary>Suspense ledger reconciliation details JSON</summary>
    public string? SuspenseLedgerDetailsJson { get; set; }
    
    /// <summary>Nostro reconciled</summary>
    public bool NostroReconciled { get; set; }
    
    /// <summary>Nostro reconciliation details JSON</summary>
    public string? NostroDetailsJson { get; set; }
    
    /// <summary>Clearing accounts reconciled</summary>
    public bool ClearingAccountsReconciled { get; set; }
    
    /// <summary>Clearing accounts reconciliation details JSON</summary>
    public string? ClearingAccountsDetailsJson { get; set; }
    
    /// <summary>Evidence collected during replay (JSON)</summary>
    public string? EvidenceCollectedJson { get; set; }
    
    /// <summary>Discrepancies found during reconciliation (JSON)</summary>
    public string? DiscrepanciesJson { get; set; }
    
    /// <summary>Reconciliation report generated</summary>
    public bool ReportGenerated { get; set; }
    
    /// <summary>Report PDF content (base64)</summary>
    public string? ReportPdfBase64 { get; set; }
    
    /// <summary>Report hash</summary>
    public string? ReportHash { get; set; }
    
    /// <summary>Initiated by (system or operator)</summary>
    public required string InitiatedBy { get; set; }
    
    /// <summary>LICK signature for replay record</summary>
    public string? LickSignature { get; set; }
    
    /// <summary>SHA256 hash of replay record</summary>
    public required string RecordHash { get; set; }
    
    /// <summary>Created timestamp</summary>
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    
    // Navigation
    public LedgerFinalityTransaction? Transaction { get; set; }
}



internal static class SecureGuidGenerator
{
    public static Guid Create()
    {
        var bytes = new byte[16];
        RandomNumberGenerator.Fill(bytes);
        return new Guid(bytes);
    }
}

/// <summary>
/// Phase 2: Posting Attestation Enforcement
/// External accountability mechanism requiring banks to attest to posting status.
/// Silence = refusal. Refusal = escalation trigger. Absence after SLA = violation.
/// </summary>
public class PostingAttestation
{
    public Guid Id { get; set; } = SecureGuidGenerator.Create();
    
    public Guid TransactionId { get; set; }
    
    /// <summary>Bank BIC/SWIFT code providing attestation</summary>
    public required string BankCode { get; set; }
    
    /// <summary>Bank name</summary>
    public required string BankName { get; set; }
    
    /// <summary>Attestation statement from bank</summary>
    public string? Statement { get; set; }
    
    /// <summary>Attestation status: PENDING, CONFIRMED, REFUSED, SILENT, EXPIRED</summary>
    public PostingAttestationStatus Status { get; set; } = PostingAttestationStatus.PENDING;
    
    /// <summary>Issuer type: SYSTEM or OFFICER</summary>
    public required string IssuerType { get; set; }
    
    /// <summary>Issuer identifier (system ID or officer ID)</summary>
    public string? IssuerId { get; set; }
    
    /// <summary>Issuer name if officer</summary>
    public string? IssuerName { get; set; }
    
    /// <summary>Optional digital signature from bank</summary>
    public string? BankSignature { get; set; }
    
    /// <summary>Attestation request sent timestamp</summary>
    public DateTime RequestedAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>Attestation response received timestamp</summary>
    public DateTime? RespondedAt { get; set; }
    
    /// <summary>SLA deadline for attestation response</summary>
    public DateTime SlaDeadline { get; set; }
    
    /// <summary>Was attestation received within SLA</summary>
    public bool WithinSla { get; set; } = true;
    
    /// <summary>Number of reminder requests sent</summary>
    public int ReminderCount { get; set; }
    
    /// <summary>Last reminder sent timestamp</summary>
    public DateTime? LastReminderAt { get; set; }
    
    /// <summary>Has this attestation triggered escalation</summary>
    public bool HasTriggeredEscalation { get; set; }
    
    /// <summary>Escalation triggered timestamp</summary>
    public DateTime? EscalationTriggeredAt { get; set; }
    
    /// <summary>LICK signature for attestation record</summary>
    public string? LickSignature { get; set; }
    
    /// <summary>SHA256 hash of attestation record</summary>
    public string? RecordHash { get; set; }
    
    /// <summary>Raw response from bank (JSON)</summary>
    public string? RawResponseJson { get; set; }
    
    /// <summary>Created timestamp</summary>
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>Updated timestamp</summary>
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
    
    // Navigation
    public LedgerFinalityTransaction? Transaction { get; set; }
}

/// <summary>
/// Phase 7: Spendability Assertion Test
/// Automatically tests if funds are actually spendable through various methods.
/// </summary>
public class SpendabilityTest
{
    public Guid Id { get; set; } = SecureGuidGenerator.Create();
    
    public Guid TransactionId { get; set; }
    
    /// <summary>Type of spendability test</summary>
    public SpendabilityTestType TestType { get; set; }
    
    /// <summary>Test result status</summary>
    public SpendabilityTestResult Result { get; set; } = SpendabilityTestResult.PENDING;
    
    /// <summary>Test amount in minor units (for micro-debit tests)</summary>
    public long? TestAmountMinorUnits { get; set; }
    
    /// <summary>Test currency</summary>
    public string? TestCurrency { get; set; }
    
    /// <summary>Test initiated timestamp</summary>
    public DateTime InitiatedAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>Test completed timestamp</summary>
    public DateTime? CompletedAt { get; set; }
    
    /// <summary>Test timeout deadline</summary>
    public DateTime TimeoutDeadline { get; set; }
    
    /// <summary>Test reference ID (for tracking)</summary>
    public string? TestReferenceId { get; set; }
    
    /// <summary>Failure reason if test failed</summary>
    public string? FailureReason { get; set; }
    
    /// <summary>Failure code from bank/system</summary>
    public string? FailureCode { get; set; }
    
    /// <summary>Has this test triggered SPENDABILITY_WITHHELD_EXCEPTION</summary>
    public bool HasTriggeredViolation { get; set; }
    
    /// <summary>Violation triggered timestamp</summary>
    public DateTime? ViolationTriggeredAt { get; set; }
    
    /// <summary>Raw test response (JSON)</summary>
    public string? RawResponseJson { get; set; }
    
    /// <summary>LICK signature for test record</summary>
    public string? LickSignature { get; set; }
    
    /// <summary>SHA256 hash of test record</summary>
    public string? RecordHash { get; set; }
    
    /// <summary>Created timestamp</summary>
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>Updated timestamp</summary>
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
    
    // Navigation
    public LedgerFinalityTransaction? Transaction { get; set; }
}

/// <summary>
/// Phase 5: Bank Narrative Lock
/// Captures and locks the first explanation from a bank to prevent story-swapping.
/// </summary>
public class NarrativeLock
{
    public Guid Id { get; set; } = SecureGuidGenerator.Create();
    
    public Guid TransactionId { get; set; }
    
    /// <summary>Bank providing the narrative</summary>
    public required string BankCode { get; set; }
    
    /// <summary>Narrative sequence number (1 = first/locked narrative)</summary>
    public int SequenceNumber { get; set; }
    
    /// <summary>The narrative text from bank</summary>
    public required string NarrativeText { get; set; }
    
    /// <summary>SHA256 hash of narrative text (immutable)</summary>
    public required string NarrativeHash { get; set; }
    
    /// <summary>Narrative lock status</summary>
    public NarrativeLockStatus Status { get; set; } = NarrativeLockStatus.AWAITING;
    
    /// <summary>Is this the first/locked narrative</summary>
    public bool IsFirstNarrative { get; set; }
    
    /// <summary>Reference to prior narrative hash (for subsequent narratives)</summary>
    public string? PriorNarrativeHash { get; set; }
    
    /// <summary>Delta explanation (for subsequent narratives)</summary>
    public string? DeltaExplanation { get; set; }
    
    /// <summary>Has drift been detected from first narrative</summary>
    public bool DriftDetected { get; set; }
    
    /// <summary>Drift score (0-100, higher = more drift)</summary>
    public int? DriftScore { get; set; }
    
    /// <summary>Has CREDIBILITY_BREACH_EVENT been triggered</summary>
    public bool CredibilityBreachTriggered { get; set; }
    
    /// <summary>Credibility breach timestamp</summary>
    public DateTime? CredibilityBreachAt { get; set; }
    
    /// <summary>Source of narrative (EMAIL, API, PHONE, LETTER)</summary>
    public required string NarrativeSource { get; set; }
    
    /// <summary>Person/system providing narrative</summary>
    public string? NarrativeProvider { get; set; }
    
    /// <summary>Narrative received timestamp</summary>
    public DateTime ReceivedAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>LICK signature for narrative record</summary>
    public string? LickSignature { get; set; }
    
    /// <summary>Created timestamp</summary>
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    
    // Navigation
    public LedgerFinalityTransaction? Transaction { get; set; }
}

}

// ── Sentinel.Escalation.Module (Sentinel.Escalation.Module.Data.SentinelDbContext) ──
namespace Sentinel.Escalation.Module.Data.Entities
{


/// <summary>
/// EF Core entity for Sentinel escalation case.
/// Stores all case data with proper indexes for querying.
/// </summary>
[Table("SentinelCases", Schema = "sentinel")]
public sealed class SentinelCaseEntity
{
    [Key]
    public Guid Id { get; set; }

    /// <summary>
    /// Unique KoreID for the case.
    /// </summary>
    [Required]
    [MaxLength(100)]
    public string KoreId { get; set; } = string.Empty;

    /// <summary>
    /// Correlation ID for tracing.
    /// </summary>
    [Required]
    [MaxLength(100)]
    public string CorrelationId { get; set; } = string.Empty;

    /// <summary>
    /// UETR (Unique End-to-End Transaction Reference) if available.
    /// </summary>
    [MaxLength(36)]
    public string? Uetr { get; set; }

    /// <summary>
    /// Bank name.
    /// </summary>
    [Required]
    [MaxLength(200)]
    public string Bank { get; set; } = string.Empty;

    /// <summary>
    /// SWIFT BIC code.
    /// </summary>
    [MaxLength(11)]
    public string? SwiftBic { get; set; }

    /// <summary>
    /// Transaction channel.
    /// </summary>
    [Required]
    [MaxLength(50)]
    public string Channel { get; set; } = string.Empty;

    /// <summary>
    /// Transaction amount.
    /// </summary>
    [Column(TypeName = "decimal(18,4)")]
    public decimal Amount{ get; set; }

    /// <summary>
    /// Currency code (ISO 4217).
    /// </summary>
    [Required]
    [MaxLength(3)]
    public string Currency { get; set; } = string.Empty;

    /// <summary>
    /// Value date of the transaction.
    /// </summary>
    public DateOnly ValueDate { get; set; }

    /// <summary>
    /// Timestamp when the transaction was posted.
    /// </summary>
    public DateTimeOffset PostedAtUtc { get; set; }

    /// <summary>
    /// SHA256 hash of the ledger entry.
    /// </summary>
    [Required]
    [MaxLength(64)]
    public string LedgerHashSha256 { get; set; } = string.Empty;

    /// <summary>
    /// Posting reference if available.
    /// </summary>
    [MaxLength(100)]
    public string? PostingReference { get; set; }

    /// <summary>
    /// Current acknowledgment status.
    /// </summary>
    [Required]
    public AckStatus AckStatus { get; set; }

    /// <summary>
    /// JSON array of ACK types seen.
    /// </summary>
    [Column(TypeName = "nvarchar(max)")]
    public string AckTypesSeenJson { get; set; } = "[]";

    /// <summary>
    /// Current escalation tier (0-5).
    /// </summary>
    public int CurrentTier { get; set; }

    /// <summary>
    /// Current state in the state machine.
    /// </summary>
    [Required]
    public SentinelState CurrentState { get; set; }

    /// <summary>
    /// JSON array of risk flags.
    /// </summary>
    [Column(TypeName = "nvarchar(max)")]
    public string RiskFlagsJson { get; set; } = "[]";

    /// <summary>
    /// Last response classification from counterparty.
    /// </summary>
    public ResponseClassification? LastResponseClassification { get; set; }

    /// <summary>
    /// Materiality level of the case.
    /// </summary>
    public Materiality Materiality { get; set; }

    /// <summary>
    /// Timestamp when the current tier was entered.
    /// </summary>
    public DateTimeOffset TierEnteredAtUtc { get; set; }

    /// <summary>
    /// SLA deadline for the current tier.
    /// </summary>
    public DateTimeOffset SlaDeadlineAtUtc { get; set; }

    /// <summary>
    /// SLA profile used for this case.
    /// </summary>
    [MaxLength(100)]
    public string? SlaProfile { get; set; }

    /// <summary>
    /// Next recommended action.
    /// </summary>
    [MaxLength(200)]
    public string NextAction { get; set; } = string.Empty;

    /// <summary>
    /// Current owner (email) of the case.
    /// </summary>
    [MaxLength(200)]
    public string? Owner { get; set; }

    /// <summary>
    /// JSON array of evidence pack URIs.
    /// </summary>
    [Column(TypeName = "nvarchar(max)")]
    public string EvidencePackUrisJson { get; set; } = "[]";

    /// <summary>
    /// URI to the audit hash manifest.
    /// </summary>
    [MaxLength(500)]
    public string? AuditHashManifestUri { get; set; }

    /// <summary>
    /// Timestamp when the case was created.
    /// </summary>
    public DateTimeOffset CreatedAtUtc { get; set; }

    /// <summary>
    /// Timestamp when the case was last updated.
    /// </summary>
    public DateTimeOffset UpdatedAtUtc { get; set; }

    /// <summary>
    /// Timestamp when the case was closed (if closed).
    /// </summary>
    public DateTimeOffset? ClosedAtUtc { get; set; }

    /// <summary>
    /// Reason for closure if closed.
    /// </summary>
    [MaxLength(500)]
    public string? ClosureReason { get; set; }

    /// <summary>
    /// Whether the case is in a terminal state.
    /// </summary>
    public bool IsTerminal { get; set; }

    /// <summary>
    /// JSON object containing the last evidence submitted.
    /// </summary>
    [Column(TypeName = "nvarchar(max)")]
    public string? LastEvidenceJson { get; set; }

    /// <summary>
    /// Navigation property to escalation events.
    /// </summary>
    public ICollection<SentinelEscalationEventEntity> Events { get; set; } = new List<SentinelEscalationEventEntity>();

    /// <summary>
    /// Navigation property to scheduled timers.
    /// </summary>
    public ICollection<SentinelTimerEntity> Timers { get; set; } = new List<SentinelTimerEntity>();
}



/// <summary>
/// EF Core entity for Sentinel escalation event.
/// Immutable audit log of all state changes and actions.
/// </summary>
[Table("SentinelEscalationEvents", Schema = "sentinel")]
public sealed class SentinelEscalationEventEntity
{
    [Key]
    public Guid Id { get; set; }

    /// <summary>
    /// Unique event ID.
    /// </summary>
    [Required]
    [MaxLength(100)]
    public string EventId { get; set; } = string.Empty;

    /// <summary>
    /// Foreign key to the case.
    /// </summary>
    public Guid CaseId { get; set; }

    /// <summary>
    /// KoreID of the case (denormalized for querying).
    /// </summary>
    [Required]
    [MaxLength(100)]
    public string KoreId { get; set; } = string.Empty;

    /// <summary>
    /// Correlation ID for tracing.
    /// </summary>
    [Required]
    [MaxLength(100)]
    public string CorrelationId { get; set; } = string.Empty;

    /// <summary>
    /// Request ID that triggered this event.
    /// </summary>
    [Required]
    [MaxLength(100)]
    public string RequestId { get; set; } = string.Empty;

    /// <summary>
    /// Timestamp of the event.
    /// </summary>
    public DateTimeOffset TimestampUtc { get; set; }

    /// <summary>
    /// Tier at the time of the event.
    /// </summary>
    public int? Tier { get; set; }

    /// <summary>
    /// Previous state before the event.
    /// </summary>
    public SentinelState? PreviousState { get; set; }

    /// <summary>
    /// New state after the event.
    /// </summary>
    public SentinelState? NewState { get; set; }

    /// <summary>
    /// Action type that was performed.
    /// </summary>
    [Required]
    [MaxLength(100)]
    public string Action { get; set; } = string.Empty;

    /// <summary>
    /// Outcome of the action.
    /// </summary>
    [Required]
    [MaxLength(100)]
    public string Outcome { get; set; } = string.Empty;

    /// <summary>
    /// Reason for the action.
    /// </summary>
    [MaxLength(500)]
    public string? Reason { get; set; }

    /// <summary>
    /// Actor type (SYSTEM or HUMAN).
    /// </summary>
    [Required]
    public ActorType ActorType { get; set; }

    /// <summary>
    /// Actor email if human.
    /// </summary>
    [MaxLength(200)]
    public string? ActorEmail { get; set; }

    /// <summary>
    /// Whether human gate was required.
    /// </summary>
    public bool HumanGateRequired { get; set; }

    /// <summary>
    /// Whether human gate was acknowledged.
    /// </summary>
    public bool HumanGateAcknowledged { get; set; }

    /// <summary>
    /// Human gate acknowledger email.
    /// </summary>
    [MaxLength(200)]
    public string? HumanGateAcknowledger { get; set; }

    /// <summary>
    /// URI to generated artifact (PDF, etc.).
    /// </summary>
    [MaxLength(500)]
    public string? ArtifactUri { get; set; }

    /// <summary>
    /// SHA256 hash of the artifact.
    /// </summary>
    [MaxLength(64)]
    public string? ArtifactHash { get; set; }

    /// <summary>
    /// URI to the hash manifest.
    /// </summary>
    [MaxLength(500)]
    public string? HashManifestUri { get; set; }

    /// <summary>
    /// JSON object containing the evidence submitted.
    /// </summary>
    [Column(TypeName = "nvarchar(max)")]
    public string? EvidenceJson { get; set; }

    /// <summary>
    /// JSON object containing the full request payload.
    /// </summary>
    [Column(TypeName = "nvarchar(max)")]
    public string? RequestPayloadJson { get; set; }

    /// <summary>
    /// Severity level of the event.
    /// </summary>
    [MaxLength(20)]
    public string? Severity { get; set; }

    /// <summary>
    /// Whether this was a dry run.
    /// </summary>
    public bool IsDryRun { get; set; }

    /// <summary>
    /// Navigation property to the case.
    /// </summary>
    [ForeignKey(nameof(CaseId))]
    public SentinelCaseEntity? Case { get; set; }
}



/// <summary>
/// EF Core entity for Sentinel SLA timers.
/// Persisted timers that survive restarts.
/// </summary>
[Table("SentinelTimers", Schema = "sentinel")]
public sealed class SentinelTimerEntity
{
    [Key]
    public Guid Id { get; set; }

    /// <summary>
    /// Foreign key to the case.
    /// </summary>
    public Guid CaseId { get; set; }

    /// <summary>
    /// KoreID of the case (denormalized for querying).
    /// </summary>
    [Required]
    [MaxLength(100)]
    public string KoreId { get; set; } = string.Empty;

    /// <summary>
    /// Type of timer event.
    /// </summary>
    [Required]
    [MaxLength(50)]
    public string TimerType { get; set; } = string.Empty;

    /// <summary>
    /// Current tier when timer was created.
    /// </summary>
    public int Tier { get; set; }

    /// <summary>
    /// When the timer is due.
    /// </summary>
    public DateTimeOffset DueAtUtc { get; set; }

    /// <summary>
    /// When the timer was created.
    /// </summary>
    public DateTimeOffset CreatedAtUtc { get; set; }

    /// <summary>
    /// Whether the timer has been processed.
    /// </summary>
    public bool IsProcessed { get; set; }

    /// <summary>
    /// When the timer was processed.
    /// </summary>
    public DateTimeOffset? ProcessedAtUtc { get; set; }

    /// <summary>
    /// Whether the timer was cancelled.
    /// </summary>
    public bool IsCancelled { get; set; }

    /// <summary>
    /// When the timer was cancelled.
    /// </summary>
    public DateTimeOffset? CancelledAtUtc { get; set; }

    /// <summary>
    /// Reason for cancellation.
    /// </summary>
    [MaxLength(500)]
    public string? CancellationReason { get; set; }

    /// <summary>
    /// Navigation property to the case.
    /// </summary>
    [ForeignKey(nameof(CaseId))]
    public SentinelCaseEntity? Case { get; set; }
}

/// <summary>
/// Timer types for Sentinel SLA tracking.
/// </summary>
public static class SentinelTimerTypes
{
    public const string SLA_BREACH = "SLA_BREACH";
    public const string NO_RESPONSE = "NO_RESPONSE";
    public const string ACK_TIMEOUT = "ACK_TIMEOUT";
    public const string ESCALATION_DUE = "ESCALATION_DUE";
}

}

// ── Sentinel.Inbound.Module (Sentinel.Inbound.Module.Data.SentinelInboundDbContext) ──
namespace Sentinel.Inbound.Module.Data.Entities
{


/// <summary>
/// Core entity for Sentinel Inbound Non-Posted incidents.
/// Tracks settlement confirmed but not posted funds.
/// TRIGGER: SENTINEL-INBOUND-NONPOSTED-001
/// </summary>
[Table("sentinel_inbound_incidents", Schema = "sentinel")]
public class SentinelInboundIncidentEntity
{
    [Key]
    [Column("id")]
    public long Id { get; set; }

    [Required]
    [Column("incident_id")]
    [MaxLength(100)]
    public string IncidentId { get; set; } = string.Empty;

    [Required]
    [Column("kore_id")]
    [MaxLength(34)]
    public string KoreId { get; set; } = string.Empty;

    [Column("uetr")]
    [MaxLength(36)]
    public string? Uetr { get; set; }

    [Column("trn")]
    [MaxLength(50)]
    public string? Trn { get; set; }

    [Required]
    [Column("source")]
    [MaxLength(50)]
    public string Source { get; set; } = "KORENET_TRACE";

    [Required]
    [Column("amount", TypeName = "decimal(18,4)")]
    public decimal Amount { get; set; }

    [Required]
    [Column("currency")]
    [MaxLength(3)]
    public string Currency { get; set; } = string.Empty;

    [Column("beneficiary_name")]
    [MaxLength(255)]
    public string? BeneficiaryName { get; set; }

    [Column("beneficiary_account")]
    [MaxLength(50)]
    public string? BeneficiaryAccount { get; set; }

    [Column("beneficiary_iban")]
    [MaxLength(34)]
    public string? BeneficiaryIban { get; set; }

    [Column("beneficiary_bank")]
    [MaxLength(255)]
    public string? BeneficiaryBank { get; set; }

    [Column("beneficiary_bic")]
    [MaxLength(11)]
    public string? BeneficiaryBic { get; set; }

    [Required]
    [Column("bank_brand")]
    [MaxLength(50)]
    public string BankBrand { get; set; } = "OTHER";

    [Required]
    [Column("status")]
    [MaxLength(50)]
    public string Status { get; set; } = "PENDING";

    [Required]
    [Column("settlement_confirmed")]
    public bool SettlementConfirmed { get; set; }

    [Column("settlement_confirmed_at_utc")]
    public DateTime? SettlementConfirmedAtUtc { get; set; }

    [Required]
    [Column("ledger_posted")]
    public bool LedgerPosted { get; set; }

    [Column("ledger_posted_at_utc")]
    public DateTime? LedgerPostedAtUtc { get; set; }

    [Required]
    [Column("reject_returned")]
    public bool RejectReturned { get; set; }

    [Column("reject_returned_at_utc")]
    public DateTime? RejectReturnedAtUtc { get; set; }

    [Required]
    [Column("freeze_notice_served")]
    public bool FreezeNoticeServed { get; set; }

    [Column("freeze_notice_served_at_utc")]
    public DateTime? FreezeNoticeServedAtUtc { get; set; }

    [Required]
    [Column("ops_confirmed_received")]
    public bool OpsConfirmedReceived { get; set; }

    [Required]
    [Column("is_treasury_or_large_value")]
    public bool IsTreasuryOrLargeValue { get; set; }

    [Required]
    [Column("is_same_bank_treasury")]
    public bool IsSameBankTreasury { get; set; }

    [Column("sla_category")]
    [MaxLength(50)]
    public string? SlaCategory { get; set; }

    [Required]
    [Column("is_armed")]
    public bool IsArmed { get; set; }

    [Column("armed_at_utc")]
    public DateTime? ArmedAtUtc { get; set; }

    [Column("sla_due_at_utc")]
    public DateTime? SlaDueAtUtc { get; set; }

    [Column("sla_minutes")]
    public int? SlaMinutes { get; set; }

    [Required]
    [Column("is_violation")]
    public bool IsViolation { get; set; }

    [Column("violation_detected_at_utc")]
    public DateTime? ViolationDetectedAtUtc { get; set; }

    [Required]
    [Column("escalation_level")]
    public int EscalationLevel { get; set; }

    [Column("l1_escalated_at_utc")]
    public DateTime? L1EscalatedAtUtc { get; set; }

    [Column("l2_escalated_at_utc")]
    public DateTime? L2EscalatedAtUtc { get; set; }

    [Required]
    [Column("regulator_pack_ready")]
    public bool RegulatorPackReady { get; set; }

    [Column("regulator_pack_ready_at_utc")]
    public DateTime? RegulatorPackReadyAtUtc { get; set; }

    [Column("inferred_ledger_location")]
    [MaxLength(100)]
    public string? InferredLedgerLocation { get; set; }

    [Column("ledger_inference_confidence")]
    public double? LedgerInferenceConfidence { get; set; }

    [Column("narrative_change_count")]
    public int NarrativeChangeCount { get; set; }

    [Column("contradiction_count")]
    public int ContradictionCount { get; set; }

    [Column("raw_payload_json")]
    public string? RawPayloadJson { get; set; }

    [Column("evidence_chain_head_hash")]
    [MaxLength(64)]
    public string? EvidenceChainHeadHash { get; set; }

    [Column("resolution_type")]
    [MaxLength(50)]
    public string? ResolutionType { get; set; }

    [Column("resolved_at_utc")]
    public DateTime? ResolvedAtUtc { get; set; }

    [Column("resolution_notes")]
    [MaxLength(2000)]
    public string? ResolutionNotes { get; set; }

    [Required]
    [Column("occurred_at_utc")]
    public DateTime OccurredAtUtc { get; set; }

    [Required]
    [Column("created_at_utc")]
    public DateTime CreatedAtUtc { get; set; }

    [Column("updated_at_utc")]
    public DateTime? UpdatedAtUtc { get; set; }

    [Column("row_version")]
    [Timestamp]
    public byte[]? RowVersion { get; set; }

    public ICollection<SentinelInboundTransitionEntity> Transitions { get; set; } = new List<SentinelInboundTransitionEntity>();
    public ICollection<SentinelInboundEvidenceEntity> Evidence { get; set; } = new List<SentinelInboundEvidenceEntity>();
    public ICollection<SentinelInboundNarrativeEntity> Narratives { get; set; } = new List<SentinelInboundNarrativeEntity>();
    public ICollection<SentinelInboundEscalationEntity> Escalations { get; set; } = new List<SentinelInboundEscalationEntity>();
    public ICollection<SentinelRegulatorBriefingEntity> RegulatorBriefings { get; set; } = new List<SentinelRegulatorBriefingEntity>();
    public ICollection<SentinelSubmissionEntity> Submissions { get; set; } = new List<SentinelSubmissionEntity>();
}

/// <summary>
/// Tracks state transitions for incidents.
/// </summary>
[Table("sentinel_inbound_transitions", Schema = "sentinel")]
public class SentinelInboundTransitionEntity
{
    [Key]
    [Column("id")]
    public long Id { get; set; }

    [Required]
    [Column("incident_id")]
    public long IncidentId { get; set; }

    [Required]
    [Column("from_status")]
    [MaxLength(50)]
    public string FromStatus { get; set; } = string.Empty;

    [Required]
    [Column("to_status")]
    [MaxLength(50)]
    public string ToStatus { get; set; } = string.Empty;

    [Column("trigger")]
    [MaxLength(100)]
    public string? Trigger { get; set; }

    [Column("triggered_by")]
    [MaxLength(255)]
    public string? TriggeredBy { get; set; }

    [Column("notes")]
    [MaxLength(2000)]
    public string? Notes { get; set; }

    [Column("data_hash")]
    [MaxLength(64)]
    public string? DataHash { get; set; }

    [Required]
    [Column("transitioned_at_utc")]
    public DateTime TransitionedAtUtc { get; set; }

    [ForeignKey(nameof(IncidentId))]
    public SentinelInboundIncidentEntity? Incident { get; set; }
}

/// <summary>
/// Stores immutable evidence for incidents.
/// </summary>
[Table("sentinel_inbound_evidence", Schema = "sentinel")]
public class SentinelInboundEvidenceEntity
{
    [Key]
    [Column("id")]
    public long Id { get; set; }

    [Required]
    [Column("evidence_id")]
    [MaxLength(100)]
    public string EvidenceId { get; set; } = string.Empty;

    [Required]
    [Column("incident_id")]
    public long IncidentId { get; set; }

    [Required]
    [Column("evidence_type")]
    [MaxLength(50)]
    public string EvidenceType { get; set; } = string.Empty;

    [Column("description")]
    [MaxLength(500)]
    public string? Description { get; set; }

    [Column("collected_by")]
    [MaxLength(255)]
    public string? CollectedBy { get; set; }

    [Required]
    [Column("content_json")]
    public string ContentJson { get; set; } = "{}";

    [Required]
    [Column("content_hash")]
    [MaxLength(64)]
    public string ContentHash { get; set; } = string.Empty;

    [Column("previous_hash")]
    [MaxLength(64)]
    public string? PreviousHash { get; set; }

    [Column("chain_position")]
    public int ChainPosition { get; set; }

    [Column("blob_uri")]
    [MaxLength(500)]
    public string? BlobUri { get; set; }

    [Column("lick_signature")]
    [MaxLength(512)]
    public string? LickSignature { get; set; }

    [Required]
    [Column("is_immutable")]
    public bool IsImmutable { get; set; } = true;

    [Required]
    [Column("collected_at_utc")]
    public DateTime CollectedAtUtc { get; set; }

    [Required]
    [Column("created_at_utc")]
    public DateTime CreatedAtUtc { get; set; }

    [ForeignKey(nameof(IncidentId))]
    public SentinelInboundIncidentEntity? Incident { get; set; }
}

/// <summary>
/// Captures narratives from various sources for contradiction detection.
/// Anti-gaslight engine storage.
/// </summary>
[Table("sentinel_inbound_narratives", Schema = "sentinel")]
public class SentinelInboundNarrativeEntity
{
    [Key]
    [Column("id")]
    public long Id { get; set; }

    [Required]
    [Column("narrative_id")]
    [MaxLength(100)]
    public string NarrativeId { get; set; } = string.Empty;

    [Required]
    [Column("incident_id")]
    public long IncidentId { get; set; }

    [Required]
    [Column("kore_id")]
    [MaxLength(34)]
    public string KoreId { get; set; } = string.Empty;

    [Required]
    [Column("source")]
    [MaxLength(50)]
    public string Source { get; set; } = string.Empty;

    [Column("actor_name")]
    [MaxLength(255)]
    public string? ActorName { get; set; }

    [Column("actor_role")]
    [MaxLength(100)]
    public string? ActorRole { get; set; }

    [Required]
    [Column("bank_brand")]
    [MaxLength(50)]
    public string BankBrand { get; set; } = "OTHER";

    [Required]
    [Column("channel")]
    [MaxLength(50)]
    public string Channel { get; set; } = string.Empty;

    [Required]
    [Column("text")]
    public string Text { get; set; } = string.Empty;

    [Required]
    [Column("normalized_text")]
    public string NormalizedText { get; set; } = string.Empty;

    [Required]
    [Column("text_hash")]
    [MaxLength(64)]
    public string TextHash { get; set; } = string.Empty;

    [Required]
    [Column("captured_at_utc")]
    public DateTime CapturedAtUtc { get; set; }

    [Required]
    [Column("created_at_utc")]
    public DateTime CreatedAtUtc { get; set; }

    [ForeignKey(nameof(IncidentId))]
    public SentinelInboundIncidentEntity? Incident { get; set; }

    public ICollection<SentinelNarrativeChangeEntity> Changes { get; set; } = new List<SentinelNarrativeChangeEntity>();
}

/// <summary>
/// Tracks detected narrative changes and contradictions.
/// </summary>
[Table("sentinel_narrative_changes", Schema = "sentinel")]
public class SentinelNarrativeChangeEntity
{
    [Key]
    [Column("id")]
    public long Id { get; set; }

    [Required]
    [Column("change_id")]
    [MaxLength(100)]
    public string ChangeId { get; set; } = string.Empty;

    [Required]
    [Column("incident_id")]
    public long IncidentId { get; set; }

    [Required]
    [Column("previous_narrative_id")]
    public long PreviousNarrativeId { get; set; }

    [Required]
    [Column("current_narrative_id")]
    public long CurrentNarrativeId { get; set; }

    [Required]
    [Column("change_type")]
    [MaxLength(50)]
    public string ChangeType { get; set; } = string.Empty;

    [Required]
    [Column("confidence_score")]
    public double ConfidenceScore { get; set; }

    [Column("lexical_diff")]
    public string? LexicalDiff { get; set; }

    [Column("detected_patterns_json")]
    public string? DetectedPatternsJson { get; set; }

    [Required]
    [Column("triggered_escalation")]
    public bool TriggeredEscalation { get; set; }

    [Required]
    [Column("detected_at_utc")]
    public DateTime DetectedAtUtc { get; set; }

    [Required]
    [Column("created_at_utc")]
    public DateTime CreatedAtUtc { get; set; }

    [ForeignKey(nameof(PreviousNarrativeId))]
    public SentinelInboundNarrativeEntity? PreviousNarrative { get; set; }

    [ForeignKey(nameof(CurrentNarrativeId))]
    public SentinelInboundNarrativeEntity? CurrentNarrative { get; set; }
}

/// <summary>
/// Tracks escalation actions taken.
/// </summary>
[Table("sentinel_inbound_escalations", Schema = "sentinel")]
public class SentinelInboundEscalationEntity
{
    [Key]
    [Column("id")]
    public long Id { get; set; }

    [Required]
    [Column("escalation_id")]
    [MaxLength(100)]
    public string EscalationId { get; set; } = string.Empty;

    [Required]
    [Column("incident_id")]
    public long IncidentId { get; set; }

    [Required]
    [Column("level")]
    public int Level { get; set; }

    [Required]
    [Column("trigger_reason")]
    [MaxLength(100)]
    public string TriggerReason { get; set; } = string.Empty;

    [Column("routing_target")]
    [MaxLength(255)]
    public string? RoutingTarget { get; set; }

    [Column("routing_target_name")]
    [MaxLength(255)]
    public string? RoutingTargetName { get; set; }

    [Column("routing_target_email")]
    [MaxLength(255)]
    public string? RoutingTargetEmail { get; set; }

    [Column("notification_channels_json")]
    public string? NotificationChannelsJson { get; set; }

    [Column("message_subject")]
    [MaxLength(500)]
    public string? MessageSubject { get; set; }

    [Column("message_body")]
    public string? MessageBody { get; set; }

    [Required]
    [Column("status")]
    [MaxLength(50)]
    public string Status { get; set; } = "PENDING";

    [Column("sent_at_utc")]
    public DateTime? SentAtUtc { get; set; }

    [Column("acknowledged_at_utc")]
    public DateTime? AcknowledgedAtUtc { get; set; }

    [Column("acknowledged_by")]
    [MaxLength(255)]
    public string? AcknowledgedBy { get; set; }

    [Required]
    [Column("created_at_utc")]
    public DateTime CreatedAtUtc { get; set; }

    [Column("updated_at_utc")]
    public DateTime? UpdatedAtUtc { get; set; }

    [ForeignKey(nameof(IncidentId))]
    public SentinelInboundIncidentEntity? Incident { get; set; }
}

/// <summary>
/// Stores bank ledger inferences.
/// </summary>
[Table("sentinel_bank_ledger_inferences", Schema = "sentinel")]
public class SentinelBankLedgerInferenceEntity
{
    [Key]
    [Column("id")]
    public long Id { get; set; }

    [Required]
    [Column("inference_id")]
    [MaxLength(100)]
    public string InferenceId { get; set; } = string.Empty;

    [Required]
    [Column("incident_id")]
    public long IncidentId { get; set; }

    [Required]
    [Column("ledger_type")]
    [MaxLength(100)]
    public string LedgerType { get; set; } = string.Empty;

    [Required]
    [Column("confidence_score")]
    public double ConfidenceScore { get; set; }

    [Column("basis")]
    [MaxLength(500)]
    public string? Basis { get; set; }

    [Column("evidence_json")]
    public string? EvidenceJson { get; set; }

    [Required]
    [Column("inferred_at_utc")]
    public DateTime InferredAtUtc { get; set; }

    [Required]
    [Column("created_at_utc")]
    public DateTime CreatedAtUtc { get; set; }
}

/// <summary>
/// Stores regulator briefings per bank.
/// </summary>
[Table("sentinel_regulator_briefings", Schema = "sentinel")]
public class SentinelRegulatorBriefingEntity
{
    [Key]
    [Column("id")]
    public long Id { get; set; }

    [Required]
    [Column("briefing_id")]
    [MaxLength(100)]
    public string BriefingId { get; set; } = string.Empty;

    [Required]
    [Column("incident_id")]
    public long IncidentId { get; set; }

    [Required]
    [Column("bank_brand")]
    [MaxLength(50)]
    public string BankBrand { get; set; } = string.Empty;

    [Required]
    [Column("regulator_name")]
    [MaxLength(255)]
    public string RegulatorName { get; set; } = string.Empty;

    [Column("regulator_frameworks")]
    [MaxLength(500)]
    public string? RegulatorFrameworks { get; set; }

    [Column("frameworks")]
    [MaxLength(500)]
    public string? Frameworks { get; set; }

    [Required]
    [Column("briefing_json")]
    public string BriefingJson { get; set; } = "{}";

    [Column("briefing_json_blob_uri")]
    [MaxLength(500)]
    public string? BriefingJsonBlobUri { get; set; }

    [Required]
    [Column("briefing_json_hash")]
    [MaxLength(64)]
    public string BriefingJsonHash { get; set; } = string.Empty;

    [Column("pdf_blob_uri")]
    [MaxLength(500)]
    public string? PdfBlobUri { get; set; }

    [Column("pdf_hash")]
    [MaxLength(64)]
    public string? PdfHash { get; set; }

    [Column("evidence_chain_head_hash")]
    [MaxLength(64)]
    public string? EvidenceChainHeadHash { get; set; }

    [Required]
    [Column("status")]
    [MaxLength(50)]
    public string Status { get; set; } = "GENERATED";

    [Required]
    [Column("generated_at_utc")]
    public DateTime GeneratedAtUtc { get; set; }

    [Required]
    [Column("created_at_utc")]
    public DateTime CreatedAtUtc { get; set; }

    [ForeignKey(nameof(IncidentId))]
    public SentinelInboundIncidentEntity? Incident { get; set; }
}

/// <summary>
/// Tracks submission kits and their status.
/// </summary>
[Table("sentinel_submissions", Schema = "sentinel")]
public class SentinelSubmissionEntity
{
    [Key]
    [Column("id")]
    public long Id { get; set; }

    [Required]
    [Column("submission_id")]
    [MaxLength(100)]
    public string SubmissionId { get; set; } = string.Empty;

    [Required]
    [Column("incident_id")]
    public long IncidentId { get; set; }

    [Required]
    [Column("bank_brand")]
    [MaxLength(50)]
    public string BankBrand { get; set; } = string.Empty;

    [Required]
    [Column("mode")]
    [MaxLength(50)]
    public string Mode { get; set; } = "PREPARE_ONLY";

    [Required]
    [Column("status")]
    [MaxLength(50)]
    public string Status { get; set; } = "PREPARED";

    [Required]
    [Column("prepared_at_utc")]
    public DateTime PreparedAtUtc { get; set; }

    [Column("submitted_at_utc")]
    public DateTime? SubmittedAtUtc { get; set; }

    [Column("human_ack_at_utc")]
    public DateTime? HumanAckAtUtc { get; set; }

    [Column("human_ack_by")]
    [MaxLength(255)]
    public string? HumanAckBy { get; set; }

    [Required]
    [Column("requires_human_ack")]
    public bool RequiresHumanAck { get; set; } = true;

    [Column("email_to")]
    [MaxLength(500)]
    public string? EmailTo { get; set; }

    [Column("email_cc")]
    [MaxLength(500)]
    public string? EmailCc { get; set; }

    [Column("kit_blob_uri")]
    [MaxLength(500)]
    public string? KitBlobUri { get; set; }

    [Required]
    [Column("kit_sha256")]
    [MaxLength(64)]
    public string KitSha256 { get; set; } = string.Empty;

    [Column("draft_email_blob_uri")]
    [MaxLength(500)]
    public string? DraftEmailBlobUri { get; set; }

    [Column("draft_email_sha256")]
    [MaxLength(64)]
    public string? DraftEmailSha256 { get; set; }

    [Column("regulator_email_to")]
    [MaxLength(500)]
    public string? RegulatorEmailTo { get; set; }

    [Column("regulator_email_cc")]
    [MaxLength(500)]
    public string? RegulatorEmailCc { get; set; }

    [Column("internal_ops_email_to")]
    [MaxLength(500)]
    public string? InternalOpsEmailTo { get; set; }

    [Column("internal_compliance_email_to")]
    [MaxLength(500)]
    public string? InternalComplianceEmailTo { get; set; }

    [Column("sent_message_id")]
    [MaxLength(255)]
    public string? SentMessageId { get; set; }

    [Column("webhook_response_json")]
    public string? WebhookResponseJson { get; set; }

    [Column("ticket_id")]
    [MaxLength(100)]
    public string? TicketId { get; set; }

    [Column("last_error")]
    [MaxLength(2000)]
    public string? LastError { get; set; }

    [Required]
    [Column("created_at_utc")]
    public DateTime CreatedAtUtc { get; set; }

    [Column("updated_at_utc")]
    public DateTime? UpdatedAtUtc { get; set; }

    [ForeignKey(nameof(IncidentId))]
    public SentinelInboundIncidentEntity? Incident { get; set; }
}

/// <summary>
/// Stores inbound settlement signals.
/// </summary>
[Table("sentinel_inbound_signals", Schema = "sentinel")]
public class SentinelInboundSignalEntity
{
    [Key]
    [Column("id")]
    public long Id { get; set; }

    [Required]
    [Column("event_id")]
    [MaxLength(100)]
    public string EventId { get; set; } = string.Empty;

    [Required]
    [Column("source")]
    [MaxLength(50)]
    public string Source { get; set; } = string.Empty;

    [Required]
    [Column("kore_id")]
    [MaxLength(34)]
    public string KoreId { get; set; } = string.Empty;

    [Column("uetr")]
    [MaxLength(36)]
    public string? Uetr { get; set; }

    [Column("trn")]
    [MaxLength(50)]
    public string? Trn { get; set; }

    [Required]
    [Column("amount", TypeName = "decimal(18,4)")]
    public decimal Amount { get; set; }

    [Required]
    [Column("currency")]
    [MaxLength(3)]
    public string Currency { get; set; } = string.Empty;

    [Column("beneficiary_json")]
    public string? BeneficiaryJson { get; set; }

    [Column("signals_json")]
    public string? SignalsJson { get; set; }

    [Column("classification_hints_json")]
    public string? ClassificationHintsJson { get; set; }

    [Column("raw_payload")]
    public string? RawPayload { get; set; }

    [Column("processed")]
    public bool Processed { get; set; }

    [Column("incident_id")]
    public long? IncidentId { get; set; }

    [Required]
    [Column("occurred_at_utc")]
    public DateTime OccurredAtUtc { get; set; }

    [Required]
    [Column("received_at_utc")]
    public DateTime ReceivedAtUtc { get; set; }

    [Required]
    [Column("created_at_utc")]
    public DateTime CreatedAtUtc { get; set; }
}

/// <summary>
/// Stores Shadow Mode state for Sentinel dry-run to live-fire transition.
/// Phase A: Shadow Mode (24-72 hours) - all triggers execute but enforcement is suppressed.
/// </summary>
[Table("sentinel_shadow_mode_states", Schema = "sentinel")]
public class SentinelShadowModeStateEntity
{
    [Key]
    [Column("id")]
    public long Id { get; set; }

    [Required]
    [Column("config_json")]
    public string ConfigJson { get; set; } = "{}";

    [Required]
    [Column("updated_at_utc")]
    public DateTime UpdatedAtUtc { get; set; }
}

/// <summary>
/// Tracks Shadow Mode exit criteria detections.
/// </summary>
[Table("sentinel_shadow_mode_detections", Schema = "sentinel")]
public class SentinelShadowModeDetectionEntity
{
    [Key]
    [Column("id")]
    public long Id { get; set; }

    [Required]
    [Column("detection_id")]
    [MaxLength(100)]
    public string DetectionId { get; set; } = string.Empty;

    [Required]
    [Column("criterion_type")]
    [MaxLength(100)]
    public string CriterionType { get; set; } = string.Empty;

    [Required]
    [Column("incident_id")]
    [MaxLength(100)]
    public string IncidentId { get; set; } = string.Empty;

    [Required]
    [Column("kore_id")]
    [MaxLength(34)]
    public string KoreId { get; set; } = string.Empty;

    [Column("details_json")]
    public string? DetailsJson { get; set; }

    [Required]
    [Column("detected_at_utc")]
    public DateTime DetectedAtUtc { get; set; }

    [Required]
    [Column("created_at_utc")]
    public DateTime CreatedAtUtc { get; set; }
}

/// <summary>
/// Stores Live-Fire enforcement state for Sentinel Phase B.
/// Phase B: Live-Fire Enforcement - actual enforcement actions enabled after shadow mode exit criteria met.
/// </summary>
[Table("sentinel_live_fire_states", Schema = "sentinel")]
public class SentinelLiveFireStateEntity
{
    [Key]
    [Column("id")]
    public long Id { get; set; }

    [Required]
    [Column("state_json")]
    public string StateJson { get; set; } = "{}";

    [Required]
    [Column("updated_at_utc")]
    public DateTime UpdatedAtUtc { get; set; }
}

/// <summary>
/// Tracks Live-Fire enforcement actions taken or suppressed.
/// Records whether each enforcement action was actually executed (Live-Fire) or just logged (Shadow).
/// </summary>
[Table("sentinel_live_fire_actions", Schema = "sentinel")]
public class SentinelLiveFireActionEntity
{
    [Key]
    [Column("id")]
    public long Id { get; set; }

    [Required]
    [Column("action_id")]
    [MaxLength(100)]
    public string ActionId { get; set; } = string.Empty;

    [Required]
    [Column("incident_id")]
    [MaxLength(100)]
    public string IncidentId { get; set; } = string.Empty;

    [Required]
    [Column("escalation_level")]
    public int EscalationLevel { get; set; }

    [Required]
    [Column("action_type")]
    [MaxLength(100)]
    public string ActionType { get; set; } = string.Empty;

    [Required]
    [Column("was_enforced")]
    public bool WasEnforced { get; set; }

    [Required]
    [Column("mode")]
    [MaxLength(50)]
    public string Mode { get; set; } = "Shadow";

    [Column("details")]
    public string? Details { get; set; }

    [Required]
    [Column("created_at_utc")]
    public DateTime CreatedAtUtc { get; set; }
}
}

// ── KoreNet.Sentinel.Worker (KoreNet.Sentinel.Worker.Data.SentinelDbContext) ──
namespace KoreNet.Sentinel.Worker.Models
{


/// <summary>
/// Tracks payment visibility state for the Sentinel Visibility Watchdog.
/// Monitors when payments are settled/credited but beneficiary visibility is not confirmed.
/// </summary>
[Table("payment_visibility_state", Schema = "sentinel")]
public class PaymentVisibilityState
{
    [Key]
    [Column("id")]
    public long Id { get; set; }

    /// <summary>
    /// Unique KoreNet transaction identifier.
    /// </summary>
    [Column("kore_id")]
    [Required]
    public Guid KoreId { get; set; }

    /// <summary>
    /// External transfer identifier (e.g., bank reference).
    /// </summary>
    [Column("transfer_id")]
    [MaxLength(100)]
    public string? TransferId { get; set; }

    /// <summary>
    /// Payment rail: EFT, SWIFT, SEPA, FEDWIRE, RTP, ACH, etc.
    /// </summary>
    [Column("rail")]
    [Required]
    [MaxLength(20)]
    public string Rail { get; set; } = string.Empty;

    /// <summary>
    /// Bank code or SWIFT BIC.
    /// </summary>
    [Column("bank")]
    [Required]
    [MaxLength(50)]
    public string Bank { get; set; } = string.Empty;

    /// <summary>
    /// Beneficiary name.
    /// </summary>
    [Column("beneficiary_name")]
    [MaxLength(200)]
    public string? BeneficiaryName { get; set; }

    /// <summary>
    /// Beneficiary account number.
    /// </summary>
    [Column("beneficiary_account")]
    [MaxLength(50)]
    public string? BeneficiaryAccount { get; set; }

    /// <summary>
    /// Transaction amount.
    /// </summary>
    [Column("amount", TypeName = "decimal(18,2)")]
    public decimal Amount { get; set; }

    /// <summary>
    /// Currency code (ISO 4217).
    /// </summary>
    [Column("currency")]
    [Required]
    [MaxLength(3)]
    public string Currency { get; set; } = string.Empty;

    /// <summary>
    /// Value date of the payment.
    /// </summary>
    [Column("value_date")]
    public DateOnly ValueDate { get; set; }

    /// <summary>
    /// Settlement status: INITIATED, SUBMITTED, SETTLED, CREDIT_CONFIRMED.
    /// </summary>
    [Column("settlement_status")]
    [Required]
    [MaxLength(30)]
    public string SettlementStatus { get; set; } = SettlementStatuses.INITIATED;

    /// <summary>
    /// Visibility status: UNKNOWN, NOT_CONFIRMED, CONFIRMED.
    /// </summary>
    [Column("visibility_status")]
    [Required]
    [MaxLength(20)]
    public string VisibilityStatus { get; set; } = VisibilityStatuses.UNKNOWN;

    /// <summary>
    /// Evidence references as JSON: EFTConfirmationId, UETR, POPId, CreditConfirmationId, AckRefs, etc.
    /// </summary>
    [Column("evidence_refs", TypeName = "nvarchar(max)")]
    public string? EvidenceRefs { get; set; }

    /// <summary>
    /// Timestamp of the last event received for this payment.
    /// </summary>
    [Column("last_event_at")]
    public DateTime LastEventAt { get; set; }

    /// <summary>
    /// Timestamp when the payment first reached SETTLED status.
    /// </summary>
    [Column("first_settled_at")]
    public DateTime? FirstSettledAt { get; set; }

    /// <summary>
    /// Timestamp when credit was first confirmed.
    /// </summary>
    [Column("first_credit_confirmed_at")]
    public DateTime? FirstCreditConfirmedAt { get; set; }

    /// <summary>
    /// Timestamp when visibility was confirmed by beneficiary or ops.
    /// </summary>
    [Column("visibility_confirmed_at")]
    public DateTime? VisibilityConfirmedAt { get; set; }

    /// <summary>
    /// Current escalation level (0 = no escalation, 1-4 = escalation ladder).
    /// </summary>
    [Column("escalation_level")]
    public int EscalationLevel { get; set; } = 0;

    /// <summary>
    /// Timestamp when the next escalation should occur.
    /// </summary>
    [Column("next_escalation_at")]
    public DateTime? NextEscalationAt { get; set; }

    /// <summary>
    /// User or system that confirmed visibility.
    /// </summary>
    [Column("confirmed_by")]
    [MaxLength(100)]
    public string? ConfirmedBy { get; set; }

    /// <summary>
    /// Channel through which visibility was confirmed.
    /// </summary>
    [Column("confirmation_channel")]
    [MaxLength(50)]
    public string? ConfirmationChannel { get; set; }

    /// <summary>
    /// Notes from visibility confirmation.
    /// </summary>
    [Column("confirmation_note")]
    [MaxLength(1000)]
    public string? ConfirmationNote { get; set; }

    /// <summary>
    /// Record creation timestamp.
    /// </summary>
    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    /// <summary>
    /// Record last update timestamp.
    /// </summary>
    [Column("updated_at")]
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Settlement status constants.
/// </summary>
public static class SettlementStatuses
{
    public const string INITIATED = "INITIATED";
    public const string SUBMITTED = "SUBMITTED";
    public const string SETTLED = "SETTLED";
    public const string CREDIT_CONFIRMED = "CREDIT_CONFIRMED";
}

/// <summary>
/// Visibility status constants.
/// </summary>
public static class VisibilityStatuses
{
    public const string UNKNOWN = "UNKNOWN";
    public const string NOT_CONFIRMED = "NOT_CONFIRMED";
    public const string CONFIRMED = "CONFIRMED";
}



/// <summary>
/// Logs escalation events for the Sentinel Visibility Watchdog.
/// Records all escalation actions taken for audit and debugging.
/// </summary>
[Table("escalation_event_log", Schema = "sentinel")]
public class EscalationEventLog
{
    [Key]
    [Column("id")]
    public long Id { get; set; }

    /// <summary>
    /// KoreNet transaction identifier this escalation relates to.
    /// </summary>
    [Column("kore_id")]
    [Required]
    public Guid KoreId { get; set; }

    /// <summary>
    /// Escalation level (1-4 in the ladder).
    /// </summary>
    [Column("level")]
    public int Level { get; set; }

    /// <summary>
    /// Escalation channel: Teams, Email, CRM, ServiceBus.
    /// </summary>
    [Column("channel")]
    [Required]
    [MaxLength(30)]
    public string Channel { get; set; } = string.Empty;

    /// <summary>
    /// Payload sent to the escalation channel as JSON.
    /// </summary>
    [Column("payload", TypeName = "nvarchar(max)")]
    public string? Payload { get; set; }

    /// <summary>
    /// Timestamp when the escalation was sent.
    /// </summary>
    [Column("sent_at")]
    public DateTime SentAt { get; set; }

    /// <summary>
    /// Result of the escalation: SUCCESS, FAILED, PARTIAL.
    /// </summary>
    [Column("result")]
    [Required]
    [MaxLength(20)]
    public string Result { get; set; } = string.Empty;

    /// <summary>
    /// Error message if escalation failed.
    /// </summary>
    [Column("error")]
    [MaxLength(2000)]
    public string? Error { get; set; }

    /// <summary>
    /// Reference ID returned by the escalation channel (e.g., Teams message ID, email ID).
    /// </summary>
    [Column("reference_id")]
    [MaxLength(200)]
    public string? ReferenceId { get; set; }

    /// <summary>
    /// Duration in milliseconds to send the escalation.
    /// </summary>
    [Column("duration_ms")]
    public int? DurationMs { get; set; }
}

/// <summary>
/// Escalation channel constants.
/// </summary>
public static class EscalationChannels
{
    public const string TEAMS = "Teams";
    public const string EMAIL = "Email";
    public const string CRM = "CRM";
    public const string SERVICE_BUS = "ServiceBus";
}

/// <summary>
/// Escalation result constants.
/// </summary>
public static class EscalationResults
{
    public const string SUCCESS = "SUCCESS";
    public const string FAILED = "FAILED";
    public const string PARTIAL = "PARTIAL";
}

}
