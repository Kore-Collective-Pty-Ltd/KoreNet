using System.Data.Common;
using Azure.Messaging.ServiceBus;
using KoreNet.OmegaEngine.Omega777;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;

namespace KoreNet.OmegaEngine.Extensions;

/// <summary>Host configuration for the Omega777 outbound execution controls.</summary>
public sealed class Omega777Options
{
    /// <summary>sha256 digest of the running release (deployment metadata). Unset → every route stays blocked.</summary>
    public string? ReleaseDigest { get; set; }

    /// <summary>Environment name the running release is deployed to.</summary>
    public string? Environment { get; set; }

    /// <summary>Authenticated SQL connection factory for durable journal and mandate usage. Unset → in-memory (single process).</summary>
    public Func<IServiceProvider, DbConnection>? SqlConnectionFactory { get; set; }

    /// <summary>Per-rail recovery contracts. Unlisted rails get no safe replay and no status enquiry.</summary>
    public List<RailRecoveryProfile> RailRecoveryProfiles { get; } = [];
}

public static class Omega777ServiceCollectionExtensions
{
    /// <summary>
    /// Registers OmegaSupreme, OmegaSovereign, OmegaAssurance and OmegaEternal
    /// with fail-closed defaults: no release trust, no mandate source and an
    /// unset release digest all block transmission. Hosts register real
    /// <see cref="ReleaseAuthorityTrust"/>, <see cref="IInstitutionMandateSource"/>
    /// and <see cref="IUllPostingSink"/> implementations before or after this call.
    /// </summary>
    public static IServiceCollection AddOmega777ExecutionControls(
        this IServiceCollection services, Action<Omega777Options>? configure = null)
    {
        var options = new Omega777Options();
        configure?.Invoke(options);

        services.TryAddSingleton(TimeProvider.System);
        services.TryAddSingleton<IRuntimeReleaseIdentity>(new RuntimeReleaseIdentity(
            string.IsNullOrWhiteSpace(options.ReleaseDigest) ? "unconfigured" : options.ReleaseDigest.Trim(),
            string.IsNullOrWhiteSpace(options.Environment) ? "unconfigured" : options.Environment.Trim()));

        services.TryAddSingleton(ReleaseAuthorityTrust.Empty);
        services.TryAddSingleton<ReleaseAuthorityVerifier>();
        services.TryAddSingleton<IOmega777AuditSink, LoggingOmega777AuditSink>();
        services.TryAddSingleton<ISentinelFindingSink>(sp =>
            sp.GetService<ServiceBusClient>() is { } client
                ? new ServiceBusSentinelFindingSink(client)
                : new InMemorySentinelFindingSink());

        services.TryAddSingleton<IInstitutionMandateSource, NoMandateSource>();
        if (options.SqlConnectionFactory is { } factory)
        {
            services.TryAddSingleton<IReleaseDecisionStore>(sp => new SqlReleaseDecisionStore(() => factory(sp)));
            services.TryAddSingleton<IRouteRegistry>(sp => new SqlRouteRegistry(() => factory(sp)));
            services.TryAddSingleton<IRouteFindingStore>(sp => new SqlRouteFindingStore(() => factory(sp)));
            services.TryAddSingleton<IMandateUsageLedger>(sp => new SqlMandateUsageLedger(() => factory(sp)));
            services.TryAddSingleton<IInstructionJournal>(sp => new SqlInstructionJournal(() => factory(sp)));
        }
        else
        {
            services.TryAddSingleton<IReleaseDecisionStore, InMemoryReleaseDecisionStore>();
            services.TryAddSingleton<IRouteRegistry, InMemoryRouteRegistry>();
            services.TryAddSingleton<IRouteFindingStore, InMemoryRouteFindingStore>();
            services.TryAddSingleton<IMandateUsageLedger, InMemoryMandateUsageLedger>();
            services.TryAddSingleton<IInstructionJournal, InMemoryInstructionJournal>();
        }

        services.TryAddSingleton<MandateEnforcer>();
        services.TryAddSingleton<RouteActivationService>(sp => new RouteActivationService(
            sp.GetRequiredService<ReleaseAuthorityVerifier>(), sp.GetRequiredService<IRuntimeReleaseIdentity>(),
            sp.GetRequiredService<IReleaseDecisionStore>(), sp.GetRequiredService<IRouteRegistry>(),
            sp.GetRequiredService<IRouteFindingStore>(), sp.GetRequiredService<IOmega777AuditSink>(),
            sp.GetRequiredService<TimeProvider>()));
        services.TryAddSingleton<RouteAssuranceMonitor>();
        services.TryAddSingleton<IOutboundExecutionGate>(sp => new Omega777OutboundExecutionGate(
            sp.GetRequiredService<IRuntimeReleaseIdentity>(), sp.GetRequiredService<IRouteRegistry>(),
            sp.GetRequiredService<IReleaseDecisionStore>(), sp.GetRequiredService<ReleaseAuthorityVerifier>(),
            sp.GetRequiredService<IRouteFindingStore>(), sp.GetRequiredService<MandateEnforcer>(),
            sp.GetRequiredService<IOmega777AuditSink>(), sp.GetRequiredService<TimeProvider>()));
        services.TryAddSingleton(new RailRecoveryProfiles(options.RailRecoveryProfiles));
        services.TryAddSingleton<RecoverableInstructionDispatcher>(sp => new RecoverableInstructionDispatcher(
            sp.GetRequiredService<IOutboundExecutionGate>(), sp.GetRequiredService<IInstructionJournal>(),
            sp.GetRequiredService<RailRecoveryProfiles>(), sp.GetRequiredService<IOmega777AuditSink>(),
            sp.GetService<IBankStatusEnquiry>(), sp.GetRequiredService<TimeProvider>()));
        return services;
    }
}
