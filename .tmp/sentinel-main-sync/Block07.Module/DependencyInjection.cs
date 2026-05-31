using Block07.Module.Services;

namespace Block07.Module;

public static class DependencyInjection
{
    public static IServiceCollection AddBlock07Services(this IServiceCollection services)
    {
        services.AddSingleton<IExtinguishmentLedgerService, ExtinguishmentLedgerService>();
        services.AddSingleton<IBlock07AuditService, Block07AuditService>();
        return services;
    }
}
