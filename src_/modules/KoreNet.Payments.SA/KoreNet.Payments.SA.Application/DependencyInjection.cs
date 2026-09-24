using KoreNet.Payments.SA.Application.Remediation;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Payments.SA.Application;

public static class DependencyInjection
{
    public static IServiceCollection AddPaymentsSaApplication(this IServiceCollection services)
    {
        services.AddScoped<ISaRemediationPipeline, SaRemediationPipeline>();
        services.AddScoped<ISaSweepExecutor, SaSweepExecutor>();
        services.AddScoped<IGlobalRepairPlaybookExecutor, GlobalRepairPlaybookExecutor>();
        services.AddScoped<ISaPortfolioService, SaPortfolioService>();
        return services;
    }
}
