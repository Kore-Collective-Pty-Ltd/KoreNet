using SovereignGlobal.Module.Services;

namespace SovereignGlobal.Module;

public static class DependencyInjection
{
    public static IServiceCollection AddSovereignGlobalServices(this IServiceCollection services)
    {
        services.AddSingleton<IUnResolutionService, UnResolutionService>();
        services.AddSingleton<IImfDebtService, ImfDebtService>();
        services.AddSingleton<IBisAlignmentService, BisAlignmentService>();
        services.AddSingleton<ICentralBankInteropService, CentralBankInteropService>();
        return services;
    }
}
