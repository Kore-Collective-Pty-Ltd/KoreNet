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
                client.DefaultRequestHeaders.Add("User-Agent", "OmniView/7777.7.7");
                client.DefaultRequestHeaders.Add("X-OmniView-Version", "7777.7.7");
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

            // OmniVision GodMode 48 Service - Omega Celestial Sovereign Quantum Edition
            // Comprehensive 48-hour visibility windows with mega ultra prime infinity+++ capabilities
            // Includes all LICK variants, UV variants, Global Lift Blanket, GFO 19 ops,
            // Global Release, Global Card Repair, Global KIP Resync, Global Crypto Broadcast,
            // Global Merge/Sync with Permanence, Ledger Orchestration, and Sovereignty/Transparency
            services.AddScoped<IOmniVisionGodMode48Service, OmniVisionGodMode48Service>();

            // OPS-CONTACT-VERIFY Service - Production-ready implementation
            // Monitors treasury transactions and settlement visibility delays
            // Checks Ops Contact Register, triggers discovery if missing/stale
            // Notifies operators with current status, escalation path, and time-to-resolution
            services.AddScoped<IOpsContactVerifyService, OpsContactVerifyService>();

            return services;
        }
    }
}
