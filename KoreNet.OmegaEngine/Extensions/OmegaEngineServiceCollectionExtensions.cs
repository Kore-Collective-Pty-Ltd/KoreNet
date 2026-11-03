using Azure.Identity;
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
    public static IServiceCollection AddOmegaEngine(
        this IServiceCollection services,
        string? serviceBusConnectionString,
        string? serviceBusNamespaceFqdn = null)
    {
        // Omega layers
        services.AddSingleton<IOmegaLayer, ReflexiveOmegaLayer>();
        services.AddSingleton<IOmegaLayer, TeleologicalOmegaLayer>();
        services.AddSingleton<IOmegaLayer, SovereignFoundationalOmegaLayer>();

        // Prefer Workload Identity; retain a validated SAS connection string for local recovery.
        services.AddSingleton(_ => !string.IsNullOrWhiteSpace(serviceBusNamespaceFqdn)
            ? new ServiceBusClient(serviceBusNamespaceFqdn, new WorkloadIdentityCredential())
            : new ServiceBusClient(serviceBusConnectionString
                ?? throw new InvalidOperationException("OmegaEngine Service Bus authentication is not configured.")));

        // System intervention via Azure Service Bus
        services.AddSingleton<ISystemIntervention, AzureServiceBusSystemIntervention>();

        // Sentinel escalation handler
        services.AddSingleton<SentinelEscalationHandler>();

        // Continuous omega monitoring background service
        services.AddHostedService<OmegaMonitoringService>();

        // QUEST Hyperledger Quantum — spec-backed registry, diagnostics,
        // declared-feed converter and sealed settlement-slip artifacts.
        // Fail-closed on a missing/invalid spec; no fabricated registries.
        services.AddSingleton<QuestHyperledgerQuantumService>();

        return services;
    }
}
