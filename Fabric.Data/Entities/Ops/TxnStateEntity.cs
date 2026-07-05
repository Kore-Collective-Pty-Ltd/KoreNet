using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using System.Linq;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Entities.Ops
{
    /// <summary>
    /// Entity for tracking transaction state in the Sentinel state machine.
    /// Implements strict finite state machine with 16 canonical states.
    /// Per Section A of KoreNet Ops Control Plane specification.
    /// </summary>
    [Table("txn_state", Schema = "ops")]
    public class TxnStateEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("kore_id")]
        [MaxLength(100)]
        public string KoreId { get; set; } = string.Empty;

        [Required]
        [Column("correlation_id")]
        public Guid CorrelationId { get; set; }

        [Required]
        [Column("current_state")]
        [MaxLength(50)]
        public string CurrentState { get; set; } = "CREATED";

        [Column("previous_state")]
        [MaxLength(50)]
        public string? PreviousState { get; set; }

        [Required]
        [Column("state_entered_at")]
        public DateTime StateEnteredAt { get; set; }

        [Column("state_exited_at")]
        public DateTime? StateExitedAt { get; set; }

        [Column("transaction_id")]
        [MaxLength(100)]
        public string? TransactionId { get; set; }

        [Column("provider_id")]
        [MaxLength(100)]
        public string? ProviderId { get; set; }

        [Column("provider_reference")]
        [MaxLength(255)]
        public string? ProviderReference { get; set; }

        [Column("bank_code")]
        [MaxLength(20)]
        public string? BankCode { get; set; }

        [Column("bank_reference")]
        [MaxLength(255)]
        public string? BankReference { get; set; }

        [Column("uetr")]
        public Guid? Uetr { get; set; }

        [Column("trn")]
        [MaxLength(50)]
        public string? Trn { get; set; }

        [Column("amount")]
        [Precision(18, 4)]
        public decimal? Amount { get; set; }

        [Column("currency")]
        [MaxLength(3)]
        public string? Currency { get; set; }

        [Column("beneficiary_id")]
        [MaxLength(100)]
        public string? BeneficiaryId { get; set; }

        [Column("beneficiary_name")]
        [MaxLength(255)]
        public string? BeneficiaryName { get; set; }

        [Column("source_vault_id")]
        [MaxLength(100)]
        public string? SourceVaultId { get; set; }

        [Column("escalation_level")]
        public int EscalationLevel { get; set; } = 0;

        [Column("sla_deadline_provider_ack")]
        public DateTime? SlaDeadlineProviderAck { get; set; }

        [Column("sla_deadline_bank_credit")]
        public DateTime? SlaDeadlineBankCredit { get; set; }

        [Column("sla_deadline_statement")]
        public DateTime? SlaDeadlineStatement { get; set; }

        [Column("sla_deadline_resolution")]
        public DateTime? SlaDeadlineResolution { get; set; }

        [Column("sla_breached")]
        public bool SlaBreached { get; set; } = false;

        [Column("sla_breach_type")]
        [MaxLength(50)]
        public string? SlaBreachType { get; set; }

        [Column("sla_breached_at")]
        public DateTime? SlaBreachedAt { get; set; }

        [Column("freeze_id")]
        public Guid? FreezeId { get; set; }

        [Column("kill_switch_id")]
        public Guid? KillSwitchId { get; set; }

        [Column("case_id")]
        public Guid? CaseId { get; set; }

        [Column("mismatch_id")]
        public Guid? MismatchId { get; set; }

        [Column("evidence_pack_id")]
        public Guid? EvidencePackId { get; set; }

        [Column("last_event_id")]
        public Guid? LastEventId { get; set; }

        [Column("last_event_type")]
        [MaxLength(100)]
        public string? LastEventType { get; set; }

        [Column("last_event_at")]
        public DateTime? LastEventAt { get; set; }

        [Column("transition_count")]
        public int TransitionCount { get; set; } = 0;

        [Column("metadata_json")]
        public string? MetadataJson { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("created_by")]
        [MaxLength(100)]
        public string? CreatedBy { get; set; }

        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        [Column("updated_by")]
        [MaxLength(100)]
        public string? UpdatedBy { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }

    /// <summary>
    /// Canonical transaction states for the Sentinel state machine.
    /// </summary>
    public static class TxnStates
    {
        public const string CREATED = "CREATED";
        public const string SENT = "SENT";
        public const string PROVIDER_ACKED = "PROVIDER_ACKED";
        public const string PROVIDER_NACKED = "PROVIDER_NACKED";
        public const string BANK_SIGNAL_PENDING = "BANK_SIGNAL_PENDING";
        public const string BANK_CREDIT_OBSERVED = "BANK_CREDIT_OBSERVED";
        public const string BANK_DEBIT_OBSERVED = "BANK_DEBIT_OBSERVED";
        public const string STATEMENT_CONFIRMED = "STATEMENT_CONFIRMED";
        public const string INTERNAL_POSTED = "INTERNAL_POSTED";
        public const string RECONCILED = "RECONCILED";
        public const string MISMATCH = "MISMATCH";
        public const string ESCALATED = "ESCALATED";
        public const string FROZEN = "FROZEN";
        public const string KILL_SWITCHED = "KILL_SWITCHED";
        public const string RESOLVED = "RESOLVED";
        public const string CLOSED = "CLOSED";

        public static readonly string[] AllStates = new[]
        {
            CREATED, SENT, PROVIDER_ACKED, PROVIDER_NACKED, BANK_SIGNAL_PENDING,
            BANK_CREDIT_OBSERVED, BANK_DEBIT_OBSERVED, STATEMENT_CONFIRMED,
            INTERNAL_POSTED, RECONCILED, MISMATCH, ESCALATED, FROZEN,
            KILL_SWITCHED, RESOLVED, CLOSED
        };

        public static bool IsValidState(string state) => AllStates.Contains(state);
    }
}
