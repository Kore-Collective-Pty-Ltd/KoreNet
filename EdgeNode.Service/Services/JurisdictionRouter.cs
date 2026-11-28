using System.Collections.Frozen;
using KoreNet.EdgeNode.Configuration;
using KoreNet.EdgeNode.Models;
using Microsoft.Extensions.Options;

namespace KoreNet.EdgeNode.Services;

public interface IJurisdictionRouter
{
    Task<RoutingDecision> RouteTransactionAsync(TransactionRelayRequest request, CancellationToken ct = default);
    Task<RoutingDecision> RouteByCountriesAsync(string sourceCountry, string destinationCountry,
        string currency, decimal amount, string transactionId, CancellationToken ct = default);
    string ResolveJurisdiction(string swiftBic);
    IReadOnlyList<JurisdictionNode> GetNodesForJurisdiction(string jurisdiction);
    IReadOnlyList<RoutingTableEntry> GetRoutingTable();
}

public sealed class JurisdictionRouter : IJurisdictionRouter
{
    private readonly IPaymentRailRegistry _railRegistry;
    private readonly ICorridorManager _corridorManager;
    private readonly RoutingConfiguration _config;
    private readonly BankConfiguration _bank;
    private readonly ILogger<JurisdictionRouter> _logger;
    private readonly FrozenDictionary<string, JurisdictionConfig> _jurisdictions;
    private readonly FrozenDictionary<string, string> _bicPrefixToCountry;
    private readonly FrozenDictionary<string, List<JurisdictionNode>> _nodesByJurisdiction;

    public JurisdictionRouter(
        IPaymentRailRegistry railRegistry,
        ICorridorManager corridorManager,
        IOptions<RoutingConfiguration> routingConfig,
        IOptions<BankConfiguration> bankConfig,
        ILogger<JurisdictionRouter> logger)
    {
        _railRegistry = railRegistry;
        _corridorManager = corridorManager;
        _config = routingConfig.Value;
        _bank = bankConfig.Value;
        _logger = logger;

        _jurisdictions = BuildJurisdictions().ToFrozenDictionary();
        _bicPrefixToCountry = BuildBicPrefixMap().ToFrozenDictionary();
        _nodesByJurisdiction = BuildNodeMap().ToFrozenDictionary();

        logger.LogInformation(
            "JurisdictionRouter initialized: {JCount} jurisdictions, {NCount} node groups, enforce={Enforce}",
            _jurisdictions.Count, _nodesByJurisdiction.Count, _config.EnforceJurisdictionRouting);
    }

    public async Task<RoutingDecision> RouteTransactionAsync(TransactionRelayRequest request, CancellationToken ct = default)
    {
        var sourceCountry = ResolveJurisdiction(request.SourceBank);
        var destCountry = ResolveJurisdiction(request.DestinationBank);

        return await RouteByCountriesAsync(sourceCountry, destCountry,
            request.Currency, request.Amount, request.TransactionId, ct);
    }

