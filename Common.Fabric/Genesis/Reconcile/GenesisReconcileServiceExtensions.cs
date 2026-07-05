using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace Common.Fabric.Genesis.Reconcile
{
    /// <summary>
    /// Extension methods for registering Genesis Reconcile services.
    /// </summary>
    public static class GenesisReconcileServiceExtensions
    {
        /// <summary>
        /// Adds Genesis Reconcile services to the service collection.
        /// </summary>
        public static IServiceCollection AddGenesisReconcileServices(
            this IServiceCollection services,
            IConfiguration configuration)
        {
            services.Configure<GenesisReconcileConfig>(
                configuration.GetSection(GenesisReconcileConfig.ConfigSection));

            services.AddSingleton<IGenesisReconcilePlanner, GenesisReconcilePlanner>();
            services.AddSingleton<ISentinelGenesisReconcileTrigger, SentinelGenesisReconcileTrigger>();
            services.AddSingleton<IGenesisReconcileJobEnqueuer, ServiceBusGenesisReconcileJobEnqueuer>();
            services.AddSingleton<IGenesisReconcileAuditService, FileBasedGenesisReconcileAuditService>();
            services.AddSingleton<IGenesisReconcileOpsNotifier, GenesisReconcileOpsNotifier>();
            services.AddSingleton<ICoreLedgerDataService, CoreLedgerDataService>();
            services.AddSingleton<IKoreLedgerDataService, KoreLedgerDataService>();
            services.AddSingleton<IKillSwitchService, KillSwitchService>();
            services.AddSingleton<IUniversalLickService, UniversalLickService>();
            services.AddSingleton<IGenesisApiClient, GenesisApiClient>();
            services.AddSingleton<IWebhookSignatureValidator, HmacWebhookSignatureValidator>();

            services.AddHostedService<GenesisReconcileWorker>();

            services.AddHttpClient("GenesisApi", client =>
            {
                client.Timeout = TimeSpan.FromMinutes(5);
                client.DefaultRequestHeaders.Add("User-Agent", "KoreNet-GenesisReconcile/1.0");
            });

            services.AddHttpClient("CoreLedger", client =>
            {
                client.Timeout = TimeSpan.FromMinutes(2);
                client.DefaultRequestHeaders.Add("User-Agent", "KoreNet-GenesisReconcile/1.0");
            });

            services.AddHttpClient("KoreLedger", client =>
            {
                client.Timeout = TimeSpan.FromMinutes(2);
                client.DefaultRequestHeaders.Add("User-Agent", "KoreNet-GenesisReconcile/1.0");
            });

            services.AddHttpClient("EmailService", client =>
            {
                client.Timeout = TimeSpan.FromSeconds(30);
            });

            services.AddHttpClient("TeamsWebhook", client =>
            {
                client.Timeout = TimeSpan.FromSeconds(30);
            });

            services.AddHttpClient("OpsWebhook", client =>
            {
                client.Timeout = TimeSpan.FromSeconds(30);
            });

            services.AddHttpClient("KillSwitch", client =>
            {
                client.Timeout = TimeSpan.FromSeconds(10);
            });

            services.AddHttpClient("LickService", client =>
            {
                client.Timeout = TimeSpan.FromSeconds(30);
            });

            return services;
        }

        /// <summary>
        /// Adds Genesis Reconcile webhook controller to MVC.
        /// </summary>
        public static IMvcBuilder AddGenesisReconcileControllers(this IMvcBuilder builder)
        {
            return builder.AddApplicationPart(typeof(LogicAppWebhookBridgeController).Assembly);
        }
    }
}
