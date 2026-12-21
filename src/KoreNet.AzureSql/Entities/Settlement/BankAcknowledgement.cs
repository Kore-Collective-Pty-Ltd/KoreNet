namespace KoreNet.AzureSql.Entities.Settlement;

/// <summary>
/// An acknowledgement issued by a bank or rail. Externally sourced evidence.
/// </summary>
/// <remarks>
/// <para>
/// Every row must carry the SHA-256 of the message it came from and name the
/// channel that delivered it. <c>public.bankserv_settlement_confirmations</c>
/// holds 234 rows that look like acknowledgements but were written by internal
/// processes (<c>sa-historical-ingestion</c>, <c>gbcc-directive-executor</c>),
/// not by BankServ. Requiring source bytes makes that distinction structural.
/// </para>
/// <para>
/// <c>IsInternallyGenerated</c> exists so such records can be migrated honestly
/// rather than discarded or quietly promoted. An internally generated
/// acknowledgement never satisfies the settlement finality constraint.
/// </para>
/// </remarks>
public sealed class BankAcknowledgement
{
    public long AcknowledgementPk { get; set; }

    public string BankBic { get; set; } = null!;

    /// <summary>The reference the BANK issued. Externally assigned, never ours.</summary>
    public string BankReference { get; set; } = null!;

    /// <summary>pain.002, camt.054, MT900/910, pacs.002, or the rail's own form.</summary>
    public string MessageType { get; set; } = null!;

    public string Status { get; set; } = null!;
    public string? ReasonCode { get; set; }

    public decimal? AcknowledgedAmount { get; set; }
    public string? Currency { get; set; }

    /// <summary>SHA-256 of the raw message. Required — evidence without bytes is an assertion.</summary>
    public string SourceSha256 { get; set; } = null!;

    /// <summary>How it arrived: SFTP, EBICS, API, SWIFT.</summary>
    public string SourceChannel { get; set; } = null!;

    public string? SourceFileName { get; set; }

    /// <summary>
    /// True when the row was produced inside KoreNet rather than received from a
    /// bank. Such a row can never satisfy the finality constraint.
    /// </summary>
    public bool IsInternallyGenerated { get; set; }

    public string? Uetr { get; set; }
    public string? EndToEndId { get; set; }
    public string CorrelationId { get; set; } = null!;

    public DateTimeOffset ReceivedAt { get; set; }
    public DateTimeOffset? BankTimestamp { get; set; }
}