    public async Task<RoutingDecision> RouteByCountriesAsync(string sourceCountry, string destinationCountry,
        string currency, decimal amount, string transactionId, CancellationToken ct = default)
    {
        RoutingDecision decision;
        var corridor = _corridorManager.GetCorridor(sourceCountry, destinationCountry);

        if (corridor is null)
        {
            _logger.LogWarning(
                "No corridor found for {Source} → {Dest}; routing blocked",
                sourceCountry, destinationCountry);

            decision = BuildFallbackDecision(sourceCountry, destinationCountry,
                currency, amount, transactionId);
        }
        else
        {
        var entryNode = ResolveEntryNode(sourceCountry, corridor);
        var exitNode = ResolveExitNode(destinationCountry, corridor);

        var jurisdictionCompliant = ValidateJurisdictionCompliance(
            sourceCountry, destinationCountry, entryNode, exitNode, corridor);
        var selectedRail = SelectRail(corridor, currency, amount);
        if (string.Equals(selectedRail, "UNROUTABLE", StringComparison.OrdinalIgnoreCase))
        {
            jurisdictionCompliant = false;
        }

        _logger.LogInformation(
            "Routing {TxId}: {Source} → {Dest} via {Rail} corridor={CorridorId} " +
            "entry={Entry} exit={Exit} compliant={Compliant}",
            transactionId, sourceCountry, destinationCountry,
            selectedRail, corridor.CorridorId, entryNode, exitNode, jurisdictionCompliant);

        decision = new RoutingDecision
        {
            TransactionId = transactionId,
            SelectedCorridor = corridor.CorridorId,
            SelectedRail = selectedRail,
            EntryNode = entryNode,
            ExitNode = exitNode,
            SourceJurisdiction = sourceCountry,
            DestinationJurisdiction = destinationCountry,
            IntermediaryNodes = corridor.IntermediaryNodes,
            JurisdictionCompliant = jurisdictionCompliant,
            Reason = jurisdictionCompliant
                ? $"Routed via {corridor.CorridorId} on {selectedRail}"
                : $"Jurisdiction mismatch: entry/exit nodes outside required regions",
            DecidedAt = DateTimeOffset.UtcNow,
            EstimatedFee = amount * corridor.FeePercentage / 100m,
            SettlementCurrency = corridor.SettlementCurrency
        };
        }

        // TRUTH-ADOPT: every routing resolution is recorded as a durable
        // outcome decision (the OutcomeDecisionLog). An identical
        // re-resolution replays cleanly; a conflicting route for the same
        // transaction is conflicting authority and fails closed — the
        // decision is marked non-compliant so neither the routing API nor
        // the transaction relay can act on it.
        if (!string.IsNullOrWhiteSpace(transactionId))
        {
            var verdict = await EdgeNodeTruthGuards.RecordRoutingDecisionAsync(decision, ct);
            if (!verdict.Allowed)
            {
                _logger.LogWarning(
                    "Routing decision for {TxId} denied by outcome-decision ledger: {Code} — {Detail}",
                    transactionId, verdict.Code, verdict.Detail);
                decision = decision with
                {
                    JurisdictionCompliant = false,
                    Reason = $"{decision.Reason} | blocked: outcome-decision — {verdict.Code}: {verdict.Detail}"
                };
            }
        }

        return decision;
    }

    public string ResolveJurisdiction(string swiftBic)
    {
        if (string.IsNullOrEmpty(swiftBic) || swiftBic.Length < 6)
            return "UNKNOWN";

        // SWIFT BIC country code is characters 5-6 (0-indexed: 4-5)
        var countryCode = swiftBic[4..6].ToUpperInvariant();

        return countryCode switch
        {
            "ZA" => "ZA",
            "GB" or "UK" => "GB",
            "US" => "US",
            "DE" or "FR" or "IT" or "ES" or "NL" or "BE" or "AT" or "IE" or "PT"
                or "FI" or "GR" or "LU" or "MT" or "CY" or "SK" or "SI" or "EE"
                or "LV" or "LT" or "HR" => "EU",
            "AE" => "AE",
            "SG" => "SG",
            "CN" or "HK" => "CN",
            "JP" => "JP",
            "AU" => "AU",
            "IN" => "IN",
            "BR" => "BR",
            "CH" => "CH",
            "CA" => "CA",
            "KR" => "KR",
            "MX" => "MX",
            "NG" or "KE" or "GH" or "TZ" or "UG" or "RW" or "ET" or "ZW"
                or "MZ" or "BW" or "NA" or "MU" or "SZ" or "LS" => "SADC",
            _ => countryCode
        };
    }

    public IReadOnlyList<JurisdictionNode> GetNodesForJurisdiction(string jurisdiction) =>
        _nodesByJurisdiction.TryGetValue(jurisdiction, out var nodes) ? nodes : [];

    public IReadOnlyList<RoutingTableEntry> GetRoutingTable()
    {
        var entries = new List<RoutingTableEntry>();
        foreach (var corridor in _corridorManager.GetAllCorridors())
        {
            entries.Add(new RoutingTableEntry
            {
                SourceCountry = corridor.SourceJurisdiction,
                DestinationCountry = corridor.DestinationJurisdiction,
                EntryNodeRegion = corridor.EntryNodeRegion,
                ExitNodeRegion = corridor.ExitNodeRegion,
                PreferredRail = corridor.PreferredRail,
                CorridorId = corridor.CorridorId
            });
        }
        return entries;
    }

