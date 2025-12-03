using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Configuration;
using JPM.Module.Services;
using JPM.Module.Sandbox;

namespace JPM.Module
{
    /// <summary>
    /// Dependency injection configuration for JPM Module
    /// Registers all JPM services with the DI container
    /// Version: 7.7.7
    /// </summary>
    public static class DependencyInjection
    {
        /// <summary>
        /// Add JPM Module services to the service collection
        /// </summary>
        public static IServiceCollection AddJpmModule(this IServiceCollection services, IConfiguration configuration)
        {
            // Register core JPM services
            services.AddScoped<IJpmOrchestrationService, JpmOrchestrationService>();
            services.AddScoped<IJpmLedgerService, JpmLedgerService>();
            services.AddScoped<IJpmComplianceService, JpmComplianceService>();
            services.AddScoped<IJpmCallbackService, JpmCallbackService>();
            
            // Register sandbox engine
            services.AddScoped<IJpmSandboxEngine, JpmSandboxEngine>();
            
            // Register PDF service for documentation generation
            services.AddScoped<IJpmPdfService, JpmPdfService>();
            
            // Register HTTP client for callbacks
            services.AddHttpClient("JpmCallback", client =>
            {
                client.Timeout = TimeSpan.FromSeconds(30);
                client.DefaultRequestHeaders.Add("User-Agent", "KoreNet-JPM-Module/7.7.7");
                client.DefaultRequestHeaders.Add("X-KoreNet-Client", "jpm-module/v7.7.7");
            });

            return services;
        }
    }
}
