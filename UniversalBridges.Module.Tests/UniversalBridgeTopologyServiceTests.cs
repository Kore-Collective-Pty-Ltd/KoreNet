using Common.Fabric.Audit;
using KoreBridge.Module.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using UniversalBridges.Module.Services;
using Xunit;

namespace UniversalBridges.Module.Tests;

/// <summary>
/// Covers the mesh the module exists to express: one-to-one pair links, many-to-many
/// omniversal paths, and the fail-closed behaviour on every unknown.
/// </summary>
public class UniversalBridgeTopologyServiceTests
{
    private const string Correlation = "test-correlation";

    private readonly Mock<IKoreBridgeService> _bridges = new(MockBehavior.Strict);
    private readonly Mock<IAuditTrail> _audit = new();
    private readonly Mock<IHttpClientFactory> _httpFactory = new();

    private UniversalBridgeTopologyService CreateSut() => new(
        _bridges.Object,
        _audit.Object,
        _httpFactory.Object,
        NullLogger<UniversalBridgeTopologyService>.Instance);

    private static Bridge Link(string id, string source, string target,
        BridgeState state = BridgeState.Active,
        int confirmations = 6,
        decimal min = 0m,
        decimal max = 1_000_000m,
        params string[] assets)
        => new(
            BridgeId: id,
            Name: $"{source}-{target}",
            SourceChain: source,
            TargetChain: target,
            Type: BridgeType.LockAndMint,
            State: state,
            CreatedAt: DateTime.UtcNow,
            Config: new BridgeConfig(confirmations, TimeSpan.FromMinutes(30), min, max,
                assets.Length == 0 ? new[] { "USDC" } : assets));

    private void GivenLinks(params Bridge[] bridges)
        => _bridges.Setup(b => b.ListBridgesAsync(It.IsAny<BridgeQuery>()))
                   .ReturnsAsync(bridges.AsEnumerable());

    // ── Topology ──────────────────────────────────────────────────────────────

    [Fact]
    public async Task Topology_derives_networks_from_both_ends_of_every_link()
    {
        GivenLinks(
            Link("BR-1", "KORECHAIN", "ETHEREUM"),
            Link("BR-2", "ETHEREUM", "POLYGON"));

        var topology = await CreateSut().GetTopologyAsync(Correlation);

        Assert.Equal(3, topology.NetworkCount);
        Assert.Equal(2, topology.LinkCount);
        Assert.Contains(topology.Networks, n => n.NetworkId == "KORECHAIN");
        Assert.Contains(topology.Networks, n => n.NetworkId == "POLYGON");
    }

    [Fact]
    public async Task Topology_reports_a_partitioned_mesh_as_not_fully_connected()
    {
        GivenLinks(
            Link("BR-1", "KORECHAIN", "ETHEREUM"),
            Link("BR-2", "SOLANA", "AVALANCHE"));

        var topology = await CreateSut().GetTopologyAsync(Correlation);

        Assert.False(topology.IsFullyConnected);
    }

    [Fact]
    public async Task Topology_reports_a_connected_mesh_as_fully_connected()
    {
        GivenLinks(
            Link("BR-1", "KORECHAIN", "ETHEREUM"),
            Link("BR-2", "ETHEREUM", "POLYGON"));

        var topology = await CreateSut().GetTopologyAsync(Correlation);

        Assert.True(topology.IsFullyConnected);
    }

    // ── One-to-one ────────────────────────────────────────────────────────────

    [Fact]
    public async Task Direct_links_resolve_in_either_direction()
    {
        GivenLinks(Link("BR-1", "KORECHAIN", "ETHEREUM"));

        var forward = await CreateSut().GetDirectLinksAsync("KORECHAIN", "ETHEREUM", Correlation);
        var reverse = await CreateSut().GetDirectLinksAsync("ETHEREUM", "KORECHAIN", Correlation);

        Assert.Single(forward);
        Assert.Single(reverse);
        Assert.Equal("BR-1", reverse[0].BridgeId);
    }

    [Fact]
    public async Task A_pair_with_a_bridge_routes_in_one_hop()
    {
        GivenLinks(Link("BR-1", "KORECHAIN", "ETHEREUM"));

        var routes = await CreateSut().FindRoutesAsync(
            new RouteSearchRequestDto("KORECHAIN", "ETHEREUM", "USDC", 100m, Correlation));

        var route = Assert.Single(routes);
        Assert.True(route.IsDirect);
        Assert.Equal(1, route.HopCount);
        Assert.Equal(new[] { "KORECHAIN", "ETHEREUM" }, route.NetworkPath);
    }

    // ── Many-to-many (omniversal) ─────────────────────────────────────────────

