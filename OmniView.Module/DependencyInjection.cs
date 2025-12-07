using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using OmniView.Module.Interfaces;
using OmniView.Module.Services;

namespace OmniView.Module
{
    public static class DependencyInjection
    {
        public static IServiceCollection AddOmniViewServices(
            this IServiceCollection services, 
            IConfiguration configuration)
        {
            services.AddHttpClient("OmniView", client =>
            {
                client.Timeout = TimeSpan.FromSeconds(30);
                client.DefaultRequestHeaders.Add("User-Agent", "OmniView/7.7.7");
                client.DefaultRequestHeaders.Add("X-OmniView-Version", "7.7.7");
            });

            services.AddMemoryCache();

            services.AddScoped<IOmniViewVisibilityEngine, OmniViewVisibilityEngine>();
            services.AddScoped<IOmniViewLedgerEventService, OmniViewLedgerEventService>();
            services.AddScoped<IOmniViewBeneficiaryIntelligenceService, OmniViewBeneficiaryIntelligenceService>();
            services.AddScoped<IOmniViewVaultBankTraceService, OmniViewVaultBankTraceService>();
            services.AddScoped<IOmniViewKRPTTriggerService, OmniViewKRPTTriggerService>();
            services.AddScoped<IOmniViewKoreChainAnchorService, OmniViewKoreChainAnchorService>();
            services.AddScoped<IOmniViewWebhookMonitorService, OmniViewWebhookMonitorService>();
            services.AddScoped<IOmniViewBankConnectorService, OmniViewBankConnectorService>();
            services.AddScoped<IOmniViewRepairJobService, OmniViewRepairJobService>();
            services.AddScoped<IOmniViewReportGeneratorService, OmniViewReportGeneratorService>();
            services.AddScoped<IOmniViewSentinelConsoleService, OmniViewSentinelConsoleService>();
            
            // Universal Visibility Repair Service - Production-ready implementation
            // Detects and repairs "credited but invisible" transactions across all banks, vaults, rails and ledgers
            services.AddScoped<IUniversalVisibilityRepairService, UniversalVisibilityRepairService>();

            return services;
        }
    }
}
