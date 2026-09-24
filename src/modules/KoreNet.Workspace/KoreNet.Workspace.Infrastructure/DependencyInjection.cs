using KoreNet.Workspace.Core.FailGate;
using KoreNet.Workspace.Core.Interfaces;
using KoreNet.Workspace.Infrastructure.Configuration;
using KoreNet.Workspace.Infrastructure.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Options;

namespace KoreNet.Workspace.Infrastructure;

public static class DependencyInjection
{
    public static IServiceCollection AddWorkspaceInfrastructure(this IServiceCollection services, IConfiguration configuration)
    {
        services
            .AddOptions<WorkspaceLiveDependencyOptions>()
            .Bind(configuration.GetSection(WorkspaceLiveDependencyOptions.SectionName))
            .ValidateOnStart();

        services.AddSingleton<IValidateOptions<WorkspaceLiveDependencyOptions>, WorkspaceLiveDependencyOptionsValidator>();

        services.AddHttpClient<IWorkspaceLiveGateway, WorkspaceLiveGateway>();
        services.AddHttpClient<IWorkspaceFailGateAuditPublisher, WorkspaceFailGateAuditPublisher>();
        services.AddHttpClient<IWorkspaceDependencyLivenessService, WorkspaceDependencyLivenessService>();

        return services;
    }
}