    [Fact]
    public async Task A_pair_without_a_bridge_routes_through_intermediaries()
    {
        GivenLinks(
            Link("BR-1", "KORECHAIN", "ETHEREUM"),
            Link("BR-2", "ETHEREUM", "POLYGON"),
            Link("BR-3", "POLYGON", "SOLANA"));

        var routes = await CreateSut().FindRoutesAsync(
            new RouteSearchRequestDto("KORECHAIN", "SOLANA", "USDC", 100m, Correlation));

        var route = Assert.Single(routes);
        Assert.False(route.IsDirect);
        Assert.Equal(3, route.HopCount);
        Assert.Equal(new[] { "KORECHAIN", "ETHEREUM", "POLYGON", "SOLANA" }, route.NetworkPath);
    }

    [Fact]
    public async Task Shorter_paths_are_returned_before_longer_ones()
    {
        GivenLinks(
            Link("BR-DIRECT", "KORECHAIN", "SOLANA"),
            Link("BR-1", "KORECHAIN", "ETHEREUM"),
            Link("BR-2", "ETHEREUM", "SOLANA"));

        var routes = await CreateSut().FindRoutesAsync(
            new RouteSearchRequestDto("KORECHAIN", "SOLANA", "USDC", 100m, Correlation));

        Assert.True(routes.Count >= 2);
        Assert.Equal(1, routes[0].HopCount);
    }

    [Fact]
    public async Task Routing_does_not_revisit_a_network()
    {
        GivenLinks(
            Link("BR-1", "KORECHAIN", "ETHEREUM"),
            Link("BR-2", "ETHEREUM", "POLYGON"),
            Link("BR-3", "POLYGON", "KORECHAIN"),
            Link("BR-4", "POLYGON", "SOLANA"));

        var routes = await CreateSut().FindRoutesAsync(
            new RouteSearchRequestDto("KORECHAIN", "SOLANA", "USDC", 100m, Correlation));

        Assert.All(routes, r => Assert.Equal(r.NetworkPath.Count, r.NetworkPath.Distinct().Count()));
    }

    [Fact]
    public async Task Hops_beyond_the_limit_are_not_routed()
    {
        GivenLinks(
            Link("BR-1", "A", "B"),
            Link("BR-2", "B", "C"),
            Link("BR-3", "C", "D"));

        var routes = await CreateSut().FindRoutesAsync(
            new RouteSearchRequestDto("A", "D", "USDC", 100m, Correlation, MaxHops: 2));

        Assert.Empty(routes);
    }

    [Fact]
    public async Task An_unreachable_network_yields_no_route()
    {
        GivenLinks(
            Link("BR-1", "KORECHAIN", "ETHEREUM"),
            Link("BR-2", "SOLANA", "AVALANCHE"));

        var routes = await CreateSut().FindRoutesAsync(
            new RouteSearchRequestDto("KORECHAIN", "SOLANA", "USDC", 100m, Correlation));

        Assert.Empty(routes);
    }

    [Fact]
    public async Task The_same_path_always_yields_the_same_route_id()
    {
        GivenLinks(Link("BR-1", "KORECHAIN", "ETHEREUM"));
        var request = new RouteSearchRequestDto("KORECHAIN", "ETHEREUM", "USDC", 100m, Correlation);

        var first = await CreateSut().FindRoutesAsync(request);
        var second = await CreateSut().FindRoutesAsync(request);

        Assert.Equal(first[0].RouteId, second[0].RouteId);
    }

    // ── Link eligibility ──────────────────────────────────────────────────────

    [Fact]
    public async Task An_inactive_link_is_not_traversed()
    {
        GivenLinks(Link("BR-1", "KORECHAIN", "ETHEREUM", state: BridgeState.Paused));

        var routes = await CreateSut().FindRoutesAsync(
            new RouteSearchRequestDto("KORECHAIN", "ETHEREUM", "USDC", 100m, Correlation));

        Assert.Empty(routes);
    }

    [Fact]
    public async Task A_link_that_does_not_carry_the_asset_is_not_traversed()
    {
        GivenLinks(Link("BR-1", "KORECHAIN", "ETHEREUM", assets: "USDT"));

        var routes = await CreateSut().FindRoutesAsync(
            new RouteSearchRequestDto("KORECHAIN", "ETHEREUM", "USDC", 100m, Correlation));

        Assert.Empty(routes);
    }

    [Fact]
    public async Task An_amount_outside_the_link_limits_is_not_traversed()
    {
        GivenLinks(Link("BR-1", "KORECHAIN", "ETHEREUM", min: 10m, max: 500m));

        var overMax = await CreateSut().FindRoutesAsync(
            new RouteSearchRequestDto("KORECHAIN", "ETHEREUM", "USDC", 5_000m, Correlation));
        var underMin = await CreateSut().FindRoutesAsync(
            new RouteSearchRequestDto("KORECHAIN", "ETHEREUM", "USDC", 1m, Correlation));

        Assert.Empty(overMax);
        Assert.Empty(underMin);
    }

