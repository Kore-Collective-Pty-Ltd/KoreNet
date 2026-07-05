using KoreCardGateway.Module.Configuration;
using KoreCardGateway.Module.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Http.Resilience;

namespace KoreCardGateway.Module;

public static class DependencyInjection
{
    public static IServiceCollection AddKoreCardGateway(this IServiceCollection services, IConfiguration configuration)
    {
        services.Configure<CardNetworkOptions>(configuration.GetSection("CardNetworks"));

        services.AddHttpClient<VisaNetworkService>()
            .AddStandardResilienceHandler();

        services.AddHttpClient<MasterCardNetworkService>()
            .AddStandardResilienceHandler();

        services.AddHttpClient<AmexNetworkService>()
            .AddStandardResilienceHandler();

        services.AddHttpClient<DiscoverNetworkService>()
            .AddStandardResilienceHandler();

        services.AddHttpClient<UnionPayNetworkService>()
            .AddStandardResilienceHandler();

        services.AddScoped<ICardNetworkService, VisaNetworkService>();
        services.AddScoped<ICardNetworkService, MasterCardNetworkService>();
        services.AddScoped<ICardNetworkService, AmexNetworkService>();
        services.AddScoped<ICardNetworkService, DiscoverNetworkService>();
        services.AddScoped<ICardNetworkService, UnionPayNetworkService>();

        services.AddScoped<ICardGatewayCoordinator, CardGatewayCoordinator>();

        return services;
    }
}
