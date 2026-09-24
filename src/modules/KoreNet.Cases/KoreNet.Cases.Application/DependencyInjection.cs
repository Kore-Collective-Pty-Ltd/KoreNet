using KoreNet.Cases.Application.Services;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Cases.Application;

public static class DependencyInjection
{
    public static IServiceCollection AddCasesApplication(this IServiceCollection services)
    {
        services.AddScoped<ICaseManagementService, CaseManagementService>();
        services.AddScoped<IEvidencePackService, EvidencePackService>();
        return services;
    }
}
