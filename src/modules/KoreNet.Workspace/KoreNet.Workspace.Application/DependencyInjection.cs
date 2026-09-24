using KoreNet.Workspace.Application.Services;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Workspace.Application;

public static class DependencyInjection
{
    public static IServiceCollection AddWorkspaceApplication(this IServiceCollection services)
    {
        services.AddScoped<IWorkspaceDashboardService, WorkspaceDashboardService>();
        services.AddScoped<IWorkflowService, WorkflowService>();
        services.AddScoped<IAccountingService, AccountingService>();
        services.AddScoped<ISignatureService, SignatureService>();
        return services;
    }
}
