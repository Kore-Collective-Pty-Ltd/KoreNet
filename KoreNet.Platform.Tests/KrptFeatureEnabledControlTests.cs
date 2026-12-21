using System.Security.Claims;
using KoreNet.Platform.Contracts;
using KoreNet.Platform.Events;
using KoreNet.Platform.Hosting;
using KoreNet.Platform.ToolHub;
using Microsoft.AspNetCore.Authorization;
using Microsoft.Extensions.DependencyInjection;
using Xunit;

namespace KoreNet.Platform.Tests;

public sealed class KrptFeatureEnabledControlTests
{
    private static ClaimsPrincipal Caller(string tenant = "tenant-a", bool authenticated = true,
        bool agent = false) => new(new ClaimsIdentity(
            new[] { new Claim("oid", "fixture-operator"), new Claim("tid", tenant) }
                .Concat(agent ? new[] { new Claim("agent_id", "fixture-agent") } : []),
            authenticated ? "isolated-test" : null));

    private static CorrelationContext Context(string tenant = "tenant-a") => new()
    {
        CorrelationId = "fixture-correlation", CausationId = "fixture-cause", TenantId = tenant,
        Principal = new PlatformPrincipal { Id = "fixture-operator", TenantId = tenant },
    };

    private static ToolDescriptor Descriptor(string? flag = "fixture-feature",
        ToolLifecycle lifecycle = ToolLifecycle.Enabled) => new()
    {
        Metadata = TestHost.Tool("fixture.feature").Metadata, FeatureFlag = flag,
        FeatureEnabled = false, Lifecycle = lifecycle,
        Tenants = new HashSet<string>(StringComparer.Ordinal) { "tenant-a" },
    };

    private static KrptFeatureEnabledControl Control(ServiceProvider services,
        PolicyFixture policy, IEventPublisher? publisher = null) => new(
            services.GetRequiredService<IToolRegistry>(),
            publisher ?? services.GetRequiredService<IEventPublisher>(), policy,
            new AuthorizationPolicyBuilder().RequireAuthenticatedUser().Build(),
            new PlatformSecurityOptions());

    [Fact]
    public async Task Authorized_existing_control_publishes_canonical_event_and_changes_discovery()
    {
        using var services = TestHost.Build();
        var registry = services.GetRequiredService<IToolRegistry>();
        await registry.RegisterAsync(Descriptor(), Context());
        var policy = new PolicyFixture(true);
        var control = Control(services, policy);
        Assert.Empty(registry.Discover(new ToolQuery { TenantId = "tenant-a" }));

        var result = await control.EnableAsync("fixture.feature", Caller(), Context());

        Assert.NotNull(result);
        Assert.Equal("KRPT.FEATURE.ENABLED", result.EventType);
        Assert.True(Guid.TryParse(result.EventId, out _));
        Assert.Equal("fixture-correlation", result.CorrelationId);
        Assert.Equal("fixture-cause", result.CausationId);
        Assert.Equal("tenant-a", result.TenantId);
        Assert.Equal("fixture-operator", result.ActorId);
        Assert.Equal("fixture-feature", result.FeatureFlag);
        Assert.True(result.Servable);
        Assert.IsType<ToolDescriptor>(policy.Resource);
        Assert.Single(registry.Discover(new ToolQuery { TenantId = "tenant-a" }));
        Assert.Same(result, Assert.Single(services.GetRequiredService<IEventSubscriber>()
            .Snapshot.OfType<KrptFeatureEnabledEvent>()));
        Assert.Null(await control.EnableAsync("fixture.feature", Caller(), Context()));
        Assert.Single(services.GetRequiredService<IEventSubscriber>().Snapshot.OfType<KrptFeatureEnabledEvent>());
    }

