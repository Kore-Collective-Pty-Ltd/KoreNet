using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Configuration;
using OmniView.Core.Configuration;
using OmniView.Core.Interfaces;
using OmniView.Ingestion.Adapters.CoreLedger;
using OmniView.Ingestion.Adapters.Vault;
using OmniView.Ingestion.Adapters.Chain;
using OmniView.Ingestion.Adapters.PaymentGateway;
using OmniView.Ingestion.Adapters.Messaging;
using OmniView.Ingestion.Adapters.Bank;
using OmniView.Ingestion.Adapters.Card;
using OmniView.Ingestion.Adapters.ServiceBus;
using OmniView.Ingestion.Adapters.Audit;
using OmniView.Ingestion.Services;

namespace OmniView.Ingestion
{
    public static class DependencyInjection
    {
        public static IServiceCollection AddOmniViewIngestion(
            this IServiceCollection services,
            IConfiguration configuration)
        {
            services.Configure<OmniViewConfiguration>(configuration.GetSection("OmniView"));

            services.AddHttpClient();

            services.AddScoped<ISourceAdapter, KoreLedgerAdapter>();
            services.AddScoped<ICoreLedgerSourceAdapter, KoreLedgerAdapter>();

            services.AddScoped<ISourceAdapter, KoreVaultAdapter>();
            services.AddScoped<IVaultSourceAdapter, KoreVaultAdapter>();

            services.AddScoped<ISourceAdapter, EthereumChainAdapter>();
            services.AddScoped<IChainIndexerSourceAdapter, EthereumChainAdapter>();

            services.AddScoped<ISourceAdapter, BitcoinChainAdapter>();

            services.AddScoped<ISourceAdapter, PaystackAdapter>();
            services.AddScoped<IPaymentGatewaySourceAdapter, PaystackAdapter>();

            services.AddScoped<ISourceAdapter, SwiftMessageAdapter>();
            services.AddScoped<IMessageStoreAdapter, SwiftMessageAdapter>();

            services.AddScoped<ISourceAdapter, Iso20022MessageAdapter>();

            services.AddScoped<ISourceAdapter, AzureServiceBusAdapter>();
            services.AddScoped<IServiceBusSourceAdapter, AzureServiceBusAdapter>();

            services.AddScoped<ISourceAdapter, AuditLogAdapter>();
            services.AddScoped<IAuditLogSourceAdapter, AuditLogAdapter>();

            RegisterStripeAdapters(services, configuration);
            RegisterBankAdapters(services, configuration);
            RegisterCardProcessorAdapters(services, configuration);
            RegisterAdditionalChainAdapters(services, configuration);
            RegisterAdditionalPaymentGatewayAdapters(services, configuration);

            services.AddScoped<IngestionOrchestrator>();

            return services;
        }

        private static void RegisterStripeAdapters(IServiceCollection services, IConfiguration configuration)
        {
            var config = configuration.GetSection("OmniView").Get<OmniViewConfiguration>();
            if (config == null) return;

            if (config.PaymentGateways.StripeMedialaw.Enabled)
            {
                services.AddScoped<ISourceAdapter>(sp =>
                {
                    var logger = sp.GetRequiredService<Microsoft.Extensions.Logging.ILogger<StripeAdapter>>();
                    var httpFactory = sp.GetRequiredService<IHttpClientFactory>();
                    return new StripeAdapter(logger, config.PaymentGateways.StripeMedialaw, httpFactory, "Medialaw");
                });
            }

            if (config.PaymentGateways.StripeInfinitePower.Enabled)
            {
                services.AddScoped<ISourceAdapter>(sp =>
                {
                    var logger = sp.GetRequiredService<Microsoft.Extensions.Logging.ILogger<StripeAdapter>>();
                    var httpFactory = sp.GetRequiredService<IHttpClientFactory>();
                    return new StripeAdapter(logger, config.PaymentGateways.StripeInfinitePower, httpFactory, "InfinitePower");
                });
            }
        }

        // OmniViewConfiguration pre-populates adapter catalogues with empty
        // placeholders. The configuration binder appends real entries after those
        // defaults, so group by adapter name and prefer the entry that carries the
        // endpoint/connection key field. This mirrors the EthereumChainAdapter
        // selection rule and prevents a placeholder and a real adapter with the
        // same name from both registering.
        private static IEnumerable<T> PreferConfiguredEntries<T>(
            IEnumerable<T> entries,
            Func<T, string> nameSelector,
            Func<T, string> keyFieldSelector)
        {
            return entries
                .GroupBy(entry => nameSelector(entry), StringComparer.OrdinalIgnoreCase)
                .Select(group => group
                    .OrderByDescending(entry => !string.IsNullOrWhiteSpace(keyFieldSelector(entry)))
                    .First());
        }

        private static void RegisterBankAdapters(IServiceCollection services, IConfiguration configuration)
        {
            var config = configuration.GetSection("OmniView").Get<OmniViewConfiguration>();
            if (config == null || !config.BankSide.BankCoreApisEnabled) return;

            foreach (var bankConfig in PreferConfiguredEntries(
                         config.BankSide.BankCoreSystems,
                         bank => bank.Name,
                         bank => bank.BaseUrl))
            {
                if (bankConfig.Enabled)
                {
                    var bankName = bankConfig.Name;
                    services.AddScoped<ISourceAdapter>(sp =>
                    {
                        var logger = sp.GetRequiredService<Microsoft.Extensions.Logging.ILogger<BankCoreAdapter>>();
                        var httpFactory = sp.GetRequiredService<IHttpClientFactory>();
                        return new BankCoreAdapter(logger, bankConfig, httpFactory);
                    });
                }
            }
        }

        private static void RegisterCardProcessorAdapters(IServiceCollection services, IConfiguration configuration)
        {
            var config = configuration.GetSection("OmniView").Get<OmniViewConfiguration>();
            if (config == null || !config.CardProcessors.Enabled) return;

            foreach (var processorConfig in PreferConfiguredEntries(
                         config.CardProcessors.Processors,
                         processor => processor.Name,
                         processor => processor.StatementDbConnection))
            {
                if (processorConfig.Enabled)
                {
                    var processorName = processorConfig.Name;
                    services.AddScoped<ISourceAdapter>(sp =>
                    {
                        var logger = sp.GetRequiredService<Microsoft.Extensions.Logging.ILogger<CardProcessorAdapter>>();
                        return new CardProcessorAdapter(logger, processorConfig);
                    });
                }
            }
        }

        private static void RegisterAdditionalChainAdapters(IServiceCollection services, IConfiguration configuration)
        {
            var config = configuration.GetSection("OmniView").Get<OmniViewConfiguration>();
            if (config == null) return;

            foreach (var chainConfig in config.KoreNetSources.KoreChain.ChainIndexers)
            {
                if (!chainConfig.Enabled) continue;

                switch (chainConfig.Name)
                {
                    case "POLYGON_INDEXER":
                    case "BSC_INDEXER":
                    case "AVALANCHE_INDEXER":
                    case "ARBITRUM_INDEXER":
                        break;
                    case "USDT_TRON_INDEXER":
                        break;
                }
            }
        }

        private static void RegisterAdditionalPaymentGatewayAdapters(IServiceCollection services, IConfiguration configuration)
        {
            var config = configuration.GetSection("OmniView").Get<OmniViewConfiguration>();
            if (config == null || !config.PaymentGateways.Enabled) return;
        }
    }
}
