using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Configuration;
using Common.Fabric.Banking;
using Common.Fabric.Compliance;
using Common.Fabric.Validators;
using Common.Fabric.CBDC;

namespace Common.Fabric.ULL
{
    public static class ULLExtensions
    {
        public static IServiceCollection AddUniversalLiquidityLedger(this IServiceCollection services, IConfiguration configuration)
        {
            services.AddScoped<IUniversalLiquidityLedgerService, UniversalLiquidityLedgerService>();
            services.AddScoped<IGlobalBankingIntegrationService, GlobalBankingIntegrationService>();
            services.AddScoped<IRegulatoryComplianceEngine, RegulatoryComplianceEngine>();
            services.AddScoped<IBaselCalculationService, BaselCalculationService>();
            services.AddScoped<IFatfValidationService, FatfValidationService>();
            services.AddScoped<IOfacScreeningService, OfacScreeningService>();
            services.AddScoped<IAzureGlobalValidatorNetwork, AzureGlobalValidatorNetwork>();
            services.AddScoped<ICBDCIntegrationService, CBDCIntegrationService>();

            return services;
        }
    }
}
