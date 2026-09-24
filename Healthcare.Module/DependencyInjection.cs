using Healthcare.Module.Services;

namespace Healthcare.Module;

public static class DependencyInjection
{
    public static IServiceCollection AddHealthcareServices(this IServiceCollection services)
    {
        services.AddSingleton<IHealthcareClaimService, HealthcareClaimService>();
        services.AddSingleton<IHealthcareProviderService, HealthcareProviderService>();
        services.AddSingleton<IPatientIdentityService, PatientIdentityService>();
        return services;
    }
}
