using UBI.Module.Services;

namespace UBI.Module;

public static class DependencyInjection
{
    public static IServiceCollection AddUbiServices(this IServiceCollection services)
    {
        services.AddSingleton<IUbiRecipientService, UbiRecipientService>();
        services.AddSingleton<IUbiDistributionService, UbiDistributionService>();
        services.AddSingleton<IUbiContractService, UbiContractService>();
        return services;
    }
}
