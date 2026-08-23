using Microsoft.Extensions.Configuration;

namespace CardManagementPortal.Module.Services;

public interface IKcmProjectInventoryCatalog
{
    KcmProjectInventorySnapshot GetSnapshot();
}

public sealed class KcmProjectInventoryCatalog : IKcmProjectInventoryCatalog
{
    private readonly IConfiguration _configuration;
    private readonly IWebHostEnvironment _environment;

    private static readonly DataSourceDefinition[] DataSources =
    [
        Source("kore-card", "KoreCard", "cards", "KoreCardAPI", "KORECARD_API_URL", "https://korecard.korenet.cloud"),
        Source("quantum", "Quantum Handshake", "security", "QuantumAPI", "QUANTUM_API_URL", "https://quantum-handshake.korenet.cloud"),
        Source("korenet-api", "KoreNet API", "platform", "KoreNetAPI", "KORENET_API_URL", "https://api.korenet.cloud/api"),
        Source("tier-one-trading", "Tier One Trading", "trading", "TierOneTradingAPI", "TIER_ONE_TRADING_API_URL", "http://tier-one-trading.default.svc.cluster.local"),
        Source("blockchain", "KoreChain", "blockchain", "BlockchainAPI", "BLOCKCHAIN_API_URL", "https://korechain.korenet.cloud"),
        Source("oracle", "Oracle", "market-data", "OracleAPI", "ORACLE_API_URL", "https://koreoracle.korenet.cloud"),
        Source("settlement", "Settlement", "settlement", "SettlementAPI", "SETTLEMENT_API_URL", "https://settlement.korenet.cloud"),
        Source("treasury", "Treasury", "treasury", "TreasuryAPI", "TREASURY_API_URL", "https://treasury.korenet.cloud"),
        Source("governance", "Governance", "governance", "GovernanceAPI", "GOVERNANCE_API_URL", "https://governance.korenet.cloud"),
        Source("compliance", "Compliance", "compliance", "ComplianceAPI", "COMPLIANCE_API_URL", "https://compliance.korenet.cloud"),
        Source("crm", "CRM", "crm", "CrmPayrollAPI", "CRM_PAYROLL_API_URL", "https://crm.korenet.cloud"),
        Source("ncd", "NCD", "capital-markets", "NcdAPI", "NCD_API_URL", "https://ncd.korenet.cloud"),
        Source("escrow", "Escrow", "settlement", "EscrowAPI", "ESCROW_API_URL", "https://escrow.korenet.cloud"),
        Source("kore-router", "KoreRouter", "routing", "KoreRouterAPI", "KOREROUTER_API_URL", "https://korerouter.korenet.cloud"),
        Source("kore-now", "KoreNow", "real-time", "KoreNowAPI", "KORENOW_API_URL", "https://korenow.korenet.cloud"),
        Source("kore-id", "KoreID", "identity", "KoreIDAPI", "KOREID_API_URL", "https://koreid.korenet.cloud"),
        Source("kore-pulse", "KorePulse", "analytics", "KorePulseAPI", "KOREPULSE_API_URL", "https://korepulse.korenet.cloud"),
        Source("paylockx", "PayLockX", "payments", "PayLockXAPI", "PAYLOCKX_API_URL", "https://paylockx.korenet.cloud"),
        Source("fraud-detection", "Fraud Detection", "risk", "FraudDetectionAPI", "FRAUD_API_URL", "https://card-fraud-detection.korenet.cloud"),
        Source("kore-orchestrator", "KoreOrchestrator", "orchestration", "KoreOrchestratorAPI", "KOREORCHESTRATOR_API_URL", "https://orchestrator.korenet.cloud"),
        Source("kore-nation", "KoreNation", "sovereign", "KoreNationAPI", "KORENATION_API_URL", "https://korenation.korenet.cloud"),
        Source("kore-oracle", "KoreOracle", "market-data", "KoreOracleAPI", "KOREORACLE_API_URL", "https://koreoracle.korenet.cloud"),
        Source("kore-vault", "KoreVault", "custody", "KoreVaultAPI", "KOREVAULT_API_URL", "https://vault.korenet.cloud"),
        Source("kore-pay", "KorePay", "payments", "KorePayAPI", "KOREPAY_API_URL", "https://korepay.korenet.cloud"),
        Source("kore-treasury", "KoreTreasury", "treasury", "KoreTreasuryAPI", "KORETREASURY_API_URL", "https://koretreasury.korenet.cloud"),
        Source("kore-ledger", "KoreLedger", "ledger", "KoreLedgerAPI", "KORELEDGER_API_URL", "https://koreledger.korenet.cloud"),
        Source("money-supply", "Money Supply", "monetary", "MoneySupplyAPI", "MONEY_SUPPLY_API_URL", "http://korenet-akskoreneet-moneysupply.korenet.svc.cluster.local"),
        Source("corridor", "Corridor Management", "routing", "CorridorAPI", "CORRIDOR_API_URL", "http://korenet-akskoreneet-corridor-management.korenet.svc.cluster.local"),
        Source("kore-audit", "KoreAudit", "audit", "KoreAuditAPI", "KOREAUDIT_API_URL", "https://koreaudit.korenet.cloud"),
        Source("kore-bridge", "KoreBridge", "bridge", "KoreBridgeAPI", "KOREBRIDGE_API_URL", "https://korebridge.korenet.cloud"),
        Source("swift-bridge", "SWIFT Bridge", "messaging", "SwiftBridgeAPI", "SWIFTBRIDGE_API_URL", "https://swiftbridge.korenet.cloud"),
        Source("atomic-swap", "Atomic Swap", "digital-assets", "AtomicSwapAPI", "ATOMICSWAP_API_URL", "https://atomicswap.korenet.cloud"),
        Source("stablecoin", "Stablecoin", "digital-assets", "StablecoinAPI", "STABLECOIN_API_URL", "https://stablecoin.korenet.cloud"),
        Source("kore-dex", "KoreDEX", "trading", "KoreDexAPI", "KOREDEX_API_URL", "https://koredex.korenet.cloud"),
        Source("kore-exchange", "KoreExchange", "trading", "KoreExchangeAPI", "KOREEXCHANGE_API_URL", "https://koreexchange.korenet.cloud"),
        Source("sahara-sands", "Sahara Sands", "markets", "SaharaSandsAPI", "SAHARASANDS_API_URL", "https://sahara.korenet.cloud"),
        Source("afro-nexus", "AfroNexus", "platform", "AfroNexusAPI", "AFRONEXUS_API_URL", "https://afronexus.korenet.cloud"),
        Source("commodity-hub", "Commodity Hub", "markets", "CommodityHubAPI", "COMMODITYHUB_API_URL", "https://commodityhub.korenet.cloud"),
        Source("ual", "Universal Asset Ledger", "ledger", "UALAPI", "UAL_API_URL", "https://ual.korenet.cloud"),
        Source("ull", "Universal Liquidity Ledger", "liquidity", "ULLAPI", "ULL_API_URL", "https://ull.korenet.cloud"),
        Source("kore-card-gateway", "KoreCard Gateway", "cards", "KoreCardGatewayAPI", "KORECARDGATEWAY_API_URL", "https://korecardgateway.korenet.cloud"),
        Source("quest", "Q.U.E.S.T.", "query", "QuestAPI", "QUEST_API_URL", "https://quest.korenet.cloud"),
        Source("one-kore", "OneKore", "platform", "OneKoreAPI", "ONEKORE_API_URL", "https://onekore.korenet.cloud"),
        Source("kore-hq", "KoreHQ", "operations", "KoreHQAPI", "KOREHQ_API_URL", "https://korehq.korenet.cloud"),
        Source("sentinel", "Sentinel", "security", "SentinelAPI", "SENTINEL_API_URL", "https://sentinel.korenet.cloud"),
        Source("kore-guard", "KoreGuard", "security", "KoreGuardAPI", "KOREGUARD_API_URL", "https://koreguard.korenet.cloud"),
        Source("smart-contracts", "Smart Contracts", "digital-assets", "SmartContractsAPI", "SMARTCONTRACTS_API_URL", "https://smartcontracts.korenet.cloud"),
        Source("lick", "LICK Signing", "signing", "LICKAPI", "LICK_API_URL", "https://lick.korenet.cloud"),
        Source("kore-iso20022", "KoreISO 20022", "messaging", "KoreISO20022API", "KOREISO20022_API_URL", "https://koreiso.korenet.cloud"),
        Source("korebank", "KoreBank", "banking", "KoreBankAPI", "KOREBANK_API_URL", "https://korebank.korenet.cloud"),
        Source("swift-dashboard", "SWIFT Dashboard", "messaging", "SwiftDashboardAPI", "SWIFT_DASHBOARD_URL", "https://api.korenet.cloud/swift-dashboard.html"),
        Source("kma", "KMA", "payments", "KMAAPI", "KMA_API_URL", "https://kma.korenet.cloud"),
        Source("uma", "UMA", "payments", "UMAAPI", "UMA_API_URL", "https://uma.korenet.cloud"),
        Source("uma-me", "UMA.me", "external-standard", "UmaMeAPI", "UMA_ME_URL", "https://www.uma.me"),
        Source("vaults", "Vaults", "custody", "VaultsAPI", "VAULTS_API_URL", "https://vaults.korenet.cloud"),
        Source("payments", "Payments", "payments", "PaymentsAPI", "PAYMENTS_API_URL", "https://payments.korenet.cloud"),
        Source("crypto", "Crypto", "digital-assets", "CryptoAPI", "CRYPTO_API_URL", "https://crypto.korenet.cloud"),
        Source("koreone", "KoreOne", "platform", "KoreOneAPI", "KOREONE_API_URL", "https://koreone.korenet.cloud")
    ];

