using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Configuration;
using Common.Fabric.Banking;
using Common.Fabric.Compliance;
using Common.Fabric.Validators;
using Common.Fabric.CBDC;
using Common.Fabric.Workers;

namespace Common.Fabric.ULL
{
    public static class ULLExtensions
    {
        public static IServiceCollection AddUniversalLiquidityLedger(this IServiceCollection services, IConfiguration configuration)
        {
            services.AddScoped<IUniversalLiquidityLedgerService, UniversalLiquidityLedgerService>();
            services.AddHostedService<PerpetualAccountSyncWorker>();
            services.AddSingleton<IGlobalBankingIntegrationService, GlobalBankingIntegrationService>();
            services.AddScoped<IRegulatoryComplianceEngine, RegulatoryComplianceEngine>();
            services.AddScoped<IBaselCalculationService, BaselCalculationService>();
            services.AddScoped<IFatfValidationService, FatfValidationService>();
            services.AddScoped<IOfacScreeningService, OfacScreeningService>();
            services.AddSingleton<IAzureGlobalValidatorNetwork, AzureGlobalValidatorNetwork>();
            services.AddSingleton<ICBDCIntegrationService, CBDCIntegrationService>();

            return services;
        }
    }
}
