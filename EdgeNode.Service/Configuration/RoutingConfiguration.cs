namespace KoreNet.EdgeNode.Configuration;

public sealed class RoutingConfiguration
{
    public bool EnforceJurisdictionRouting { get; init; } = true;
    public bool AllowTransitNodes { get; init; } = true;
    public int MaxIntermediaryHops { get; init; } = 3;
    public string DefaultSettlementCurrency { get; init; } = "USD";
    public Dictionary<string, JurisdictionConfig> Jurisdictions { get; init; } = new();
    public List<CorridorConfig> Corridors { get; init; } = [];
    public List<RailConfig> Rails { get; init; } = [];
}

public sealed class JurisdictionConfig
{
    public required string CountryCode { get; init; }
    public required string Name { get; init; }
    public required string ComplianceZone { get; init; }
    public required string PrimaryRegion { get; init; }
    public List<string> FallbackRegions { get; init; } = [];
    public required string Regulator { get; init; }
    public List<string> SupportedRails { get; init; } = [];
    public List<string> LocalCurrencies { get; init; } = [];
    public List<string> SwiftBicPrefixes { get; init; } = [];
}

public sealed class CorridorConfig
{
    public required string SourceCountry { get; init; }
    public required string DestinationCountry { get; init; }
    public required string PreferredRail { get; init; }
    public List<string> FallbackRails { get; init; } = [];
    public decimal FeePercentage { get; init; }
    public string? SettlementCurrency { get; init; }
}

public sealed class RailConfig
{
    public required string Code { get; init; }
    public required string Name { get; init; }
    public required string Jurisdiction { get; init; }
    public required string Currency { get; init; }
    public required string RailType { get; init; }
    public required string SettlementSpeed { get; init; }
    public decimal MaxTransactionLimit { get; init; }
    public bool RequiresRegulatorApproval { get; init; }
    public bool IsRtgs { get; init; }
    public List<string> SupportedFormats { get; init; } = [];
}
