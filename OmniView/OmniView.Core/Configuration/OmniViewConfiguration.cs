using System;
using System.Collections.Generic;

namespace OmniView.Core.Configuration
{
                public class OmniViewConfiguration
                {
                    public JobMetadata JobMetadata { get; set; } = new();
                    public DateRangeConfig DateRange { get; set; } = new();
                    public AccountFilterConfig AccountFilters { get; set; } = new();
                    public OutputConfig Outputs { get; set; } = new();
                    public OutputConfig Output => Outputs;
                    public StackOptions StackOptions { get; set; } = new();
                    public KoreNetInternalSources KoreNetSources { get; set; } = new();
                    public PaymentGatewayConfig PaymentGateways { get; set; } = new();
                    public MessagingStoreConfig MessagingStores { get; set; } = new();
                    public BankSideConfig BankSide { get; set; } = new();
                    public CardProcessorConfig CardProcessors { get; set; } = new();
                    public LickKrptUvConfig LickKrptUv { get; set; } = new();
                }

    public class JobMetadata
    {
        public string JobName { get; set; } = "OmniViewUniversalVisibility";
        public string JobId { get; set; } = string.Empty;
    }

    public class DateRangeConfig
    {
        public DateTime DateFrom { get; set; } = new DateTime(2024, 1, 1, 0, 0, 0, DateTimeKind.Utc);
        public DateTime DateTo { get; set; } = new DateTime(2025, 12, 31, 23, 59, 59, DateTimeKind.Utc);
    }

    public class AccountFilterConfig
    {
        public bool FilterByAccountsEnabled { get; set; } = false;
        public List<string> FilterAccounts { get; set; } = new();
    }

    public class OutputConfig
    {
        public string ReportOutputDir { get; set; } = "/data/omniview/reports";
        public string ExportOutputDir { get; set; } = "/data/omniview/exports";
        public string LogOutputDir { get; set; } = "/data/omniview/logs";
    }

    public class StackOptions
    {
        public bool UseDotNet9Backend { get; set; } = true;
        public bool UsePythonHelpers { get; set; } = true;
    }

    public class KoreNetInternalSources
    {
        public CoreLedgerConfig CoreLedger { get; set; } = new();
        public CustomerLedgerConfig CustomerLedger { get; set; } = new();
        public KoreVaultConfig KoreVault { get; set; } = new();
        public KoreChainConfig KoreChain { get; set; } = new();
        public FlashLoanLedgerConfig FlashLoanLedger { get; set; } = new();
        public KorePayConfig KorePay { get; set; } = new();
        public AuditDbConfig AuditDb { get; set; } = new();
        public ServiceBusConfig ServiceBus { get; set; } = new();
        public AppInsightsConfig AppInsights { get; set; } = new();
    }

    public class CoreLedgerConfig
    {
        public bool Enabled { get; set; } = true;
        public string Provider { get; set; } = "Postgres";
        public string ConnectionString { get; set; } = string.Empty;
    }

    public class CustomerLedgerConfig
    {
        public bool Enabled { get; set; } = true;
        public string Provider { get; set; } = "Postgres";
        public string ConnectionString { get; set; } = string.Empty;
    }

    public class KoreVaultConfig
    {
        public bool Enabled { get; set; } = true;
        public string Provider { get; set; } = "Postgres";
        public string ConnectionString { get; set; } = string.Empty;
    }

    public class KoreChainConfig
    {
        public bool IndexDbEnabled { get; set; } = true;
        public string IndexDbProvider { get; set; } = "Postgres";
        public string IndexDbConnectionString { get; set; } = string.Empty;
        public bool GenericChainIndexersEnabled { get; set; } = true;
        public List<ChainIndexerConfig> ChainIndexers { get; set; } = new()
        {
            new() { Name = "BTC_INDEXER", Enabled = true, Type = "BitcoinNodeOrIndexAPI", RpcUrl = "", ApiKey = "" },
            new() { Name = "ETH_INDEXER", Enabled = true, Type = "EthereumNodeOrIndexAPI", RpcUrl = "", ApiKey = "" },
            new() { Name = "USDT_TRON_INDEXER", Enabled = true, Type = "TronUSDTIndexAPI", RpcUrl = "", ApiKey = "" },
            new() { Name = "POLYGON_INDEXER", Enabled = true, Type = "PolygonNodeOrIndexAPI", RpcUrl = "", ApiKey = "" },
            new() { Name = "BSC_INDEXER", Enabled = true, Type = "BscNodeOrIndexAPI", RpcUrl = "", ApiKey = "" },
            new() { Name = "AVALANCHE_INDEXER", Enabled = true, Type = "AvalancheNodeOrIndexAPI", RpcUrl = "", ApiKey = "" },
            new() { Name = "ARBITRUM_INDEXER", Enabled = true, Type = "ArbitrumNodeOrIndexAPI", RpcUrl = "", ApiKey = "" }
        };
    }

