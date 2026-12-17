using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Entities.Invariants
{
    /// <summary>
    /// Foundational Invariants Layer (FIL) Entity - Version 7.7.7
    /// Implements axiomatic constraints that make invalid states impossible.
    /// 
    /// Core Axioms:
    /// 1. No action without identity
    /// 2. No state change without authority
    /// 3. No ledger entry without ownership
    /// 4. Acknowledged value cannot be suppressed
    /// 5. Outcomes converge deterministically
    /// </summary>
    [Table("foundational_invariants", Schema = "invariants")]
    [Index(nameof(InvariantCode), IsUnique = true)]
    [Index(nameof(Category))]
    [Index(nameof(IsActive))]
    [Index(nameof(EnforcementLevel))]
    public class FoundationalInvariantEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>Unique invariant code (e.g., FIL-001-IDENTITY)</summary>
        [Required]
        [Column("invariant_code")]
        [MaxLength(50)]
        public string InvariantCode { get; set; } = string.Empty;

        /// <summary>Human-readable name</summary>
        [Required]
        [Column("name")]
        [MaxLength(255)]
        public string Name { get; set; } = string.Empty;

        /// <summary>Detailed description of the invariant</summary>
        [Required]
        [Column("description")]
        [MaxLength(2000)]
        public string Description { get; set; } = string.Empty;

        /// <summary>Category: IDENTITY, AUTHORITY, OWNERSHIP, ACKNOWLEDGEMENT, CONVERGENCE</summary>
        [Required]
        [Column("category")]
        [MaxLength(50)]
        public string Category { get; set; } = string.Empty;

        /// <summary>Enforcement level: COMPILE_TIME, RUNTIME, BOTH</summary>
        [Required]
        [Column("enforcement_level")]
        [MaxLength(20)]
        public string EnforcementLevel { get; set; } = "BOTH";

        /// <summary>Whether this invariant is currently active</summary>
        [Required]
        [Column("is_active")]
        public bool IsActive { get; set; } = true;

        /// <summary>Whether this invariant is locked (cannot be modified)</summary>
        [Required]
        [Column("is_locked")]
        public bool IsLocked { get; set; } = false;

        /// <summary>When the invariant was locked</summary>
        [Column("locked_at")]
        public DateTime? LockedAt { get; set; }

        /// <summary>Who locked the invariant</summary>
        [Column("locked_by")]
        [MaxLength(100)]
        public string? LockedBy { get; set; }

        /// <summary>Validation expression (C# expression or JSON schema)</summary>
        [Column("validation_expression")]
        public string? ValidationExpression { get; set; }

        /// <summary>Error message when invariant is violated</summary>
        [Required]
        [Column("violation_message")]
        [MaxLength(1000)]
        public string ViolationMessage { get; set; } = string.Empty;

        /// <summary>Severity of violation: CRITICAL, HIGH, MEDIUM, LOW</summary>
        [Required]
        [Column("violation_severity")]
        [MaxLength(20)]
        public string ViolationSeverity { get; set; } = "CRITICAL";

        /// <summary>Action on violation: REJECT, ESCALATE, LOG_AND_CONTINUE</summary>
        [Required]
        [Column("violation_action")]
        [MaxLength(30)]
        public string ViolationAction { get; set; } = "REJECT";

        /// <summary>Total violation count</summary>
        [Column("violation_count")]
        public long ViolationCount { get; set; } = 0;

        /// <summary>Last violation timestamp</summary>
        [Column("last_violation_at")]
        public DateTime? LastViolationAt { get; set; }

        /// <summary>Configuration as JSON</summary>
        [Column("configuration_json", TypeName = "nvarchar(max)")]
        public string? ConfigurationJson { get; set; }

        /// <summary>Metadata as JSON</summary>
        [Column("metadata_json", TypeName = "nvarchar(max)")]
        public string? MetadataJson { get; set; }

        /// <summary>Version number for tracking changes</summary>
        [Required]
        [Column("version")]
        public int Version { get; set; } = 1;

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
    }

    /// <summary>
    /// Tracks violations of foundational invariants for audit and forensics.
    /// </summary>
    [Table("invariant_violations", Schema = "invariants")]
    [Index(nameof(InvariantId))]
    [Index(nameof(ViolatedAt))]
    [Index(nameof(Severity))]
    [Index(nameof(IsResolved))]
    public class InvariantViolationEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>Reference to the violated invariant</summary>
        [Required]
        [Column("invariant_id")]
        public Guid InvariantId { get; set; }

        /// <summary>Invariant code for quick reference</summary>
        [Required]
        [Column("invariant_code")]
        [MaxLength(50)]
        public string InvariantCode { get; set; } = string.Empty;

        /// <summary>When the violation occurred</summary>
        [Required]
        [Column("violated_at")]
        public DateTime ViolatedAt { get; set; }

        /// <summary>Severity of the violation</summary>
        [Required]
        [Column("severity")]
        [MaxLength(20)]
        public string Severity { get; set; } = "CRITICAL";

        /// <summary>Context of the violation (operation type)</summary>
        [Required]
        [Column("context")]
        [MaxLength(100)]
        public string Context { get; set; } = string.Empty;

        /// <summary>Actor who triggered the violation</summary>
        [Column("actor_id")]
        [MaxLength(100)]
        public string? ActorId { get; set; }

        /// <summary>KoreID associated with the violation</summary>
        [Column("kore_id")]
        public Guid? KoreId { get; set; }

        /// <summary>Vault ID if applicable</summary>
        [Column("vault_id")]
        [MaxLength(34)]
        public string? VaultId { get; set; }

        /// <summary>Transaction ID if applicable</summary>
        [Column("transaction_id")]
        [MaxLength(100)]
        public string? TransactionId { get; set; }

        /// <summary>Detailed violation message</summary>
        [Required]
        [Column("message")]
        [MaxLength(2000)]
        public string Message { get; set; } = string.Empty;

        /// <summary>Stack trace or additional context</summary>
        [Column("stack_trace")]
        public string? StackTrace { get; set; }

        /// <summary>Request payload that caused the violation (sanitized)</summary>
        [Column("request_payload_json", TypeName = "nvarchar(max)")]
        public string? RequestPayloadJson { get; set; }

        /// <summary>Action taken: REJECTED, ESCALATED, LOGGED</summary>
        [Required]
        [Column("action_taken")]
        [MaxLength(30)]
        public string ActionTaken { get; set; } = "REJECTED";

        /// <summary>Whether the violation has been resolved</summary>
        [Required]
        [Column("is_resolved")]
        public bool IsResolved { get; set; } = false;

        /// <summary>When the violation was resolved</summary>
        [Column("resolved_at")]
        public DateTime? ResolvedAt { get; set; }

        /// <summary>Who resolved the violation</summary>
        [Column("resolved_by")]
        [MaxLength(100)]
        public string? ResolvedBy { get; set; }

        /// <summary>Resolution notes</summary>
        [Column("resolution_notes")]
        [MaxLength(2000)]
        public string? ResolutionNotes { get; set; }

        /// <summary>Correlation ID for tracing</summary>
        [Column("correlation_id")]
        public Guid? CorrelationId { get; set; }

        /// <summary>Evidence hash for immutability</summary>
        [Column("evidence_hash")]
        [MaxLength(128)]
        public string? EvidenceHash { get; set; }

        /// <summary>Record creation timestamp</summary>
        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        /// <summary>Navigation property to Invariant</summary>
        [ForeignKey(nameof(InvariantId))]
        public virtual FoundationalInvariantEntity? Invariant { get; set; }
    }

    /// <summary>
    /// Tracks the state of axiomatic state machines for deterministic convergence.
    /// </summary>
    [Table("axiomatic_state_machines", Schema = "invariants")]
    [Index(nameof(MachineCode), IsUnique = true)]
    [Index(nameof(CurrentState))]
    [Index(nameof(IsConverged))]
    public class AxiomaticStateMachineEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>Unique machine code (e.g., ASM-SETTLEMENT-001)</summary>
        [Required]
        [Column("machine_code")]
        [MaxLength(50)]
        public string MachineCode { get; set; } = string.Empty;

        /// <summary>Human-readable name</summary>
        [Required]
        [Column("name")]
        [MaxLength(255)]
        public string Name { get; set; } = string.Empty;

        /// <summary>Description of the state machine</summary>
        [Column("description")]
        [MaxLength(2000)]
        public string? Description { get; set; }

        /// <summary>Current state of the machine</summary>
        [Required]
        [Column("current_state")]
        [MaxLength(50)]
        public string CurrentState { get; set; } = "INITIAL";

        /// <summary>Previous state for audit trail</summary>
        [Column("previous_state")]
        [MaxLength(50)]
        public string? PreviousState { get; set; }

        /// <summary>Whether the machine has converged to a terminal state</summary>
        [Required]
        [Column("is_converged")]
        public bool IsConverged { get; set; } = false;

        /// <summary>When convergence was achieved</summary>
        [Column("converged_at")]
        public DateTime? ConvergedAt { get; set; }

        /// <summary>Terminal state if converged</summary>
        [Column("terminal_state")]
        [MaxLength(50)]
        public string? TerminalState { get; set; }

        /// <summary>Associated KoreID</summary>
        [Column("kore_id")]
        public Guid? KoreId { get; set; }

        /// <summary>Associated UETR</summary>
        [Column("uetr")]
        public Guid? UETR { get; set; }

        /// <summary>Associated Vault ID</summary>
        [Column("vault_id")]
        [MaxLength(34)]
        public string? VaultId { get; set; }

        /// <summary>State definition as JSON (valid states and transitions)</summary>
        [Required]
        [Column("state_definition_json", TypeName = "nvarchar(max)")]
        public string StateDefinitionJson { get; set; } = "{}";

        /// <summary>Transition history as JSON</summary>
        [Column("transition_history_json", TypeName = "nvarchar(max)")]
        public string? TransitionHistoryJson { get; set; }

        /// <summary>Current context/payload as JSON</summary>
        [Column("context_json", TypeName = "nvarchar(max)")]
        public string? ContextJson { get; set; }

        /// <summary>Total transitions made</summary>
        [Column("transition_count")]
        public int TransitionCount { get; set; } = 0;

        /// <summary>Last transition timestamp</summary>
        [Column("last_transition_at")]
        public DateTime? LastTransitionAt { get; set; }

        /// <summary>SLA deadline for convergence</summary>
        [Column("sla_deadline")]
        public DateTime? SlaDeadline { get; set; }

        /// <summary>Whether SLA was breached</summary>
        [Column("sla_breached")]
        public bool SlaBreached { get; set; } = false;

        /// <summary>Whether the machine is locked (no more transitions)</summary>
        [Required]
        [Column("is_locked")]
        public bool IsLocked { get; set; } = false;

        /// <summary>When the machine was locked</summary>
        [Column("locked_at")]
        public DateTime? LockedAt { get; set; }

        /// <summary>Correlation ID for tracing</summary>
        [Column("correlation_id")]
        public Guid? CorrelationId { get; set; }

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
    }

    /// <summary>
    /// Tracks acknowledgement events that cannot be suppressed.
    /// Once acknowledged, value is treated as real and owned.
    /// </summary>
    [Table("acknowledgement_events", Schema = "invariants")]
    [Index(nameof(AckId), IsUnique = true)]
    [Index(nameof(KoreId))]
    [Index(nameof(UETR))]
    [Index(nameof(AckType))]
    [Index(nameof(IsPosted))]
    [Index(nameof(AcknowledgedAt))]
    public class AcknowledgementEventEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>Unique acknowledgement ID</summary>
        [Required]
        [Column("ack_id")]
        [MaxLength(100)]
        public string AckId { get; set; } = string.Empty;

        /// <summary>Type of acknowledgement: RAIL_ACK, BANK_ACK, SWIFT_ACK, LEDGER_ACK</summary>
        [Required]
        [Column("ack_type")]
        [MaxLength(30)]
        public string AckType { get; set; } = string.Empty;

        /// <summary>Source of the acknowledgement (bank, rail, system)</summary>
        [Required]
        [Column("source")]
        [MaxLength(100)]
        public string Source { get; set; } = string.Empty;

        /// <summary>Associated KoreID</summary>
        [Required]
        [Column("kore_id")]
        public Guid KoreId { get; set; }

        /// <summary>Associated UETR</summary>
        [Column("uetr")]
        public Guid? UETR { get; set; }

        /// <summary>Acknowledged amount</summary>
        [Required]
        [Column("amount")]
        [Precision(20, 2)]
        public decimal Amount { get; set; }

        /// <summary>Currency code</summary>
        [Required]
        [Column("currency")]
        [MaxLength(3)]
        public string Currency { get; set; } = "USD";

        /// <summary>When the acknowledgement was received</summary>
        [Required]
        [Column("acknowledged_at")]
        public DateTime AcknowledgedAt { get; set; }

        /// <summary>Whether the value has been posted to ledger</summary>
        [Required]
        [Column("is_posted")]
        public bool IsPosted { get; set; } = false;

        /// <summary>When the value was posted</summary>
        [Column("posted_at")]
        public DateTime? PostedAt { get; set; }

        /// <summary>SLA deadline for posting</summary>
        [Column("posting_sla_deadline")]
        public DateTime? PostingSlaDeadline { get; set; }

        /// <summary>Whether posting SLA was breached</summary>
        [Column("posting_sla_breached")]
        public bool PostingSlaBreached { get; set; } = false;

        /// <summary>Whether escalation has been triggered</summary>
        [Column("escalation_triggered")]
        public bool EscalationTriggered { get; set; } = false;

        /// <summary>Escalation level if triggered</summary>
        [Column("escalation_level")]
        public int? EscalationLevel { get; set; }

        /// <summary>Raw acknowledgement payload</summary>
        [Column("raw_payload_json", TypeName = "nvarchar(max)")]
        public string? RawPayloadJson { get; set; }

        /// <summary>Evidence hash for immutability</summary>
        [Required]
        [Column("evidence_hash")]
        [MaxLength(128)]
        public string EvidenceHash { get; set; } = string.Empty;

        /// <summary>Vault ID if applicable</summary>
        [Column("vault_id")]
        [MaxLength(34)]
        public string? VaultId { get; set; }

        /// <summary>Beneficiary account reference</summary>
        [Column("beneficiary_account_ref")]
        [MaxLength(255)]
        public string? BeneficiaryAccountRef { get; set; }

        /// <summary>Correlation ID for tracing</summary>
        [Column("correlation_id")]
        public Guid? CorrelationId { get; set; }

        /// <summary>Metadata as JSON</summary>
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
    }

    /// <summary>
    /// Convergence obligation tracking - ensures acknowledged value converges to posted state.
    /// </summary>
    [Table("convergence_obligations", Schema = "invariants")]
    [Index(nameof(ObligationId), IsUnique = true)]
    [Index(nameof(AckEventId))]
    [Index(nameof(Status))]
    [Index(nameof(SlaDeadline))]
    public class ConvergenceObligationEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>Unique obligation ID</summary>
        [Required]
        [Column("obligation_id")]
        [MaxLength(100)]
        public string ObligationId { get; set; } = string.Empty;

        /// <summary>Reference to the acknowledgement event</summary>
        [Required]
        [Column("ack_event_id")]
        public Guid AckEventId { get; set; }

        /// <summary>Status: PENDING, CONVERGING, CONVERGED, ESCALATED, FAILED</summary>
        [Required]
        [Column("status")]
        [MaxLength(30)]
        public string Status { get; set; } = "PENDING";

        /// <summary>Target state for convergence</summary>
        [Required]
        [Column("target_state")]
        [MaxLength(50)]
        public string TargetState { get; set; } = "POSTED";

        /// <summary>Current state</summary>
        [Required]
        [Column("current_state")]
        [MaxLength(50)]
        public string CurrentState { get; set; } = "ACKNOWLEDGED";

        /// <summary>SLA deadline for convergence</summary>
        [Required]
        [Column("sla_deadline")]
        public DateTime SlaDeadline { get; set; }

        /// <summary>Whether SLA was breached</summary>
        [Column("sla_breached")]
        public bool SlaBreached { get; set; } = false;

        /// <summary>When SLA was breached</summary>
        [Column("sla_breached_at")]
        public DateTime? SlaBreachedAt { get; set; }

        /// <summary>Current escalation tier (0-5)</summary>
        [Column("escalation_tier")]
        public int EscalationTier { get; set; } = 0;

        /// <summary>When convergence was achieved</summary>
        [Column("converged_at")]
        public DateTime? ConvergedAt { get; set; }

        /// <summary>Retry count</summary>
        [Column("retry_count")]
        public int RetryCount { get; set; } = 0;

        /// <summary>Last retry timestamp</summary>
        [Column("last_retry_at")]
        public DateTime? LastRetryAt { get; set; }

        /// <summary>Evidence pack ID if escalated</summary>
        [Column("evidence_pack_id")]
        public Guid? EvidencePackId { get; set; }

        /// <summary>Actions taken as JSON</summary>
        [Column("actions_json", TypeName = "nvarchar(max)")]
        public string? ActionsJson { get; set; }

        /// <summary>Correlation ID for tracing</summary>
        [Column("correlation_id")]
        public Guid? CorrelationId { get; set; }

        /// <summary>Record creation timestamp</summary>
        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        /// <summary>Last update timestamp</summary>
        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        /// <summary>Navigation property to AcknowledgementEvent</summary>
        [ForeignKey(nameof(AckEventId))]
        public virtual AcknowledgementEventEntity? AcknowledgementEvent { get; set; }
    }
}
