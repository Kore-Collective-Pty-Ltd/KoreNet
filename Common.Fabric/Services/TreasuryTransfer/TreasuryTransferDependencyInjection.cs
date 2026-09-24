using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Services.TreasuryTransfer
{
    /// <summary>
    /// Dependency injection extensions for Treasury Transfer Orchestrator services.
    /// </summary>
    public static class TreasuryTransferDependencyInjection
    {
        /// <summary>
        /// Adds Treasury Transfer Orchestrator services to the service collection.
        /// </summary>
        public static IServiceCollection AddTreasuryTransferOrchestrator(this IServiceCollection services)
        {
            // Register repository
            // services.AddScoped<ITreasuryTransferRepository, TreasuryTransferRepository>(); // excluded: Services/TreasuryTransfer/TreasuryTransferRepository.cs

            // Register connectors
            services.AddSingleton<GenericManualOpsConnector>();
            // services.AddSingleton<IBankTreasuryConnectorFactory, BankTreasuryConnectorFactory>(); // excluded: TreasuryTransferRepository.cs

            // Register orchestrator
            services.AddScoped<ITreasuryTransferOrchestrator, TreasuryTransferOrchestrator>();

            // Register Sentinel integration
            services.AddScoped<ISentinelTreasuryTransferService, SentinelTreasuryTransferService>();

            // Register HTTP client for callbacks
            services.AddHttpClient("SentinelCallback", client =>
            {
                client.Timeout = TimeSpan.FromSeconds(30);
                client.DefaultRequestHeaders.Add("User-Agent", "KoreNet-TreasuryTransfer-Orchestrator/7.7.7");
            });

            return services;
        }
    }
}
