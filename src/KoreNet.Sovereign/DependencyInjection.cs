using Microsoft.Extensions.DependencyInjection;
using KoreNet.Sovereign.Engines;

namespace KoreNet.Sovereign
{
    public static class DependencyInjection
    {
        public static IServiceCollection AddKoreNetSovereign(this IServiceCollection services)
        {
            services.AddSingleton<IMonetaryGuardrailEngine, MonetaryGuardrailEngine>();
            services.AddSingleton<ISovereignExemptionEngine, SovereignExemptionEngine>();
            services.AddSingleton<IAmendmentEngine, AmendmentEngine>();
            services.AddSingleton<IConstitutionalEngine, ConstitutionalEngine>();
            services.AddSingleton<ISovereignOrchestrationEngine, SovereignOrchestrationEngine>();
            services.AddSingleton<IGenesisGlobalAuditEngine, GenesisGlobalAuditEngine>();
            services.AddSingleton<ISovereignMonitoringEngine, SovereignMonitoringEngine>();

            return services;
        }
    }
}
