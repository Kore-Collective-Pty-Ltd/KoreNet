namespace KoreNet.Ksscp.Domain;

/// <summary>
/// Spec §37 — the canonical transaction identity correlating every identifier a
/// payment acquires across rails, ledgers and transports.
/// </summary>
public sealed record CanonicalTransactionIdentity
{
    public required string KoreId { get; init; }
    public string? Uetr { get; init; }
    public string? CorrelationId { get; init; }
    public string? ExternalReference { get; init; }
    public string? EndToEndId { get; init; }
    public string? InstructionId { get; init; }
    public string? TransactionId { get; init; }
    public string? ClearingReference { get; init; }
    public string? SettlementReference { get; init; }
    public string? RtgsReference { get; init; }
    public string? CoreJournalId { get; init; }
    public string? PostingId { get; init; }
    public string? ShadowLedgerId { get; init; }
    public string? CommonLedgerId { get; init; }
    public string? NostroLedgerId { get; init; }
    public string? VaultTransactionId { get; init; }
    public string? DltTransactionId { get; init; }
    public string? ServiceBusMessageId { get; init; }
    public string? EventGridEventId { get; init; }
    public string? EventHubOffset { get; init; }
    public string? LogicAppRunId { get; init; }

    /// <summary>All identifiers this identity is known by — for correlation indexing.</summary>
    public IEnumerable<(string Field, string Value)> AllIds()
    {
        var map = new (string Field, string? Value)[]
        {
            ("koreId", KoreId), ("uetr", Uetr), ("correlationId", CorrelationId),
            ("externalReference", ExternalReference), ("endToEndId", EndToEndId),
            ("instructionId", InstructionId), ("transactionId", TransactionId),
            ("clearingReference", ClearingReference), ("settlementReference", SettlementReference),
            ("rtgsReference", RtgsReference), ("coreJournalId", CoreJournalId),
            ("postingId", PostingId), ("shadowLedgerId", ShadowLedgerId),
            ("commonLedgerId", CommonLedgerId), ("nostroLedgerId", NostroLedgerId),
            ("vaultTransactionId", VaultTransactionId), ("dltTransactionId", DltTransactionId),
            ("serviceBusMessageId", ServiceBusMessageId), ("eventGridEventId", EventGridEventId),
            ("eventHubOffset", EventHubOffset), ("logicAppRunId", LogicAppRunId)
        };
        foreach (var (field, value) in map)
            if (value is not null)
                yield return (field, value);
    }
}
