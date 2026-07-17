using KoreNet.Compliance.SA.Application.Services;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Compliance.SA.Application;

public static class DependencyInjection
{
    public static IServiceCollection AddComplianceSaApplication(this IServiceCollection services)
    {
        services.AddScoped<IComplianceClassificationService, ComplianceClassificationService>();
        return services;
    }
}
