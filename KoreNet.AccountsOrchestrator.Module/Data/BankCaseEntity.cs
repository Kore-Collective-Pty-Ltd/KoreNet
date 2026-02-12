using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using KoreNet.AccountsOrchestrator.Module.Models;

namespace KoreNet.AccountsOrchestrator.Module.Data;

/// <summary>
/// Database entity for BankCase with indexed columns for queries and JSONB for complex nested objects.
/// </summary>
[Table("bank_cases")]
public class BankCaseEntity
{
    [Key]
    [Column("id")]
    [MaxLength(36)]
    // PRODUCTION: ID generation requires real KoreID service integration
    // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";

    [Required]
    [Column("bank_name")]
    [MaxLength(255)]
    public string BankName { get; set; } = string.Empty;

    [Required]
    [Column("bic")]
    [MaxLength(11)]
    public string BIC { get; set; } = string.Empty;

    [Required]
    [Column("connector_name")]
    [MaxLength(255)]
    public string ConnectorName { get; set; } = string.Empty;

    [Required]
    [Column("state")]
    [MaxLength(100)]
    public string State { get; set; } = BankCaseState.PENDING.ToString();

    [Required]
    [Column("current_phase")]
    [MaxLength(100)]
    public string CurrentPhase { get; set; } = BankCasePhase.Phase0_CapabilityProof.ToString();

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Column("updated_at")]
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

    [Column("error_message")]
    public string? ErrorMessage { get; set; }

    [Column("hold_reason")]
    public string? HoldReason { get; set; }

    [Column("human_ack_received")]
    public bool HumanAckReceived { get; set; } = false;

    [Column("human_ack_by")]
    [MaxLength(255)]
    public string? HumanAckBy { get; set; }

    [Column("human_ack_at")]
    public DateTime? HumanAckAt { get; set; }

    [Column("idempotency_key")]
    [MaxLength(255)]
    public string? IdempotencyKey { get; set; }

    [Column("lick_signature")]
    public string? LickSignature { get; set; }

    /// <summary>
    /// JSONB column containing the full BankCase payload including all nested objects.
    /// This allows storing complex objects without normalizing into many tables.
    /// </summary>
    [Column("payload_json", TypeName = "jsonb")]
    public string PayloadJson { get; set; } = "{}";
}

/// <summary>
/// Database entity for distributed locking with lease-based expiration.
/// </summary>
[Table("bank_case_locks")]
public class BankCaseLockEntity
{
    [Key]
    [Column("bank_case_id")]
    [MaxLength(36)]
    public string BankCaseId { get; set; } = string.Empty;

    [Required]
    [Column("worker_id")]
    [MaxLength(255)]
    public string WorkerId { get; set; } = string.Empty;

    [Required]
    [Column("expires_at")]
    public DateTime ExpiresAt { get; set; }

    [Column("acquired_at")]
    public DateTime AcquiredAt { get; set; } = DateTime.UtcNow;
}
