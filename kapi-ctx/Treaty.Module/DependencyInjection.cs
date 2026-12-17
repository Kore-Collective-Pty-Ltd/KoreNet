using Treaty.Module.Services;

namespace Treaty.Module;

public static class DependencyInjection
{
    public static IServiceCollection AddTreatyServices(this IServiceCollection services)
    {
        services.AddSingleton<ITreatyRegistryService, TreatyRegistryService>();
        services.AddSingleton<ITreatyEnforcementService, TreatyEnforcementService>();
        services.AddSingleton<ITreatyAuditService, TreatyAuditService>();
        return services;
    }
}
