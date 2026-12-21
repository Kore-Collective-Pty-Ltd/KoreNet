using ACB.Module.Services;
using Microsoft.Extensions.DependencyInjection;

namespace ACB.Module;

public static class DependencyInjection
{
    public static IServiceCollection AddAcbServices(this IServiceCollection services)
    {
        services.AddSingleton<IClearingService, ClearingService>();
        services.AddSingleton<IInterbankSettlementService, InterbankSettlementService>();
        services.AddSingleton<ICorridorLiquidityService, CorridorLiquidityService>();
        services.AddSingleton<ISovereignSettlementCoordinatorService, SovereignSettlementCoordinatorService>();
        return services;
    }
}