    private string SelectRail(PaymentCorridor corridor, string currency, decimal amount)
    {
        var preferredRail = _railRegistry.GetRail(corridor.PreferredRail);
        if (preferredRail is not null && IsRailEligible(preferredRail, currency, amount, corridor))
        {
            return corridor.PreferredRail;
        }

        foreach (var fallback in corridor.FallbackRails)
        {
            var rail = _railRegistry.GetRail(fallback);
            if (rail is not null && IsRailEligible(rail, currency, amount, corridor))
                return fallback;
        }

        _logger.LogWarning(
            "No eligible verified rail for corridor {CorridorId}: source={Source}, destination={Destination}, currency={Currency}, amount={Amount}",
            corridor.CorridorId,
            corridor.SourceJurisdiction,
            corridor.DestinationJurisdiction,
            currency,
            amount);
        return "UNROUTABLE";
    }

    private bool IsRailEligible(
        PaymentRail rail,
        string currency,
        decimal amount,
        PaymentCorridor corridor)
    {
        if (rail.MaxTransactionLimit is not null && amount > rail.MaxTransactionLimit)
            return false;

        if (!string.Equals(rail.Currency, "MULTI", StringComparison.OrdinalIgnoreCase)
            && !string.Equals(rail.Currency, currency, StringComparison.OrdinalIgnoreCase))
            return false;

        if (rail.Code == "SWIFT_GPI")
        {
            _logger.LogWarning(
                "SWIFT_GPI is transport metadata only for corridor {CorridorId}; external bank/SWIFT entitlement and receipt are required",
                corridor.CorridorId);
            return false;
        }

        var sourceJurisdiction = _jurisdictions.GetValueOrDefault(corridor.SourceJurisdiction);
        var destinationJurisdiction = _jurisdictions.GetValueOrDefault(corridor.DestinationJurisdiction);
        if (sourceJurisdiction is not null
            && !sourceJurisdiction.SupportedRails.Contains(rail.Code, StringComparer.OrdinalIgnoreCase))
            return false;
        if (destinationJurisdiction is not null
            && !destinationJurisdiction.SupportedRails.Contains(rail.Code, StringComparer.OrdinalIgnoreCase))
            return false;

        return true;
    }

    private string ResolveEntryNode(string sourceCountry, PaymentCorridor corridor)
    {
        if (!_config.EnforceJurisdictionRouting)
            return corridor.EntryNodeRegion;

        var jurisdiction = _jurisdictions.GetValueOrDefault(sourceCountry);
        if (jurisdiction is not null)
            return jurisdiction.PrimaryRegion;

        return corridor.EntryNodeRegion;
    }

    private string ResolveExitNode(string destinationCountry, PaymentCorridor corridor)
    {
        if (!_config.EnforceJurisdictionRouting)
            return corridor.ExitNodeRegion;

        var jurisdiction = _jurisdictions.GetValueOrDefault(destinationCountry);
        if (jurisdiction is not null)
            return jurisdiction.PrimaryRegion;

        return corridor.ExitNodeRegion;
    }

    private bool ValidateJurisdictionCompliance(
        string sourceCountry, string destinationCountry,
        string entryNode, string exitNode, PaymentCorridor corridor)
    {
        if (!_config.EnforceJurisdictionRouting)
            return true;

        var sourceJurisdiction = _jurisdictions.GetValueOrDefault(sourceCountry);
        var destJurisdiction = _jurisdictions.GetValueOrDefault(destinationCountry);

        // Entry node must be in the source jurisdiction's region
        if (sourceJurisdiction is not null)
        {
            var validEntryRegions = new List<string> { sourceJurisdiction.PrimaryRegion };
            validEntryRegions.AddRange(sourceJurisdiction.FallbackRegions);

            if (!validEntryRegions.Contains(entryNode))
            {
                _logger.LogWarning(
                    "Entry node {Entry} not in source jurisdiction {Source} regions: {Regions}",
                    entryNode, sourceCountry, string.Join(", ", validEntryRegions));
                return false;
            }
        }

        // Exit node must be in the destination jurisdiction's region
        if (destJurisdiction is not null)
        {
            var validExitRegions = new List<string> { destJurisdiction.PrimaryRegion };
            validExitRegions.AddRange(destJurisdiction.FallbackRegions);

            if (!validExitRegions.Contains(exitNode))
            {
                _logger.LogWarning(
                    "Exit node {Exit} not in destination jurisdiction {Dest} regions: {Regions}",
                    exitNode, destinationCountry, string.Join(", ", validExitRegions));
                return false;
            }
        }

        // Intermediary hops check
        if (corridor.IntermediaryNodes.Count > _config.MaxIntermediaryHops)
        {
            _logger.LogWarning("Corridor {Corridor} exceeds max intermediary hops ({Count} > {Max})",
                corridor.CorridorId, corridor.IntermediaryNodes.Count, _config.MaxIntermediaryHops);
            return false;
        }

        return true;
    }

