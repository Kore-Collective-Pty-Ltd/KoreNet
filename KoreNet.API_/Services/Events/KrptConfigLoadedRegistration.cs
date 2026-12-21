using KoreNet.Common.Krpt;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using MSTeamsNotification.Module.Services;

namespace KoreNet.API.Messaging;

public static class KrptConfigLoadedRegistration
{
    public static IServiceCollection AddKrptConfigLoadedCatalog(this IServiceCollection services,
        string catalogPath, Guid tenantId, Func<IServiceProvider, IEventPublisher> publisher)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(catalogPath);
        ArgumentNullException.ThrowIfNull(publisher);
        if (tenantId == Guid.Empty)
            throw new ArgumentException("A trusted host tenant is required.", nameof(tenantId));
        if (services.Any(descriptor => descriptor.ServiceType == typeof(KrptTriggerRegistry) ||
            descriptor.ServiceType == typeof(KrptConfigLoadedControl)))
            throw new InvalidOperationException("Replace the existing canonical catalog registration; do not add a second loader.");

        services.AddSingleton<IKrptConfigLoadedAuditSink>(provider => new KrptConfigLoadedAuditSink(
            publisher(provider), provider.GetRequiredService<ITeamsNotificationService>(),
            provider.GetRequiredService<IConfiguration>(), provider.GetRequiredService<ILogger<KrptConfigLoadedAuditSink>>()));
        services.AddSingleton(provider => new KrptConfigLoadedControl(catalogPath, tenantId,
            Guid.NewGuid(), Guid.NewGuid(), provider.GetRequiredService<IKrptConfigLoadedAuditSink>(),
            provider.GetService<TimeProvider>()));
        services.AddSingleton(provider => provider.GetRequiredService<KrptConfigLoadedControl>()
            .LoadAsync().GetAwaiter().GetResult().Registry);
        services.AddHostedService<KrptConfigLoadedStartup>();
        return services;
    }
}

public sealed class KrptConfigLoadedStartup(KrptConfigLoadedControl control) : IHostedService
{
    public async Task StartAsync(CancellationToken cancellationToken)
    {
        var result = await control.LoadAsync(cancellationToken);
        if (!result.Dispatch.Executed)
            throw new InvalidOperationException("Canonical catalog observation was refused; host startup is incomplete.");
    }

    public Task StopAsync(CancellationToken cancellationToken) => Task.CompletedTask;
}