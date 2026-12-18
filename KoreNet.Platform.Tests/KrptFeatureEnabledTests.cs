using KoreNet.Platform.Contracts;
using KoreNet.Platform.Events;
using KoreNet.Platform.ToolHub;
using Microsoft.Extensions.DependencyInjection;
using Xunit;

namespace KoreNet.Platform.Tests;

public sealed class KrptFeatureEnabledTests
{
    private static KrptFeatureEnabledEvidence Inspect(
        ToolUpdated source, IToolRegistry registry, CorrelationContext context,
        CancellationToken cancellationToken = default) =>
        KrptFeatureEnabledEvidence.Inspect(source, registry, context,
            DateTimeOffset.UtcNow, TimeSpan.FromMinutes(1), cancellationToken);

    private static CorrelationContext Context(string tenant = "tenant-a") => new()
    {
        CorrelationId = "feature-test-correlation",
        CausationId = "feature-test-cause",
        TenantId = tenant,
        Principal = new PlatformPrincipal { Id = "fixture-operator", TenantId = tenant },
    };

    private static ToolDescriptor Tool(
        ToolLifecycle lifecycle = ToolLifecycle.Enabled,
        string? flag = "fixture-feature",
        string version = "1.0.0") => new()
    {
        Metadata = TestHost.Tool("fixture.feature", version: version).Metadata,
        Lifecycle = lifecycle,
        FeatureFlag = flag,
        FeatureEnabled = false,
        Tenants = new HashSet<string>(StringComparer.Ordinal) { "tenant-a" },
    };

    [Fact]
    public async Task Actual_feature_control_enables_discovery_and_preserves_source_event()
    {
        using var services = TestHost.Build();
        var registry = services.GetRequiredService<IToolRegistry>();
        var events = services.GetRequiredService<IEventSubscriber>();
        var context = Context();
        await registry.RegisterAsync(Tool(), context);
        Assert.Empty(registry.Discover(new ToolQuery { TenantId = context.TenantId }));

        await registry.SetFeatureFlagAsync("fixture.feature", true, context);
        var source = Assert.Single(events.Snapshot.OfType<ToolUpdated>());
        var evidence = Inspect(source, registry, context);

        Assert.Same(source, evidence.SourceEvent);
        Assert.Equal("feature-on", source.Change);
        Assert.Equal("fixture-feature", evidence.FeatureFlag);
        Assert.Equal(context.CorrelationId, evidence.SourceEvent.CorrelationId);
        Assert.Equal(context.CausationId, evidence.SourceEvent.CausationId);
        Assert.Equal(context.TenantId, evidence.SourceEvent.TenantId);
        Assert.True(evidence.Servable);
        Assert.Single(registry.Discover(new ToolQuery { TenantId = context.TenantId }));
        Assert.Empty(registry.Discover(new ToolQuery { TenantId = "tenant-b" }));
    }

    [Theory]
    [InlineData(ToolLifecycle.Draft)]
    [InlineData(ToolLifecycle.Disabled)]
    public async Task Feature_on_never_overrides_lifecycle_restrictions(ToolLifecycle lifecycle)
    {
        using var services = TestHost.Build();
        var registry = services.GetRequiredService<IToolRegistry>();
        var events = services.GetRequiredService<IEventSubscriber>();
        var context = Context();
        await registry.RegisterAsync(Tool(lifecycle), context);
        await registry.SetFeatureFlagAsync("fixture.feature", true, context);

        var evidence = Inspect(
            Assert.Single(events.Snapshot.OfType<ToolUpdated>()), registry, context);

        Assert.Equal(lifecycle, evidence.Lifecycle);
        Assert.False(evidence.Servable);
        Assert.Empty(registry.Discover(new ToolQuery { TenantId = context.TenantId }));
    }

