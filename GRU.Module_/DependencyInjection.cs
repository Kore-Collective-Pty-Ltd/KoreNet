using GRU.Module.Services;

namespace GRU.Module;

public static class DependencyInjection
{
    public static IServiceCollection AddGruServices(this IServiceCollection services)
    {
        services.AddSingleton<IGruStateService, GruStateService>();
        services.AddSingleton<IOracleInputService, OracleInputService>();
        services.AddSingleton<IReserveBasketService, ReserveBasketService>();
        services.AddSingleton<IGruValuationEngine, GruValuationEngine>();
        return services;
    }
}
