using KorePraetor.Module.Services;
using Microsoft.Extensions.DependencyInjection;

namespace KorePraetor.Module;

public static class DependencyInjection
{
    public static IServiceCollection AddKorePraetorServices(this IServiceCollection services)
    {
        services.AddSingleton<IPraetorService, PraetorService>();
        return services;
    }
}
