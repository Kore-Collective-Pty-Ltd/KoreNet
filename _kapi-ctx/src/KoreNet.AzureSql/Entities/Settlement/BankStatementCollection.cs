namespace KoreNet.AzureSql.Entities.Settlement;

/// <summary>
/// One attempt to collect statements from a bank channel, logged whether or not
/// it found anything.
/// </summary>
/// <remarks>
/// "The bank published no statement" is a fact worth recording. Without this
/// table an absent statement is indistinguishable from a collector that never
/// ran, and silence gets read as success.
/// </remarks>
public sealed class BankStatementCollection
{
    public long CollectionPk { get; set; }

    public string BankBic { get; set; } = null!;
    public string? AccountIdentifier { get; set; }
    public string SourceChannel { get; set; } = null!;

    public DateTimeOffset AttemptedAt { get; set; }

    /// <summary>
    /// INGESTED, NO_STATEMENT, UNBALANCED, PARSE_FAILED, TRANSPORT_FAILED or NOT_CONFIGURED.
    /// </summary>
    public string Outcome { get; set; } = null!;

    public int FilesFound { get; set; }
    public int StatementsIngested { get; set; }
    public string? Detail { get; set; }
    public string? CorrelationId { get; set; }
}
