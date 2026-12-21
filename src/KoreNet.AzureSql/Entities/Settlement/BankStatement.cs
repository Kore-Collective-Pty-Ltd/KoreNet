namespace KoreNet.AzureSql.Entities.Settlement;

/// <summary>
/// A statement as issued by a bank. The evidence base for reconciliation:
/// a ledger position is only corroborated when it matches a row that
/// originated in bank-issued bytes.
/// </summary>
public sealed class BankStatement
{
    public long StatementPk { get; set; }

    public string BankBic { get; set; } = null!;

    /// <summary>The bank's own statement identifier. Unique per BIC.</summary>
    public string StatementId { get; set; } = null!;

    public string AccountIdentifier { get; set; } = null!;
    public string? AccountName { get; set; }
    public string Currency { get; set; } = null!;

    public decimal OpeningBalance { get; set; }
    public decimal ClosingBalance { get; set; }
    public decimal CreditTotal { get; set; }
    public decimal DebitTotal { get; set; }
    public int EntryCount { get; set; }

    /// <summary>
    /// The bank's own arithmetic check: opening + credits - debits = closing.
    /// Stored rather than recomputed so an unbalanced statement stays visible
    /// instead of being quietly ingested.
    /// </summary>
    public bool Balanced { get; set; }

    public DateOnly? StatementDate { get; set; }
    public DateTimeOffset? PeriodFrom { get; set; }
    public DateTimeOffset? PeriodTo { get; set; }

    public string SourceChannel { get; set; } = null!;
    public string SourceFormat { get; set; } = null!;
    public string SourceFileName { get; set; } = null!;

    /// <summary>SHA-256 of the raw file, so a row always traces back to bank-issued bytes.</summary>
    public string SourceSha256 { get; set; } = null!;

    public DateTimeOffset CollectedAt { get; set; }
    public DateTimeOffset IngestedAt { get; set; }
    public string? CorrelationId { get; set; }

    public ICollection<BankStatementEntry> Entries { get; set; } = new List<BankStatementEntry>();
}