    public class ChainIndexerConfig
    {
        public string Name { get; set; } = string.Empty;
        public bool Enabled { get; set; } = true;
        public string Type { get; set; } = string.Empty;
        public string RpcUrl { get; set; } = string.Empty;
        public string? ExpectedChainId { get; set; }
        public string ApiKey { get; set; } = string.Empty;
    }

    public class FlashLoanLedgerConfig
    {
        public bool CosmosEnabled { get; set; } = true;
        public string CosmosConnectionString { get; set; } = string.Empty;
        public bool PostgresEnabled { get; set; } = true;
        public string PostgresConnectionString { get; set; } = string.Empty;
    }

    public class KorePayConfig
    {
        public bool Enabled { get; set; } = true;
        public string Provider { get; set; } = "Postgres";
        public string ConnectionString { get; set; } = string.Empty;
    }

    public class AuditDbConfig
    {
        public bool Enabled { get; set; } = true;
        public string Provider { get; set; } = "Postgres";
        public string ConnectionString { get; set; } = string.Empty;
    }

    public class ServiceBusConfig
    {
        public bool Enabled { get; set; } = true;
        public string Namespace { get; set; } = "korenet";
        public string ConnectionString { get; set; } = string.Empty;
        public List<string> Topics { get; set; } = new()
        {
            "transactions.core",
            "transactions.bank",
            "transactions.vault",
            "transactions.chain",
            "transactions.card",
            "transactions.gateway",
            "krpt.triggers",
            "uv.events"
        };
    }

    public class AppInsightsConfig
    {
        public bool Enabled { get; set; } = true;
        public string Name { get; set; } = "korenetai";
        public string ConnectionString { get; set; } = string.Empty;
    }

        public class PaymentGatewayConfig
        {
            public bool Enabled { get; set; } = true;
            public PaystackConfig Paystack { get; set; } = new();
            public StripeConfig StripeMedialaw { get; set; } = new();
            public StripeConfig StripeInfinitePower { get; set; } = new();
            public PayPalConfig PayPal { get; set; } = new();
            public OvexConfig Ovex { get; set; } = new();
            public GenericGatewayConfig Flutterwave { get; set; } = new();
            public GenericGatewayConfig Razorpay { get; set; } = new();
            public GenericGatewayConfig Skrill { get; set; } = new();
            public GenericGatewayConfig Paytm { get; set; } = new();
            public GenericGatewayConfig Payeer { get; set; } = new();
            public GenericGatewayConfig PerfectMoney { get; set; } = new();
            public WiseConfig Wise { get; set; } = new();
            public GenericGatewayConfig Revolut { get; set; } = new();
        }

    public class PaystackConfig
    {
        public bool Enabled { get; set; } = true;
        public string SecretKey { get; set; } = string.Empty;
        public string WebhookLogDbConnection { get; set; } = string.Empty;
        public string ApiBaseUrl { get; set; } = "https://api.paystack.co";
    }

    public class StripeConfig
    {
        public bool Enabled { get; set; } = true;
        public string SecretKey { get; set; } = string.Empty;
        public string WebhookDbConnection { get; set; } = string.Empty;
    }

    public class PayPalConfig
    {
        public bool Enabled { get; set; } = true;
        public string ApiBaseUrl { get; set; } = "https://api.paypal.com";
        public string WebhookDbConnection { get; set; } = string.Empty;
        public string ClientId { get; set; } = string.Empty;
        public string ClientSecret { get; set; } = string.Empty;
    }

    public class OvexConfig
    {
        public bool Enabled { get; set; } = true;
        public string ApiBaseUrl { get; set; } = "https://api.ovex.io";
        public string ApiKey { get; set; } = string.Empty;
        public string DbConnection { get; set; } = string.Empty;
    }

    public class WiseConfig
    {
        public bool Enabled { get; set; } = true;
        public string ApiBaseUrl { get; set; } = "https://api.transferwise.com";
        public string ApiToken { get; set; } = string.Empty;
        public string ProfileId { get; set; } = string.Empty;
        public string DbConnection { get; set; } = string.Empty;
    }

    public class GenericGatewayConfig
    {
        public bool Enabled { get; set; } = true;
        public string ApiBaseUrl { get; set; } = string.Empty;
        public string ApiKey { get; set; } = string.Empty;
        public string LogDbConnection { get; set; } = string.Empty;
    }

