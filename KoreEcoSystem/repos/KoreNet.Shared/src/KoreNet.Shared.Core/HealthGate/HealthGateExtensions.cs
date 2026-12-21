using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Shared.Core.HealthGate;

public static class HealthGateExtensions
{
    public static IServiceCollection AddHealthGate(this IServiceCollection services, Action<HealthGateOptions>? configure = null)
    {
        services.Configure<HealthGateOptions>(opts => { opts.FailClosed = true; configure?.Invoke(opts); });
        services.AddSingleton<IReadinessIncidentEmitter, LocalReadinessIncidentEmitter>();
        services.AddSingleton<HealthGateService>();
        services.AddHostedService<HealthGateHostedService>();
        return services;
    }

    public static IServiceCollection AddToggleDependency(this IServiceCollection services, string url)
    {
        services.AddHttpClient("HealthGate_Toggle");
        services.AddSingleton<IHealthGateDependency>(sp =>
            new HttpHealthGateDependency("ToggleService", url,
                sp.GetRequiredService<IHttpClientFactory>().CreateClient("HealthGate_Toggle")));
        return services;
    }

    public static IServiceCollection AddLickDependency(this IServiceCollection services, string url)
    {
        services.AddHttpClient("HealthGate_LICK");
        services.AddSingleton<IHealthGateDependency>(sp =>
            new HttpHealthGateDependency("LICKVerifier", url,
                sp.GetRequiredService<IHttpClientFactory>().CreateClient("HealthGate_LICK")));
        return services;
    }

    public static IServiceCollection AddAuditDependency(this IServiceCollection services, string url)
    {
        services.AddHttpClient("HealthGate_Audit");
        services.AddSingleton<IHealthGateDependency>(sp =>
            new HttpHealthGateDependency("AuditService", url,
                sp.GetRequiredService<IHttpClientFactory>().CreateClient("HealthGate_Audit")));
        return services;
    }

    public static IServiceCollection AddSchemaRegistryDependency(this IServiceCollection services, string url)
    {
        services.AddHttpClient("HealthGate_Schema");
        services.AddSingleton<IHealthGateDependency>(sp =>
            new HttpHealthGateDependency("SchemaRegistry", url,
                sp.GetRequiredService<IHttpClientFactory>().CreateClient("HealthGate_Schema")));
        return services;
    }
}
