using KoreAegis.Module.Services;
using Microsoft.Extensions.DependencyInjection;

namespace KoreAegis.Module;

public static class DependencyInjection
{
    public static IServiceCollection AddKoreAegisServices(this IServiceCollection services)
    {
        services.AddSingleton<IAegisService, AegisService>();
        return services;
    }
}
