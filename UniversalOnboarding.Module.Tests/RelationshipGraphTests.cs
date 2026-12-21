using System.Text.Json.Nodes;
using FluentAssertions;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Services;
using Xunit;

namespace UniversalOnboarding.Module.Tests;

/// <summary>
/// Relationship graph (§20/§62): edge validation, endpoint resolution,
/// active-triple dedupe, temporal soft delete, bounded subgraph, hierarchy view.
/// InMemory EF store verifies persistence logic only — production store is MSSQL.
/// </summary>
public class RelationshipGraphTests : IDisposable
{
    private readonly OnboardingDbContext _db;
    private readonly OnboardingService _onboarding;
    private readonly RelationshipGraphService _graph;
    private readonly RelationshipGraphEngine _engine = new();

    public RelationshipGraphTests()
    {
        var options = new DbContextOptionsBuilder<OnboardingDbContext>()
            .UseInMemoryDatabase($"graph-test-{Guid.NewGuid()}")
            .Options;
        _db = new OnboardingDbContext(options);

        var hasher = new DsmHasher();
        var audit = new AuditFabric(_db, hasher);
        _onboarding = new OnboardingService(_db, new OnboardingStateMachine(),
            new TemplateResolver(), new CapabilityResolver(), new PolicyEngine(),
            audit, new RegistryQueryService(_db));
        _graph = new RelationshipGraphService(_db, _onboarding, _engine, audit);
    }

    public void Dispose() => _db.Dispose();

    private Task<OnboardingApplicationEntity> InitiateAsync(string kind, string name, string? parent = null)
        => _onboarding.InitiateAsync(new OnboardingService.InitiateRequest(
            kind, null, name, "ZA", "admin", null, null, parent, null, "tester"));

    // ---------- engine validation ----------

    [Fact]
    public void ValidateEdge_RejectsUnknownType_SelfLoop_AndMissingEndpoints()
    {
        _engine.ValidateEdge("OB-1", "OB-2", "BOGUS")
            .Should().Contain(e => e.Contains("unknown edge type"));
        _engine.ValidateEdge("OB-1", "OB-1", "OWNS")
            .Should().Contain(e => e.Contains("self-loop"));
        _engine.ValidateEdge(null, "OB-2", "OWNS")
            .Should().Contain(e => e.Contains("from onboarding id"));
        _engine.ValidateEdge("OB-1", "", "OWNS")
            .Should().Contain(e => e.Contains("to onboarding id"));
        _engine.ValidateEdge("OB-1", "OB-2", "owns")
            .Should().BeEmpty("edge type matching is case-insensitive");
        foreach (var t in RelationshipGraphEngine.AllowedEdgeTypes)
            _engine.ValidateEdge("OB-1", "OB-2", t).Should().BeEmpty();
    }

    // ---------- add edge ----------

    [Fact]
    public async Task AddEdge_ResolvesEndpoints_AndAudits()
    {
        var kingdom = await InitiateAsync("KINGDOM", "Test Kingdom");
        var country = await InitiateAsync("COUNTRY", "Test Country");

        var edge = await _graph.AddEdgeAsync(kingdom.OnboardingId, country.OnboardingId,
            "owns", new JsonObject { ["stake"] = 100 }, "admin");

        edge.EdgeType.Should().Be("OWNS");
        edge.FromOnboardingId.Should().Be(kingdom.OnboardingId);
        edge.FromKind.Should().Be("KINGDOM");
        edge.ToName.Should().Be("Test Country");
        edge.ValidTo.Should().BeNull();
        edge.CorrelationId.Should().StartWith("COR-");

        (await _db.AuditEvents.CountAsync(e => e.Action == "RelationshipEdgeAdded"))
            .Should().Be(1);
    }

    [Fact]
    public async Task AddEdge_FailsClosed_WhenEndpointMissing()
    {
        var a = await InitiateAsync("BANK", "Real Bank");
        var act = () => _graph.AddEdgeAsync(a.OnboardingId, "OB-does-not-exist", "SERVICES", null, "admin");
        await act.Should().ThrowAsync<KeyNotFoundException>();
        (await _db.Set<RelationshipEdgeEntity>().CountAsync()).Should().Be(0);
    }