    private static readonly SoftwareInventoryItem[] CoreSoftware =
    [
        new("kcm2", "KCM2 Card Operations Platform", "portal", "CardManagementPortal.Module", "IMPLEMENTED"),
        new("kcm1", "KCM1 Monetary Operations Platform", "portal", "frontend", "IMPLEMENTED"),
        new("tier-one", "Tier One Trading Platform", "trading", "services/tier-one-trading", "IMPLEMENTED"),
        new("postgresql", "PostgreSQL persistence", "data", "CardManagementPortalDbContext", "IMPLEMENTED"),
        new("eventbus", "KoreNet EventBus", "messaging", "Common.Fabric", "IMPLEMENTED")
    ];

    public KcmProjectInventoryCatalog(
        IConfiguration configuration,
        IWebHostEnvironment environment)
    {
        _configuration = configuration;
        _environment = environment;
    }

    public KcmProjectInventorySnapshot GetSnapshot()
    {
        var panels = Directory.Exists(_environment.WebRootPath)
            ? Directory.EnumerateFiles(_environment.WebRootPath, "*.html", SearchOption.TopDirectoryOnly)
                .Select(path => Path.GetFileNameWithoutExtension(path))
                .OrderBy(name => name, StringComparer.Ordinal)
                .Select(name => new PanelInventoryItem(
                    name,
                    PanelLabel(name),
                    name == "index" ? "/" : $"/{name}",
                    "IMPLEMENTED",
                    "packaged-html"))
                .ToArray()
            : [];

        var dataSources = DataSources.Select(definition =>
        {
            var configuredValue = string.IsNullOrWhiteSpace(definition.ConfigurationKey)
                ? null
                : _configuration[definition.ConfigurationKey];
            return new DataSourceInventoryItem(
                definition.Key,
                definition.Name,
                definition.Domain,
                definition.ClientName,
                definition.ConfigurationKey,
                configuredValue ?? definition.DefaultUrl,
                string.IsNullOrWhiteSpace(configuredValue) ? "REVIEWED_DEFAULT" : "EXPLICIT_CONFIGURATION",
                "CONFIGURED",
                "AddHttpClient registration; availability not inferred");
        }).ToArray();

        var software = CoreSoftware
            .Concat(dataSources.Select(source => new SoftwareInventoryItem(
                source.Key,
                source.Name,
                "integration-client",
                source.ClientName,
                source.State)))
            .DistinctBy(item => item.Key)
            .OrderBy(item => item.Name, StringComparer.Ordinal)
            .ToArray();

        return new KcmProjectInventorySnapshot(
            panels,
            dataSources,
            software,
            [],
            new InventoryCounts(panels.Length, dataSources.Length, software.Length, 0),
            "NO_APPROVED_EQUIPMENT_RECORDS",
            "Equipment remains empty until an approved source record identifies physical hardware belonging to this project.");
    }