    public class MessagingStoreConfig
    {
        public SwiftStoreConfig SwiftStore { get; set; } = new();
        public Iso20022StoreConfig Iso20022Store { get; set; } = new();
    }

    public class SwiftStoreConfig
    {
        public bool Enabled { get; set; } = true;
        public string Provider { get; set; } = "Postgres";
        public string ConnectionString { get; set; } = string.Empty;
        public List<string> MessageTypes { get; set; } = new() { "MT103", "MT910", "MT199", "MT202", "MT202COV" };
    }

    public class Iso20022StoreConfig
    {
        public bool Enabled { get; set; } = true;
        public string Provider { get; set; } = "Postgres";
        public string ConnectionString { get; set; } = string.Empty;
        public List<string> MessageTypes { get; set; } = new() { "pacs.008", "pacs.009", "camt.053", "camt.054" };
    }

    public class BankSideConfig
    {
        public bool BankCoreApisEnabled { get; set; } = true;
        public List<BankCoreSystemConfig> BankCoreSystems { get; set; } = new()
        {
            new() { Name = "FNB_CORE", Enabled = true, Type = "CoreBankingAPI", BaseUrl = "", AuthType = "OAuth2" },
            new() { Name = "ABSA_CORE", Enabled = true, Type = "CoreBankingAPI", BaseUrl = "", AuthType = "OAuth2" },
            new() { Name = "STANDARD_BANK_CORE", Enabled = true, Type = "CoreBankingAPI", BaseUrl = "", AuthType = "OAuth2" },
            new() { Name = "NEDBANK_CORE", Enabled = true, Type = "CoreBankingAPI", BaseUrl = "", AuthType = "OAuth2" },
            new() { Name = "CAPITEC_CORE", Enabled = true, Type = "CoreBankingAPI", BaseUrl = "", AuthType = "OAuth2" },
            new() { Name = "INVESTEC_CORE", Enabled = true, Type = "CoreBankingAPI", BaseUrl = "", AuthType = "OAuth2" },
            new() { Name = "DISCOVERY_CORE", Enabled = true, Type = "CoreBankingAPI", BaseUrl = "", AuthType = "OAuth2" },
            new() { Name = "JPM_CORE", Enabled = true, Type = "HostToHostOrAPIGateway", BaseUrl = "", AuthType = "mTLS" },
            new() { Name = "HSBC_CORE", Enabled = true, Type = "HostToHostOrAPIGateway", BaseUrl = "", AuthType = "mTLS" },
            new() { Name = "BANK_OF_AMERICA_CORE", Enabled = true, Type = "HostToHostOrAPIGateway", BaseUrl = "", AuthType = "mTLS" },
            new() { Name = "BARCLAYS_CORE", Enabled = true, Type = "CoreBankingAPI", BaseUrl = "", AuthType = "OAuth2" },
            new() { Name = "DEUTSCHE_CORE", Enabled = true, Type = "CoreBankingAPI", BaseUrl = "", AuthType = "OAuth2" },
            new() { Name = "EMIRATES_NBD_CORE", Enabled = true, Type = "CoreBankingAPI", BaseUrl = "", AuthType = "OAuth2" },
            new() { Name = "EMIRATES_ISLAMIC_CORE", Enabled = true, Type = "CoreBankingAPI", BaseUrl = "", AuthType = "OAuth2" },
            new() { Name = "WELLS_FARGO_CORE", Enabled = true, Type = "HostToHostOrAPIGateway", BaseUrl = "", AuthType = "mTLS" },
            new() { Name = "CITIBANK_CORE", Enabled = true, Type = "HostToHostOrAPIGateway", BaseUrl = "", AuthType = "mTLS" }
        };
        public bool OpenBankingAggregatorsEnabled { get; set; } = true;
        public List<OpenBankingProviderConfig> OpenBankingProviders { get; set; } = new()
        {
            new() { Name = "YAPILY", Enabled = true, BaseUrl = "https://api.yapily.com", ApiKey = "" },
            new() { Name = "PLAID", Enabled = true, BaseUrl = "https://api.plaid.com", ApiKey = "" },
            new() { Name = "TRUELAYER", Enabled = true, BaseUrl = "https://api.truelayer.com", ApiKey = "" }
        };
        public bool TreasurySystemsEnabled { get; set; } = true;
        public List<TreasurySystemConfig> TreasurySystems { get; set; } = new()
        {
            new() { Name = "INTERNAL_TREASURY", Enabled = true, Provider = "Postgres", ConnectionString = "" },
            new() { Name = "BANK_TREASURY_FNB", Enabled = true, Type = "FileFeedOrAPI", ConnectionString = "" }
        };
    }

