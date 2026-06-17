using KoreVirtualCardManager.Module.Services;
using Microsoft.Extensions.DependencyInjection;

namespace KoreVirtualCardManager.Module;

public static class DependencyInjection
{
    public static IServiceCollection AddKoreVirtualCardManager(this IServiceCollection services)
    {
        services.AddScoped<IVirtualCardService, VirtualCardService>();
        return services;
    }
}
