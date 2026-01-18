using System;
using System.Collections.Generic;
using System.Linq;
using Common.Fabric.DLT.Models;

namespace Common.Fabric.DLT
{
    /// <summary>
    /// BankConfigMapper - Handles all bank customisation and overlays
    /// Provides centralized configuration management for all banks in the KoreNet network
    /// </summary>
    public class BankConfigMapper
    {
        private readonly Dictionary<string, BankConfiguration> _bankConfigs;
        private readonly Dictionary<string, RegionalOverlay> _regionalOverlays;

        public BankConfigMapper()
        {
            _bankConfigs = InitializeBankConfigurations();
            _regionalOverlays = InitializeRegionalOverlays();
        }

        /// <summary>
        /// Get configuration for a specific bank
        /// </summary>
        public BankConfiguration GetBankConfig(string bankCode)
        {
            if (_bankConfigs.TryGetValue(bankCode.ToUpperInvariant(), out var config))
            {
                return config;
            }
            throw new ArgumentException($"Bank configuration not found for: {bankCode}");
        }

        /// <summary>
        /// Get all bank configurations
        /// </summary>
        public IReadOnlyDictionary<string, BankConfiguration> GetAllBankConfigs()
        {
            return _bankConfigs;
        }

        /// <summary>
        /// Get banks by region
        /// </summary>
        public IEnumerable<BankConfiguration> GetBanksByRegion(string region)
        {
            return _bankConfigs.Values.Where(b => b.Region.Equals(region, StringComparison.OrdinalIgnoreCase));
        }

        /// <summary>
        /// Get regional overlay configuration
        /// </summary>
        public RegionalOverlay GetRegionalOverlay(string region)
        {
            if (_regionalOverlays.TryGetValue(region.ToUpperInvariant(), out var overlay))
            {
                return overlay;
            }
            throw new ArgumentException($"Regional overlay not found for: {region}");
        }

        /// <summary>
        /// Apply regional overlay to bank configuration
        /// </summary>
        public BankConfiguration ApplyOverlay(string bankCode)
        {
            var config = GetBankConfig(bankCode);
            var overlay = GetRegionalOverlay(config.Region);
            
            // Apply regional defaults if not set
            config.Timezone ??= overlay.DefaultTimezone;
            config.CutoffTime ??= overlay.DefaultCutoffTime;
            config.SettlementWindow ??= overlay.DefaultSettlementWindow;
            
            return config;
        }

