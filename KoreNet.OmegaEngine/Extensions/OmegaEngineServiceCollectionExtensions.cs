using Azure.Messaging.ServiceBus;
using KoreNet.Governance.Contracts;
using KoreNet.OmegaEngine.Layers;
using KoreNet.OmegaEngine.Services;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.OmegaEngine.Extensions;

/// <summary>
/// DI registration for all 3 mandatory omega layers, monitoring, and intervention services.
/// </summary>
public static class OmegaEngineServiceCollectionExtensions
{
    public static IServiceCollection AddOmegaEngine(this IServiceCollection services, string serviceBusConnectionString)
    {
        // Omega layers
        services.AddSingleton<IOmegaLayer, ReflexiveOmegaLayer>();
        services.AddSingleton<IOmegaLayer, TeleologicalOmegaLayer>();
        services.AddSingleton<IOmegaLayer, SovereignFoundationalOmegaLayer>();

        // Azure Service Bus client
        services.AddSingleton(sp => new ServiceBusClient(serviceBusConnectionString));

        // System intervention via Azure Service Bus
        services.AddSingleton<ISystemIntervention, AzureServiceBusSystemIntervention>();

        // Sentinel escalation handler
        services.AddSingleton<SentinelEscalationHandler>();

        // Continuous omega monitoring background service
        services.AddHostedService<OmegaMonitoringService>();

        return services;
    }
}
