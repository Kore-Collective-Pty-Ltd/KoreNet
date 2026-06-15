using CardCorrespondence.Module.Services;
using Microsoft.Extensions.DependencyInjection;

namespace CardCorrespondence.Module;

public static class DependencyInjection
{
    public static IServiceCollection AddCardCorrespondence(this IServiceCollection services)
    {
        services.AddScoped<INotificationService, NotificationService>();
        return services;
    }
}