        private Dictionary<string, BankConfiguration> InitializeBankConfigurations()
        {
            return new Dictionary<string, BankConfiguration>(StringComparer.OrdinalIgnoreCase)
            {
                // =====================================================
                // SOUTH AFRICAN BANKS
                // =====================================================
                ["FNB"] = new BankConfiguration
                {
                    BankCode = "FNB",
                    BankName = "First National Bank Limited",
                    SwiftCode = "FIRNZAJJ",
                    BranchCode = "250655",
                    Country = "ZA",
                    Region = "AFRICA_SOUTH",
                    Currency = "ZAR",
                    Regulators = new[] { "SARB", "FSCA" },
                    SlaPostingMaxHours = 6,
                    RiskClass = "HIGH",
                    EarlyEscalationEnabled = true,
                    PaymentRails = new[] { "RTGS", "EFT", "SWIFT", "SAMOS", "SASWITCH" },
                    SupportsRTGS = true,
                    SupportsSAMOS = true,
                    SupportsSASWITCH = true,
                    SupportsEFT = true,
                    ApiEndpoint = "https://api.korenet.cloud",
                    VaultType = "INSTITUTIONAL",
                    ComplianceLevel = "TIER_1_INSTITUTIONAL",
                    WeeklyLimit = 500000000.00m,
                    DailyLimit = 150000000.00m,
                    SingleTransactionLimit = 50000000.00m,
                    MultiSigThreshold = 2,
                    PrimaryColorHex = "#009639",
                    SecondaryColorHex = "#FFFFFF",
                    IsActive = true
                },
                ["CAPITEC"] = new BankConfiguration
                {
                    BankCode = "CAPITEC",
                    BankName = "Capitec Bank Limited",
                    SwiftCode = "CABORAZJX",
                    BranchCode = "470010",
                    Country = "ZA",
                    Region = "AFRICA_SOUTH",
                    Currency = "ZAR",
                    Regulators = new[] { "SARB", "FSCA" },
                    SlaPostingMaxHours = 2,
                    RiskClass = "VERY_HIGH",
                    EarlyEscalationEnabled = true,
                    PaymentRails = new[] { "RTGS", "EFT", "SWIFT", "SAMOS", "SASWITCH" },
                    SupportsRTGS = true,
                    SupportsSAMOS = true,
                    SupportsSASWITCH = true,
                    SupportsEFT = true,
                    ApiEndpoint = "https://api.korenet.cloud",
                    VaultType = "RETAIL",
                    ComplianceLevel = "TIER_1_RETAIL",
                    WeeklyLimit = 200000000.00m,
                    DailyLimit = 50000000.00m,
                    SingleTransactionLimit = 10000000.00m,
                    MultiSigThreshold = 2,
                    PrimaryColorHex = "#0033A0",
                    SecondaryColorHex = "#FFFFFF",
                    IsActive = true
                },
                ["ABSA"] = new BankConfiguration
                {
                    BankCode = "ABSA",
                    BankName = "ABSA Bank Limited",
                    SwiftCode = "ABSAZAJJ",
                    BranchCode = "632005",
                    Country = "ZA",
                    Region = "AFRICA_SOUTH",
                    Currency = "ZAR",
                    Regulators = new[] { "SARB", "FSCA" },
                    SlaPostingMaxHours = 24,
                    RiskClass = "MEDIUM",
                    EarlyEscalationEnabled = false,
                    PaymentRails = new[] { "RTGS", "EFT", "SWIFT", "SAMOS", "SASWITCH" },
                    SupportsRTGS = true,
                    SupportsSAMOS = true,
                    SupportsSASWITCH = true,
                    SupportsEFT = true,
                    ApiEndpoint = "https://api.korenet.cloud",
                    VaultType = "INSTITUTIONAL",
                    ComplianceLevel = "TIER_1_INSTITUTIONAL",
                    WeeklyLimit = 500000000.00m,
                    DailyLimit = 150000000.00m,
                    SingleTransactionLimit = 50000000.00m,
                    MultiSigThreshold = 2,
                    PrimaryColorHex = "#AF0000",
                    SecondaryColorHex = "#FFFFFF",
                    IsActive = true
                },
                ["INVESTEC"] = new BankConfiguration
                {
                    BankCode = "INVESTEC",
                    BankName = "Investec Bank Limited",
                    SwiftCode = "IVESZAJJ",
                    BranchCode = "580105",
                    Country = "ZA",
                    Region = "AFRICA_SOUTH",
                    Currency = "ZAR",
                    Regulators = new[] { "SARB", "FSCA" },
                    SlaPostingMaxHours = 12,
                    RiskClass = "MEDIUM",
                    EarlyEscalationEnabled = false,
                    PaymentRails = new[] { "RTGS", "EFT", "SWIFT", "SAMOS", "SASWITCH" },
                    SupportsRTGS = true,
                    SupportsSAMOS = true,
                    SupportsSASWITCH = true,
                    SupportsEFT = true,
                    ApiEndpoint = "https://api.korenet.cloud",
                    VaultType = "PRIVATE_BANKING",
                    ComplianceLevel = "TIER_1_PRIVATE",
                    WeeklyLimit = 1000000000.00m,
                    DailyLimit = 300000000.00m,
                    SingleTransactionLimit = 100000000.00m,
                    MultiSigThreshold = 3,
                    PrimaryColorHex = "#003366",
                    SecondaryColorHex = "#C5A900",
                    IsActive = true
                },
                ["NEDBANK"] = new BankConfiguration
                {
                    BankCode = "NEDBANK",
                    BankName = "Nedbank Limited",
                    SwiftCode = "NEDSZAJJ",
                    BranchCode = "198765",
                    Country = "ZA",
                    Region = "AFRICA_SOUTH",
                    Currency = "ZAR",
                    Regulators = new[] { "SARB", "FSCA" },
                    SlaPostingMaxHours = 12,
                    RiskClass = "MEDIUM",
                    EarlyEscalationEnabled = false,
                    PaymentRails = new[] { "RTGS", "EFT", "SWIFT", "SAMOS", "SASWITCH" },
                    SupportsRTGS = true,
                    SupportsSAMOS = true,
                    SupportsSASWITCH = true,
                    SupportsEFT = true,
                    ApiEndpoint = "https://api.korenet.cloud",
                    VaultType = "INSTITUTIONAL",
                    ComplianceLevel = "TIER_1_INSTITUTIONAL",
                    WeeklyLimit = 500000000.00m,
                    DailyLimit = 150000000.00m,
                    SingleTransactionLimit = 50000000.00m,
                    MultiSigThreshold = 2,
                    PrimaryColorHex = "#009639",
                    SecondaryColorHex = "#FFFFFF",
                    IsActive = true
                },
                ["STANDARD_BANK"] = new BankConfiguration
                {
                    BankCode = "STANDARD_BANK",
                    BankName = "Standard Bank of South Africa Limited",
                    SwiftCode = "SBZAZAJJ",
                    BranchCode = "051001",
                    Country = "ZA",
                    Region = "AFRICA_SOUTH",
                    Currency = "ZAR",
                    Regulators = new[] { "SARB", "FSCA" },
                    SlaPostingMaxHours = 12,
                    RiskClass = "MEDIUM",
                    EarlyEscalationEnabled = false,
                    PaymentRails = new[] { "RTGS", "EFT", "SWIFT", "SAMOS", "SASWITCH" },
                    SupportsRTGS = true,
                    SupportsSAMOS = true,
                    SupportsSASWITCH = true,
                    SupportsEFT = true,
                    ApiEndpoint = "https://api.korenet.cloud",
                    VaultType = "INSTITUTIONAL",
                    ComplianceLevel = "TIER_1_INSTITUTIONAL",
                    WeeklyLimit = 500000000.00m,
                    DailyLimit = 150000000.00m,
                    SingleTransactionLimit = 50000000.00m,
                    MultiSigThreshold = 2,
                    PrimaryColorHex = "#0033A1",
                    SecondaryColorHex = "#FFFFFF",
                    IsActive = true
                },
                ["TYMEBANK"] = new BankConfiguration
                {
                    BankCode = "TYMEBANK",
                    BankName = "TymeBank Limited",
                    SwiftCode = "TABORAZJ",
                    BranchCode = "678910",
                    Country = "ZA",
                    Region = "AFRICA_SOUTH",
                    Currency = "ZAR",
                    Regulators = new[] { "SARB", "FSCA" },
                    SlaPostingMaxHours = 2,
                    RiskClass = "HIGH",
                    EarlyEscalationEnabled = true,
                    PaymentRails = new[] { "RTGS", "EFT", "SASWITCH" },
                    SupportsRTGS = true,
                    SupportsSAMOS = false,
                    SupportsSASWITCH = true,
                    SupportsEFT = true,
                    ApiEndpoint = "https://api.korenet.cloud",
                    VaultType = "DIGITAL_RETAIL",
                    ComplianceLevel = "TIER_2_DIGITAL",
                    WeeklyLimit = 100000000.00m,
                    DailyLimit = 25000000.00m,
                    SingleTransactionLimit = 5000000.00m,
                    MultiSigThreshold = 2,
                    PrimaryColorHex = "#FFD700",
                    SecondaryColorHex = "#000000",
                    IsActive = true
                },
                ["DISCOVERY_BANK"] = new BankConfiguration
                {
                    BankCode = "DISCOVERY_BANK",
                    BankName = "Discovery Bank Limited",
                    SwiftCode = "DABORAZJ",
                    BranchCode = "679000",
                    Country = "ZA",
                    Region = "AFRICA_SOUTH",
                    Currency = "ZAR",
                    Regulators = new[] { "SARB", "FSCA" },
                    SlaPostingMaxHours = 2,
                    RiskClass = "HIGH",
                    EarlyEscalationEnabled = true,
                    PaymentRails = new[] { "RTGS", "EFT", "SASWITCH" },
                    SupportsRTGS = true,
                    SupportsSAMOS = false,
                    SupportsSASWITCH = true,
                    SupportsEFT = true,
                    ApiEndpoint = "https://api.korenet.cloud",
                    VaultType = "DIGITAL_RETAIL",
                    ComplianceLevel = "TIER_2_DIGITAL",
                    WeeklyLimit = 100000000.00m,
                    DailyLimit = 25000000.00m,
                    SingleTransactionLimit = 5000000.00m,
                    MultiSigThreshold = 2,
                    PrimaryColorHex = "#FF6600",
                    SecondaryColorHex = "#FFFFFF",
                    IsActive = true
                },
                ["AFRICAN_BANK"] = new BankConfiguration
                {
                    BankCode = "AFRICAN_BANK",
                    BankName = "African Bank Limited",
                    SwiftCode = "AFBOZAJJ",
                    BranchCode = "430000",
                    Country = "ZA",
                    Region = "AFRICA_SOUTH",
                    Currency = "ZAR",
                    Regulators = new[] { "SARB", "FSCA" },
                    SlaPostingMaxHours = 6,
                    RiskClass = "HIGH",
                    EarlyEscalationEnabled = true,
                    PaymentRails = new[] { "EFT", "SASWITCH" },
                    SupportsRTGS = false,
                    SupportsSAMOS = false,
                    SupportsSASWITCH = true,
                    SupportsEFT = true,
                    ApiEndpoint = "https://api.korenet.cloud",
                    VaultType = "RETAIL",
                    ComplianceLevel = "TIER_2_RETAIL",
                    WeeklyLimit = 50000000.00m,
                    DailyLimit = 10000000.00m,
                    SingleTransactionLimit = 2000000.00m,
                    MultiSigThreshold = 2,
                    PrimaryColorHex = "#E31837",
                    SecondaryColorHex = "#FFFFFF",
                    IsActive = true
                },
                ["BIDVEST_BANK"] = new BankConfiguration
                {
                    BankCode = "BIDVEST_BANK",
                    BankName = "Bidvest Bank Limited",
                    SwiftCode = "BIDVZAJJ",
                    BranchCode = "462005",
                    Country = "ZA",
                    Region = "AFRICA_SOUTH",
                    Currency = "ZAR",
                    Regulators = new[] { "SARB", "FSCA" },
                    SlaPostingMaxHours = 12,
                    RiskClass = "MEDIUM",
                    EarlyEscalationEnabled = false,
                    PaymentRails = new[] { "RTGS", "EFT", "SWIFT", "SASWITCH" },
                    SupportsRTGS = true,
                    SupportsSAMOS = true,
                    SupportsSASWITCH = true,
                    SupportsEFT = true,
                    ApiEndpoint = "https://api.korenet.cloud",
                    VaultType = "CORPORATE",
                    ComplianceLevel = "TIER_1_CORPORATE",
                    WeeklyLimit = 300000000.00m,
                    DailyLimit = 100000000.00m,
                    SingleTransactionLimit = 30000000.00m,
                    MultiSigThreshold = 2,
                    PrimaryColorHex = "#003366",
                    SecondaryColorHex = "#FFD700",
                    IsActive = true
                },
                ["SASFIN"] = new BankConfiguration
                {
                    BankCode = "SASFIN",
                    BankName = "Sasfin Bank Limited",
                    SwiftCode = "SASFZAJJ",
                    BranchCode = "683000",
                    Country = "ZA",
                    Region = "AFRICA_SOUTH",
                    Currency = "ZAR",
                    Regulators = new[] { "SARB", "FSCA" },
                    SlaPostingMaxHours = 12,
                    RiskClass = "MEDIUM",
                    EarlyEscalationEnabled = false,
                    PaymentRails = new[] { "RTGS", "EFT", "SWIFT", "SASWITCH" },
                    SupportsRTGS = true,
                    SupportsSAMOS = true,
                    SupportsSASWITCH = true,
                    SupportsEFT = true,
                    ApiEndpoint = "https://api.korenet.cloud",
                    VaultType = "CORPORATE",
                    ComplianceLevel = "TIER_1_CORPORATE",
                    WeeklyLimit = 200000000.00m,
                    DailyLimit = 75000000.00m,
                    SingleTransactionLimit = 25000000.00m,
                    MultiSigThreshold = 2,
                    PrimaryColorHex = "#1E3A5F",
                    SecondaryColorHex = "#FFFFFF",
                    IsActive = true
                },
                ["GRINDROD_BANK"] = new BankConfiguration
                {
                    BankCode = "GRINDROD_BANK",
                    BankName = "Grindrod Bank Limited",
                    SwiftCode = "GRINZAJJ",
                    BranchCode = "584000",
                    Country = "ZA",
                    Region = "AFRICA_SOUTH",
                    Currency = "ZAR",
                    Regulators = new[] { "SARB", "FSCA" },
                    SlaPostingMaxHours = 12,
                    RiskClass = "MEDIUM",
                    EarlyEscalationEnabled = false,
                    PaymentRails = new[] { "RTGS", "EFT", "SWIFT", "SASWITCH" },
                    SupportsRTGS = true,
                    SupportsSAMOS = true,
                    SupportsSASWITCH = true,
                    SupportsEFT = true,
                    ApiEndpoint = "https://api.korenet.cloud",
                    VaultType = "CORPORATE",
                    ComplianceLevel = "TIER_1_CORPORATE",
                    WeeklyLimit = 200000000.00m,
                    DailyLimit = 75000000.00m,
                    SingleTransactionLimit = 25000000.00m,
                    MultiSigThreshold = 2,
                    PrimaryColorHex = "#003366",
                    SecondaryColorHex = "#FFFFFF",
                    IsActive = true
                },
                ["MERCANTILE_BANK"] = new BankConfiguration
                {
                    BankCode = "MERCANTILE_BANK",
                    BankName = "Mercantile Bank Limited",
                    SwiftCode = "MERCZAJJ",
                    BranchCode = "450105",
                    Country = "ZA",
                    Region = "AFRICA_SOUTH",
                    Currency = "ZAR",
                    Regulators = new[] { "SARB", "FSCA" },
                    SlaPostingMaxHours = 12,
                    RiskClass = "MEDIUM",
                    EarlyEscalationEnabled = false,
                    PaymentRails = new[] { "RTGS", "EFT", "SWIFT", "SASWITCH" },
                    SupportsRTGS = true,
                    SupportsSAMOS = true,
                    SupportsSASWITCH = true,
                    SupportsEFT = true,
                    ApiEndpoint = "https://api.korenet.cloud",
                    VaultType = "CORPORATE",
                    ComplianceLevel = "TIER_1_CORPORATE",
                    WeeklyLimit = 200000000.00m,
                    DailyLimit = 75000000.00m,
                    SingleTransactionLimit = 25000000.00m,
                    MultiSigThreshold = 2,
                    PrimaryColorHex = "#1E3A5F",
                    SecondaryColorHex = "#C5A900",
                    IsActive = true
                },

                // =====================================================
                // UNITED STATES BANKS
                // =====================================================
                ["JPM"] = new BankConfiguration
                {
                    BankCode = "JPM",
                    BankName = "JPMorgan Chase Bank, N.A.",
                    SwiftCode = "CHASUS33",
                    BranchCode = "021000021",
                    Country = "US",
                    Region = "AMERICAS_NORTH",
                    Currency = "USD",
                    Regulators = new[] { "OCC", "FED" },
                    SlaPostingMaxHours = 6,
                    RiskClass = "MEDIUM",
                    EarlyEscalationEnabled = true,
                    PaymentRails = new[] { "FEDWIRE", "ACH", "SWIFT", "CHIPS" },
                    SupportsRTGS = true,
                    SupportsSAMOS = false,
                    SupportsSASWITCH = false,
                    SupportsEFT = true,
                    ApiEndpoint = "https://api.korenet.cloud",
                    VaultType = "INSTITUTIONAL",
                    ComplianceLevel = "TIER_1_GLOBAL",
                    WeeklyLimit = 5000000000.00m,
                    DailyLimit = 1500000000.00m,
                    SingleTransactionLimit = 500000000.00m,
                    MultiSigThreshold = 3,
                    PrimaryColorHex = "#003087",
                    SecondaryColorHex = "#FFFFFF",
                    IsActive = true
                },
                ["CITIBANK"] = new BankConfiguration
                {
                    BankCode = "CITIBANK",
                    BankName = "Citibank, N.A.",
                    SwiftCode = "CITIUS33",
                    BranchCode = "021000089",
                    Country = "US",
                    Region = "AMERICAS_NORTH",
                    Currency = "USD",
                    Regulators = new[] { "OCC", "FED" },
                    SlaPostingMaxHours = 24,
                    RiskClass = "HIGH",
                    EarlyEscalationEnabled = false,
                    PaymentRails = new[] { "FEDWIRE", "ACH", "SWIFT", "CHIPS" },
                    SupportsRTGS = true,
                    SupportsSAMOS = false,
                    SupportsSASWITCH = false,
                    SupportsEFT = true,
                    ApiEndpoint = "https://api.korenet.cloud",
                    VaultType = "INSTITUTIONAL",
                    ComplianceLevel = "TIER_1_GLOBAL",
                    WeeklyLimit = 5000000000.00m,
                    DailyLimit = 1500000000.00m,
                    SingleTransactionLimit = 500000000.00m,
                    MultiSigThreshold = 3,
                    PrimaryColorHex = "#003B70",
                    SecondaryColorHex = "#FFFFFF",
                    IsActive = true
                },
                ["BOFA"] = new BankConfiguration
                {
                    BankCode = "BOFA",
                    BankName = "Bank of America, N.A.",
                    SwiftCode = "BOFAUS3N",
                    BranchCode = "026009593",
                    Country = "US",
                    Region = "AMERICAS_NORTH",
                    Currency = "USD",
                    Regulators = new[] { "OCC", "FED" },
                    SlaPostingMaxHours = 6,
                    RiskClass = "MEDIUM",
                    EarlyEscalationEnabled = true,
                    PaymentRails = new[] { "FEDWIRE", "ACH", "SWIFT", "CHIPS" },
                    SupportsRTGS = true,
                    SupportsSAMOS = false,
                    SupportsSASWITCH = false,
                    SupportsEFT = true,
                    ApiEndpoint = "https://api.korenet.cloud",
                    VaultType = "INSTITUTIONAL",
                    ComplianceLevel = "TIER_1_GLOBAL",
                    WeeklyLimit = 5000000000.00m,
                    DailyLimit = 1500000000.00m,
                    SingleTransactionLimit = 500000000.00m,
                    MultiSigThreshold = 3,
                    PrimaryColorHex = "#012169",
                    SecondaryColorHex = "#E31837",
                    IsActive = true
                },
                ["WELLS_FARGO"] = new BankConfiguration
                {
                    BankCode = "WELLS_FARGO",
                    BankName = "Wells Fargo Bank, N.A.",
                    SwiftCode = "WFBIUS6S",
                    BranchCode = "121000248",
                    Country = "US",
                    Region = "AMERICAS_NORTH",
                    Currency = "USD",
                    Regulators = new[] { "OCC", "FED" },
                    SlaPostingMaxHours = 6,
                    RiskClass = "MEDIUM",
                    EarlyEscalationEnabled = true,
                    PaymentRails = new[] { "FEDWIRE", "ACH", "SWIFT", "CHIPS" },
                    SupportsRTGS = true,
                    SupportsSAMOS = false,
                    SupportsSASWITCH = false,
                    SupportsEFT = true,
                    ApiEndpoint = "https://api.korenet.cloud",
                    VaultType = "INSTITUTIONAL",
                    ComplianceLevel = "TIER_1_GLOBAL",
                    WeeklyLimit = 5000000000.00m,
                    DailyLimit = 1500000000.00m,
                    SingleTransactionLimit = 500000000.00m,
                    MultiSigThreshold = 3,
                    PrimaryColorHex = "#D71E28",
                    SecondaryColorHex = "#FFCD41",
                    IsActive = true
                },
                ["TRUIST"] = new BankConfiguration
                {
                    BankCode = "TRUIST",
                    BankName = "Truist Bank",
                    SwiftCode = "SABORAZJ",
                    BranchCode = "061000104",
                    Country = "US",
                    Region = "AMERICAS_NORTH",
                    Currency = "USD",
                    Regulators = new[] { "OCC", "FED" },
                    SlaPostingMaxHours = 12,
                    RiskClass = "MEDIUM",
                    EarlyEscalationEnabled = false,
                    PaymentRails = new[] { "FEDWIRE", "ACH", "SWIFT" },
                    SupportsRTGS = true,
                    SupportsSAMOS = false,
                    SupportsSASWITCH = false,
                    SupportsEFT = true,
                    ApiEndpoint = "https://api.korenet.cloud",
                    VaultType = "INSTITUTIONAL",
                    ComplianceLevel = "TIER_1_REGIONAL",
                    WeeklyLimit = 2000000000.00m,
                    DailyLimit = 600000000.00m,
                    SingleTransactionLimit = 200000000.00m,
                    MultiSigThreshold = 2,
                    PrimaryColorHex = "#5C068C",
                    SecondaryColorHex = "#FFFFFF",
                    IsActive = true
                },

                // =====================================================
                // EUROPEAN BANKS
                // =====================================================
                ["DEUTSCHE_BANK"] = new BankConfiguration
                {
                    BankCode = "DEUTSCHE_BANK",
                    BankName = "Deutsche Bank AG",
                    SwiftCode = "DEUTDEFF",
                    BranchCode = "500700",
                    Country = "DE",
                    Region = "EUROPE_WEST",
                    Currency = "EUR",
                    Regulators = new[] { "BaFin" },
                    SlaPostingMaxHours = 24,
                    RiskClass = "MEDIUM_LOW",
                    EarlyEscalationEnabled = false,
                    PaymentRails = new[] { "TARGET2", "SEPA", "SWIFT" },
                    SupportsRTGS = true,
                    SupportsSAMOS = false,
                    SupportsSASWITCH = false,
                    SupportsEFT = true,
                    ApiEndpoint = "https://api.korenet.cloud",
                    VaultType = "INSTITUTIONAL",
                    ComplianceLevel = "TIER_1_GLOBAL",
                    WeeklyLimit = 5000000000.00m,
                    DailyLimit = 1500000000.00m,
                    SingleTransactionLimit = 500000000.00m,
                    MultiSigThreshold = 3,
                    PrimaryColorHex = "#0018A8",
                    SecondaryColorHex = "#FFFFFF",
                    IsActive = true
                },
                ["ABN_AMRO"] = new BankConfiguration
                {
                    BankCode = "ABN_AMRO",
                    BankName = "ABN AMRO Bank N.V.",
                    SwiftCode = "ABNANL2A",
                    BranchCode = "ABNA",
                    Country = "NL",
                    Region = "EUROPE_WEST",
                    Currency = "EUR",
                    Regulators = new[] { "DNB" },
                    SlaPostingMaxHours = 36,
                    RiskClass = "LOW",
                    EarlyEscalationEnabled = false,
                    PaymentRails = new[] { "TARGET2", "SEPA", "SWIFT" },
                    SupportsRTGS = true,
                    SupportsSAMOS = false,
                    SupportsSASWITCH = false,
                    SupportsEFT = true,
                    ApiEndpoint = "https://api.korenet.cloud",
                    VaultType = "INSTITUTIONAL",
                    ComplianceLevel = "TIER_1_REGIONAL",
                    WeeklyLimit = 2000000000.00m,
                    DailyLimit = 600000000.00m,
                    SingleTransactionLimit = 200000000.00m,
                    MultiSigThreshold = 2,
                    PrimaryColorHex = "#004C45",
                    SecondaryColorHex = "#FFD700",
                    IsActive = true
                },
                ["ING"] = new BankConfiguration
                {
                    BankCode = "ING",
                    BankName = "ING Bank N.V.",
                    SwiftCode = "INGBNL2A",
                    BranchCode = "INGB",
                    Country = "NL",
                    Region = "EUROPE_WEST",
                    Currency = "EUR",
                    Regulators = new[] { "DNB" },
                    SlaPostingMaxHours = 36,
                    RiskClass = "LOW",
                    EarlyEscalationEnabled = false,
                    PaymentRails = new[] { "TARGET2", "SEPA", "SWIFT" },
                    SupportsRTGS = true,
                    SupportsSAMOS = false,
                    SupportsSASWITCH = false,
                    SupportsEFT = true,
                    ApiEndpoint = "https://api.korenet.cloud",
                    VaultType = "INSTITUTIONAL",
                    ComplianceLevel = "TIER_1_GLOBAL",
                    WeeklyLimit = 3000000000.00m,
                    DailyLimit = 900000000.00m,
                    SingleTransactionLimit = 300000000.00m,
                    MultiSigThreshold = 2,
                    PrimaryColorHex = "#FF6200",
                    SecondaryColorHex = "#FFFFFF",
                    IsActive = true
                },
                ["RABOBANK"] = new BankConfiguration
                {
                    BankCode = "RABOBANK",
                    BankName = "Cooperatieve Rabobank U.A.",
                    SwiftCode = "RABONL2U",
                    BranchCode = "RABO",
                    Country = "NL",
                    Region = "EUROPE_WEST",
                    Currency = "EUR",
                    Regulators = new[] { "DNB" },
                    SlaPostingMaxHours = 36,
                    RiskClass = "LOW",
                    EarlyEscalationEnabled = false,
                    PaymentRails = new[] { "TARGET2", "SEPA", "SWIFT" },
                    SupportsRTGS = true,
                    SupportsSAMOS = false,
                    SupportsSASWITCH = false,
                    SupportsEFT = true,
                    ApiEndpoint = "https://api.korenet.cloud",
                    VaultType = "INSTITUTIONAL",
                    ComplianceLevel = "TIER_1_REGIONAL",
                    WeeklyLimit = 2000000000.00m,
                    DailyLimit = 600000000.00m,
                    SingleTransactionLimit = 200000000.00m,
                    MultiSigThreshold = 2,
                    PrimaryColorHex = "#FF6600",
                    SecondaryColorHex = "#003366",
                    IsActive = true
                },
                ["BNP"] = new BankConfiguration
                {
                    BankCode = "BNP",
                    BankName = "BNP Paribas S.A.",
                    SwiftCode = "BNPAFRPP",
                    BranchCode = "30004",
                    Country = "FR",
                    Region = "EUROPE_WEST",
                    Currency = "EUR",
                    Regulators = new[] { "ACPR" },
                    SlaPostingMaxHours = 24,
                    RiskClass = "MEDIUM_LOW",
                    EarlyEscalationEnabled = false,
                    PaymentRails = new[] { "TARGET2", "SEPA", "SWIFT" },
                    SupportsRTGS = true,
                    SupportsSAMOS = false,
                    SupportsSASWITCH = false,
                    SupportsEFT = true,
                    ApiEndpoint = "https://api.korenet.cloud",
                    VaultType = "INSTITUTIONAL",
                    ComplianceLevel = "TIER_1_GLOBAL",
                    WeeklyLimit = 5000000000.00m,
                    DailyLimit = 1500000000.00m,
                    SingleTransactionLimit = 500000000.00m,
                    MultiSigThreshold = 3,
                    PrimaryColorHex = "#00965E",
                    SecondaryColorHex = "#FFFFFF",
                    IsActive = true
                },
                ["BPER"] = new BankConfiguration
                {
                    BankCode = "BPER",
                    BankName = "BPER Banca S.p.A.",
                    SwiftCode = "BPMOIT22",
                    BranchCode = "05387",
                    Country = "IT",
                    Region = "EUROPE_SOUTH",
                    Currency = "EUR",
                    Regulators = new[] { "BANCA_DITALIA" },
                    SlaPostingMaxHours = 24,
                    RiskClass = "MEDIUM_LOW",
                    EarlyEscalationEnabled = false,
                    PaymentRails = new[] { "TARGET2", "SEPA", "SWIFT" },
                    SupportsRTGS = true,
                    SupportsSAMOS = false,
                    SupportsSASWITCH = false,
                    SupportsEFT = true,
                    ApiEndpoint = "https://api.korenet.cloud",
                    VaultType = "INSTITUTIONAL",
                    ComplianceLevel = "TIER_1_REGIONAL",
                    WeeklyLimit = 1000000000.00m,
                    DailyLimit = 300000000.00m,
                    SingleTransactionLimit = 100000000.00m,
                    MultiSigThreshold = 2,
                    PrimaryColorHex = "#E30613",
                    SecondaryColorHex = "#FFFFFF",
                    IsActive = true
                },
                ["BARCLAYS"] = new BankConfiguration
                {
                    BankCode = "BARCLAYS",
                    BankName = "Barclays Bank PLC",
                    SwiftCode = "BABORAZJ",
                    BranchCode = "203301",
                    Country = "GB",
                    Region = "EUROPE_WEST",
                    Currency = "GBP",
                    Regulators = new[] { "FCA", "PRA" },
                    SlaPostingMaxHours = 24,
                    RiskClass = "MEDIUM",
                    EarlyEscalationEnabled = false,
                    PaymentRails = new[] { "CHAPS", "BACS", "FPS", "SWIFT" },
                    SupportsRTGS = true,
                    SupportsSAMOS = false,
                    SupportsSASWITCH = false,
                    SupportsEFT = true,
                    ApiEndpoint = "https://api.korenet.cloud",
                    VaultType = "INSTITUTIONAL",
                    ComplianceLevel = "TIER_1_GLOBAL",
                    WeeklyLimit = 5000000000.00m,
                    DailyLimit = 1500000000.00m,
                    SingleTransactionLimit = 500000000.00m,
                    MultiSigThreshold = 3,
                    PrimaryColorHex = "#00AEEF",
                    SecondaryColorHex = "#FFFFFF",
                    IsActive = true
                },
                ["HSBC"] = new BankConfiguration
                {
                    BankCode = "HSBC",
                    BankName = "HSBC Holdings plc",
                    SwiftCode = "HSBCHKHH",
                    BranchCode = "400001",
                    Country = "GB",
                    Region = "EUROPE_WEST",
                    Currency = "GBP",
                    Regulators = new[] { "FCA", "PRA", "HKMA" },
                    SlaPostingMaxHours = 24,
                    RiskClass = "MEDIUM_LOW",
                    EarlyEscalationEnabled = false,
                    PaymentRails = new[] { "CHAPS", "BACS", "FPS", "SWIFT", "RTGS_HK" },
                    SupportsRTGS = true,
                    SupportsSAMOS = false,
                    SupportsSASWITCH = false,
                    SupportsEFT = true,
                    ApiEndpoint = "https://api.korenet.cloud",
                    VaultType = "INSTITUTIONAL",
                    ComplianceLevel = "TIER_1_GLOBAL",
                    WeeklyLimit = 10000000000.00m,
                    DailyLimit = 3000000000.00m,
                    SingleTransactionLimit = 1000000000.00m,
                    MultiSigThreshold = 3,
                    PrimaryColorHex = "#DB0011",
                    SecondaryColorHex = "#FFFFFF",
                    IsActive = true
                },

                // =====================================================
                // ASIA / MIDDLE EAST BANKS
                // =====================================================
                ["BANK_OF_CHINA"] = new BankConfiguration
                {
                    BankCode = "BANK_OF_CHINA",
                    BankName = "Bank of China Limited",
                    SwiftCode = "BKCHCNBJ",
                    BranchCode = "104100",
                    Country = "CN",
                    Region = "ASIA_EAST",
                    Currency = "CNY",
                    Regulators = new[] { "PBOC" },
                    SlaPostingMaxHours = 24,
                    RiskClass = "MEDIUM",
                    EarlyEscalationEnabled = false,
                    PaymentRails = new[] { "CNAPS", "CIPS", "SWIFT" },
                    SupportsRTGS = true,
                    SupportsSAMOS = false,
                    SupportsSASWITCH = false,
                    SupportsEFT = true,
                    ApiEndpoint = "https://api.korenet.cloud",
                    VaultType = "INSTITUTIONAL",
                    ComplianceLevel = "TIER_1_GLOBAL",
                    WeeklyLimit = 10000000000.00m,
                    DailyLimit = 3000000000.00m,
                    SingleTransactionLimit = 1000000000.00m,
                    MultiSigThreshold = 3,
                    PrimaryColorHex = "#C41230",
                    SecondaryColorHex = "#FFFFFF",
                    IsActive = true
                },
                ["EMIRATES_NBD"] = new BankConfiguration
                {
                    BankCode = "EMIRATES_NBD",
                    BankName = "Emirates NBD Bank PJSC",
                    SwiftCode = "EABORAZJ",
                    BranchCode = "033",
                    Country = "AE",
                    Region = "MIDDLE_EAST",
                    Currency = "AED",
                    Regulators = new[] { "CBUAE" },
                    SlaPostingMaxHours = 12,
                    RiskClass = "MEDIUM",
                    EarlyEscalationEnabled = false,
                    PaymentRails = new[] { "UAEFTS", "SWIFT" },
                    SupportsRTGS = true,
                    SupportsSAMOS = false,
                    SupportsSASWITCH = false,
                    SupportsEFT = true,
                    ApiEndpoint = "https://api.korenet.cloud",
                    VaultType = "INSTITUTIONAL",
                    ComplianceLevel = "TIER_1_REGIONAL",
                    WeeklyLimit = 2000000000.00m,
                    DailyLimit = 600000000.00m,
                    SingleTransactionLimit = 200000000.00m,
                    MultiSigThreshold = 2,
                    PrimaryColorHex = "#003366",
                    SecondaryColorHex = "#FFD700",
                    IsActive = true
                },

                // =====================================================
                // GLOBAL PAYMENT PROVIDERS
                // =====================================================
                ["WISE"] = new BankConfiguration
                {
                    BankCode = "WISE",
                    BankName = "Wise Payments Limited",
                    SwiftCode = "TRWIBEB1",
                    BranchCode = "WISE",
                    Country = "GB",
                    Region = "GLOBAL",
                    Currency = "GBP",
                    Regulators = new[] { "FCA", "FSCA" },
                    SlaPostingMaxHours = 1,
                    RiskClass = "LOW",
                    EarlyEscalationEnabled = true,
                    PaymentRails = new[] { "WISE_INSTANT", "FPS", "SEPA", "SWIFT" },
                    SupportsRTGS = false,
                    SupportsSAMOS = false,
                    SupportsSASWITCH = false,
                    SupportsEFT = true,
                    ApiEndpoint = "https://api.korenet.cloud",
                    VaultType = "PAYMENT_PROVIDER",
                    ComplianceLevel = "TIER_1_FINTECH",
                    WeeklyLimit = 500000000.00m,
                    DailyLimit = 150000000.00m,
                    SingleTransactionLimit = 50000000.00m,
                    MultiSigThreshold = 2,
                    PrimaryColorHex = "#00B9FF",
                    SecondaryColorHex = "#163300",
                    IsActive = true
                }
            };
        }