    [Fact]
    public async Task AddEdge_RejectsInvalid_BeforePersistence()
    {
        var a = await InitiateAsync("BANK", "A");
        var act = () => _graph.AddEdgeAsync(a.OnboardingId, a.OnboardingId, "OWNS", null, "admin");
        await act.Should().ThrowAsync<ArgumentException>().WithMessage("*self-loop*");
    }

    [Fact]
    public async Task AddEdge_Dedupes_ActiveTriple()
    {
        var a = await InitiateAsync("KINGDOM", "K");
        var b = await InitiateAsync("COUNTRY", "C");

        var first = await _graph.AddEdgeAsync(a.OnboardingId, b.OnboardingId, "OWNS", null, "admin");
        var second = await _graph.AddEdgeAsync(a.OnboardingId, b.OnboardingId, "OWNS", null, "admin");

        second.EdgeId.Should().Be(first.EdgeId);
        (await _db.Set<RelationshipEdgeEntity>().CountAsync()).Should().Be(1);

        // A different type on the same pair is a distinct edge.
        var third = await _graph.AddEdgeAsync(a.OnboardingId, b.OnboardingId, "CONTROLS", null, "admin");
        third.EdgeId.Should().NotBe(first.EdgeId);
    }

    // ---------- soft delete ----------

    [Fact]
    public async Task RemoveEdge_SoftDeletes_NeverHardDeletes()
    {
        var a = await InitiateAsync("KINGDOM", "K");
        var b = await InitiateAsync("COUNTRY", "C");
        var edge = await _graph.AddEdgeAsync(a.OnboardingId, b.OnboardingId, "OWNS", null, "admin");

        var removed = await _graph.RemoveEdgeAsync(edge.EdgeId, "admin");
        removed.ValidTo.Should().NotBeNull();

        // Row survives; excluded from the active edge set.
        (await _db.Set<RelationshipEdgeEntity>().CountAsync()).Should().Be(1);
        (await _graph.EdgesForAsync(a.OnboardingId)).Should().BeEmpty();
        (await _graph.EdgesForAsync(a.OnboardingId, includeExpired: true)).Should().HaveCount(1);
        (await _db.AuditEvents.CountAsync(e => e.Action == "RelationshipEdgeRemoved")).Should().Be(1);

        // A re-add after closure creates a NEW edge (dedupe applies to active only).
        var reAdded = await _graph.AddEdgeAsync(a.OnboardingId, b.OnboardingId, "OWNS", null, "admin");
        reAdded.EdgeId.Should().NotBe(edge.EdgeId);
    }

    [Fact]
    public async Task EdgesFor_ReturnsInboundAndOutbound()
    {
        var a = await InitiateAsync("BANK", "Bank A");
        var b = await InitiateAsync("ENTITY", "Entity B");
        var c = await InitiateAsync("ENTITY", "Entity C");
        await _graph.AddEdgeAsync(a.OnboardingId, b.OnboardingId, "SERVICES", null, "admin");
        await _graph.AddEdgeAsync(c.OnboardingId, a.OnboardingId, "BANKS", null, "admin");

        var edges = await _graph.EdgesForAsync(a.OnboardingId);
        edges.Should().HaveCount(2);
        edges.Should().Contain(e => e.EdgeType == "SERVICES" && e.FromOnboardingId == a.OnboardingId);
        edges.Should().Contain(e => e.EdgeType == "BANKS" && e.ToOnboardingId == a.OnboardingId);
    }

    // ---------- graph view ----------

