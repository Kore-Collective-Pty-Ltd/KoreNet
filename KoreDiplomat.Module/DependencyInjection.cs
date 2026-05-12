using KoreDiplomat.Module.Services;
using Microsoft.Extensions.DependencyInjection;

namespace KoreDiplomat.Module;

public static class DependencyInjection
{
    public static IServiceCollection AddKoreDiplomatServices(this IServiceCollection services)
    {
        services.AddSingleton<IDiplomatService, DiplomatService>();
        return services;
    }
}
