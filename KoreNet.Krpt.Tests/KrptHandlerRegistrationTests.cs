using System.Reflection;
using KoreNet.Common.Krpt;
using Microsoft.Extensions.DependencyInjection;
using Xunit;

namespace KoreNet.Krpt.Tests;

/// <summary>
/// Handlers were compiled but never reachable: nothing resolved
/// <see cref="IEnumerable{IKrptTriggerHandler}"/>, so a trigger with a handler still refused as
/// unimplemented at runtime. These tests hold the registration honest.
/// </summary>
public sealed class KrptHandlerRegistrationTests
{
    /// <summary>
    /// Handlers the container cannot build. Two groups: those taking per-request evidence, and the
    /// classic-constructor handlers that hold caller-supplied input in readonly fields. Both are
    /// constructed by their controller at the point the input has been validated.
    /// </summary>
    private static readonly Dictionary<string, string> Excluded = new(StringComparer.Ordinal)
    {
        ["KrptConfigChangedHandler"] = "takes per-request KrptConfigChangedEvidence",
        ["KrptConfigLoadedHandler"] = "takes per-request KrptConfigLoadedSnapshot",
        ["KrptCryptoHsmFailureHandler"] = "takes the KrptHsmOperationOutcome its producer observed",
        ["KrptDuplicateEventHandler"] = "takes per-request KrptDuplicateEventEvidence",
        ["KrptMetricHandler"] = "takes per-request KrptMetricEvidence",
        ["KrptSystemStartHandler"] = "takes a KrptSystemStartProducer supplied by the caller",
        ["KrptSystemHealthCheckHandler"] = "constructed by KrptHealthController",
        ["KrptSystemDegradedHandler"] = "derives from KrptSystemHealthCheckHandler",
        ["KrptSystemLivenessHandler"] = "derives from KrptSystemHealthCheckHandler",
        ["KrptSystemReadinessHandler"] = "derives from KrptSystemHealthCheckHandler",
        ["KrptConfigDriftHandler"] = ClassicCtor,
        ["KrptConfigInvalidHandler"] = ClassicCtor,
        ["KrptCryptoSignatureFailureHandler"] = ClassicCtor,
        ["KrptCryptoVerifyHandler"] = ClassicCtor,
        ["KrptErrorRateHandler"] = ClassicCtor,
        ["KrptLatencyBreachHandler"] = ClassicCtor,
        ["KrptRecoveryReconcileHandler"] = ClassicCtor,
        ["KrptRecoveryVerifyHandler"] = ClassicCtor,
        ["KrptRetentionHandler"] = ClassicCtor,
        ["KrptSchemaMigrationAdapter"] = ClassicCtor,
        ["KrptSchemaValidationHandler"] = ClassicCtor,
        ["KrptSloBreachHandler"] = ClassicCtor,
        ["KrptSystemRecoveryHandler"] = ClassicCtor,
        ["KrptSystemStopHandler"] = ClassicCtor,
    };

    private const string ClassicCtor = "classic constructor taking caller-supplied input";

    private static HashSet<Type> Registered()
    {
        var services = new ServiceCollection();
        services.AddKrptTriggerHandlers();
        return [.. services
            .Where(d => d.ServiceType == typeof(IKrptTriggerHandler))
            .Select(d => d.ImplementationType!)];
    }

    private static Type[] Compiled() =>
        [.. typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(t => t is { IsClass: true, IsAbstract: false, IsPublic: true }
                && typeof(IKrptTriggerHandler).IsAssignableFrom(t))];

    /// <summary>A handler nobody registers is indistinguishable at runtime from one never written.</summary>
    [Fact]
    public void Every_compiled_handler_is_registered_or_named_in_the_exclusion_list()
    {
        var missing = Compiled()
            .Where(t => !Registered().Contains(t) && !Excluded.ContainsKey(t.Name))
            .Select(t => t.Name)
            .OrderBy(n => n, StringComparer.Ordinal)
            .ToArray();

        Assert.True(
            missing.Length == 0,
            "Compiled but neither registered nor excluded: " + string.Join(", ", missing));
    }

    /// <summary>Otherwise the list keeps excusing handlers that no longer exist.</summary>
    [Fact]
    public void The_exclusion_list_names_no_handler_that_has_since_been_removed_or_wired()
    {
        var compiled = Compiled().Select(t => t.Name).ToHashSet(StringComparer.Ordinal);
        var registered = Registered().Select(t => t.Name).ToHashSet(StringComparer.Ordinal);

        var stale = Excluded.Keys
            .Where(name => !compiled.Contains(name) || registered.Contains(name))
            .OrderBy(n => n, StringComparer.Ordinal)
            .ToArray();

        Assert.True(stale.Length == 0, "Stale exclusion entries: " + string.Join(", ", stale));
    }

    /// <summary>
    /// The DI contract: registry plus a family audit sink. A handler that reaches for anything
    /// else has taken a dependency the container-wide registration cannot satisfy.
    /// </summary>
    [Fact]
    public void Registered_handlers_depend_only_on_the_registry_and_interfaces()
    {
        var offenders = Registered()
            .SelectMany(t => t.GetConstructors().Single().GetParameters()
                .Where(p => p.ParameterType != typeof(KrptTriggerRegistry) && !p.ParameterType.IsInterface)
                .Select(p => $"{t.Name}.{p.Name}:{p.ParameterType.Name}"))
            .OrderBy(n => n, StringComparer.Ordinal)
            .ToArray();

        Assert.True(offenders.Length == 0, "Unsatisfiable dependencies: " + string.Join(", ", offenders));
    }

    private class NoopSink : DispatchProxy
    {
        protected override object? Invoke(MethodInfo? targetMethod, object?[]? args) =>
            targetMethod?.ReturnType == typeof(Task) ? Task.CompletedTask : null;
    }

