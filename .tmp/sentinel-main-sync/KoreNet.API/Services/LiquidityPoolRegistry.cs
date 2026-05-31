using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Caching.Distributed;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services
{
    public class LiquidityPoolRegistry : ILiquidityPoolRegistry
    {
        private readonly ILogger<LiquidityPoolRegistry> _logger;
        private readonly IServiceScopeFactory _scopeFactory;
        private readonly IDistributedCache _cache;

        private static readonly DistributedCacheEntryOptions PoolTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromDays(365) };

        private static string PoolKey(string poolId) => $"liquidity:pool:{poolId}";
        private static string AllocKey(string poolId) => $"liquidity:allocs:{poolId}";
        private const string AllPoolIdsKey = "liquidity:pool:index";

        public LiquidityPoolRegistry(
            ILogger<LiquidityPoolRegistry> logger,
            IServiceScopeFactory scopeFactory,
            IDistributedCache cache)
        {
            _logger = logger;
            _scopeFactory = scopeFactory;
            _cache = cache;

            // Fire-and-forget initialization (only sets keys that don't already exist)
            _ = InitializeDefaultPoolsAsync();
        }

        private async Task InitializeDefaultPoolsAsync()
        {
            var defaultPools = new List<LiquidityPoolInfo>
            {
                new LiquidityPoolInfo
                {
                    PoolId = "FNB-20B-ZAR-POOL",
                    PoolName = "FNB 20B ZAR Liquidity Pool",
                    BankCode = "FNB",
                    BankName = "First National Bank",
                    SwiftCode = "FIRNZAJJ",
                    Currency = "ZAR",
                    TotalCapacity = 20_000_000_000m,
                    AvailableCapacity = 20_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "FNB-SOVEREIGN-VAULT-20B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "FNB 20B ZAR Liquidity Pool",
                        ["operator"] = "InstitutionalVaultController",
                        ["rollback_method"] = "Quantum Time-Lock Auto-Rollback"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "ABSA-10B-ZAR-POOL",
                    PoolName = "ABSA 10B ZAR Sovereign Vault Pool",
                    BankCode = "ABSA",
                    BankName = "ABSA Bank Limited",
                    SwiftCode = "ABSAZAJJ",
                    Currency = "ZAR",
                    TotalCapacity = 10_000_000_000m,
                    AvailableCapacity = 10_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "ABSA-SOVEREIGN-VAULT-10B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "ABSA Sovereign Vault",
                        ["operator"] = "ABSASovereignVaultController",
                        ["branch_code"] = "632005"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "CAPITEC-5B-ZAR-POOL",
                    PoolName = "Capitec 5B ZAR Business Pool",
                    BankCode = "CAPITEC",
                    BankName = "Capitec Bank",
                    SwiftCode = "CABLZAJJ",
                    Currency = "ZAR",
                    TotalCapacity = 5_000_000_000m,
                    AvailableCapacity = 5_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "CAPITEC-BUSINESS-VAULT-5B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Capitec Business Liquidity Pool",
                        ["operator"] = "CapitecBusinessVaultController"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "NEDBANK-10B-ZAR-POOL",
                    PoolName = "Nedbank 10B ZAR Corporate Pool",
                    BankCode = "NEDBANK",
                    BankName = "Nedbank Limited",
                    SwiftCode = "NEDSZAJJ",
                    Currency = "ZAR",
                    TotalCapacity = 10_000_000_000m,
                    AvailableCapacity = 10_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "NEDBANK-CORPORATE-VAULT-10B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Nedbank Corporate Liquidity Pool",
                        ["operator"] = "NedbankCorporateVaultController"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "STANDARD-BANK-15B-ZAR-POOL",
                    PoolName = "Standard Bank 15B ZAR Treasury Pool",
                    BankCode = "STANDARD",
                    BankName = "Standard Bank of South Africa",
                    SwiftCode = "SBZAZAJJ",
                    Currency = "ZAR",
                    TotalCapacity = 15_000_000_000m,
                    AvailableCapacity = 15_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "STANDARD-BANK-TREASURY-VAULT-15B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Standard Bank Treasury Pool",
                        ["operator"] = "StandardBankTreasuryController"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "INVESTEC-EUR-39.5T-POOL",
                    PoolName = "Investec 39.5T EUR Nostro Pool",
                    BankCode = "INVESTEC",
                    BankName = "Investec Bank Limited",
                    SwiftCode = "IVESZAJJXXX",
                    Currency = "EUR",
                    TotalCapacity = 39_500_000_000_000m,
                    AvailableCapacity = 39_500_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "INVESTEC-NOSTRO-EUR-39.5T",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Investec Nostro EUR Pool",
                        ["operator"] = "InvestecNostroController",
                        ["nostro_type"] = "INFINITY"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "ABN-AMRO-10B-EUR-POOL",
                    PoolName = "ABN AMRO 10B EUR Liquidity Pool",
                    BankCode = "ABNAMRO",
                    BankName = "ABN AMRO Bank N.V.",
                    SwiftCode = "ABNANL2A",
                    Currency = "EUR",
                    TotalCapacity = 10_000_000_000m,
                    AvailableCapacity = 10_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "ABN-AMRO-TREASURY-VAULT-10B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "ABN AMRO Treasury Pool",
                        ["operator"] = "ABNAMROTreasuryController",
                        ["region"] = "Netherlands",
                        ["regulatory_jurisdiction"] = "EU"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "WISE-5B-MULTI-POOL",
                    PoolName = "Wise 5B Multi-Currency Liquidity Pool",
                    BankCode = "WISE",
                    BankName = "Wise Payments Limited",
                    SwiftCode = "TRWIBEB1",
                    Currency = "MULTI",
                    TotalCapacity = 5_000_000_000m,
                    AvailableCapacity = 5_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "WISE-MULTI-CURRENCY-VAULT-5B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Wise Multi-Currency Pool",
                        ["operator"] = "WisePaymentsController",
                        ["supported_currencies"] = "EUR,USD,GBP,ZAR,AUD,CAD,CHF,JPY,SGD,HKD",
                        ["settlement_type"] = "T+0",
                        ["api_integration"] = "WISE_API_V3"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "REVOLUT-5B-MULTI-POOL",
                    PoolName = "Revolut 5B Multi-Currency Liquidity Pool",
                    BankCode = "REVOLUT",
                    BankName = "Revolut Ltd",
                    SwiftCode = "REVOGB2L",
                    Currency = "MULTI",
                    TotalCapacity = 5_000_000_000m,
                    AvailableCapacity = 5_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "REVOLUT-MULTI-CURRENCY-VAULT-5B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Revolut Business Pool",
                        ["operator"] = "RevolutBusinessController",
                        ["supported_currencies"] = "EUR,USD,GBP,ZAR,AUD,CAD,CHF,JPY,SGD,HKD,PLN,CZK,SEK,NOK,DKK",
                        ["settlement_type"] = "T+0",
                        ["api_integration"] = "REVOLUT_BUSINESS_API_V2"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "CITIBANK-50B-USD-POOL",
                    PoolName = "Citibank 50B USD Global Liquidity Pool",
                    BankCode = "CITIBANK",
                    BankName = "Citibank N.A.",
                    SwiftCode = "CITIUS33",
                    Currency = "USD",
                    TotalCapacity = 50_000_000_000m,
                    AvailableCapacity = 50_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "CITIBANK-GLOBAL-TREASURY-VAULT-50B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Citibank Global Treasury Pool",
                        ["operator"] = "CitibankGlobalTreasuryController",
                        ["region"] = "Global",
                        ["regulatory_jurisdiction"] = "US"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "JPM-100B-USD-POOL",
                    PoolName = "JP Morgan 100B USD Institutional Pool",
                    BankCode = "JPM",
                    BankName = "JPMorgan Chase Bank N.A.",
                    SwiftCode = "CHASUS33",
                    Currency = "USD",
                    TotalCapacity = 100_000_000_000m,
                    AvailableCapacity = 100_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "JPM-INSTITUTIONAL-VAULT-100B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "JP Morgan Institutional Pool",
                        ["operator"] = "JPMInstitutionalController",
                        ["region"] = "Global",
                        ["regulatory_jurisdiction"] = "US"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "FIDELITY-25B-USD-POOL",
                    PoolName = "Fidelity 25B USD Investment Pool",
                    BankCode = "FIDELITY",
                    BankName = "Fidelity Investments",
                    SwiftCode = "FIDEUS33",
                    Currency = "USD",
                    TotalCapacity = 25_000_000_000m,
                    AvailableCapacity = 25_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "FIDELITY-INVESTMENT-VAULT-25B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Fidelity Investment Pool",
                        ["operator"] = "FidelityInvestmentController",
                        ["region"] = "US",
                        ["regulatory_jurisdiction"] = "US"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "BOFA-75B-USD-POOL",
                    PoolName = "Bank of America 75B USD Corporate Pool",
                    BankCode = "BOFA",
                    BankName = "Bank of America N.A.",
                    SwiftCode = "BOFAUS3N",
                    Currency = "USD",
                    TotalCapacity = 75_000_000_000m,
                    AvailableCapacity = 75_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "BOFA-CORPORATE-VAULT-75B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Bank of America Corporate Pool",
                        ["operator"] = "BOFACorporateController",
                        ["region"] = "US",
                        ["regulatory_jurisdiction"] = "US"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "BARCLAYS-30B-GBP-POOL",
                    PoolName = "Barclays 30B GBP UK Pool",
                    BankCode = "BARCLAYS",
                    BankName = "Barclays Bank PLC",
                    SwiftCode = "BARCGB22",
                    Currency = "GBP",
                    TotalCapacity = 30_000_000_000m,
                    AvailableCapacity = 30_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "BARCLAYS-UK-TREASURY-VAULT-30B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Barclays UK Treasury Pool",
                        ["operator"] = "BarclaysUKTreasuryController",
                        ["region"] = "UK",
                        ["regulatory_jurisdiction"] = "UK"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "HSBC-UK-40B-GBP-POOL",
                    PoolName = "HSBC UK 40B GBP Pool",
                    BankCode = "HSBC-UK",
                    BankName = "HSBC UK Bank PLC",
                    SwiftCode = "HBUKGB4B",
                    Currency = "GBP",
                    TotalCapacity = 40_000_000_000m,
                    AvailableCapacity = 40_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "HSBC-UK-TREASURY-VAULT-40B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "HSBC UK Treasury Pool",
                        ["operator"] = "HSBCUKTreasuryController",
                        ["region"] = "UK",
                        ["regulatory_jurisdiction"] = "UK"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "BOC-HK-50B-HKD-POOL",
                    PoolName = "Bank of China HK 50B HKD Pool",
                    BankCode = "BOC-HK",
                    BankName = "Bank of China (Hong Kong) Limited",
                    SwiftCode = "BKCHHKHH",
                    Currency = "HKD",
                    TotalCapacity = 50_000_000_000m,
                    AvailableCapacity = 50_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "BOC-HK-TREASURY-VAULT-50B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Bank of China HK Treasury Pool",
                        ["operator"] = "BOCHKTreasuryController",
                        ["region"] = "Hong Kong",
                        ["regulatory_jurisdiction"] = "HK"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "HSBC-HK-30B-HKD-POOL",
                    PoolName = "HSBC Hong Kong 30B HKD Pool",
                    BankCode = "HSBC-HK",
                    BankName = "The Hongkong and Shanghai Banking Corporation Limited",
                    SwiftCode = "HSBCHKHH",
                    Currency = "HKD",
                    TotalCapacity = 30_000_000_000m,
                    AvailableCapacity = 30_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "HSBC-HK-TREASURY-VAULT-30B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "HSBC Hong Kong Treasury Pool",
                        ["operator"] = "HSBCHKTreasuryController",
                        ["region"] = "Hong Kong",
                        ["regulatory_jurisdiction"] = "HK"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "LLOYDS-25B-GBP-POOL",
                    PoolName = "Lloyds Bank 25B GBP Pool",
                    BankCode = "LLOYDS",
                    BankName = "Lloyds Bank PLC",
                    SwiftCode = "LOYDGB2L",
                    Currency = "GBP",
                    TotalCapacity = 25_000_000_000m,
                    AvailableCapacity = 25_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "LLOYDS-UK-TREASURY-VAULT-25B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Lloyds UK Treasury Pool",
                        ["operator"] = "LloydsUKTreasuryController",
                        ["region"] = "UK",
                        ["regulatory_jurisdiction"] = "UK"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "UBS-50B-CHF-POOL",
                    PoolName = "UBS 50B CHF Pool",
                    BankCode = "UBS",
                    BankName = "UBS AG",
                    SwiftCode = "UBSWCHZH",
                    Currency = "CHF",
                    TotalCapacity = 50_000_000_000m,
                    AvailableCapacity = 50_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "UBS-SWISS-TREASURY-VAULT-50B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "UBS Swiss Treasury Pool",
                        ["operator"] = "UBSSwissTreasuryController",
                        ["region"] = "Switzerland",
                        ["regulatory_jurisdiction"] = "CH"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "DEUTSCHE-40B-EUR-POOL",
                    PoolName = "Deutsche Bank 40B EUR Pool",
                    BankCode = "DEUTSCHE",
                    BankName = "Deutsche Bank AG",
                    SwiftCode = "DEUTDEFF",
                    Currency = "EUR",
                    TotalCapacity = 40_000_000_000m,
                    AvailableCapacity = 40_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "DEUTSCHE-TREASURY-VAULT-40B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Deutsche Bank Treasury Pool",
                        ["operator"] = "DeutscheBankTreasuryController",
                        ["region"] = "Germany",
                        ["regulatory_jurisdiction"] = "EU"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "MACQUARIE-20B-AUD-POOL",
                    PoolName = "Macquarie Bank 20B AUD Pool",
                    BankCode = "MACQUARIE",
                    BankName = "Macquarie Bank Limited",
                    SwiftCode = "MACQAU2S",
                    Currency = "AUD",
                    TotalCapacity = 20_000_000_000m,
                    AvailableCapacity = 20_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "MACQUARIE-TREASURY-VAULT-20B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Macquarie Bank Treasury Pool",
                        ["operator"] = "MacquarieTreasuryController",
                        ["region"] = "Australia",
                        ["regulatory_jurisdiction"] = "AU"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "METROBANK-MANILA-10B-PHP-POOL",
                    PoolName = "Metro Bank Manila 10B PHP Pool",
                    BankCode = "METROBANK-MANILA",
                    BankName = "Metropolitan Bank and Trust Company",
                    SwiftCode = "MBTCPHMM",
                    Currency = "PHP",
                    TotalCapacity = 10_000_000_000m,
                    AvailableCapacity = 10_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "METROBANK-MANILA-TREASURY-VAULT-10B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Metro Bank Manila Treasury Pool",
                        ["operator"] = "MetroBankManilaTreasuryController",
                        ["region"] = "Philippines",
                        ["regulatory_jurisdiction"] = "PH"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "CDC-MANILA-5B-PHP-POOL",
                    PoolName = "CDC Manila 5B PHP Pool",
                    BankCode = "CDC-MANILA",
                    BankName = "China Development Corporation Manila",
                    SwiftCode = "CDCMPHMM",
                    Currency = "PHP",
                    TotalCapacity = 5_000_000_000m,
                    AvailableCapacity = 5_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "CDC-MANILA-TREASURY-VAULT-5B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "CDC Manila Treasury Pool",
                        ["operator"] = "CDCManilaTreasuryController",
                        ["region"] = "Philippines",
                        ["regulatory_jurisdiction"] = "PH"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "HAMILTON-RESERVE-10B-USD-POOL",
                    PoolName = "Hamilton Reserve Bank 10B USD Pool",
                    BankCode = "HAMILTON",
                    BankName = "Hamilton Reserve Bank",
                    SwiftCode = "HMRBUS33",
                    Currency = "USD",
                    TotalCapacity = 10_000_000_000m,
                    AvailableCapacity = 10_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "HAMILTON-RESERVE-VAULT-10B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Hamilton Reserve Treasury Pool",
                        ["operator"] = "HamiltonReserveTreasuryController",
                        ["region"] = "Caribbean",
                        ["regulatory_jurisdiction"] = "KN"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "BARCLAYS-SUISSE-20B-CHF-POOL",
                    PoolName = "Barclays Suisse 20B CHF Pool",
                    BankCode = "BARCLAYS-SUISSE",
                    BankName = "Barclays Bank (Suisse) SA",
                    SwiftCode = "BARCCHZZ",
                    Currency = "CHF",
                    TotalCapacity = 20_000_000_000m,
                    AvailableCapacity = 20_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "BARCLAYS-SUISSE-TREASURY-VAULT-20B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Barclays Suisse Treasury Pool",
                        ["operator"] = "BarclaysSuisseTreasuryController",
                        ["region"] = "Switzerland",
                        ["regulatory_jurisdiction"] = "CH"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "WELLS-FARGO-60B-USD-POOL",
                    PoolName = "Wells Fargo 60B USD Pool",
                    BankCode = "WELLSFARGO",
                    BankName = "Wells Fargo Bank N.A.",
                    SwiftCode = "WFBIUS6S",
                    Currency = "USD",
                    TotalCapacity = 60_000_000_000m,
                    AvailableCapacity = 60_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "WELLS-FARGO-TREASURY-VAULT-60B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Wells Fargo Treasury Pool",
                        ["operator"] = "WellsFargoTreasuryController",
                        ["region"] = "US",
                        ["regulatory_jurisdiction"] = "US"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "STANBIC-UGANDA-5B-UGX-POOL",
                    PoolName = "Stanbic Uganda 5B UGX Pool",
                    BankCode = "STANBIC-UGANDA",
                    BankName = "Stanbic Bank Uganda Limited",
                    SwiftCode = "SBICUGKX",
                    Currency = "UGX",
                    TotalCapacity = 5_000_000_000m,
                    AvailableCapacity = 5_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "STANBIC-UGANDA-TREASURY-VAULT-5B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Stanbic Uganda Treasury Pool",
                        ["operator"] = "StanbicUgandaTreasuryController",
                        ["region"] = "Uganda",
                        ["regulatory_jurisdiction"] = "UG"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "STANBIC-GHANA-5B-GHS-POOL",
                    PoolName = "Stanbic Ghana 5B GHS Pool",
                    BankCode = "STANBIC-GHANA",
                    BankName = "Stanbic Bank Ghana Limited",
                    SwiftCode = "SBICGHAC",
                    Currency = "GHS",
                    TotalCapacity = 5_000_000_000m,
                    AvailableCapacity = 5_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "STANBIC-GHANA-TREASURY-VAULT-5B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Stanbic Ghana Treasury Pool",
                        ["operator"] = "StanbicGhanaTreasuryController",
                        ["region"] = "Ghana",
                        ["regulatory_jurisdiction"] = "GH"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "STANBIC-ZIMBABWE-5B-ZWL-POOL",
                    PoolName = "Stanbic Zimbabwe 5B ZWL Pool",
                    BankCode = "STANBIC-ZIMBABWE",
                    BankName = "Stanbic Bank Zimbabwe Limited",
                    SwiftCode = "SBICZWHX",
                    Currency = "ZWL",
                    TotalCapacity = 5_000_000_000m,
                    AvailableCapacity = 5_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "STANBIC-ZIMBABWE-TREASURY-VAULT-5B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Stanbic Zimbabwe Treasury Pool",
                        ["operator"] = "StanbicZimbabweTreasuryController",
                        ["region"] = "Zimbabwe",
                        ["regulatory_jurisdiction"] = "ZW"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "ABSA-GHANA-5B-GHS-POOL",
                    PoolName = "ABSA Ghana 5B GHS Pool",
                    BankCode = "ABSA-GHANA",
                    BankName = "ABSA Bank Ghana Limited",
                    SwiftCode = "BARCGHAC",
                    Currency = "GHS",
                    TotalCapacity = 5_000_000_000m,
                    AvailableCapacity = 5_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "ABSA-GHANA-TREASURY-VAULT-5B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "ABSA Ghana Treasury Pool",
                        ["operator"] = "ABSAGhanaTreasuryController",
                        ["region"] = "Ghana",
                        ["regulatory_jurisdiction"] = "GH"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "CALBANK-GHANA-3B-GHS-POOL",
                    PoolName = "CalBank Ghana 3B GHS Pool",
                    BankCode = "CALBANK",
                    BankName = "CalBank PLC",
                    SwiftCode = "CALGGHAS",
                    Currency = "GHS",
                    TotalCapacity = 3_000_000_000m,
                    AvailableCapacity = 3_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "CALBANK-GHANA-TREASURY-VAULT-3B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "CalBank Ghana Treasury Pool",
                        ["operator"] = "CalBankGhanaTreasuryController",
                        ["region"] = "Ghana",
                        ["regulatory_jurisdiction"] = "GH"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "BANKABC-ZIMBABWE-3B-ZWL-POOL",
                    PoolName = "Bank ABC Zimbabwe 3B ZWL Pool",
                    BankCode = "BANKABC-ZW",
                    BankName = "African Banking Corporation Zimbabwe",
                    SwiftCode = "FMBZZWHX",
                    Currency = "ZWL",
                    TotalCapacity = 3_000_000_000m,
                    AvailableCapacity = 3_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "BANKABC-ZIMBABWE-TREASURY-VAULT-3B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Bank ABC Zimbabwe Treasury Pool",
                        ["operator"] = "BankABCZimbabweTreasuryController",
                        ["region"] = "Zimbabwe",
                        ["regulatory_jurisdiction"] = "ZW"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "BANKABC-KENYA-3B-KES-POOL",
                    PoolName = "Bank ABC Kenya 3B KES Pool",
                    BankCode = "BANKABC-KE",
                    BankName = "African Banking Corporation Kenya",
                    SwiftCode = "ABCLKENA",
                    Currency = "KES",
                    TotalCapacity = 3_000_000_000m,
                    AvailableCapacity = 3_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "BANKABC-KENYA-TREASURY-VAULT-3B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Bank ABC Kenya Treasury Pool",
                        ["operator"] = "BankABCKenyaTreasuryController",
                        ["region"] = "Kenya",
                        ["regulatory_jurisdiction"] = "KE"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "BANKABC-UGANDA-3B-UGX-POOL",
                    PoolName = "Bank ABC Uganda 3B UGX Pool",
                    BankCode = "BANKABC-UG",
                    BankName = "African Banking Corporation Uganda",
                    SwiftCode = "FMBZUGKA",
                    Currency = "UGX",
                    TotalCapacity = 3_000_000_000m,
                    AvailableCapacity = 3_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "BANKABC-UGANDA-TREASURY-VAULT-3B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Bank ABC Uganda Treasury Pool",
                        ["operator"] = "BankABCUgandaTreasuryController",
                        ["region"] = "Uganda",
                        ["regulatory_jurisdiction"] = "UG"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "BANK-OF-UGANDA-10B-UGX-POOL",
                    PoolName = "Bank of Uganda 10B UGX Pool",
                    BankCode = "BOU",
                    BankName = "Bank of Uganda",
                    SwiftCode = "UGBAUGKA",
                    Currency = "UGX",
                    TotalCapacity = 10_000_000_000m,
                    AvailableCapacity = 10_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "BANK-OF-UGANDA-TREASURY-VAULT-10B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Bank of Uganda Central Bank Pool",
                        ["operator"] = "BankOfUgandaTreasuryController",
                        ["region"] = "Uganda",
                        ["regulatory_jurisdiction"] = "UG"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "EQUITY-BCDC-5B-CDF-POOL",
                    PoolName = "Equity BCDC 5B CDF Pool",
                    BankCode = "EQUITY-BCDC",
                    BankName = "Equity BCDC",
                    SwiftCode = "BCDCCDKI",
                    Currency = "CDF",
                    TotalCapacity = 5_000_000_000m,
                    AvailableCapacity = 5_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "EQUITY-BCDC-TREASURY-VAULT-5B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Equity BCDC Treasury Pool",
                        ["operator"] = "EquityBCDCTreasuryController",
                        ["region"] = "DRC",
                        ["regulatory_jurisdiction"] = "CD"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "EQUITY-UGANDA-5B-UGX-POOL",
                    PoolName = "Equity Bank Uganda 5B UGX Pool",
                    BankCode = "EQUITY-UGANDA",
                    BankName = "Equity Bank Uganda Limited",
                    SwiftCode = "EQBLUGKA",
                    Currency = "UGX",
                    TotalCapacity = 5_000_000_000m,
                    AvailableCapacity = 5_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "EQUITY-UGANDA-TREASURY-VAULT-5B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Equity Bank Uganda Treasury Pool",
                        ["operator"] = "EquityUgandaTreasuryController",
                        ["region"] = "Uganda",
                        ["regulatory_jurisdiction"] = "UG"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "EXIM-UGANDA-3B-UGX-POOL",
                    PoolName = "Exim Bank Uganda 3B UGX Pool",
                    BankCode = "EXIM-UGANDA",
                    BankName = "Exim Bank Uganda Limited",
                    SwiftCode = "EXTNUGKA",
                    Currency = "UGX",
                    TotalCapacity = 3_000_000_000m,
                    AvailableCapacity = 3_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "EXIM-UGANDA-TREASURY-VAULT-3B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Exim Bank Uganda Treasury Pool",
                        ["operator"] = "EximUgandaTreasuryController",
                        ["region"] = "Uganda",
                        ["regulatory_jurisdiction"] = "UG"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "GCB-GHANA-5B-GHS-POOL",
                    PoolName = "GCB Bank Ghana 5B GHS Pool",
                    BankCode = "GCB",
                    BankName = "GCB Bank Limited",
                    SwiftCode = "GHCBGHAC",
                    Currency = "GHS",
                    TotalCapacity = 5_000_000_000m,
                    AvailableCapacity = 5_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "GCB-GHANA-TREASURY-VAULT-5B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "GCB Bank Ghana Treasury Pool",
                        ["operator"] = "GCBGhanaTreasuryController",
                        ["region"] = "Ghana",
                        ["regulatory_jurisdiction"] = "GH"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "BOG-GHANA-20B-GHS-POOL",
                    PoolName = "Bank of Ghana 20B GHS Pool",
                    BankCode = "BOG",
                    BankName = "Bank of Ghana",
                    SwiftCode = "BAGHGHAC",
                    Currency = "GHS",
                    TotalCapacity = 20_000_000_000m,
                    AvailableCapacity = 20_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "BOG-GHANA-CENTRAL-VAULT-20B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Bank of Ghana Central Bank Pool",
                        ["operator"] = "BankOfGhanaTreasuryController",
                        ["region"] = "Ghana",
                        ["regulatory_jurisdiction"] = "GH"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "ACCESS-BOTSWANA-3B-BWP-POOL",
                    PoolName = "Access Bank Botswana 3B BWP Pool",
                    BankCode = "ACCESS-BOTSWANA",
                    BankName = "Access Bank Botswana Limited",
                    SwiftCode = "FMBZBWGA",
                    Currency = "BWP",
                    TotalCapacity = 3_000_000_000m,
                    AvailableCapacity = 3_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "ACCESS-BOTSWANA-TREASURY-VAULT-3B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Access Bank Botswana Treasury Pool",
                        ["operator"] = "AccessBotswanaTreasuryController",
                        ["region"] = "Botswana",
                        ["regulatory_jurisdiction"] = "BW"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "AFRICAN-BANK-5B-ZAR-POOL",
                    PoolName = "African Bank 5B ZAR Pool",
                    BankCode = "AFRICAN-BANK",
                    BankName = "African Bank Limited",
                    SwiftCode = "AFRCZAJJ",
                    Currency = "ZAR",
                    TotalCapacity = 5_000_000_000m,
                    AvailableCapacity = 5_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "AFRICAN-BANK-TREASURY-VAULT-5B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "African Bank Treasury Pool",
                        ["operator"] = "AfricanBankTreasuryController",
                        ["region"] = "South Africa",
                        ["regulatory_jurisdiction"] = "ZA"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "ACCESS-BANK-SA-5B-ZAR-POOL",
                    PoolName = "Access Bank South Africa 5B ZAR Pool",
                    BankCode = "ACCESS-BANK-SA",
                    BankName = "Access Bank South Africa",
                    SwiftCode = "BATHZAJJ",
                    Currency = "ZAR",
                    TotalCapacity = 5_000_000_000m,
                    AvailableCapacity = 5_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "ACCESS-BANK-SA-TREASURY-VAULT-5B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Access Bank SA Treasury Pool",
                        ["operator"] = "AccessBankSATreasuryController",
                        ["region"] = "South Africa",
                        ["regulatory_jurisdiction"] = "ZA"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "ITHALA-3B-ZAR-POOL",
                    PoolName = "Ithala Bank 3B ZAR Pool",
                    BankCode = "ITHALA",
                    BankName = "Ithala SOC Limited",
                    SwiftCode = "ITHLZAJJ",
                    Currency = "ZAR",
                    TotalCapacity = 3_000_000_000m,
                    AvailableCapacity = 3_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "ITHALA-TREASURY-VAULT-3B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Ithala Bank Treasury Pool",
                        ["operator"] = "IthalaTreasuryController",
                        ["region"] = "South Africa",
                        ["regulatory_jurisdiction"] = "ZA"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "SASFIN-5B-ZAR-POOL",
                    PoolName = "Sasfin Bank 5B ZAR Pool",
                    BankCode = "SASFIN",
                    BankName = "Sasfin Bank Limited",
                    SwiftCode = "SASFZAJJ",
                    Currency = "ZAR",
                    TotalCapacity = 5_000_000_000m,
                    AvailableCapacity = 5_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "SASFIN-TREASURY-VAULT-5B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Sasfin Bank Treasury Pool",
                        ["operator"] = "SasfinTreasuryController",
                        ["region"] = "South Africa",
                        ["regulatory_jurisdiction"] = "ZA"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "BIDVEST-5B-ZAR-POOL",
                    PoolName = "Bidvest Bank 5B ZAR Pool",
                    BankCode = "BIDVEST",
                    BankName = "Bidvest Bank Limited",
                    SwiftCode = "BIDZAJJ",
                    Currency = "ZAR",
                    TotalCapacity = 5_000_000_000m,
                    AvailableCapacity = 5_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "BIDVEST-TREASURY-VAULT-5B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Bidvest Bank Treasury Pool",
                        ["operator"] = "BidvestTreasuryController",
                        ["region"] = "South Africa",
                        ["regulatory_jurisdiction"] = "ZA"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "TYMEBANK-5B-ZAR-POOL",
                    PoolName = "TymeBank 5B ZAR Pool",
                    BankCode = "TYMEBANK",
                    BankName = "TymeBank Limited",
                    SwiftCode = "CBZAZAJJ",
                    Currency = "ZAR",
                    TotalCapacity = 5_000_000_000m,
                    AvailableCapacity = 5_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "TYMEBANK-TREASURY-VAULT-5B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "TymeBank Treasury Pool",
                        ["operator"] = "TymeBankTreasuryController",
                        ["region"] = "South Africa",
                        ["regulatory_jurisdiction"] = "ZA"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "PAYONEER-10B-USD-POOL",
                    PoolName = "Payoneer 10B USD Pool",
                    BankCode = "PAYONEER",
                    BankName = "Payoneer Global Inc",
                    SwiftCode = "PAYOUS33",
                    Currency = "USD",
                    TotalCapacity = 10_000_000_000m,
                    AvailableCapacity = 10_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "PAYONEER-TREASURY-VAULT-10B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Payoneer Global Treasury Pool",
                        ["operator"] = "PayoneerTreasuryController",
                        ["region"] = "Global",
                        ["regulatory_jurisdiction"] = "US"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "BINANCE-50B-USDT-POOL",
                    PoolName = "Binance 50B USDT Pool",
                    BankCode = "BINANCE",
                    BankName = "Binance Holdings Limited",
                    SwiftCode = "BINAUS33",
                    Currency = "USDT",
                    TotalCapacity = 50_000_000_000m,
                    AvailableCapacity = 50_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "BINANCE-TREASURY-VAULT-50B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Binance Exchange Treasury Pool",
                        ["operator"] = "BinanceTreasuryController",
                        ["region"] = "Global",
                        ["regulatory_jurisdiction"] = "KY"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "OKX-30B-USDT-POOL",
                    PoolName = "OKX 30B USDT Pool",
                    BankCode = "OKX",
                    BankName = "OKX Exchange",
                    SwiftCode = "OKXUS33",
                    Currency = "USDT",
                    TotalCapacity = 30_000_000_000m,
                    AvailableCapacity = 30_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "OKX-TREASURY-VAULT-30B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "OKX Exchange Treasury Pool",
                        ["operator"] = "OKXTreasuryController",
                        ["region"] = "Global",
                        ["regulatory_jurisdiction"] = "SC"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "KRAKEN-20B-USD-POOL",
                    PoolName = "Kraken 20B USD Pool",
                    BankCode = "KRAKEN",
                    BankName = "Kraken Digital Asset Exchange",
                    SwiftCode = "KRKNUS33",
                    Currency = "USD",
                    TotalCapacity = 20_000_000_000m,
                    AvailableCapacity = 20_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "KRAKEN-TREASURY-VAULT-20B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Kraken Exchange Treasury Pool",
                        ["operator"] = "KrakenTreasuryController",
                        ["region"] = "Global",
                        ["regulatory_jurisdiction"] = "US"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "COINBASE-40B-USD-POOL",
                    PoolName = "Coinbase 40B USD Pool",
                    BankCode = "COINBASE",
                    BankName = "Coinbase Global Inc",
                    SwiftCode = "COINUS33",
                    Currency = "USD",
                    TotalCapacity = 40_000_000_000m,
                    AvailableCapacity = 40_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "COINBASE-TREASURY-VAULT-40B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Coinbase Exchange Treasury Pool",
                        ["operator"] = "CoinbaseTreasuryController",
                        ["region"] = "Global",
                        ["regulatory_jurisdiction"] = "US"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "SPECTRACOIN-5B-EUR-POOL",
                    PoolName = "SpectraCoin 5B EUR Pool",
                    BankCode = "SPECTRACOIN",
                    BankName = "SpectraCoin UAB",
                    SwiftCode = "SPECLT22",
                    Currency = "EUR",
                    TotalCapacity = 5_000_000_000m,
                    AvailableCapacity = 5_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "SPECTRACOIN-TREASURY-VAULT-5B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "SpectraCoin Treasury Pool",
                        ["operator"] = "SpectraCoinTreasuryController",
                        ["region"] = "Europe",
                        ["regulatory_jurisdiction"] = "LT"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "VALE-100B-USD-POOL",
                    PoolName = "Vale 100B USD Pool",
                    BankCode = "VALE",
                    BankName = "Vale S.A.",
                    SwiftCode = "VALEBR33",
                    Currency = "USD",
                    TotalCapacity = 100_000_000_000m,
                    AvailableCapacity = 100_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "VALE-TREASURY-VAULT-100B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Vale Corporate Treasury Pool",
                        ["operator"] = "ValeTreasuryController",
                        ["region"] = "Brazil",
                        ["regulatory_jurisdiction"] = "BR"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "UPSTREAM-10B-USD-POOL",
                    PoolName = "Upstream 10B USD Pool",
                    BankCode = "UPSTREAM",
                    BankName = "Upstream Exchange",
                    SwiftCode = "UPSTUS33",
                    Currency = "USD",
                    TotalCapacity = 10_000_000_000m,
                    AvailableCapacity = 10_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "UPSTREAM-TREASURY-VAULT-10B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Upstream Exchange Treasury Pool",
                        ["operator"] = "UpstreamTreasuryController",
                        ["region"] = "Global",
                        ["regulatory_jurisdiction"] = "US"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "OVEX-5B-ZAR-POOL",
                    PoolName = "OVEX 5B ZAR Pool",
                    BankCode = "OVEX",
                    BankName = "OVEX (Pty) Ltd",
                    SwiftCode = "OVEXZAJJ",
                    Currency = "ZAR",
                    TotalCapacity = 5_000_000_000m,
                    AvailableCapacity = 5_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "OVEX-TREASURY-VAULT-5B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "OVEX Exchange Treasury Pool",
                        ["operator"] = "OVEXTreasuryController",
                        ["region"] = "South Africa",
                        ["regulatory_jurisdiction"] = "ZA"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "VALE-100B-USD-POOL-RJ",
                    PoolName = "Vale S.A. 100B USD Pool (Rio de Janeiro)",
                    BankCode = "VALE-RJ",
                    BankName = "Vale S.A.",
                    SwiftCode = "VALEBRRJ",
                    Currency = "USD",
                    TotalCapacity = 100_000_000_000m,
                    AvailableCapacity = 100_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "VALE-TREASURY-VAULT-100B-RJ",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Vale S.A. Corporate Treasury Pool",
                        ["operator"] = "ValeTreasuryController",
                        ["region"] = "Brazil",
                        ["regulatory_jurisdiction"] = "BR"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "KASIKORN-20B-THB-POOL",
                    PoolName = "Kasikorn Bank 20B THB Pool",
                    BankCode = "KASIKORN",
                    BankName = "Kasikorn Bank PCL",
                    SwiftCode = "KASITHBK",
                    Currency = "THB",
                    TotalCapacity = 20_000_000_000m,
                    AvailableCapacity = 20_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "KASIKORN-TREASURY-VAULT-20B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Kasikorn Bank Treasury Pool",
                        ["operator"] = "KasikornTreasuryController",
                        ["region"] = "Thailand",
                        ["regulatory_jurisdiction"] = "TH"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "KB-BANK-30B-KRW-POOL",
                    PoolName = "KB Kookmin Bank 30B KRW Pool",
                    BankCode = "KB-BANK",
                    BankName = "KB Kookmin Bank",
                    SwiftCode = "CZNBKRSE",
                    Currency = "KRW",
                    TotalCapacity = 30_000_000_000_000m,
                    AvailableCapacity = 30_000_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "KB-BANK-TREASURY-VAULT-30T",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "KB Kookmin Bank Treasury Pool",
                        ["operator"] = "KBBankTreasuryController",
                        ["region"] = "South Korea",
                        ["regulatory_jurisdiction"] = "KR"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "MANDIRI-50B-IDR-POOL",
                    PoolName = "Bank Mandiri 50B IDR Pool",
                    BankCode = "MANDIRI",
                    BankName = "Bank Mandiri (Persero) Tbk",
                    SwiftCode = "BMRIIDJA",
                    Currency = "IDR",
                    TotalCapacity = 50_000_000_000_000m,
                    AvailableCapacity = 50_000_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "MANDIRI-TREASURY-VAULT-50T",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Bank Mandiri Treasury Pool",
                        ["operator"] = "MandiriTreasuryController",
                        ["region"] = "Indonesia",
                        ["regulatory_jurisdiction"] = "ID"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "LLOYDS-OF-LONDON-50B-GBP-POOL",
                    PoolName = "Lloyd's of London 50B GBP Pool",
                    BankCode = "LLOYDS-OF-LONDON",
                    BankName = "Lloyd's of London",
                    SwiftCode = "LLOYGB2L",
                    Currency = "GBP",
                    TotalCapacity = 50_000_000_000m,
                    AvailableCapacity = 50_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "LLOYDS-OF-LONDON-TREASURY-VAULT-50B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Lloyd's of London Insurance Treasury Pool",
                        ["operator"] = "LloydsOfLondonTreasuryController",
                        ["region"] = "UK",
                        ["regulatory_jurisdiction"] = "GB"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "COMMONWEALTH-RESERVE-100B-USD-POOL",
                    PoolName = "Commonwealth Reserve 100B USD Pool",
                    BankCode = "COMMONWEALTH-RESERVE",
                    BankName = "Commonwealth Reserve Bank",
                    SwiftCode = "CWRBUS33",
                    Currency = "USD",
                    TotalCapacity = 100_000_000_000m,
                    AvailableCapacity = 100_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "COMMONWEALTH-RESERVE-TREASURY-VAULT-100B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Commonwealth Reserve Treasury Pool",
                        ["operator"] = "CommonwealthReserveTreasuryController",
                        ["region"] = "Global",
                        ["regulatory_jurisdiction"] = "US"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "ING-BANK-30B-EUR-POOL",
                    PoolName = "ING Bank 30B EUR Pool",
                    BankCode = "ING",
                    BankName = "ING Bank N.V.",
                    SwiftCode = "INGBNL2A",
                    Currency = "EUR",
                    TotalCapacity = 30_000_000_000m,
                    AvailableCapacity = 30_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "ING-BANK-TREASURY-VAULT-30B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "ING Bank Treasury Pool",
                        ["operator"] = "INGBankTreasuryController",
                        ["region"] = "Netherlands",
                        ["regulatory_jurisdiction"] = "NL"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "CURRENCY-CLOUD-10B-MULTI-POOL",
                    PoolName = "Currency Cloud 10B Multi Pool",
                    BankCode = "CURRENCY-CLOUD",
                    BankName = "Currency Cloud Limited",
                    SwiftCode = "CCLDGB2L",
                    Currency = "MULTI",
                    TotalCapacity = 10_000_000_000m,
                    AvailableCapacity = 10_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "CURRENCY-CLOUD-TREASURY-VAULT-10B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Currency Cloud Treasury Pool",
                        ["operator"] = "CurrencyCloudTreasuryController",
                        ["region"] = "UK",
                        ["regulatory_jurisdiction"] = "GB"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "DISCOVERY-BANK-5B-ZAR-POOL",
                    PoolName = "Discovery Bank 5B ZAR Pool",
                    BankCode = "DISCOVERY",
                    BankName = "Discovery Bank Limited",
                    SwiftCode = "DISCZAJJXXX",
                    Currency = "ZAR",
                    TotalCapacity = 5_000_000_000m,
                    AvailableCapacity = 5_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "DISCOVERY-TREASURY-VAULT-5B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Discovery Bank Treasury Pool",
                        ["operator"] = "DiscoveryTreasuryController",
                        ["region"] = "South Africa",
                        ["regulatory_jurisdiction"] = "ZA"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "UBA-20B-NGN-POOL",
                    PoolName = "United Bank for Africa 20B NGN Pool",
                    BankCode = "UBA",
                    BankName = "United Bank for Africa Plc",
                    SwiftCode = "UNAFNGLA",
                    Currency = "NGN",
                    TotalCapacity = 20_000_000_000_000m,
                    AvailableCapacity = 20_000_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "UBA-TREASURY-VAULT-20T",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "UBA Treasury Pool",
                        ["operator"] = "UBATreasuryController",
                        ["region"] = "Nigeria",
                        ["regulatory_jurisdiction"] = "NG"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "ECOBANK-15B-XOF-POOL",
                    PoolName = "Ecobank 15B XOF Pool",
                    BankCode = "ECOBANK",
                    BankName = "Ecobank Transnational Incorporated",
                    SwiftCode = "ECOCTGTG",
                    Currency = "XOF",
                    TotalCapacity = 15_000_000_000_000m,
                    AvailableCapacity = 15_000_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "ECOBANK-TREASURY-VAULT-15T",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Ecobank Treasury Pool",
                        ["operator"] = "EcobankTreasuryController",
                        ["region"] = "West Africa",
                        ["regulatory_jurisdiction"] = "TG"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "STANCHART-HK-30B-HKD-POOL",
                    PoolName = "Standard Chartered Hong Kong 30B HKD Pool",
                    BankCode = "STANCHART-HK",
                    BankName = "Standard Chartered Bank (Hong Kong) Limited",
                    SwiftCode = "SCBLHKHH",
                    Currency = "HKD",
                    TotalCapacity = 30_000_000_000m,
                    AvailableCapacity = 30_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "STANCHART-HK-TREASURY-VAULT-30B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Standard Chartered HK Treasury Pool",
                        ["operator"] = "StanChartHKTreasuryController",
                        ["region"] = "Hong Kong",
                        ["regulatory_jurisdiction"] = "HK"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "STANCHART-LONDON-40B-GBP-POOL",
                    PoolName = "Standard Chartered London 40B GBP Pool",
                    BankCode = "STANCHART-LONDON",
                    BankName = "Standard Chartered Bank PLC",
                    SwiftCode = "SCBLGB2L",
                    Currency = "GBP",
                    TotalCapacity = 40_000_000_000m,
                    AvailableCapacity = 40_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "STANCHART-LONDON-TREASURY-VAULT-40B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Standard Chartered London Treasury Pool",
                        ["operator"] = "StanChartLondonTreasuryController",
                        ["region"] = "UK",
                        ["regulatory_jurisdiction"] = "GB"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "STANCHART-BOTSWANA-5B-BWP-POOL",
                    PoolName = "Standard Chartered Botswana 5B BWP Pool",
                    BankCode = "STANCHART-BOTSWANA",
                    BankName = "Standard Chartered Bank Botswana Limited",
                    SwiftCode = "SCBLBWGX",
                    Currency = "BWP",
                    TotalCapacity = 5_000_000_000m,
                    AvailableCapacity = 5_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "STANCHART-BOTSWANA-TREASURY-VAULT-5B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Standard Chartered Botswana Treasury Pool",
                        ["operator"] = "StanChartBotswanaTreasuryController",
                        ["region"] = "Botswana",
                        ["regulatory_jurisdiction"] = "BW"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "STANCHART-SINGAPORE-50B-SGD-POOL",
                    PoolName = "Standard Chartered Singapore 50B SGD Pool",
                    BankCode = "STANCHART-SINGAPORE",
                    BankName = "Standard Chartered Bank (Singapore) Limited",
                    SwiftCode = "SCBLSGSG",
                    Currency = "SGD",
                    TotalCapacity = 50_000_000_000m,
                    AvailableCapacity = 50_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "STANCHART-SINGAPORE-TREASURY-VAULT-50B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Standard Chartered Singapore Treasury Pool",
                        ["operator"] = "StanChartSingaporeTreasuryController",
                        ["region"] = "Singapore",
                        ["regulatory_jurisdiction"] = "SG"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "STANCHART-SA-10B-ZAR-POOL",
                    PoolName = "Standard Chartered South Africa 10B ZAR Pool",
                    BankCode = "STANCHART-SA",
                    BankName = "Standard Chartered Bank South Africa",
                    SwiftCode = "SCBLZAJJ",
                    Currency = "ZAR",
                    TotalCapacity = 10_000_000_000m,
                    AvailableCapacity = 10_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "STANCHART-SA-TREASURY-VAULT-10B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Standard Chartered SA Treasury Pool",
                        ["operator"] = "StanChartSATreasuryController",
                        ["region"] = "South Africa",
                        ["regulatory_jurisdiction"] = "ZA"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "MASTERCARD-100B-USD-POOL",
                    PoolName = "Mastercard 100B USD Pool",
                    BankCode = "MASTERCARD",
                    BankName = "Mastercard International Incorporated",
                    SwiftCode = "MASTUS33",
                    Currency = "USD",
                    TotalCapacity = 100_000_000_000m,
                    AvailableCapacity = 100_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "MASTERCARD-TREASURY-VAULT-100B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Mastercard Global Treasury Pool",
                        ["operator"] = "MastercardTreasuryController",
                        ["region"] = "Global",
                        ["regulatory_jurisdiction"] = "US"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "VISA-150B-USD-POOL",
                    PoolName = "Visa 150B USD Pool",
                    BankCode = "VISA",
                    BankName = "Visa Inc.",
                    SwiftCode = "VISAUS33",
                    Currency = "USD",
                    TotalCapacity = 150_000_000_000m,
                    AvailableCapacity = 150_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "VISA-TREASURY-VAULT-150B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Visa Global Treasury Pool",
                        ["operator"] = "VisaTreasuryController",
                        ["region"] = "Global",
                        ["regulatory_jurisdiction"] = "US"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "DISCOVERY-CARD-5B-ZAR-POOL",
                    PoolName = "Discovery Card 5B ZAR Pool",
                    BankCode = "DISCOVERY-CARD",
                    BankName = "Discovery Card Services",
                    SwiftCode = "DISCZAJJ",
                    Currency = "ZAR",
                    TotalCapacity = 5_000_000_000m,
                    AvailableCapacity = 5_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "DISCOVERY-CARD-TREASURY-VAULT-5B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Discovery Card Treasury Pool",
                        ["operator"] = "DiscoveryCardTreasuryController",
                        ["region"] = "South Africa",
                        ["regulatory_jurisdiction"] = "ZA"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "AMEX-80B-USD-POOL",
                    PoolName = "American Express 80B USD Pool",
                    BankCode = "AMEX",
                    BankName = "American Express Company",
                    SwiftCode = "AETCUS33",
                    Currency = "USD",
                    TotalCapacity = 80_000_000_000m,
                    AvailableCapacity = 80_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "AMEX-TREASURY-VAULT-80B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "American Express Global Treasury Pool",
                        ["operator"] = "AmexTreasuryController",
                        ["region"] = "Global",
                        ["regulatory_jurisdiction"] = "US"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "DINERS-20B-USD-POOL",
                    PoolName = "Diners Club 20B USD Pool",
                    BankCode = "DINERS",
                    BankName = "Diners Club International",
                    SwiftCode = "DCINUS33",
                    Currency = "USD",
                    TotalCapacity = 20_000_000_000m,
                    AvailableCapacity = 20_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "DINERS-TREASURY-VAULT-20B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "Diners Club Global Treasury Pool",
                        ["operator"] = "DinersTreasuryController",
                        ["region"] = "Global",
                        ["regulatory_jurisdiction"] = "US"
                    }
                },
                new LiquidityPoolInfo
                {
                    PoolId = "UNIONPAY-200B-CNY-POOL",
                    PoolName = "UnionPay 200B CNY Pool",
                    BankCode = "UNIONPAY",
                    BankName = "China UnionPay Co., Ltd.",
                    SwiftCode = "CUPCCNSH",
                    Currency = "CNY",
                    TotalCapacity = 200_000_000_000m,
                    AvailableCapacity = 200_000_000_000m,
                    ReservedCapacity = 0m,
                    VaultId = "UNIONPAY-TREASURY-VAULT-200B",
                    Status = "ACTIVE",
                    OmniVisionEnabled = true,
                    TreasuryAttached = true,
                    Metadata = new Dictionary<string, string>
                    {
                        ["source_fund"] = "UnionPay Global Treasury Pool",
                        ["operator"] = "UnionPayTreasuryController",
                        ["region"] = "China",
                        ["regulatory_jurisdiction"] = "CN"
                    }
                }
            };

            foreach (var pool in defaultPools)
            {
                // Only initialise if key doesn't exist yet (avoids overwriting live capacity data)
                if (await _cache.GetStringAsync(PoolKey(pool.PoolId)) == null)
                {
                    await _cache.SetStringAsync(PoolKey(pool.PoolId), JsonSerializer.Serialize(pool), PoolTtl);
                    await _cache.SetStringAsync(AllocKey(pool.PoolId), JsonSerializer.Serialize(new List<CreditAllocationRecord>()), PoolTtl);
                }
            }

            // Build pool ID index (only set if not already present to avoid race on startup)
            if (await _cache.GetStringAsync(AllPoolIdsKey) == null)
            {
                var ids = defaultPools.Select(p => p.PoolId).ToList();
                await _cache.SetStringAsync(AllPoolIdsKey, JsonSerializer.Serialize(ids), PoolTtl);
            }

            _logger.LogInformation("Initialized {Count} default liquidity pools", defaultPools.Count);
        }

        private async Task<LiquidityPoolInfo?> GetPoolFromCacheAsync(string poolId, CancellationToken ct = default)
        {
            var raw = await _cache.GetStringAsync(PoolKey(poolId), ct);
            return raw != null ? JsonSerializer.Deserialize<LiquidityPoolInfo>(raw) : null;
        }

        private async Task SetPoolInCacheAsync(LiquidityPoolInfo pool, CancellationToken ct = default)
        {
            await _cache.SetStringAsync(PoolKey(pool.PoolId), JsonSerializer.Serialize(pool), PoolTtl, ct);
        }

        private async Task<List<CreditAllocationRecord>> GetAllocsAsync(string poolId, CancellationToken ct = default)
        {
            var raw = await _cache.GetStringAsync(AllocKey(poolId), ct);
            return raw != null ? JsonSerializer.Deserialize<List<CreditAllocationRecord>>(raw)! : new List<CreditAllocationRecord>();
        }

        private async Task SetAllocsAsync(string poolId, List<CreditAllocationRecord> allocs, CancellationToken ct = default)
        {
            await _cache.SetStringAsync(AllocKey(poolId), JsonSerializer.Serialize(allocs), PoolTtl, ct);
        }

        public async Task<LiquidityPoolInfo?> GetPoolAsync(string poolId, CancellationToken ct = default)
        {
            return await GetPoolFromCacheAsync(poolId, ct);
        }

        public async Task<LiquidityPoolInfo?> GetPoolByBankAsync(string bankCode, CancellationToken ct = default)
        {
            // Scan known pools — a real implementation would maintain a bank-code index; this is acceptable for the current pool count
            var allPools = await GetAllPoolsAsync(ct);
            return allPools.FirstOrDefault(p =>
                p.BankCode.Equals(bankCode, StringComparison.OrdinalIgnoreCase) ||
                p.BankName.Contains(bankCode, StringComparison.OrdinalIgnoreCase));
        }

        public async Task<IEnumerable<LiquidityPoolInfo>> GetAllPoolsAsync(CancellationToken ct = default)
        {
            // Return all pools whose keys are known; we scan the index key
            var indexRaw = await _cache.GetStringAsync(AllPoolIdsKey, ct);
            if (indexRaw == null) return Enumerable.Empty<LiquidityPoolInfo>();
            var poolIds = JsonSerializer.Deserialize<List<string>>(indexRaw)!;
            var result = new List<LiquidityPoolInfo>();
            foreach (var id in poolIds)
            {
                var pool = await GetPoolFromCacheAsync(id, ct);
                if (pool != null) result.Add(pool);
            }
            return result;
        }

        public async Task<LiquidityPoolInfo> RegisterOrUpdatePoolAsync(LiquidityPoolInfo pool, CancellationToken ct = default)
        {
            pool.UpdatedAt = DateTime.UtcNow;

            var existing = await GetPoolFromCacheAsync(pool.PoolId, ct);
            if (existing != null)
            {
                existing.PoolName = pool.PoolName;
                existing.TotalCapacity = pool.TotalCapacity;
                existing.AvailableCapacity = pool.AvailableCapacity;
                existing.ReservedCapacity = pool.ReservedCapacity;
                if (existing.ReservedCapacity < 0)
                {
                    existing.ReservedCapacity = 0;
                }
                if (existing.AvailableCapacity + existing.ReservedCapacity > existing.TotalCapacity)
                {
                    existing.AvailableCapacity = Math.Max(0, existing.TotalCapacity - existing.ReservedCapacity);
                }
                existing.Status = pool.Status;
                existing.OmniVisionEnabled = pool.OmniVisionEnabled;
                existing.TreasuryAttached = pool.TreasuryAttached;
                existing.UpdatedAt = DateTime.UtcNow;
                await SetPoolInCacheAsync(existing, ct);
            }
            else
            {
                await SetPoolInCacheAsync(pool, ct);
                await _cache.SetStringAsync(AllocKey(pool.PoolId), JsonSerializer.Serialize(new List<CreditAllocationRecord>()), PoolTtl, ct);
                // Add to index
                var idxRaw = await _cache.GetStringAsync(AllPoolIdsKey, ct);
                var ids = idxRaw != null ? JsonSerializer.Deserialize<List<string>>(idxRaw)! : new List<string>();
                if (!ids.Contains(pool.PoolId)) { ids.Add(pool.PoolId); }
                await _cache.SetStringAsync(AllPoolIdsKey, JsonSerializer.Serialize(ids), PoolTtl, ct);
            }

            using (var scope = _scopeFactory.CreateScope())
            {
                var auditTrail = scope.ServiceProvider.GetRequiredService<IAuditTrail>();
                await auditTrail.LogAsync("LiquidityPoolRegistered", new
                {
                    poolId = pool.PoolId,
                    poolName = pool.PoolName,
                    bankCode = pool.BankCode,
                    totalCapacity = pool.TotalCapacity,
                    currency = pool.Currency
                });
            }

            _logger.LogInformation("Registered/Updated liquidity pool {PoolId} with capacity {Capacity} {Currency}",
                pool.PoolId, pool.TotalCapacity, pool.Currency);

            return pool;
        }

        public async Task<bool> ReserveCapacityAsync(string poolId, decimal amount, string allocationId, CancellationToken ct = default)
        {
            var pool = await GetPoolFromCacheAsync(poolId, ct);
            if (pool == null)
            {
                _logger.LogWarning("Pool {PoolId} not found for capacity reservation", poolId);
                return false;
            }

            if (pool.AvailableCapacity < amount)
            {
                _logger.LogWarning("Insufficient capacity in pool {PoolId}. Available: {Available}, Requested: {Requested}",
                    poolId, pool.AvailableCapacity, amount);
                return false;
            }

            pool.AvailableCapacity -= amount;
            pool.ReservedCapacity += amount;
            pool.UpdatedAt = DateTime.UtcNow;
            await SetPoolInCacheAsync(pool, ct);

            using (var scope = _scopeFactory.CreateScope())
            {
                var auditTrail = scope.ServiceProvider.GetRequiredService<IAuditTrail>();
                await auditTrail.LogAsync("LiquidityCapacityReserved", new
                {
                    poolId,
                    allocationId,
                    amount,
                    newAvailableCapacity = pool.AvailableCapacity,
                    newReservedCapacity = pool.ReservedCapacity
                });
            }

            _logger.LogInformation("Reserved {Amount} {Currency} from pool {PoolId} for allocation {AllocationId}",
                amount, pool.Currency, poolId, allocationId);

            return true;
        }

        public async Task<bool> ReleaseCapacityAsync(string poolId, decimal amount, string allocationId, CancellationToken ct = default)
        {
            var pool = await GetPoolFromCacheAsync(poolId, ct);
            if (pool == null)
            {
                _logger.LogWarning("Pool {PoolId} not found for capacity release", poolId);
                return false;
            }

            pool.AvailableCapacity += amount;
            pool.ReservedCapacity -= amount;
            pool.UpdatedAt = DateTime.UtcNow;
            await SetPoolInCacheAsync(pool, ct);

            using (var scope = _scopeFactory.CreateScope())
            {
                var auditTrail = scope.ServiceProvider.GetRequiredService<IAuditTrail>();
                await auditTrail.LogAsync("LiquidityCapacityReleased", new
                {
                    poolId,
                    allocationId,
                    amount,
                    newAvailableCapacity = pool.AvailableCapacity,
                    newReservedCapacity = pool.ReservedCapacity
                });
            }

            _logger.LogInformation("Released {Amount} {Currency} back to pool {PoolId} from allocation {AllocationId}",
                amount, pool.Currency, poolId, allocationId);

            return true;
        }

        public async Task<LiquidityPoolSnapshot> GetPoolSnapshotAsync(string poolId, CancellationToken ct = default)
        {
            var pool = await GetPoolFromCacheAsync(poolId, ct);
            if (pool == null)
            {
                return new LiquidityPoolSnapshot { PoolId = poolId, Status = "NOT_FOUND" };
            }

            var allocations = await GetAllocsAsync(poolId, ct);

            var snapshot = new LiquidityPoolSnapshot
            {
                PoolId = pool.PoolId,
                PoolName = pool.PoolName,
                TotalCapacity = pool.TotalCapacity,
                AvailableCapacity = pool.AvailableCapacity,
                ReservedCapacity = pool.ReservedCapacity,
                UtilizationRate = pool.UtilizationRate,
                ActiveAllocations = allocations.Count(a => a.AllocationStatus == "ACTIVE"),
                TotalAllocatedAmount = allocations.Where(a => a.AllocationStatus == "ACTIVE").Sum(a => a.Amount),
                SnapshotTimestamp = DateTime.UtcNow,
                Status = pool.Status
            };

            if (snapshot.UtilizationRate > 80)
                snapshot.Warnings.Add("High utilization rate - consider increasing pool capacity");

            if (snapshot.UtilizationRate > 95)
            {
                snapshot.Status = "WARNING";
                snapshot.Warnings.Add("Critical utilization rate - pool near capacity");
            }

            return snapshot;
        }

        public async Task<IEnumerable<CreditAllocationRecord>> GetPoolAllocationsAsync(string poolId, CancellationToken ct = default)
        {
            return await GetAllocsAsync(poolId, ct);
        }

        public async void AddAllocationRecord(string poolId, CreditAllocationRecord record)
        {
            var allocs = await GetAllocsAsync(poolId);
            allocs.Add(record);
            await SetAllocsAsync(poolId, allocs);
        }
    }
}