        public class BankCoreSystemConfig
        {
            public string Name { get; set; } = string.Empty;
            public bool Enabled { get; set; } = true;
            public string Type { get; set; } = string.Empty;
            public string BaseUrl { get; set; } = string.Empty;
            public string AuthType { get; set; } = string.Empty;
            public string? ApiKey { get; set; }
            public string ClientId { get; set; } = string.Empty;
            public string ClientSecret { get; set; } = string.Empty;
            public string Scope { get; set; } = "read_transactions read_balances";
            public SftpConfig? StatementSftp { get; set; }
        }

    public class SftpConfig
    {
        public bool Enabled { get; set; } = true;
        public string Host { get; set; } = string.Empty;
        public string User { get; set; } = string.Empty;
        public string KeyPath { get; set; } = string.Empty;
        public string RemoteDir { get; set; } = "/statements";
    }

    public class OpenBankingProviderConfig
    {
        public string Name { get; set; } = string.Empty;
        public bool Enabled { get; set; } = true;
        public string BaseUrl { get; set; } = string.Empty;
        public string ApiKey { get; set; } = string.Empty;
    }

    public class TreasurySystemConfig
    {
        public string Name { get; set; } = string.Empty;
        public bool Enabled { get; set; } = true;
        public string Provider { get; set; } = "Postgres";
        public string Type { get; set; } = string.Empty;
        public string ConnectionString { get; set; } = string.Empty;
    }

    public class CardProcessorConfig
    {
        public bool Enabled { get; set; } = true;
        public List<CardProcessorSystemConfig> Processors { get; set; } = new()
        {
            new() { Name = "VISA_PROCESSOR", Enabled = true, StatementDbConnection = "" },
            new() { Name = "MASTERCARD_PROCESSOR", Enabled = true, StatementDbConnection = "" },
            new() { Name = "AMEX_PROCESSOR", Enabled = true, StatementDbConnection = "" },
            new() { Name = "DISCOVER_PROCESSOR", Enabled = true, StatementDbConnection = "" },
            new() { Name = "UNIONPAY_PROCESSOR", Enabled = true, StatementDbConnection = "" }
        };
    }

    public class CardProcessorSystemConfig
    {
        public string Name { get; set; } = string.Empty;
        public bool Enabled { get; set; } = true;
        public string StatementDbConnection { get; set; } = string.Empty;
    }

    public class LickKrptUvConfig
    {
        public LickSovereignConfig LickSovereign { get; set; } = new();
        public LickStandardConfig LickStandard { get; set; } = new();
        public LickUniversalConfig LickUniversal { get; set; } = new();
        public KrptTriggerConfig KrptTrigger { get; set; } = new();
        public UvEngineConfig UvEngine { get; set; } = new();
        public AnchorEndpointConfig? UllAnchor { get; set; }
        public BlockchainAnchorConfig? BlockchainAnchor { get; set; }
    }

    public class AnchorEndpointConfig
    {
        public string Endpoint { get; set; } = string.Empty;
        public string ApiKey { get; set; } = string.Empty;
    }

    public class BlockchainAnchorConfig
    {
        public string Endpoint { get; set; } = string.Empty;
        public string ApiKey { get; set; } = string.Empty;
        public string Network { get; set; } = "Ethereum";
    }

    public class LickSovereignConfig
    {
        public bool Enabled { get; set; } = true;
        public string Endpoint { get; set; } = "https://lick.korenet.cloud/api/sovereign/sign";
        public string ApiKey { get; set; } = string.Empty;
    }

    public class LickStandardConfig
    {
        public bool Enabled { get; set; } = true;
        public string Endpoint { get; set; } = "https://lick.korenet.cloud/api/standard/sign";
        public string ApiKey { get; set; } = string.Empty;
    }

    public class LickUniversalConfig
    {
        public bool Enabled { get; set; } = true;
        public string Endpoint { get; set; } = "https://lick.korenet.cloud/api/universal/sign";
        public string ApiKey { get; set; } = string.Empty;
    }

    public class KrptTriggerConfig
    {
        public bool Enabled { get; set; } = true;
        public string Endpoint { get; set; } = "https://sentinel.korenet.cloud/api/krpt/triggers";
        public string ApiKey { get; set; } = string.Empty;
    }

    public class UvEngineConfig
    {
        public bool Enabled { get; set; } = true;
        public string Endpoint { get; set; } = "https://sentinel.korenet.cloud/api/uv/events";
        public string ApiKey { get; set; } = string.Empty;
    }
}
