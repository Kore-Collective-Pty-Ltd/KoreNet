using FluentAssertions;
using GBA.Module.Services;
using MessagingRail.Adapters.Module.Abstractions;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KORS.GoLive.Module.Tests;

/// <summary>
/// GBA reports rail reachability. The distinction that matters is unconfigured
/// versus unhealthy: a rail with no adapter is unknown, and must never be
/// presented as a measured outage.
/// </summary>
public class GbaOrchestratorServiceTests
{
    private static IMessagingRailAdapter Adapter(string id, string rail, bool healthy, string? error = null)
    {
        var mock = new Mock<IMessagingRailAdapter>();
        mock.SetupGet(a => a.AdapterId).Returns(id);
        mock.SetupGet(a => a.RailName).Returns(rail);
        mock.Setup(a => a.CheckHealthAsync(It.IsAny<CancellationToken>()))
            .ReturnsAsync(new AdapterHealthResult(healthy, id, rail, DateTime.UtcNow, error));
        return mock.Object;
    }

    private static IMessagingRailAdapter ThrowingAdapter(string id, string rail)
    {
        var mock = new Mock<IMessagingRailAdapter>();
        mock.SetupGet(a => a.AdapterId).Returns(id);
        mock.SetupGet(a => a.RailName).Returns(rail);
        mock.Setup(a => a.CheckHealthAsync(It.IsAny<CancellationToken>()))
            .ThrowsAsync(new HttpRequestException("gateway unreachable"));
        return mock.Object;
    }

    private static GbaOrchestratorService Service(params IMessagingRailAdapter[] adapters)
        => new(adapters, NullLogger<GbaOrchestratorService>.Instance);

    [Fact]
    public async Task NoAdapters_ReportsNothingConfiguredAndMeshNotOk()
    {
        var report = await Service().GetRailStatusAsync();
        var corridor = await Service().GetCorridorHealthAsync();

        report.RailsKnown.Should().Be(0);
        report.RailsConfigured.Should().Be(0);
        report.RailsHealthy.Should().Be(0);
        // An estate with no wired rails is unknown, not a healthy mesh.
        corridor.MeshOk.Should().BeFalse();
    }

    [Fact]
    public async Task HealthyAdapter_IsReportedConfiguredAndHealthy()
    {
        var report = await Service(Adapter("PASA_SETTLEMENT", "PASA", healthy: true)).GetRailStatusAsync();

        var rail = report.Rails.Should().ContainSingle().Subject;
        rail.Configured.Should().BeTrue();
        rail.Healthy.Should().BeTrue();
        rail.LatencyMs.Should().NotBeNull();
        report.RailsHealthy.Should().Be(1);
    }

    [Fact]
    public async Task UnhealthyAdapter_CountsAsUnhealthyNotUnconfigured()
    {
        var report = await Service(Adapter("ACH_CLEARING", "ACH", healthy: false, error: "503"))
            .GetRailStatusAsync();

        report.RailsConfigured.Should().Be(1);
        report.RailsUnhealthy.Should().Be(1);
        report.Rails[0].ErrorMessage.Should().Be("503");
    }

    [Fact]
    public async Task UnknownRail_IsReportedUnconfiguredWithNullHealth()
    {
        var probe = await Service().ProbeRailAsync("SWIFT_GPI");

        probe.Configured.Should().BeFalse();
        // Null, not false: nothing was measured, so nothing is claimed.
        probe.Healthy.Should().BeNull();
        probe.ErrorMessage.Should().Be("No adapter registered for this rail");
    }

    [Fact]
    public async Task ProbeFailure_IsCapturedAsUnhealthyNotThrown()
    {
        var probe = await Service(ThrowingAdapter("SEPA_CT", "SEPA")).ProbeRailAsync("SEPA_CT");

        probe.Configured.Should().BeTrue();
        probe.Healthy.Should().BeFalse();
        probe.ErrorMessage.Should().Contain("gateway unreachable");
    }

    [Fact]
    public async Task CorridorHealth_ListsDegradedRailsAndBlocksMeshOk()
    {
        var service = Service(
            Adapter("PASA_SETTLEMENT", "PASA", healthy: true),
            Adapter("ACH_CLEARING", "ACH", healthy: false));

        var corridor = await service.GetCorridorHealthAsync();

        corridor.CorridorsConfigured.Should().Be(2);
        corridor.CorridorsHealthy.Should().Be(1);
        corridor.DegradedRails.Should().BeEquivalentTo(new[] { "ACH_CLEARING" });
        corridor.MeshOk.Should().BeFalse();
    }

    [Fact]
    public void Heartbeat_ReportsAdapterCountAndReadOnlyPosture()
    {
        var heartbeat = Service(Adapter("PASA_SETTLEMENT", "PASA", healthy: true)).GetHeartbeat();

        heartbeat.AdaptersRegistered.Should().Be(1);
        heartbeat.ReadOnly.Should().BeTrue();
        heartbeat.Version.Should().Be(GbaOrchestratorService.Version);
    }
}
