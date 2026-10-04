using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Sentinel.Core.Models;

namespace Sentinel.Core.Extensions;

public static class DependencyInjectionExtensions
{
    /// <summary>
    /// Registers Sentinel client-side (WASM-compatible) services.
    /// This replaces AddSentinelCore() for browser-wasm builds.
    /// </summary>
    public static IServiceCollection AddSentinelCore(this IServiceCollection services, IConfiguration configuration,
        Func<CancellationToken, Task<string?>>? tokenProvider = null)
    {
        services.Configure<SentinelConfig>(configuration.GetSection("Sentinel"));
        services.AddSingleton(provider =>
            configuration.GetSection("Sentinel").Get<SentinelConfig>() ?? new SentinelConfig());
        var provider = tokenProvider ?? (_ => Task.FromResult<string?>(null));
        services.AddTransient(_ => new Sentinel.Core.Security.SentinelBearerTokenHandler(provider));

        services.AddHttpClient("SentinelApi", client =>
        {
            var apiUrl = configuration["ApiBaseUrl"] ?? string.Empty;
            if (!string.IsNullOrEmpty(apiUrl))
                client.BaseAddress = new Uri(apiUrl);
        })
        .AddHttpMessageHandler<Sentinel.Core.Security.SentinelBearerTokenHandler>();
        return services;
    }
}
