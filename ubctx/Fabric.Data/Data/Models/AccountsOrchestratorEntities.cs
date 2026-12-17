using System.ComponentModel.DataAnnotations;

namespace Fabric.Data.Data.Models;

/// <summary>
/// Database entity for BankCase with indexed columns for queries and a JSON payload
/// column for complex nested objects.
/// Migrated from KoreNet.AccountsOrchestrator.Module's private PostgreSQL schema
/// into the shared Fabric store (schema <c>accounts_orchestrator</c>). The former
/// <c>jsonb</c> payload column is now <c>nvarchar(max)</c> JSON text on SQL Server.
/// </summary>
public class BankCaseEntity
{
    [MaxLength(36)]
    public string Id { get; set; } = string.Empty;

    [MaxLength(255)]
    public string BankName { get; set; } = string.Empty;

    [MaxLength(11)]
    public string BIC { get; set; } = string.Empty;

    [MaxLength(255)]
    public string ConnectorName { get; set; } = string.Empty;

    // Default was BankCaseState.PENDING.ToString() in the module.
    [MaxLength(100)]
    public string State { get; set; } = "PENDING";

    // Default was BankCasePhase.Phase0_CapabilityProof.ToString() in the module.
    [MaxLength(100)]
    public string CurrentPhase { get; set; } = "Phase0_CapabilityProof";

    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

    public string? ErrorMessage { get; set; }

    public string? HoldReason { get; set; }

    public bool HumanAckReceived { get; set; } = false;

    [MaxLength(255)]
    public string? HumanAckBy { get; set; }

    public DateTime? HumanAckAt { get; set; }

    [MaxLength(255)]
    public string? IdempotencyKey { get; set; }

    public string? LickSignature { get; set; }

    /// <summary>
    /// JSON column containing the full BankCase payload including all nested objects.
    /// Stored as nvarchar(max) JSON text (formerly PostgreSQL jsonb).
    /// </summary>
    public string PayloadJson { get; set; } = "{}";
}

/// <summary>
/// Database entity for distributed locking with lease-based expiration.
/// Migrated from KoreNet.AccountsOrchestrator.Module's private schema.
/// </summary>
public class BankCaseLockEntity
{
    [MaxLength(36)]
    public string BankCaseId { get; set; } = string.Empty;

    [MaxLength(255)]
    public string WorkerId { get; set; } = string.Empty;

    public DateTime ExpiresAt { get; set; }

    public DateTime AcquiredAt { get; set; } = DateTime.UtcNow;
}
