using KoreCardGateway.Module.Configuration;
using KoreCardGateway.Module.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Polly;
using Polly.Extensions.Http;

namespace KoreCardGateway.Module;

public static class DependencyInjection
{
    public static IServiceCollection AddKoreCardGateway(this IServiceCollection services, IConfiguration configuration)
    {
        services.Configure<CardNetworkOptions>(configuration.GetSection("CardNetworks"));

        services.AddHttpClient<VisaNetworkService>()
            .AddPolicyHandler(GetRetryPolicy());

        services.AddHttpClient<MasterCardNetworkService>()
            .AddPolicyHandler(GetRetryPolicy());

        services.AddHttpClient<AmexNetworkService>()
            .AddPolicyHandler(GetRetryPolicy());

        services.AddHttpClient<DiscoverNetworkService>()
            .AddPolicyHandler(GetRetryPolicy());

        services.AddHttpClient<UnionPayNetworkService>()
            .AddPolicyHandler(GetRetryPolicy());

        services.AddScoped<ICardNetworkService, VisaNetworkService>();
        services.AddScoped<ICardNetworkService, MasterCardNetworkService>();
        services.AddScoped<ICardNetworkService, AmexNetworkService>();
        services.AddScoped<ICardNetworkService, DiscoverNetworkService>();
        services.AddScoped<ICardNetworkService, UnionPayNetworkService>();

        services.AddScoped<ICardGatewayCoordinator, CardGatewayCoordinator>();

        return services;
    }

    private static IAsyncPolicy<HttpResponseMessage> GetRetryPolicy()
    {
        return HttpPolicyExtensions
            .HandleTransientHttpError()
            .WaitAndRetryAsync(3, retryAttempt => TimeSpan.FromMilliseconds(500 * retryAttempt));
    }
}
