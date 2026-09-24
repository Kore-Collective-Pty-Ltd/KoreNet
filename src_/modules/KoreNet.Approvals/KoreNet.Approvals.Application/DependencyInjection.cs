using KoreNet.Approvals.Application.Services;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Approvals.Application;

public static class DependencyInjection
{
    public static IServiceCollection AddApprovalsApplication(this IServiceCollection services)
    {
        services.AddScoped<IApprovalsService, ApprovalsService>();
        return services;
    }
}