    [Fact]
    public async Task GraphView_RespectsDepth()
    {
        var a = await InitiateAsync("KORENATION_ENTITY", "KoreNation");
        var b = await InitiateAsync("KINGDOM", "Kingdom");
        var c = await InitiateAsync("COUNTRY", "Country");
        var d = await InitiateAsync("BANK", "Bank");
        await _graph.AddEdgeAsync(a.OnboardingId, b.OnboardingId, "OWNS", null, "admin");
        await _graph.AddEdgeAsync(b.OnboardingId, c.OnboardingId, "OWNS", null, "admin");
        await _graph.AddEdgeAsync(c.OnboardingId, d.OnboardingId, "REGULATES", null, "admin");

        var shallow = await _graph.GraphViewAsync(a.OnboardingId, depth: 1);
        var shallowNodes = shallow["nodes"]!.AsArray()
            .Select(n => n!["onboardingId"]!.GetValue<string>()).ToList();
        shallowNodes.Should().BeEquivalentTo(new[] { a.OnboardingId, b.OnboardingId });

        var deep = await _graph.GraphViewAsync(a.OnboardingId, depth: 3);
        var deepNodes = deep["nodes"]!.AsArray()
            .Select(n => n!["onboardingId"]!.GetValue<string>()).ToList();
        deepNodes.Should().BeEquivalentTo(new[]
            { a.OnboardingId, b.OnboardingId, c.OnboardingId, d.OnboardingId });
        deep["edges"]!.AsArray().Should().HaveCount(3);

        // Reverse traversal: bank root sees up the chain within depth.
        var fromBank = await _graph.GraphViewAsync(d.OnboardingId, depth: 1);
        fromBank["nodes"]!.AsArray().Select(n => n!["onboardingId"]!.GetValue<string>())
            .Should().BeEquivalentTo(new[] { d.OnboardingId, c.OnboardingId });
    }

    [Fact]
    public async Task GraphView_FailsClosed_WhenRootMissing()
    {
        var act = () => _graph.GraphViewAsync("OB-missing");
        await act.Should().ThrowAsync<KeyNotFoundException>();
    }

    // ---------- hierarchy view ----------

    [Fact]
    public async Task HierarchyView_CombinesParentLinks_AndEdges_InKindOrder()
    {
        var nation = await InitiateAsync("KORENATION_ENTITY", "KoreNation");
        var kingdom = await InitiateAsync("KINGDOM", "Kingdom", nation.OnboardingId);
        var country = await InitiateAsync("COUNTRY", "Country", kingdom.OnboardingId);
        var bank = await InitiateAsync("BANK", "Bank");
        var user = await InitiateAsync("USER", "User");

        // Edge-derived links: country REGULATES bank (down), user MEMBER_OF bank (up).
        await _graph.AddEdgeAsync(country.OnboardingId, bank.OnboardingId, "REGULATES", null, "admin");
        await _graph.AddEdgeAsync(user.OnboardingId, bank.OnboardingId, "MEMBER_OF", null, "admin");

        var tree = await _graph.HierarchyViewAsync();
        var roots = tree["roots"]!.AsArray();
        roots.Should().HaveCount(1);
        roots[0]!["kind"]!.GetValue<string>().Should().Be("KORENATION_ENTITY");

        var kingdomNode = roots[0]!["children"]!.AsArray().Single();
        kingdomNode["kind"]!.GetValue<string>().Should().Be("KINGDOM");

        var countryNode = kingdomNode["children"]!.AsArray().Single();
        countryNode["kind"]!.GetValue<string>().Should().Be("COUNTRY");

        var bankNode = countryNode["children"]!.AsArray().Single();
        bankNode["onboardingId"]!.GetValue<string>().Should().Be(bank.OnboardingId);

        var userNode = bankNode["children"]!.AsArray().Single();
        userNode["onboardingId"]!.GetValue<string>().Should().Be(user.OnboardingId);
    }

    [Fact]
    public async Task HierarchyView_ToleratesLinkCycles()
    {
        var a = await InitiateAsync("ENTITY", "A");
        var b = await InitiateAsync("ENTITY", "B");
        await _graph.AddEdgeAsync(a.OnboardingId, b.OnboardingId, "OWNS", null, "admin");
        await _graph.AddEdgeAsync(b.OnboardingId, a.OnboardingId, "OWNS", null, "admin");

        // Cycle must not hang; both nodes are each other's parent so both are roots-excluded —
        // the view must still return a well-formed document.
        var tree = await _graph.HierarchyViewAsync();
        tree["kind"]!.GetValue<string>().Should().Be("OnboardingHierarchy");
        tree["edgeCount"]!.GetValue<int>().Should().Be(2);
    }
}
