using KoreVeritas.Module.Services;
using Microsoft.Extensions.DependencyInjection;

namespace KoreVeritas.Module;

public static class DependencyInjection
{
    public static IServiceCollection AddKoreVeritasServices(this IServiceCollection services)
    {
        services.AddSingleton<IVeritasService, VeritasService>();
        return services;
    }
}