        private Dictionary<string, RegionalOverlay> InitializeRegionalOverlays()
        {
            return new Dictionary<string, RegionalOverlay>(StringComparer.OrdinalIgnoreCase)
            {
                ["AFRICA_SOUTH"] = new RegionalOverlay
                {
                    Region = "AFRICA_SOUTH",
                    DefaultTimezone = "Africa/Johannesburg",
                    DefaultCutoffTime = "16:00",
                    DefaultSettlementWindow = "T+0",
                    PrimaryRegulators = new[] { "SARB", "FSCA" },
                    SupportedRails = new[] { "RTGS", "SAMOS", "SASWITCH", "EFT", "SWIFT" },
                    DefaultCurrency = "ZAR",
                    ComplianceFramework = "FIC_ACT",
                    AmlRequirements = new[] { "FICA", "POCA", "FATF" }
                },
                ["AMERICAS_NORTH"] = new RegionalOverlay
                {
                    Region = "AMERICAS_NORTH",
                    DefaultTimezone = "America/New_York",
                    DefaultCutoffTime = "17:00",
                    DefaultSettlementWindow = "T+0",
                    PrimaryRegulators = new[] { "OCC", "FED", "FDIC" },
                    SupportedRails = new[] { "FEDWIRE", "ACH", "CHIPS", "SWIFT" },
                    DefaultCurrency = "USD",
                    ComplianceFramework = "BSA_AML",
                    AmlRequirements = new[] { "BSA", "OFAC", "FATF" }
                },
                ["EUROPE_WEST"] = new RegionalOverlay
                {
                    Region = "EUROPE_WEST",
                    DefaultTimezone = "Europe/London",
                    DefaultCutoffTime = "16:00",
                    DefaultSettlementWindow = "T+0",
                    PrimaryRegulators = new[] { "ECB", "FCA", "BaFin", "DNB" },
                    SupportedRails = new[] { "TARGET2", "SEPA", "CHAPS", "BACS", "FPS", "SWIFT" },
                    DefaultCurrency = "EUR",
                    ComplianceFramework = "AMLD6",
                    AmlRequirements = new[] { "AMLD6", "FATF", "PSD2" }
                },
                ["EUROPE_SOUTH"] = new RegionalOverlay
                {
                    Region = "EUROPE_SOUTH",
                    DefaultTimezone = "Europe/Rome",
                    DefaultCutoffTime = "16:00",
                    DefaultSettlementWindow = "T+0",
                    PrimaryRegulators = new[] { "ECB", "BANCA_DITALIA" },
                    SupportedRails = new[] { "TARGET2", "SEPA", "SWIFT" },
                    DefaultCurrency = "EUR",
                    ComplianceFramework = "AMLD6",
                    AmlRequirements = new[] { "AMLD6", "FATF" }
                },
                ["ASIA_EAST"] = new RegionalOverlay
                {
                    Region = "ASIA_EAST",
                    DefaultTimezone = "Asia/Shanghai",
                    DefaultCutoffTime = "16:00",
                    DefaultSettlementWindow = "T+0",
                    PrimaryRegulators = new[] { "PBOC", "CBIRC" },
                    SupportedRails = new[] { "CNAPS", "CIPS", "SWIFT" },
                    DefaultCurrency = "CNY",
                    ComplianceFramework = "PBOC_AML",
                    AmlRequirements = new[] { "PBOC_AML", "FATF" }
                },
                ["MIDDLE_EAST"] = new RegionalOverlay
                {
                    Region = "MIDDLE_EAST",
                    DefaultTimezone = "Asia/Dubai",
                    DefaultCutoffTime = "14:00",
                    DefaultSettlementWindow = "T+0",
                    PrimaryRegulators = new[] { "CBUAE" },
                    SupportedRails = new[] { "UAEFTS", "SWIFT" },
                    DefaultCurrency = "AED",
                    ComplianceFramework = "CBUAE_AML",
                    AmlRequirements = new[] { "CBUAE_AML", "FATF" }
                },
                ["GLOBAL"] = new RegionalOverlay
                {
                    Region = "GLOBAL",
                    DefaultTimezone = "UTC",
                    DefaultCutoffTime = "23:59",
                    DefaultSettlementWindow = "T+0",
                    PrimaryRegulators = new[] { "FCA", "FSCA" },
                    SupportedRails = new[] { "SWIFT", "SEPA", "FPS", "WISE_INSTANT" },
                    DefaultCurrency = "GBP",
                    ComplianceFramework = "MULTI_JURISDICTION",
                    AmlRequirements = new[] { "FATF", "AMLD6", "FCA_AML" }
                }
            };
        }
    }

