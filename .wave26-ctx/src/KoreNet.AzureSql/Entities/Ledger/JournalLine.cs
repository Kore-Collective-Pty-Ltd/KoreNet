namespace KoreNet.AzureSql.Entities.Ledger;

/// <summary>One side of a posting. Amount is always positive; direction carries the sign.</summary>
public sealed class JournalLine
{
    public long LinePk { get; set; }
    public long EntryPk { get; set; }
    public long AccountPk { get; set; }

    /// <summary>DEBIT or CREDIT.</summary>
    public string Direction { get; set; } = null!;

    public decimal Amount { get; set; }
    public string Currency { get; set; } = null!;
    public int LineNumber { get; set; }
    public string? Narrative { get; set; }

    public JournalEntry Entry { get; set; } = null!;
    public LedgerAccount Account { get; set; } = null!;
}

/// <summary>Posting direction.</summary>
public static class EntryDirection
{
    public const string Debit = "DEBIT";
    public const string Credit = "CREDIT";
}
