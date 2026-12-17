namespace KoreNet.EdgeNode.Models;

public sealed record PaymentRail
{
    public required string Code { get; init; }
    public required string Name { get; init; }
    public required string Jurisdiction { get; init; }
    public required string Currency { get; init; }
    public required string RailType { get; init; }
    public required string SettlementSpeed { get; init; }
    public decimal? MaxTransactionLimit { get; init; }
    public bool RequiresSarbApproval { get; init; }
    public bool IsRtgs { get; init; }
    public List<string> SupportedMessageFormats { get; init; } = [];
}

public sealed record PaymentCorridor
{
    public required string CorridorId { get; init; }
    public required string SourceJurisdiction { get; init; }
    public required string DestinationJurisdiction { get; init; }
    public required string PreferredRail { get; init; }
    public List<string> FallbackRails { get; init; } = [];
    public required string EntryNodeRegion { get; init; }
    public required string ExitNodeRegion { get; init; }
    public required string ComplianceZone { get; init; }
    public bool RequiresCrossBorderApproval { get; init; } = true;
    public List<string> IntermediaryNodes { get; init; } = [];
    public decimal FeePercentage { get; init; }
    public string? SettlementCurrency { get; init; }
}

public sealed record RoutingDecision
{
    public required string TransactionId { get; init; }
    public required string SelectedCorridor { get; init; }
    public required string SelectedRail { get; init; }
    public required string EntryNode { get; init; }
    public required string ExitNode { get; init; }
    public required string SourceJurisdiction { get; init; }
    public required string DestinationJurisdiction { get; init; }
    public List<string> IntermediaryNodes { get; init; } = [];
    public required bool JurisdictionCompliant { get; init; }
    public required string Reason { get; init; }
    public required DateTimeOffset DecidedAt { get; init; }
    public decimal EstimatedFee { get; init; }
    public string? SettlementCurrency { get; init; }
}

public sealed record JurisdictionNode
{
    public required string NodeId { get; init; }
    public required string Region { get; init; }
    public required string Jurisdiction { get; init; }
    public required string ComplianceZone { get; init; }
    public required string Tier { get; init; }
    public List<string> SupportedRails { get; init; } = [];
    public List<string> SupportedCurrencies { get; init; } = [];
    public bool IsActive { get; init; } = true;
}

public sealed record RoutingTableEntry
{
    public required string SourceCountry { get; init; }
    public required string DestinationCountry { get; init; }
    public required string EntryNodeRegion { get; init; }
    public required string ExitNodeRegion { get; init; }
    public required string PreferredRail { get; init; }
    public required string CorridorId { get; init; }
}