    private static readonly MethodInfo CreateProxy = typeof(DispatchProxy)
        .GetMethods(BindingFlags.Public | BindingFlags.Static)
        .Single(m => m.Name == nameof(DispatchProxy.Create)
            && m.IsGenericMethodDefinition
            && m.GetGenericArguments().Length == 2
            && m.GetParameters().Length == 0);

    private static object CreateSink(Type sinkInterface) =>
        CreateProxy.MakeGenericMethod(sinkInterface, typeof(NoopSink)).Invoke(null, null)!;

    /// <summary>
    /// The registration runs inside KoreNet.API, the live payment host, so a handler naming a
    /// trigger absent from the catalog would take the API down at startup. Prove it resolves, and
    /// that every registered handler actually lands in the dispatcher.
    /// </summary>
    [Fact]
    public void The_container_resolves_a_dispatcher_carrying_every_registered_handler()
    {
        var registered = Registered();
        // Without this the dispatcher assertion below passes vacuously on an empty registration.
        Assert.Equal(Compiled().Length - Excluded.Count, registered.Count);

        var services = new ServiceCollection();
        services.AddSingleton(KrptConformanceTests.LoadRegistry());

        foreach (var sink in registered
            .SelectMany(t => t.GetConstructors().Single().GetParameters())
            .Select(p => p.ParameterType)
            .Where(t => t.IsInterface)
            .Distinct())
        {
            services.AddSingleton(sink, _ => CreateSink(sink));
        }

        services.AddKrptTriggerHandlers();
        services.AddKrptDispatcher();

        using var provider = services.BuildServiceProvider();
        var dispatcher = provider.GetRequiredService<KrptDispatcher>();

        Assert.Equal(registered.Count, dispatcher.ImplementedTriggerIds.Count);
    }

    /// <summary>
    /// Registration must widen reach, not authority: these handlers still refuse the mode their
    /// trigger declares, so nothing here becomes able to actuate.
    /// </summary>
    [Fact]
    public void Registration_reports_every_handler_against_the_canonical_catalog()
    {
        var registry = KrptConformanceTests.LoadRegistry();
        var dispatcher = new KrptDispatcher(registry, []);

        Assert.Empty(dispatcher.ImplementedTriggerIds);
        Assert.Equal(registry.Count, dispatcher.UnimplementedTriggerIds.Count);
    }

    /// <summary>Invokes every per-family AddKrpt*Triggers extension, the way Program.cs does.</summary>
    private static void AddEveryFamilyRegistration(IServiceCollection services)
    {
        var methods = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(t => t is { IsAbstract: true, IsSealed: true })
            .SelectMany(t => t.GetMethods(BindingFlags.Public | BindingFlags.Static))
            .Where(m => m.Name.StartsWith("AddKrpt", StringComparison.Ordinal)
                && m.Name.EndsWith("Triggers", StringComparison.Ordinal)
                && m.GetParameters() is [{ ParameterType: var p }] && p == typeof(IServiceCollection))
            .ToArray();

        Assert.NotEmpty(methods);
        foreach (var method in methods)
        {
            method.Invoke(null, [services]);
        }
    }

    private static void AddNoopSinksFor(IServiceCollection services)
    {
        foreach (var sink in services
            .Where(d => d.ServiceType == typeof(IKrptTriggerHandler) && d.ImplementationType is not null)
            .SelectMany(d => d.ImplementationType!.GetConstructors().Single().GetParameters())
            .Select(p => p.ParameterType)
            .Where(t => t.IsInterface)
            .Distinct()
            .ToArray())
        {
            services.AddSingleton(sink, _ => CreateSink(sink));
        }
    }

    /// <summary>
    /// Program.cs wires the 20 per-family registrations; this aggregate registers the same handler
    /// types again. Resolving the same type twice is duplicate wiring, not two handlers competing
    /// for one trigger, and it must not take the host down at startup.
    /// </summary>
    [Fact]
    public void The_dispatcher_tolerates_family_and_aggregate_registration_together()
    {
        var services = new ServiceCollection();
        services.AddSingleton(KrptConformanceTests.LoadRegistry());
        AddEveryFamilyRegistration(services);
        services.AddKrptTriggerHandlers();
        AddNoopSinksFor(services);
        services.AddKrptDispatcher();

        using var provider = services.BuildServiceProvider();
        var dispatcher = provider.GetRequiredService<KrptDispatcher>();

        Assert.Equal(Registered().Count, dispatcher.ImplementedTriggerIds.Count);
    }

    /// <summary>A second type claiming a trigger is drift, not duplicate wiring.</summary>
    private sealed class ImposterHandler : IKrptTriggerHandler
    {
        public string TriggerId => KrptEmergencyGlobalPauseHandler.Id;

        public Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default) =>
            throw new NotSupportedException();
    }

    /// <summary>
    /// Deduplicating by concrete type must not blunt the real check: if two different handlers
    /// claim one trigger the host should still fail at startup rather than pick one silently.
    /// </summary>
    [Fact]
    public void Two_different_handlers_for_one_trigger_still_fail_closed()
    {
        var services = new ServiceCollection();
        services.AddSingleton(KrptConformanceTests.LoadRegistry());
        services.AddKrptTriggerHandlers();
        AddNoopSinksFor(services);
        services.AddSingleton<IKrptTriggerHandler, ImposterHandler>();
        services.AddKrptDispatcher();

        using var provider = services.BuildServiceProvider();

        var error = Assert.Throws<KrptRegistryException>(() => provider.GetRequiredService<KrptDispatcher>());
        Assert.Contains(KrptEmergencyGlobalPauseHandler.Id, error.Message, StringComparison.Ordinal);
    }
}
