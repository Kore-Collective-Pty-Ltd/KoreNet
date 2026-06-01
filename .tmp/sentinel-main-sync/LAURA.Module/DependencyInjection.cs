using LAURA.Module.Services;

namespace LAURA.Module;

public static class DependencyInjection
{
    public static IServiceCollection AddLauraServices(this IServiceCollection services)
    {
        services.AddHttpClient("LauraAdapter", client =>
        {
            client.Timeout = TimeSpan.FromSeconds(60);
        });
        services.AddSingleton<IWorkflowEngineService, WorkflowEngineService>();
        services.AddSingleton<IAutomationService, AutomationService>();
        services.AddSingleton<IInterfaceAdapterService, InterfaceAdapterService>();
        services.AddSingleton<INotificationService, NotificationService>();
        return services;
    }
}
