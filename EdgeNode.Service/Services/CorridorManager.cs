using System.Collections.Frozen;
using KoreNet.EdgeNode.Configuration;
using KoreNet.EdgeNode.Models;
using Microsoft.Extensions.Options;

namespace KoreNet.EdgeNode.Services;

public interface ICorridorManager
{
    PaymentCorridor? GetCorridor(string sourceCountry, string destinationCountry);
    IReadOnlyList<PaymentCorridor> GetCorridorsFromJurisdiction(string jurisdiction);
    IReadOnlyList<PaymentCorridor> GetCorridorsToJurisdiction(string jurisdiction);
    IReadOnlyList<PaymentCorridor> GetAllCorridors();
    bool IsCorridorActive(string sourceCountry, string destinationCountry);
}

public sealed class CorridorManager : ICorridorManager
{
    private readonly FrozenDictionary<string, PaymentCorridor> _corridors;
    private readonly ILogger<CorridorManager> _logger;

    public CorridorManager(
        IPaymentRailRegistry railRegistry,
        IOptions<RoutingConfiguration> config,
        ILogger<CorridorManager> logger)
    {
        _logger = logger;

        var corridors = BuildDefaultCorridors();

        foreach (var cc in config.Value.Corridors)
        {
            var key = $"{cc.SourceCountry}:{cc.DestinationCountry}";
            var jSource = config.Value.Jurisdictions.GetValueOrDefault(cc.SourceCountry);
            var jDest = config.Value.Jurisdictions.GetValueOrDefault(cc.DestinationCountry);

            corridors[key] = new PaymentCorridor
            {
                CorridorId = $"COR-{cc.SourceCountry}-{cc.DestinationCountry}",
                SourceJurisdiction = cc.SourceCountry,
                DestinationJurisdiction = cc.DestinationCountry,
                PreferredRail = cc.PreferredRail,
                FallbackRails = cc.FallbackRails,
                EntryNodeRegion = jSource?.PrimaryRegion ?? "southafricanorth",
                ExitNodeRegion = jDest?.PrimaryRegion ?? "southafricanorth",
                ComplianceZone = jSource?.ComplianceZone ?? "GENERIC",
                RequiresCrossBorderApproval = cc.SourceCountry != cc.DestinationCountry,
                FeePercentage = cc.FeePercentage,
                SettlementCurrency = cc.SettlementCurrency
            };
        }

        _corridors = corridors.ToFrozenDictionary();

        logger.LogInformation("CorridorManager initialized with {Count} payment corridors", _corridors.Count);
    }

    public PaymentCorridor? GetCorridor(string sourceCountry, string destinationCountry)
    {
        var key = $"{sourceCountry}:{destinationCountry}";
        return _corridors.TryGetValue(key, out var c) ? c : null;
    }

    public IReadOnlyList<PaymentCorridor> GetCorridorsFromJurisdiction(string jurisdiction) =>
        _corridors.Values.Where(c => c.SourceJurisdiction == jurisdiction).ToList();

    public IReadOnlyList<PaymentCorridor> GetCorridorsToJurisdiction(string jurisdiction) =>
        _corridors.Values.Where(c => c.DestinationJurisdiction == jurisdiction).ToList();

    public IReadOnlyList<PaymentCorridor> GetAllCorridors() => _corridors.Values.ToList();

    public bool IsCorridorActive(string sourceCountry, string destinationCountry) =>
        _corridors.ContainsKey($"{sourceCountry}:{destinationCountry}");