    // ── Fail closed ───────────────────────────────────────────────────────────

    [Fact]
    public async Task Unavailable_topology_raises_rather_than_reporting_an_empty_mesh()
    {
        _bridges.Setup(b => b.ListBridgesAsync(It.IsAny<BridgeQuery>()))
                .ThrowsAsync(new HttpRequestException("bridge registry unreachable"));

        await Assert.ThrowsAsync<UniversalBridgeTopologyException>(
            () => CreateSut().GetTopologyAsync(Correlation));
    }

    [Fact]
    public async Task A_hop_whose_validator_state_is_unknown_is_not_routable()
    {
        var route = new UniversalRouteDto("UBR-TEST", "KORECHAIN", "ETHEREUM",
            new[] { new RouteHopDto(1, "BR-1", "KORECHAIN", "ETHEREUM", 6) }, 1, true,
            new[] { "KORECHAIN", "ETHEREUM" });

        _bridges.Setup(b => b.GetBridgeStatusAsync("BR-1"))
                .ThrowsAsync(new HttpRequestException("validator unreachable"));

        var validation = await CreateSut().ValidateRouteAsync(route, "USDC", 100m, Correlation);

        Assert.False(validation.IsRoutable);
        Assert.NotEmpty(validation.BlockingReasons);
    }

    [Fact]
    public async Task A_hop_short_of_validator_consensus_is_not_routable()
    {
        var route = new UniversalRouteDto("UBR-TEST", "KORECHAIN", "ETHEREUM",
            new[] { new RouteHopDto(1, "BR-1", "KORECHAIN", "ETHEREUM", 6) }, 1, true,
            new[] { "KORECHAIN", "ETHEREUM" });

        _bridges.Setup(b => b.GetBridgeStatusAsync("BR-1"))
                .ReturnsAsync(new BridgeStatusInfo("BR-1", BridgeState.Active, 0, 0m, DateTime.UtcNow));
        _bridges.Setup(b => b.GetConsensusStatusAsync("BR-1"))
                .ReturnsAsync(new ConsensusStatus("BR-1", 10, 2, 7, DateTime.UtcNow));
        _bridges.Setup(b => b.GetLiquidityPoolAsync("BR-1", "USDC"))
                .ReturnsAsync(new LiquidityPool("BR-1", "USDC", 1_000m, 1_000m, 0m, 3, 0m));

        var validation = await CreateSut().ValidateRouteAsync(route, "USDC", 100m, Correlation);

        Assert.False(validation.IsRoutable);
        Assert.Contains(validation.BlockingReasons, r => r.Contains("consensus not met"));
    }

    [Fact]
    public async Task A_hop_short_of_liquidity_is_not_routable()
    {
        var route = new UniversalRouteDto("UBR-TEST", "KORECHAIN", "ETHEREUM",
            new[] { new RouteHopDto(1, "BR-1", "KORECHAIN", "ETHEREUM", 6) }, 1, true,
            new[] { "KORECHAIN", "ETHEREUM" });

        _bridges.Setup(b => b.GetBridgeStatusAsync("BR-1"))
                .ReturnsAsync(new BridgeStatusInfo("BR-1", BridgeState.Active, 0, 0m, DateTime.UtcNow));
        _bridges.Setup(b => b.GetConsensusStatusAsync("BR-1"))
                .ReturnsAsync(new ConsensusStatus("BR-1", 10, 9, 7, DateTime.UtcNow));
        _bridges.Setup(b => b.GetLiquidityPoolAsync("BR-1", "USDC"))
                .ReturnsAsync(new LiquidityPool("BR-1", "USDC", 50m, 50m, 0m, 3, 0m));

        var validation = await CreateSut().ValidateRouteAsync(route, "USDC", 100m, Correlation);

        Assert.False(validation.IsRoutable);
        Assert.Contains(validation.BlockingReasons, r => r.Contains("liquidity"));
    }

    [Fact]
    public async Task A_hop_meeting_consensus_liquidity_and_state_is_routable()
    {
        var route = new UniversalRouteDto("UBR-TEST", "KORECHAIN", "ETHEREUM",
            new[] { new RouteHopDto(1, "BR-1", "KORECHAIN", "ETHEREUM", 6) }, 1, true,
            new[] { "KORECHAIN", "ETHEREUM" });

        _bridges.Setup(b => b.GetBridgeStatusAsync("BR-1"))
                .ReturnsAsync(new BridgeStatusInfo("BR-1", BridgeState.Active, 0, 0m, DateTime.UtcNow));
        _bridges.Setup(b => b.GetConsensusStatusAsync("BR-1"))
                .ReturnsAsync(new ConsensusStatus("BR-1", 10, 9, 7, DateTime.UtcNow));
        _bridges.Setup(b => b.GetLiquidityPoolAsync("BR-1", "USDC"))
                .ReturnsAsync(new LiquidityPool("BR-1", "USDC", 10_000m, 10_000m, 0m, 3, 0m));

        var validation = await CreateSut().ValidateRouteAsync(route, "USDC", 100m, Correlation);

        Assert.True(validation.IsRoutable);
        Assert.Empty(validation.BlockingReasons);
    }

