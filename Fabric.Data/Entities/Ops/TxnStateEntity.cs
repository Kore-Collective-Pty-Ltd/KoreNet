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
        [Column("Id")]
        public Guid Id { get; set; }

        [Required]
        [Column("KoreId")]
        [MaxLength(50)]
        public string KoreId { get; set; } = string.Empty;

        [Required]
        [Column("CorrelationId")]
        [MaxLength(100)]
        public string CorrelationId { get; set; } = string.Empty;

        [Required]
        [Column("CurrentState")]
        [MaxLength(50)]
        public string CurrentState { get; set; } = "CREATED";

        [Column("PreviousState")]
        [MaxLength(50)]
        public string? PreviousState { get; set; }

        [Required]
        [Column("StateEnteredAt")]
        public DateTime StateEnteredAt { get; set; }

        [Column("StateExitedAt")]
        public DateTime? StateExitedAt { get; set; }

        [Column("TransactionId")]
        [MaxLength(100)]
        public string? TransactionId { get; set; }

        [Column("ProviderId")]
        [MaxLength(50)]
        public string? ProviderId { get; set; }

        [Column("ProviderReference")]
        [MaxLength(255)]
        public string? ProviderReference { get; set; }

        [Column("BankCode")]
        [MaxLength(20)]
        public string? BankCode { get; set; }

        [Column("BankReference")]
        [MaxLength(255)]
        public string? BankReference { get; set; }

        [Column("Uetr")]
        [MaxLength(50)]
        public string? Uetr { get; set; }

        [Column("Trn")]
        [MaxLength(50)]
        public string? Trn { get; set; }

        [Column("Amount")]
        [Precision(18, 4)]
        public decimal? Amount { get; set; }

        [Column("Currency")]
        [MaxLength(10)]
        public string? Currency { get; set; }

        [Column("BeneficiaryId")]
        [MaxLength(100)]
        public string? BeneficiaryId { get; set; }

        [Column("BeneficiaryName")]
        [MaxLength(255)]
        public string? BeneficiaryName { get; set; }

        [Column("SourceVaultId")]
        [MaxLength(50)]
        public string? SourceVaultId { get; set; }

        [Column("EscalationLevel")]
        public int EscalationLevel { get; set; } = 0;

        [Column("SlaDeadlineProviderAck")]
        public DateTime? SlaDeadlineProviderAck { get; set; }

        [Column("SlaDeadlineBankCredit")]
        public DateTime? SlaDeadlineBankCredit { get; set; }

        [Column("SlaDeadlineStatement")]
        public DateTime? SlaDeadlineStatement { get; set; }

        [Column("SlaDeadlineResolution")]
        public DateTime? SlaDeadlineResolution { get; set; }

        [Column("SlaBreached")]
        public bool SlaBreached { get; set; } = false;

        [Column("SlaBreachType")]
        [MaxLength(50)]
        public string? SlaBreachType { get; set; }

        [Column("SlaBreachedAt")]
        public DateTime? SlaBreachedAt { get; set; }

        [Column("FreezeId")]
        [MaxLength(100)]
        public string? FreezeId { get; set; }

        [Column("KillSwitchId")]
        public Guid? KillSwitchId { get; set; }

        [Column("CaseId")]
        [MaxLength(100)]
        public string? CaseId { get; set; }

        [Column("MismatchId")]
        public Guid? MismatchId { get; set; }

        [Column("EvidencePackId")]
        public Guid? EvidencePackId { get; set; }

        [Column("LastEventId")]
        public Guid? LastEventId { get; set; }

        [Column("LastEventType")]
        [MaxLength(100)]
        public string? LastEventType { get; set; }

        [Column("LastEventAt")]
        public DateTime? LastEventAt { get; set; }

        [Column("TransitionCount")]
        public int TransitionCount { get; set; } = 0;

        [Column("MetadataJson")]
        public string? MetadataJson { get; set; }

        [Required]
        [Column("CreatedAt")]
        public DateTime CreatedAt { get; set; }

        [Column("CreatedBy")]
        [MaxLength(100)]
        public string? CreatedBy { get; set; }

        [Column("UpdatedAt")]
        public DateTime? UpdatedAt { get; set; }

        [Column("UpdatedBy")]
        [MaxLength(100)]
        public string? UpdatedBy { get; set; }

        [Column("RowVersion")]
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