    [Fact]
    public async Task Missing_tool_does_not_emit_an_enablement_event()
    {
        using var services = TestHost.Build();
        var registry = services.GetRequiredService<IToolRegistry>();
        var events = services.GetRequiredService<IEventSubscriber>();

        Assert.Null(await registry.SetFeatureFlagAsync("fixture.missing", true, Context()));
        Assert.Empty(events.Snapshot);
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    public async Task Feature_on_without_a_registered_flag_is_not_enablement_evidence(string? flag)
    {
        using var services = TestHost.Build();
        var registry = services.GetRequiredService<IToolRegistry>();
        var events = services.GetRequiredService<IEventSubscriber>();
        var context = Context();
        await registry.RegisterAsync(Tool(flag: flag), context);
        await registry.SetFeatureFlagAsync("fixture.feature", true, context);

        Assert.Throws<InvalidOperationException>(() => Inspect(
            Assert.Single(events.Snapshot.OfType<ToolUpdated>()), registry, context));
    }

    [Fact]
    public async Task Old_feature_on_is_rejected_after_disable()
    {
        using var services = TestHost.Build();
        var registry = services.GetRequiredService<IToolRegistry>();
        var events = services.GetRequiredService<IEventSubscriber>();
        var context = Context();
        await registry.RegisterAsync(Tool(), context);
        await registry.SetFeatureFlagAsync("fixture.feature", true, context);
        var source = Assert.Single(events.Snapshot.OfType<ToolUpdated>());
        await registry.SetFeatureFlagAsync("fixture.feature", false, context);

        Assert.Throws<InvalidOperationException>(() =>
            Inspect(source, registry, context));
    }

    [Fact]
    public async Task Observation_is_read_only_and_rejects_cancellation()
    {
        using var services = TestHost.Build();
        var registry = services.GetRequiredService<IToolRegistry>();
        var events = services.GetRequiredService<IEventSubscriber>();
        var context = Context();
        await registry.RegisterAsync(Tool(), context);
        await registry.SetFeatureFlagAsync("fixture.feature", true, context);
        var source = Assert.Single(events.Snapshot.OfType<ToolUpdated>());
        var descriptor = registry.Get(source.Tool);
        using var cancellation = new CancellationTokenSource();
        cancellation.Cancel();

        Assert.Throws<OperationCanceledException>(() =>
            Inspect(source, registry, context, cancellation.Token));
        Inspect(source, registry, context);
        Assert.Same(descriptor, registry.Get(source.Tool));
        Assert.Single(events.Snapshot.OfType<ToolUpdated>());
    }

    [Theory]
    [InlineData("feature-off")]
    [InlineData("enabled")]
    [InlineData("version-activated")]
    public async Task Other_control_changes_are_not_feature_enablement(string change)
    {
        using var services = TestHost.Build();
        var registry = services.GetRequiredService<IToolRegistry>();
        var events = services.GetRequiredService<IEventSubscriber>();
        var context = Context();
        await registry.RegisterAsync(Tool(), context);
        await registry.SetFeatureFlagAsync("fixture.feature", true, context);
        var source = Assert.Single(events.Snapshot.OfType<ToolUpdated>()) with { Change = change };

        Assert.Throws<ArgumentException>(() => Inspect(source, registry, context));
    }

    [Theory]
    [InlineData("tenant")]
    [InlineData("correlation")]
    [InlineData("causation")]
    [InlineData("missing-tool")]
    [InlineData("missing-version")]
    [InlineData("missing-timestamp")]
    [InlineData("future-timestamp")]
    [InlineData("stale-timestamp")]
    public async Task Mismatched_or_missing_event_evidence_is_rejected(string mismatch)
    {
        using var services = TestHost.Build();
        var registry = services.GetRequiredService<IToolRegistry>();
        var events = services.GetRequiredService<IEventSubscriber>();
        var context = Context();
        await registry.RegisterAsync(Tool(), context);
        await registry.SetFeatureFlagAsync("fixture.feature", true, context);
        var source = Assert.Single(events.Snapshot.OfType<ToolUpdated>());
        source = mismatch switch
        {
            "tenant" => source with { TenantId = "tenant-b" },
            "correlation" => source with { CorrelationId = "other-correlation" },
            "causation" => source with { CausationId = "other-cause" },
            "missing-tool" => source with { Tool = "" },
            "missing-version" => source with { Version = "" },
            "missing-timestamp" => source with { TimestampUtc = default },
            "future-timestamp" => source with { TimestampUtc = DateTimeOffset.UtcNow.AddMinutes(1) },
            "stale-timestamp" => source with { TimestampUtc = DateTimeOffset.UtcNow.AddMinutes(-2) },
            _ => throw new ArgumentOutOfRangeException(nameof(mismatch)),
        };

        Assert.Throws<ArgumentException>(() => Inspect(source, registry, context));
    }

    [Theory]
    [InlineData("removed")]
    [InlineData("version")]
    [InlineData("tenant")]
    [InlineData("superseded")]
    public async Task Current_registry_must_still_support_event_evidence(string mismatch)
    {
        using var services = TestHost.Build();
        var registry = services.GetRequiredService<IToolRegistry>();
        var events = services.GetRequiredService<IEventSubscriber>();
        var context = Context();
        await registry.RegisterAsync(Tool(), context);
        await registry.SetFeatureFlagAsync("fixture.feature", true, context);
        var source = Assert.Single(events.Snapshot.OfType<ToolUpdated>());
        switch (mismatch)
        {
            case "removed":
                await registry.RemoveAsync(source.Tool, context);
                break;
            case "version":
                source = source with { Version = "2.0.0" };
                break;
            case "tenant":
                context = Context("tenant-b");
                source = source with { TenantId = context.TenantId };
                break;
            case "superseded":
                source = source with { TimestampUtc = registry.Get(source.Tool)!.UpdatedUtc.AddTicks(-1) };
                break;
        }

        Assert.Throws<InvalidOperationException>(() => Inspect(source, registry, context));
    }

    [Fact]
    public async Task Descriptor_comparer_cannot_widen_evidence_tenant_identity()
    {
        using var services = TestHost.Build();
        var registry = services.GetRequiredService<IToolRegistry>();
        var events = services.GetRequiredService<IEventSubscriber>();
        var context = Context("TENANT-A");
        await registry.RegisterAsync(new ToolDescriptor
        {
            Metadata = Tool().Metadata,
            Lifecycle = ToolLifecycle.Enabled,
            FeatureFlag = "fixture-feature",
            FeatureEnabled = false,
            Tenants = new HashSet<string>(StringComparer.OrdinalIgnoreCase) { "tenant-a" },
        }, context);
        await registry.SetFeatureFlagAsync("fixture.feature", true, context);

        Assert.Throws<InvalidOperationException>(() => Inspect(
            Assert.Single(events.Snapshot.OfType<ToolUpdated>()), registry, context));
    }

    [Fact]
    public async Task Missing_freshness_policy_is_rejected()
    {
        using var services = TestHost.Build();
        var registry = services.GetRequiredService<IToolRegistry>();
        var events = services.GetRequiredService<IEventSubscriber>();
        var context = Context();
        await registry.RegisterAsync(Tool(), context);
        await registry.SetFeatureFlagAsync("fixture.feature", true, context);

        Assert.Throws<ArgumentOutOfRangeException>(() => KrptFeatureEnabledEvidence.Inspect(
            Assert.Single(events.Snapshot.OfType<ToolUpdated>()), registry, context,
            DateTimeOffset.UtcNow, TimeSpan.Zero));
    }
}