    /// <summary>
    /// Bank configuration model
    /// </summary>
    public class BankConfiguration
    {
        public string BankCode { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string BranchCode { get; set; } = string.Empty;
        public string Country { get; set; } = string.Empty;
        public string Region { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public string[] Regulators { get; set; } = Array.Empty<string>();
        public int SlaPostingMaxHours { get; set; }
        public string RiskClass { get; set; } = string.Empty;
        public bool EarlyEscalationEnabled { get; set; }
        public string[] PaymentRails { get; set; } = Array.Empty<string>();
        public bool SupportsRTGS { get; set; }
        public bool SupportsSAMOS { get; set; }
        public bool SupportsSASWITCH { get; set; }
        public bool SupportsEFT { get; set; }
        public string ApiEndpoint { get; set; } = string.Empty;
        public string VaultType { get; set; } = string.Empty;
        public string ComplianceLevel { get; set; } = string.Empty;
        public decimal WeeklyLimit { get; set; }
        public decimal DailyLimit { get; set; }
        public decimal SingleTransactionLimit { get; set; }
        public int MultiSigThreshold { get; set; }
        public string PrimaryColorHex { get; set; } = string.Empty;
        public string SecondaryColorHex { get; set; } = string.Empty;
        public bool IsActive { get; set; }
        public string? Timezone { get; set; }
        public string? CutoffTime { get; set; }
        public string? SettlementWindow { get; set; }
    }

    /// <summary>
    /// Regional overlay configuration
    /// </summary>
    public class RegionalOverlay
    {
        public string Region { get; set; } = string.Empty;
        public string DefaultTimezone { get; set; } = string.Empty;
        public string DefaultCutoffTime { get; set; } = string.Empty;
        public string DefaultSettlementWindow { get; set; } = string.Empty;
        public string[] PrimaryRegulators { get; set; } = Array.Empty<string>();
        public string[] SupportedRails { get; set; } = Array.Empty<string>();
        public string DefaultCurrency { get; set; } = string.Empty;
        public string ComplianceFramework { get; set; } = string.Empty;
        public string[] AmlRequirements { get; set; } = Array.Empty<string>();
    }
}
