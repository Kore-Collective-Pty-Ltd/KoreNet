using Genesys.Module.Services;
using Microsoft.Extensions.DependencyInjection;

namespace Genesys.Module;

public static class DependencyInjection
{
    public static IServiceCollection AddGenesysControlPlane(this IServiceCollection services)
    {
        services.AddHttpClient("GenesysRouter", client =>
        {
            client.Timeout = TimeSpan.FromSeconds(90);
        });
        services.AddScoped<IGenesysChannelRouter, GenesysChannelRouter>();
        services.AddScoped<IGenesysOrchestrationService, GenesysOrchestrationService>();
        return services;
    }
}
