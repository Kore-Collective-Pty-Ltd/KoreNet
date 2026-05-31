using AFRA.Module.Services;

namespace AFRA.Module;

public static class DependencyInjection
{
    public static IServiceCollection AddAfraServices(this IServiceCollection services)
    {
        services.AddSingleton<IResourceRegistryService, ResourceRegistryService>();
        services.AddSingleton<ICommodityValuationService, CommodityValuationService>();
        services.AddSingleton<IReserveBackingService, ReserveBackingService>();
        return services;
    }
}