    [Fact]
    public async Task An_unquotable_hop_raises_rather_than_pricing_the_route_at_zero()
    {
        var route = new UniversalRouteDto("UBR-TEST", "KORECHAIN", "ETHEREUM",
            new[] { new RouteHopDto(1, "BR-1", "KORECHAIN", "ETHEREUM", 6) }, 1, true,
            new[] { "KORECHAIN", "ETHEREUM" });

        _bridges.Setup(b => b.EstimateFeeAsync(It.IsAny<FeeEstimateRequest>()))
                .ThrowsAsync(new HttpRequestException("fee service unreachable"));

        await Assert.ThrowsAsync<UniversalBridgeTopologyException>(
            () => CreateSut().QuoteRouteAsync(route, "USDC", 100m, Correlation));
    }

    [Fact]
    public async Task Quoting_sums_fees_and_confirmations_across_every_hop()
    {
        var route = new UniversalRouteDto("UBR-TEST", "A", "C",
            new[]
            {
                new RouteHopDto(1, "BR-1", "A", "B", 6),
                new RouteHopDto(2, "BR-2", "B", "C", 12)
            }, 2, false, new[] { "A", "B", "C" });

        _bridges.Setup(b => b.EstimateFeeAsync(It.Is<FeeEstimateRequest>(r => r.BridgeId == "BR-1")))
                .ReturnsAsync(new FeeEstimate("BR-1", "USDC", 100m, 1.5m, 1.5m, "USDC"));
        _bridges.Setup(b => b.EstimateFeeAsync(It.Is<FeeEstimateRequest>(r => r.BridgeId == "BR-2")))
                .ReturnsAsync(new FeeEstimate("BR-2", "USDC", 100m, 2.5m, 2.5m, "USDC"));

        var quote = await CreateSut().QuoteRouteAsync(route, "USDC", 100m, Correlation);

        Assert.Equal(4.0m, quote.TotalFee);
        Assert.Equal(18, quote.TotalConfirmations);
        Assert.Equal(2, quote.HopQuotes.Count);
    }

    [Fact]
    public async Task Execution_without_an_idempotency_key_is_refused()
    {
        var route = new UniversalRouteDto("UBR-TEST", "KORECHAIN", "ETHEREUM",
            new[] { new RouteHopDto(1, "BR-1", "KORECHAIN", "ETHEREUM", 6) }, 1, true,
            new[] { "KORECHAIN", "ETHEREUM" });

        var request = new StartRouteExecutionRequestDto(
            route, "USDC", 100m, "addr-source", "addr-target", "operator", Correlation, IdempotencyKey: "");

        await Assert.ThrowsAsync<ArgumentException>(
            () => CreateSut().StartRouteExecutionAsync(request));
    }

    [Fact]
    public async Task An_unroutable_route_is_never_handed_to_the_workflow_engine()
    {
        var route = new UniversalRouteDto("UBR-TEST", "KORECHAIN", "ETHEREUM",
            new[] { new RouteHopDto(1, "BR-1", "KORECHAIN", "ETHEREUM", 6) }, 1, true,
            new[] { "KORECHAIN", "ETHEREUM" });

        _bridges.Setup(b => b.GetBridgeStatusAsync("BR-1"))
                .ReturnsAsync(new BridgeStatusInfo("BR-1", BridgeState.Paused, 0, 0m, DateTime.UtcNow));
        _bridges.Setup(b => b.GetConsensusStatusAsync("BR-1"))
                .ReturnsAsync(new ConsensusStatus("BR-1", 10, 9, 7, DateTime.UtcNow));
        _bridges.Setup(b => b.GetLiquidityPoolAsync("BR-1", "USDC"))
                .ReturnsAsync(new LiquidityPool("BR-1", "USDC", 10_000m, 10_000m, 0m, 3, 0m));

        var request = new StartRouteExecutionRequestDto(
            route, "USDC", 100m, "addr-source", "addr-target", "operator", Correlation, "idem-key-1");

        await Assert.ThrowsAsync<UniversalBridgeTopologyException>(
            () => CreateSut().StartRouteExecutionAsync(request));

        _httpFactory.Verify(f => f.CreateClient(It.IsAny<string>()), Times.Never);
    }
}
