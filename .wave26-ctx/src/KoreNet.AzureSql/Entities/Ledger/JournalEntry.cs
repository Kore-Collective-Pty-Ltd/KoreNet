namespace KoreNet.AzureSql.Entities.Ledger;

/// <summary>A balanced set of journal lines, posted as one atomic fact.</summary>
public sealed class JournalEntry
{
    public long EntryPk { get; set; }

    /// <summary>Natural key, unique. Makes a replayed post a no-op rather than a duplicate.</summary>
    public string EntryReference { get; set; } = null!;

    public string EntryType { get; set; } = null!;
    public string Currency { get; set; } = null!;

    /// <summary>Declared totals. A database constraint requires them to be equal and positive.</summary>
    public decimal DebitTotal { get; set; }

    public decimal CreditTotal { get; set; }
    public int LineCount { get; set; }

    public DateTimeOffset OccurredAt { get; set; }

    /// <summary>
    /// Null until the entry balances and is committed. An unposted entry
    /// contributes nothing to any balance.
    /// </summary>
    public DateTimeOffset? PostedAt { get; set; }

    public string? Narrative { get; set; }

    // The six mandatory identifiers (§7.1). Not interchangeable.

    /// <summary>Platform-wide subject identity, assigned by KoreNet.</summary>
    public string? KoreId { get; set; }

    /// <summary>One end-to-end payment. UUIDv4, immutable, propagated unchanged.</summary>
    public string? Uetr { get; set; }

    /// <summary>One logical operation across services and events, assigned at the boundary.</summary>
    public string CorrelationId { get; set; } = null!;

    /// <summary>The counterparty-visible reference KoreNet emitted.</summary>
    public string? ExternalReference { get; set; }

    /// <summary>
    /// The reference the BANK returned. Externally assigned — null until the bank
    /// supplies it, and never back-filled from an internal value.
    /// </summary>
    public string? BankReference { get; set; }

    /// <summary>
    /// The reference a rail, scheme or PSP returned. Externally assigned, same rule
    /// as <see cref="BankReference"/>.
    /// </summary>
    public string? ProviderReference { get; set; }

    public ICollection<JournalLine> Lines { get; set; } = new List<JournalLine>();
}
