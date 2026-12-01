namespace Fabric.Data.Data.Models;

// ── KoreVault Credit Reconciliation entities ────────────────────────────────
// Migrated from KoreVault.CreditReconciliation.Models into the shared Fabric
// store. Names are CreditRecon-prefixed because the shared model already has
// VaultBalance (core vault balances), blockchain-monitor entities and other
// reconciliation types converging on this context.
// Tables live in the "korevault" schema — see CreditReconConfigurations.cs.

/// <summary>Vault credit balance tracked by the credit-reconciliation pipeline (schema korevault.vault_balances).</summary>
public class CreditReconVaultBalance
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string VaultId { get; set; } = string.Empty;
    public string Currency { get; set; } = string.Empty;
    public decimal Balance { get; set; }
    public decimal PendingCredits { get; set; }
    public decimal PendingDebits { get; set; }
    public DateTime LastUpdated { get; set; } = DateTime.UtcNow;
    public bool IsLocked { get; set; }
    public string? LockReason { get; set; }
    public int Version { get; set; }
}

/// <summary>Immutable audit record for every credit/debit action (schema korevault.credit_audit).</summary>
public class CreditReconAudit
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid TransactionId { get; set; }
    public string Action { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string? Details { get; set; }
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string? UserId { get; set; }
    public string? VaultId { get; set; }
    public decimal? Amount { get; set; }
    public string? Currency { get; set; }
    public string? ErrorMessage { get; set; }
    public int ProcessingTimeMs { get; set; }
    public string? NotificationChannel { get; set; }
    public bool NotificationSent { get; set; }
}

/// <summary>Blockchain deposit detected by the monitor and pending/applied to a vault (schema korevault.blockchain_transactions).</summary>
public class CreditReconBlockchainTransaction
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string TxHash { get; set; } = string.Empty;
    public string Currency { get; set; } = string.Empty;
    public string FromAddress { get; set; } = string.Empty;
    public string ToAddress { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public int Confirmations { get; set; }
    public bool IsCredited { get; set; }
    public DateTime DetectedAt { get; set; } = DateTime.UtcNow;
    public DateTime? CreditedAt { get; set; }
    public string? VaultId { get; set; }
    public string? UserId { get; set; }
    public string Status { get; set; } = "PENDING";
    public string? ErrorMessage { get; set; }
    public long BlockNumber { get; set; }
    public DateTime BlockTimestamp { get; set; }
    public string? ContractAddress { get; set; }
    public int RetryCount { get; set; }
    public DateTime? LastRetryAt { get; set; }
}

/// <summary>Daily/on-demand reconciliation report (schema korevault.reconciliation_reports).</summary>
public class CreditReconReport
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public DateTime ReportDate { get; set; } = DateTime.UtcNow;
    public string ReportType { get; set; } = "DAILY";
    public int TotalTransactionsScanned { get; set; }
    public int UncreditedTransactionsFound { get; set; }
    public int SuccessfulCredits { get; set; }
    public int FailedCredits { get; set; }
    public decimal TotalAmountProcessed { get; set; }
    public string? ReportData { get; set; }
    public bool SentToEmail { get; set; }
    public bool SentToDashboard { get; set; }
    public DateTime? SentAt { get; set; }
    public string Status { get; set; } = "GENERATED";
}