    private RoutingDecision BuildFallbackDecision(
        string sourceCountry, string destinationCountry,
        string currency, decimal amount, string transactionId)
    {
        var sourceJurisdiction = _jurisdictions.GetValueOrDefault(sourceCountry);
        var destJurisdiction = _jurisdictions.GetValueOrDefault(destinationCountry);

        return new RoutingDecision
        {
            TransactionId = transactionId,
            SelectedCorridor = $"FALLBACK-{sourceCountry}-{destinationCountry}",
            SelectedRail = "UNROUTABLE",
            EntryNode = sourceJurisdiction?.PrimaryRegion ?? "southafricanorth",
            ExitNode = destJurisdiction?.PrimaryRegion ?? "southafricanorth",
            SourceJurisdiction = sourceCountry,
            DestinationJurisdiction = destinationCountry,
            JurisdictionCompliant = false,
            Reason = $"No verified corridor or eligible local rail for {sourceCountry} → {destinationCountry}; routing blocked",
            DecidedAt = DateTimeOffset.UtcNow,
            EstimatedFee = amount * 0.50m / 100m,
            SettlementCurrency = _config.DefaultSettlementCurrency
        };
    }

    private Dictionary<string, JurisdictionConfig> BuildJurisdictions()
    {
        var j = new Dictionary<string, JurisdictionConfig>(_config.Jurisdictions);

        j.TryAdd("ZA", new JurisdictionConfig
        {
            CountryCode = "ZA", Name = "South Africa", ComplianceZone = "SARB",
            PrimaryRegion = "southafricanorth", FallbackRegions = ["southafricawest"],
            Regulator = "SARB",
            SupportedRails = ["SAMOS", "SIRESS", "EFT_ZA", "RTC_ZA", "SWIFT_GPI"],
            LocalCurrencies = ["ZAR"],
            SwiftBicPrefixes = ["ABSAZAJJ", "FIRNZAJJ", "NEDSZAJJ", "SBZAZAJJ", "LOYDGB21", "CABORJ1"]
        });

        j.TryAdd("EU", new JurisdictionConfig
        {
            CountryCode = "EU", Name = "European Union", ComplianceZone = "ECB",
            PrimaryRegion = "westeurope", FallbackRegions = ["northeurope", "francecentral", "germanywestcentral"],
            Regulator = "ECB",
            SupportedRails = ["TARGET2", "SEPA_CT", "SEPA_INST", "SWIFT_GPI"],
            LocalCurrencies = ["EUR"],
            SwiftBicPrefixes = []
        });

        j.TryAdd("GB", new JurisdictionConfig
        {
            CountryCode = "GB", Name = "United Kingdom", ComplianceZone = "FCA",
            PrimaryRegion = "uksouth", FallbackRegions = ["ukwest"],
            Regulator = "FCA",
            SupportedRails = ["CHAPS", "FASTER_PAYMENTS", "BACS", "SWIFT_GPI"],
            LocalCurrencies = ["GBP"],
            SwiftBicPrefixes = []
        });

        j.TryAdd("US", new JurisdictionConfig
        {
            CountryCode = "US", Name = "United States", ComplianceZone = "FED",
            PrimaryRegion = "eastus", FallbackRegions = ["eastus2", "westus2", "centralus"],
            Regulator = "FED",
            SupportedRails = ["FEDWIRE", "CHIPS", "ACH_US", "FEDNOW", "SWIFT_GPI"],
            LocalCurrencies = ["USD"],
            SwiftBicPrefixes = []
        });

        j.TryAdd("AE", new JurisdictionConfig
        {
            CountryCode = "AE", Name = "United Arab Emirates", ComplianceZone = "CBUAE",
            PrimaryRegion = "uaenorth", FallbackRegions = ["uaecentral"],
            Regulator = "CBUAE",
            SupportedRails = ["UAEFTS", "SWIFT_GPI"],
            LocalCurrencies = ["AED"],
            SwiftBicPrefixes = []
        });

        j.TryAdd("SG", new JurisdictionConfig
        {
            CountryCode = "SG", Name = "Singapore", ComplianceZone = "MAS",
            PrimaryRegion = "southeastasia", FallbackRegions = [],
            Regulator = "MAS",
            SupportedRails = ["MEPS_PLUS", "SWIFT_GPI"],
            LocalCurrencies = ["SGD"],
            SwiftBicPrefixes = []
        });

        j.TryAdd("CN", new JurisdictionConfig
        {
            CountryCode = "CN", Name = "China", ComplianceZone = "PBoC",
            PrimaryRegion = "eastasia", FallbackRegions = ["chinaeast2", "chinanorth2"],
            Regulator = "PBoC",
            SupportedRails = ["CNAPS", "CIPS", "SWIFT_GPI"],
            LocalCurrencies = ["CNY"],
            SwiftBicPrefixes = []
        });

        j.TryAdd("JP", new JurisdictionConfig
        {
            CountryCode = "JP", Name = "Japan", ComplianceZone = "BOJ",
            PrimaryRegion = "japaneast", FallbackRegions = ["japanwest"],
            Regulator = "BOJ",
            SupportedRails = ["BOJ_NET", "SWIFT_GPI"],
            LocalCurrencies = ["JPY"],
            SwiftBicPrefixes = []
        });

        j.TryAdd("AU", new JurisdictionConfig
        {
            CountryCode = "AU", Name = "Australia", ComplianceZone = "RBA",
            PrimaryRegion = "australiaeast", FallbackRegions = ["australiasoutheast"],
            Regulator = "RBA",
            SupportedRails = ["RITS", "NPP_AU", "SWIFT_GPI"],
            LocalCurrencies = ["AUD"],
            SwiftBicPrefixes = []
        });

        j.TryAdd("SADC", new JurisdictionConfig
        {
            CountryCode = "SADC", Name = "Southern African Development Community",
            ComplianceZone = "SARB", PrimaryRegion = "southafricanorth",
            FallbackRegions = ["southafricawest"],
            Regulator = "SARB",
            SupportedRails = ["SIRESS", "SWIFT_GPI"],
            LocalCurrencies = ["ZAR", "BWP", "NAD", "MZN", "ZWL"],
            SwiftBicPrefixes = []
        });

        return j;
    }

