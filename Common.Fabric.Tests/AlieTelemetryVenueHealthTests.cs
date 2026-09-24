using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;
using Common.Fabric.ALIE.Interfaces;
using Common.Fabric.ALIE.Proto.V1;
using Common.Fabric.ALIE.Services;
using Common.Fabric.ALIE.Venues;

using AlieEngineState = Common.Fabric.ALIE.Models.AlieEngineState;

namespace Common.Fabric.Tests;

/// <summary>
/// Health previously derived from engine state alone, so ALIE could report HEALTHY while every
/// venue was unreachable and any order would have failed closed. These assert the signal reflects
/// what the engine can actually do.
/// </summary>
public sealed class AlieTelemetryVenueHealthTests
{
    private sealed class StubVenue(string code, AlieVenueKind kind, bool configured, bool healthy, bool throws = false)
        : IAlieVenueAdapter
    {
        public string VenueCode => code;
        public AlieVenueKind Kind => kind;
        public bool IsConfigured => configured;

        public Task<AlieVenueHealth> HealthCheckAsync(CancellationToken ct = default)
            => throws
                ? throw new InvalidOperationException("venue health check exploded")
                : Task.FromResult(new AlieVenueHealth(healthy, code, null));

        public Task<AlieVenueOrderAck> SubmitOrderAsync(AlieVenueOrder order, CancellationToken ct = default)
            => throw new NotSupportedException();

        public Task<AlieVenueOrderAck> CancelOrderAsync(string venueOrderId, CancellationToken ct = default)
            => throw new NotSupportedException();
    }

    private static AlieTelemetryService Create(bool engineRunning, params IAlieVenueAdapter[] venues)
    {
        var engine = new Mock<IAlieEngineService>();
        engine.Setup(e => e.GetEngineStateAsync(It.IsAny<CancellationToken>()))
              .ReturnsAsync(new AlieEngineState { IsRunning = engineRunning, ShutdownTriggered = false, DataSourceFailureCount = 0 });

        var objectives = new Mock<IAlieObjectiveService>();
        objectives.Setup(o => o.ListObjectivesAsync(It.IsAny<ListObjectivesRequest>(), It.IsAny<CancellationToken>()))
                  .ReturnsAsync(new ObjectiveListResponse());

        var policies = new Mock<IAliePolicyService>();
        policies.Setup(p => p.ListPoliciesAsync(It.IsAny<ListPoliciesRequest>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(new PolicyListResponse());

        var provider = new Mock<IServiceProvider>();
        provider.Setup(p => p.GetService(typeof(IAlieEngineService))).Returns(engine.Object);
        provider.Setup(p => p.GetService(typeof(IAlieObjectiveService))).Returns(objectives.Object);
        provider.Setup(p => p.GetService(typeof(IAliePolicyService))).Returns(policies.Object);

        var scope = new Mock<IServiceScope>();
        scope.SetupGet(s => s.ServiceProvider).Returns(provider.Object);
        var factory = new Mock<IServiceScopeFactory>();
        factory.Setup(f => f.CreateScope()).Returns(scope.Object);

        var registry = new Mock<IAlieVenueRegistry>();
        registry.SetupGet(r => r.All).Returns(venues);

        return new AlieTelemetryService(NullLogger<AlieTelemetryService>.Instance, factory.Object, registry.Object);
    }

    [Fact]
    public async Task A_running_engine_with_no_reachable_venue_is_degraded_not_healthy()
    {
        var telemetry = Create(engineRunning: true,
            new StubVenue("JPMORGAN", AlieVenueKind.Dealer, configured: false, healthy: false),
            new StubVenue("TRADEWEB", AlieVenueKind.Platform, configured: false, healthy: false));

        var health = await telemetry.GetHealthAsync();

        Assert.Equal(HealthStatus.Degraded, health.Status);
        Assert.Equal(2, health.VenuesTotal);
        Assert.Equal(0, health.VenuesConfigured);
        Assert.Equal(0, health.VenuesReady);
    }

    [Fact]
    public async Task One_reachable_venue_is_enough_to_report_healthy()
    {
        var telemetry = Create(engineRunning: true,
            new StubVenue("JPMORGAN", AlieVenueKind.Dealer, configured: true, healthy: true),
            new StubVenue("TRADEWEB", AlieVenueKind.Platform, configured: false, healthy: false));

        var health = await telemetry.GetHealthAsync();

        Assert.Equal(HealthStatus.Healthy, health.Status);
        Assert.Equal(2, health.VenuesTotal);
        Assert.Equal(1, health.VenuesConfigured);
        Assert.Equal(1, health.VenuesReady);
    }

    /// <summary>
    /// Configuration is not connectivity. A venue with complete settings but no live session must
    /// not be counted as somewhere we can trade.
    /// </summary>
    [Fact]
    public async Task Configured_but_not_logged_on_does_not_count_as_ready()
    {
        var telemetry = Create(engineRunning: true,
            new StubVenue("HSBC", AlieVenueKind.Dealer, configured: true, healthy: false));

        var health = await telemetry.GetHealthAsync();

        Assert.Equal(HealthStatus.Degraded, health.Status);
        Assert.Equal(1, health.VenuesConfigured);
        Assert.Equal(0, health.VenuesReady);
    }

    [Fact]
    public async Task A_venue_that_throws_is_not_ready_and_does_not_take_health_down()
    {
        var telemetry = Create(engineRunning: true,
            new StubVenue("BARCLAYS", AlieVenueKind.Dealer, configured: true, healthy: false, throws: true),
            new StubVenue("GOLDMAN", AlieVenueKind.Dealer, configured: true, healthy: true));

        var health = await telemetry.GetHealthAsync();

        Assert.Equal(HealthStatus.Healthy, health.Status);
        Assert.Equal(2, health.VenuesConfigured);
        Assert.Equal(1, health.VenuesReady);
    }

    [Fact]
    public async Task Metrics_carry_the_same_venue_counts_as_health()
    {
        var telemetry = Create(engineRunning: true,
            new StubVenue("JPMORGAN", AlieVenueKind.Dealer, configured: true, healthy: true),
            new StubVenue("LLOYDS", AlieVenueKind.Dealer, configured: true, healthy: false),
            new StubVenue("BLOOMBERG", AlieVenueKind.Platform, configured: false, healthy: false));

        var health = await telemetry.GetHealthAsync();
        var metrics = await telemetry.GetMetricsAsync();

        Assert.Equal(health.VenuesTotal, metrics.VenuesTotal);
        Assert.Equal(health.VenuesConfigured, metrics.VenuesConfigured);
        Assert.Equal(health.VenuesReady, metrics.VenuesReady);
        Assert.Equal(3, metrics.VenuesTotal);
        Assert.Equal(2, metrics.VenuesConfigured);
        Assert.Equal(1, metrics.VenuesReady);
    }

    [Fact]
    public async Task A_halted_engine_stays_unhealthy_regardless_of_venue_readiness()
    {
        var telemetry = Create(engineRunning: false,
            new StubVenue("JPMORGAN", AlieVenueKind.Dealer, configured: true, healthy: true));

        var health = await telemetry.GetHealthAsync();

        Assert.Equal(HealthStatus.Degraded, health.Status);
        Assert.Equal(1, health.VenuesReady);
    }
}