    private static DataSourceDefinition Source(
        string key,
        string name,
        string domain,
        string clientName,
        string configurationKey,
        string defaultUrl) =>
        new(key, name, domain, clientName, configurationKey, defaultUrl);

    private static string PanelLabel(string key) => key switch
    {
        "index" => "Overview",
        "control-center" => "Control Center",
        "mycards" => "Card Portfolio",
        "opshub" => "Operations Hub",
        "settlementhub" => "Settlement Hub",
        "treasuryhub" => "Treasury Hub",
        "onekore" => "OneKore",
        "korechain" => "KoreChain",
        "korenation" => "KoreNation",
        "korenow" => "KoreNow",
        "korepay" => "KorePay",
        "kesf" => "KESF",
        "kma" => "KMA",
        _ => string.Join(' ', key.Split('-', StringSplitOptions.RemoveEmptyEntries)
            .Select(word => char.ToUpperInvariant(word[0]) + word[1..]))
    };
}

public sealed record DataSourceDefinition(
    string Key,
    string Name,
    string Domain,
    string ClientName,
    string ConfigurationKey,
    string DefaultUrl);

public sealed record PanelInventoryItem(
    string Key,
    string Name,
    string Route,
    string State,
    string Evidence);

public sealed record DataSourceInventoryItem(
    string Key,
    string Name,
    string Domain,
    string ClientName,
    string ConfigurationKey,
    string Url,
    string ConfigurationSource,
    string State,
    string Evidence);

public sealed record SoftwareInventoryItem(
    string Key,
    string Name,
    string Category,
    string Source,
    string State);

public sealed record EquipmentInventoryItem(
    string Key,
    string Name,
    string Category,
    string Source,
    string State);

public sealed record InventoryCounts(
    int Panels,
    int DataSources,
    int Software,
    int Equipment);

public sealed record KcmProjectInventorySnapshot(
    IReadOnlyList<PanelInventoryItem> Panels,
    IReadOnlyList<DataSourceInventoryItem> DataSources,
    IReadOnlyList<SoftwareInventoryItem> Software,
    IReadOnlyList<EquipmentInventoryItem> Equipment,
    InventoryCounts Counts,
    string EquipmentState,
    string EquipmentEvidence);
