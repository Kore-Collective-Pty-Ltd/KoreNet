namespace Fabric.Data.Data.Models;

/// <summary>
/// EF Core persistence entities for the KoreCardOrchestrator module — migrated
/// from KoreCardOrchestrator.Module's private Azure PostgreSQL schema
/// (<c>KoreCardOrchestrator.Module.Data.CardOrchestratorDbContext</c>) into the
/// shared Fabric store.
///
/// Class names carry the <c>CardOrchestrator</c> prefix because the shared
/// <c>Fabric.Data.Data.Models</c> namespace already contains card-domain types
/// (<c>CardRecord</c>, <c>CardTransaction</c>, <c>CardVaultPairing</c>) and
/// sibling card modules converge on this context.
/// </summary>
public sealed class CardOrchestratorCardEntity
{
    public string Id { get; set; } = string.Empty;
    public string UserId { get; set; } = string.Empty;
    public string MaskedPan { get; set; } = string.Empty;
    public string CardType { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string Currency { get; set; } = string.Empty;
    public DateTime IssuedAt { get; set; }
    public DateTime ExpiresAt { get; set; }
    public decimal DailyLimit { get; set; }
    public decimal MonthlyLimit { get; set; }
    public decimal TransactionLimit { get; set; }
    public int MaxTransactionsPerDay { get; set; }
    public bool OnlineEnabled { get; set; }
    public bool InternationalEnabled { get; set; }
    public bool ContactlessEnabled { get; set; }
    /// <summary>JSON document — was Postgres <c>jsonb</c>, now nvarchar(max).</summary>
    public string MetadataJson { get; set; } = "{}";
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Persistent card-transaction record for the KoreCardOrchestrator module.
/// Prefixed with <c>CardOrchestrator</c> — <c>Fabric.Data.Data.Models.CardTransaction</c>
/// already exists in the shared model.
/// </summary>
public sealed class CardOrchestratorCardTransactionEntity
{
    public string Id { get; set; } = string.Empty;
    public string CardId { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public string TransactionType { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string MerchantName { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string? AuthCode { get; set; }
    public string? DeclineReason { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    // Navigation property
    public CardOrchestratorCardEntity? Card { get; set; }
}