    private Dictionary<string, string> BuildBicPrefixMap()
    {
        var map = new Dictionary<string, string>();
        foreach (var (code, jurisdiction) in _jurisdictions)
        {
            foreach (var prefix in jurisdiction.SwiftBicPrefixes)
                map[prefix] = code;
        }
        return map;
    }

    private Dictionary<string, List<JurisdictionNode>> BuildNodeMap()
    {
        var map = new Dictionary<string, List<JurisdictionNode>>();

        foreach (var (code, jurisdiction) in _jurisdictions)
        {
            var nodes = new List<JurisdictionNode>
            {
                new()
                {
                    NodeId = $"node-{jurisdiction.PrimaryRegion}-primary",
                    Region = jurisdiction.PrimaryRegion,
                    Jurisdiction = code,
                    ComplianceZone = jurisdiction.ComplianceZone,
                    Tier = "premium",
                    SupportedRails = jurisdiction.SupportedRails,
                    SupportedCurrencies = jurisdiction.LocalCurrencies
                }
            };

            foreach (var fallbackRegion in jurisdiction.FallbackRegions)
            {
                nodes.Add(new JurisdictionNode
                {
                    NodeId = $"node-{fallbackRegion}-fallback",
                    Region = fallbackRegion,
                    Jurisdiction = code,
                    ComplianceZone = jurisdiction.ComplianceZone,
                    Tier = "standard",
                    SupportedRails = jurisdiction.SupportedRails,
                    SupportedCurrencies = jurisdiction.LocalCurrencies
                });
            }

            map[code] = nodes;
        }

        return map;
    }
}