    private static Dictionary<string, PaymentCorridor> BuildDefaultCorridors()
    {
        var corridors = new Dictionary<string, PaymentCorridor>();

        // South Africa domestic
        AddCorridor(corridors, "ZA", "ZA", "SAMOS", ["RTC_ZA", "EFT_ZA"],
            "southafricanorth", "southafricanorth", "SARB", false, 0.0m, "ZAR");

        // South Africa ↔ SADC
        AddCorridor(corridors, "ZA", "SADC", "SIRESS", ["SWIFT_GPI"],
            "southafricanorth", "southafricanorth", "SARB", true, 0.15m, "ZAR");
        AddCorridor(corridors, "SADC", "ZA", "SIRESS", ["SWIFT_GPI"],
            "southafricanorth", "southafricanorth", "SARB", true, 0.15m, "ZAR");

        // South Africa ↔ EU
        AddCorridor(corridors, "ZA", "EU", "SWIFT_GPI", ["TARGET2"],
            "southafricanorth", "westeurope", "SARB", true, 0.25m, "EUR",
            ["uksouth"]);
        AddCorridor(corridors, "EU", "ZA", "SWIFT_GPI", ["TARGET2"],
            "westeurope", "southafricanorth", "ECB", true, 0.25m, "EUR",
            ["uksouth"]);

        // South Africa ↔ UK
        AddCorridor(corridors, "ZA", "GB", "SWIFT_GPI", ["CHAPS"],
            "southafricanorth", "uksouth", "SARB", true, 0.20m, "GBP");
        AddCorridor(corridors, "GB", "ZA", "SWIFT_GPI", ["CHAPS"],
            "uksouth", "southafricanorth", "FCA", true, 0.20m, "GBP");

        // South Africa ↔ US
        AddCorridor(corridors, "ZA", "US", "SWIFT_GPI", ["FEDWIRE", "CHIPS"],
            "southafricanorth", "eastus", "SARB", true, 0.30m, "USD",
            ["westeurope"]);
        AddCorridor(corridors, "US", "ZA", "SWIFT_GPI", ["FEDWIRE", "CHIPS"],
            "eastus", "southafricanorth", "FED", true, 0.30m, "USD",
            ["westeurope"]);

        // South Africa ↔ UAE
        AddCorridor(corridors, "ZA", "AE", "SWIFT_GPI", ["UAEFTS"],
            "southafricanorth", "uaenorth", "SARB", true, 0.20m, "USD");
        AddCorridor(corridors, "AE", "ZA", "SWIFT_GPI", ["UAEFTS"],
            "uaenorth", "southafricanorth", "CBUAE", true, 0.20m, "USD");

        // South Africa ↔ Singapore
        AddCorridor(corridors, "ZA", "SG", "SWIFT_GPI", ["MEPS_PLUS"],
            "southafricanorth", "southeastasia", "SARB", true, 0.25m, "USD");
        AddCorridor(corridors, "SG", "ZA", "SWIFT_GPI", ["MEPS_PLUS"],
            "southeastasia", "southafricanorth", "MAS", true, 0.25m, "USD");

        // South Africa ↔ China
        AddCorridor(corridors, "ZA", "CN", "CIPS", ["SWIFT_GPI"],
            "southafricanorth", "eastasia", "SARB", true, 0.35m, "CNY",
            ["southeastasia"]);
        AddCorridor(corridors, "CN", "ZA", "CIPS", ["SWIFT_GPI"],
            "eastasia", "southafricanorth", "PBoC", true, 0.35m, "CNY",
            ["southeastasia"]);

        // South Africa ↔ Japan
        AddCorridor(corridors, "ZA", "JP", "SWIFT_GPI", ["BOJ_NET"],
            "southafricanorth", "japaneast", "SARB", true, 0.30m, "USD",
            ["southeastasia"]);
        AddCorridor(corridors, "JP", "ZA", "SWIFT_GPI", ["BOJ_NET"],
            "japaneast", "southafricanorth", "BOJ", true, 0.30m, "USD",
            ["southeastasia"]);

        // South Africa ↔ Australia
        AddCorridor(corridors, "ZA", "AU", "SWIFT_GPI", ["RITS", "NPP_AU"],
            "southafricanorth", "australiaeast", "SARB", true, 0.25m, "USD",
            ["southeastasia"]);
        AddCorridor(corridors, "AU", "ZA", "SWIFT_GPI", ["RITS", "NPP_AU"],
            "australiaeast", "southafricanorth", "RBA", true, 0.25m, "USD",
            ["southeastasia"]);

        // EU domestic
        AddCorridor(corridors, "EU", "EU", "TARGET2", ["SEPA_INST", "SEPA_CT"],
            "westeurope", "westeurope", "ECB", false, 0.05m, "EUR");

        // UK domestic
        AddCorridor(corridors, "GB", "GB", "CHAPS", ["FASTER_PAYMENTS", "BACS"],
            "uksouth", "uksouth", "FCA", false, 0.02m, "GBP");

        // US domestic
        AddCorridor(corridors, "US", "US", "FEDWIRE", ["FEDNOW", "ACH_US"],
            "eastus", "eastus", "FED", false, 0.01m, "USD");

        // EU ↔ US
        AddCorridor(corridors, "EU", "US", "SWIFT_GPI", ["FEDWIRE"],
            "westeurope", "eastus", "ECB", true, 0.20m, "USD");
        AddCorridor(corridors, "US", "EU", "SWIFT_GPI", ["TARGET2"],
            "eastus", "westeurope", "FED", true, 0.20m, "EUR");

        // EU ↔ UK
        AddCorridor(corridors, "EU", "GB", "SWIFT_GPI", ["CHAPS"],
            "westeurope", "uksouth", "ECB", true, 0.10m, "EUR");
        AddCorridor(corridors, "GB", "EU", "SWIFT_GPI", ["TARGET2"],
            "uksouth", "westeurope", "FCA", true, 0.10m, "GBP");

        // US ↔ UK
        AddCorridor(corridors, "US", "GB", "SWIFT_GPI", ["CHAPS"],
            "eastus", "uksouth", "FED", true, 0.15m, "USD");
        AddCorridor(corridors, "GB", "US", "SWIFT_GPI", ["FEDWIRE"],
            "uksouth", "eastus", "FCA", true, 0.15m, "GBP");

        return corridors;
    }

    private static void AddCorridor(
        Dictionary<string, PaymentCorridor> dict,
        string source, string dest, string rail, List<string> fallbacks,
        string entryRegion, string exitRegion, string complianceZone,
        bool crossBorderApproval, decimal fee, string settlementCurrency,
        List<string>? intermediaries = null)
    {
        var key = $"{source}:{dest}";
        dict[key] = new PaymentCorridor
        {
            CorridorId = $"COR-{source}-{dest}",
            SourceJurisdiction = source,
            DestinationJurisdiction = dest,
            PreferredRail = rail,
            FallbackRails = fallbacks,
            EntryNodeRegion = entryRegion,
            ExitNodeRegion = exitRegion,
            ComplianceZone = complianceZone,
            RequiresCrossBorderApproval = crossBorderApproval,
            IntermediaryNodes = intermediaries ?? [],
            FeePercentage = fee,
            SettlementCurrency = settlementCurrency
        };
    }
}
