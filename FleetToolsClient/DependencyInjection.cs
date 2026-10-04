using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Configuration;
using Polly;
using Polly.Extensions.Http;

namespace FleetToolsClient;

public static class DependencyInjection
{
    /// <summary>
    /// Registers <see cref="IFleetToolsClient"/> with retry policy (Polly) and idempotency.
    /// Call after <c>AddCommonFabric</c>.
    /// </summary>
    public static IServiceCollection AddFleetToolsClient(
        this IServiceCollection services,
        IConfiguration configuration)
    {
        services.Configure<FleetToolsOptions>(configuration.GetSection("FleetTools"));

        var opts = configuration.GetSection("FleetTools").Get<FleetToolsOptions>()
                   ?? new FleetToolsOptions();

        services.AddTransient(_ => new Security.FleetToolsAuthHandler(opts));

        services.AddHttpClient<IFleetToolsClient, FleetToolsHttpClient>(client =>
        {
            client.BaseAddress = new Uri(opts.BaseUrl);
            client.Timeout = TimeSpan.FromSeconds(opts.TimeoutSeconds);
            client.DefaultRequestHeaders.Add("X-Client-Id", "korenet-platform");
        })
        .AddHttpMessageHandler<Security.FleetToolsAuthHandler>()
        .AddPolicyHandler(HttpPolicyExtensions
            .HandleTransientHttpError()
            .WaitAndRetryAsync(
                opts.RetryCount,
                attempt => TimeSpan.FromSeconds(Math.Pow(2, attempt)),
                onRetry: (outcome, delay, attempt, _) =>
                {
                    // Structured log — no console.log in production paths.
                }));

        return services;
    }
}