    [Theory]
    [InlineData("anonymous")]
    [InlineData("agent")]
    [InlineData("tenant-header")]
    [InlineData("policy")]
    public async Task Untrusted_or_unauthorized_caller_cannot_mutate(string rejection)
    {
        using var services = TestHost.Build();
        var registry = services.GetRequiredService<IToolRegistry>();
        await registry.RegisterAsync(Descriptor(), Context());
        var control = Control(services, new PolicyFixture(rejection != "policy"));
        await Assert.ThrowsAsync<UnauthorizedAccessException>(() => control.EnableAsync("fixture.feature",
            Caller(authenticated: rejection != "anonymous", agent: rejection == "agent"),
            Context(rejection == "tenant-header" ? "tenant-b" : "tenant-a")));
        Assert.False(registry.Get("fixture.feature")!.FeatureEnabled);
        Assert.Empty(services.GetRequiredService<IEventSubscriber>().Snapshot.OfType<ToolUpdated>());
    }

    [Theory]
    [InlineData(ToolLifecycle.Draft)]
    [InlineData(ToolLifecycle.Disabled)]
    public async Task Enablement_does_not_override_lifecycle(ToolLifecycle lifecycle)
    {
        using var services = TestHost.Build();
        var registry = services.GetRequiredService<IToolRegistry>();
        await registry.RegisterAsync(Descriptor(lifecycle: lifecycle), Context());
        var result = await Control(services, new PolicyFixture(true))
            .EnableAsync("fixture.feature", Caller(), Context());
        Assert.NotNull(result);
        Assert.False(result.Servable);
        Assert.Equal(lifecycle, result.Lifecycle);
    }

    [Fact]
    public async Task Missing_flag_is_never_created_implicitly()
    {
        using var services = TestHost.Build();
        var registry = services.GetRequiredService<IToolRegistry>();
        await registry.RegisterAsync(Descriptor(flag: null), Context());
        await Assert.ThrowsAsync<InvalidOperationException>(() => Control(services, new PolicyFixture(true))
            .EnableAsync("fixture.feature", Caller(), Context()));
        Assert.False(registry.Get("fixture.feature")!.FeatureEnabled);
    }

    [Fact]
    public async Task Cancellation_before_mutation_leaves_flag_disabled()
    {
        using var services = TestHost.Build();
        var registry = services.GetRequiredService<IToolRegistry>();
        await registry.RegisterAsync(Descriptor(), Context());
        using var cancellation = new CancellationTokenSource();
        cancellation.Cancel();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => Control(services, new PolicyFixture(true))
            .EnableAsync("fixture.feature", Caller(), Context(), cancellation.Token));
        Assert.False(registry.Get("fixture.feature")!.FeatureEnabled);
    }

    [Fact]
    public async Task Delivery_failure_is_not_success_or_automatic_replay()
    {
        using var services = TestHost.Build();
        var registry = services.GetRequiredService<IToolRegistry>();
        await registry.RegisterAsync(Descriptor(), Context());
        var control = Control(services, new PolicyFixture(true), new FailedPublisher());
        await Assert.ThrowsAsync<IOException>(() => control.EnableAsync("fixture.feature", Caller(), Context()));
        Assert.True(registry.Get("fixture.feature")!.FeatureEnabled);
        Assert.Empty(services.GetRequiredService<IEventSubscriber>().Snapshot.OfType<KrptFeatureEnabledEvent>());
    }

    private sealed class FailedPublisher : IEventPublisher
    {
        public ValueTask PublishAsync(PlatformEvent @event, CancellationToken cancellationToken = default)
            => ValueTask.FromException(new IOException("Isolated delivery failure."));
    }

    private sealed class PolicyFixture(bool permitted) : IAuthorizationService
    {
        public object? Resource { get; private set; }
        public Task<AuthorizationResult> AuthorizeAsync(ClaimsPrincipal user, object? resource,
            IEnumerable<IAuthorizationRequirement> requirements)
        {
            Resource = resource;
            return Task.FromResult(permitted ? AuthorizationResult.Success() : AuthorizationResult.Failed());
        }

        public Task<AuthorizationResult> AuthorizeAsync(ClaimsPrincipal user, object? resource, string policyName)
            => throw new NotSupportedException("No named policy is invented by this fixture.");
    }
}