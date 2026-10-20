using System.Text.Json;
using System.Text.Json.Nodes;
using FluentAssertions;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Seeding;
using UniversalOnboarding.Module.Services;
using Xunit;

namespace UniversalOnboarding.Module.Tests;

/// <summary>
/// Universal Library feature tests — seed integrity, canonical URIs, assembly,
/// gap detection, universal search, tenant truth-state transitions and
/// idempotent seeding. InMemory EF store verifies persistence logic only.
/// </summary>
public class UniversalLibraryTests : IDisposable
{
    private readonly OnboardingDbContext _db;
    private readonly UniversalLibraryService _svc;
    private readonly UniversalLibraryEngine _engine = new();
    private static readonly List<LibraryObjectEntity> SeedObjects = UniversalLibrarySeed.Objects();
    private static readonly Dictionary<string, LibraryObjectEntity> SeedMap =
        SeedObjects.GroupBy(o => o.CanonicalId)
            .ToDictionary(g => g.Key, g => g.First(), StringComparer.OrdinalIgnoreCase);
    private static readonly List<LibraryRelationshipEntity> SeedEdges =
        UniversalLibrarySeed.MaterializeRelationships(SeedObjects);

    public UniversalLibraryTests()
    {
        var options = new DbContextOptionsBuilder<OnboardingDbContext>()
            .UseInMemoryDatabase($"library-test-{Guid.NewGuid()}")
            .Options;
        _db = new OnboardingDbContext(options);
        _svc = new UniversalLibraryService(_db, new AuditFabric(_db, new DsmHasher()));
    }

    public void Dispose() => _db.Dispose();

    // ---------- seed integrity ----------

    [Fact]
    public void Seed_CanonicalIds_AreUnique_AndWellFormed()
    {
        var dupes = SeedObjects.GroupBy(o => o.CanonicalId).Where(g => g.Count() > 1)
            .Select(g => g.Key).ToList();
        Assert.True(dupes.Count == 0,
            $"canonical ids must be unique; duplicates: {string.Join(", ", dupes)}");
        SeedObjects.Select(o => o.CanonicalId).Distinct(StringComparer.OrdinalIgnoreCase)
            .Should().HaveCount(SeedObjects.Count);
        foreach (var o in SeedObjects)
        {
            var (typeSeg, segments) = UniversalLibraryEngine.Parse(o.CanonicalId);
            typeSeg.Should().NotBeNullOrEmpty();
            segments.Should().NotBeEmpty();
            o.ObjectType.Should().BeOneOf(UniversalLibraryEngine.T.All);
        }
    }

    [Fact]
    public void Seed_ParentChain_IsIntact()
    {
        foreach (var o in SeedObjects.Where(o => o.ObjectType is "MODULE" or "FEATURE" or "ADDON"))
            o.ParentCanonicalId.Should().NotBeNull($"{o.CanonicalId} must have a parent");
        foreach (var o in SeedObjects.Where(o => o.ParentCanonicalId is not null))
            SeedMap.Should().ContainKey(o.ParentCanonicalId!,
                $"{o.CanonicalId} references missing parent");
    }

    [Fact]
    public void Seed_CoversRequiredCatalogueBreadth()
    {
        var byType = SeedObjects.GroupBy(o => o.ObjectType).ToDictionary(g => g.Key, g => g.Count());
        byType["PRODUCT"].Should().BeGreaterThanOrEqualTo(50);
        byType["MODULE"].Should().BeGreaterThanOrEqualTo(150);
        byType["FEATURE"].Should().BeGreaterThanOrEqualTo(400);
        byType["ADDON"].Should().BeGreaterThanOrEqualTo(60);
        byType["PARTY_TYPE"].Should().BeGreaterThanOrEqualTo(40);
        byType["TEMPLATE"].Should().BeGreaterThanOrEqualTo(30);
        byType["CERTIFICATION"].Should().BeGreaterThanOrEqualTo(30);
        byType["EXAM"].Should().BeGreaterThanOrEqualTo(150);
        byType["CONNECTOR"].Should().BeGreaterThanOrEqualTo(20);
        byType["COUNTRY_PACK"].Should().BeGreaterThanOrEqualTo(10);
        SeedObjects.Should().HaveCountGreaterThan(1000);
    }

    [Fact]
    public void Seed_AllReferences_Resolve()
    {
        foreach (var o in SeedObjects)
        {
            var missing = UniversalLibraryEngine.AllReferences(o)
                .Where(r => !SeedMap.ContainsKey(r)).ToList();
            missing.Should().BeEmpty(
                $"{o.CanonicalId} references missing objects: {string.Join(", ", missing)}");
        }
    }

    // ---------- canonical URIs ----------

    [Fact]
    public void CanonicalUri_Builds_AndParses()
    {
        var id = UniversalLibraryEngine.Uri("MODULE", "nps", "rtgs");
        id.Should().Be("KORE://MODULE/NPS/RTGS");
        var (type, segments) = UniversalLibraryEngine.Parse(id);
        type.Should().Be("MODULE");
        segments.Should().Equal("NPS", "RTGS");
        UniversalLibraryEngine.ObjectTypeOf(id).Should().Be("MODULE");
    }

    // ---------- assembly (§26–§28, §65) ----------

    [Fact]
    public void Assemble_FullCentralBank_ProducesExpectedEstate()
    {
        var plan = _engine.Assemble("central-bank", "CENTRAL-BANK/FULL",
            new JsonObject(), SeedMap, SeedEdges);

        plan.Products.Select(p => p.CanonicalId).Should().Contain(
            "KORE://PRODUCT/CENTRAL-BANK", "KORE://PRODUCT/NATIONAL-PAYMENTS",
            "KORE://PRODUCT/FINANCIAL-REGULATION", "KORE://PRODUCT/CRM",
            "KORE://PRODUCT/PMO", "KORE://PRODUCT/BPM", "KORE://PRODUCT/ACADEMY");
        plan.Modules.Select(m => m.Code).Should().Contain(
            "rtgs", "ach", "instant-payments", "cbdc", "open-market-operations",
            "standing-facilities", "reserve-management", "banking-supervision");
        plan.Features.Should().NotBeEmpty();
        plan.Roles.Select(r => r.Code).Should().Contain(
            "RTGS-OPERATOR", "RESERVE-MANAGER", "BANK-SUPERVISOR");
        plan.Certifications.Select(c => c.Code).Should().Contain(
            "CENTRAL-BANK-PRACTITIONER", "NPS-RTGS-SPECIALIST");
        plan.Controls.Select(c => c.Code).Should().Contain("DUAL-AUTHORISATION");
        plan.DesiredState.Should().NotBeNull();
        plan.Warnings.Should().BeEmpty();
    }

    [Fact]
    public void Assemble_Questions_ActivateOptionalCapabilities()
    {
        var answers = new JsonObject
        {
            ["operates_cbdc"] = true,
            ["manages_gold"] = true,
            ["provides_emergency_liquidity"] = true
        };
        var plan = _engine.Assemble("central-bank", "CENTRAL-BANK/CORE", answers, SeedMap, SeedEdges);

        plan.AddonsRequired.Select(a => a.CanonicalId).Should().Contain(
            "KORE://ADDON/CENTRAL-BANK/GOLD-RESERVE-ANALYTICS",
            "KORE://ADDON/CENTRAL-BANK/ELA-WORKFLOW-SUITE",
            "KORE://ADDON/NATIONAL-PAYMENTS/CBDC-SETTLEMENT-RAIL");
        ((JsonObject)plan.DesiredState["party"]!)["template"]!
            .GetValue<string>().Should().Be("CORE");
    }

    [Fact]
    public void Assemble_UnknownPartyType_FailsClosed()
        => FluentActions.Invoking(() =>
                _engine.Assemble("not-a-party", null, new JsonObject(), SeedMap, SeedEdges))
            .Should().Throw<KeyNotFoundException>();

    // ---------- gap detection (§59) ----------

    [Fact]
    public void Gaps_FlagOrphansAndUnresolvedReferences()
    {
        var objects = SeedObjects
            .Where(o => o.CanonicalId is "KORE://PRODUCT/CRM"
                or "KORE://MODULE/CRM/RELATIONSHIP-MANAGEMENT")
            .Append(new LibraryObjectEntity
            {
                CanonicalId = "KORE://ADDON/CRM/ORPHAN", ObjectType = "ADDON",
                Name = "Orphan", Code = "orphan", ParentCanonicalId = null
            })
            .Append(new LibraryObjectEntity
            {
                CanonicalId = "KORE://PRODUCT/BROKEN", ObjectType = "PRODUCT",
                Name = "Broken", Code = "broken",
                DependenciesJson = "[\"KORE://PRODUCT/GHOST\"]"
            })
            .ToDictionary(o => o.CanonicalId, StringComparer.OrdinalIgnoreCase);

        var gaps = _engine.DetectGaps(objects, SeedEdges);
        gaps.Should().Contain(g => g.Rule == "addon-without-parent");
        gaps.Should().Contain(g => g.Rule == "unresolved-reference"
            && g.CanonicalId == "KORE://PRODUCT/BROKEN");
        gaps.Should().Contain(g => g.Rule == "product-without-modules"
            && g.CanonicalId == "KORE://PRODUCT/BROKEN");
    }

    // ---------- search (§50) ----------

    [Fact]
    public void Search_Rtgs_SurfacesCrossTypeCluster()
    {
        var hits = _engine.Search("rtgs", SeedObjects, SeedEdges);
        hits.Should().NotBeEmpty();
        hits.Select(h => h.Object.ObjectType).Distinct().Should().Contain(
            new[] { "MODULE", "ROLE", "CERTIFICATION" });
        hits.First().Object.Code.Should().Be("rtgs");
    }

    // ---------- persistence + truth states ----------

    [Fact]
    public async Task Seed_PersistsObjects_AndIsIdempotent()
    {
        var first = await _svc.SeedAsync("tester");
        var second = await _svc.SeedAsync("tester");
        first.Objects.Should().BeGreaterThan(1000);
        second.Added.Should().Be(0);
        (await _db.Set<LibraryObjectEntity>().CountAsync()).Should().Be(first.Objects);
        (await _db.Set<LibraryRelationshipEntity>().CountAsync())
            .Should().BeGreaterThan(0);
    }

    [Fact]
    public async Task Select_IsIdempotent_AndFailsOnUnknown()
    {
        await _svc.SeedAsync("tester");
        var ids = new[] { "KORE://MODULE/NATIONAL-PAYMENTS/RTGS",
            "KORE://ADDON/NATIONAL-PAYMENTS/LIQUIDITY-SAVING" };
        var rows = await _svc.SelectAsync("OB-1", "TEN-1", ids, "tester");
        rows.Should().HaveCount(2);
        rows.All(r => r.State == "SELECTED").Should().BeTrue();
        (await _svc.SelectAsync("OB-1", "TEN-1", ids, "tester")).Should().HaveCount(2);
        await FluentActions.Awaiting(() =>
                _svc.SelectAsync("OB-1", "TEN-1", new[] { "KORE://PRODUCT/GHOST" }, "tester"))
            .Should().ThrowAsync<ArgumentException>();
    }

    [Fact]
    public async Task Transitions_AreFailClosed_WithoutEvidence()
    {
        await _svc.SeedAsync("tester");
        var rows = await _svc.SelectAsync("OB-2", "TEN-2",
            new[] { "KORE://MODULE/NATIONAL-PAYMENTS/RTGS" }, "tester");
        var cap = rows.Single();

        // illegal skip
        await FluentActions.Awaiting(() =>
                _svc.TransitionAsync(cap.TenantCapabilityId, "DEPLOYED", null, "tester"))
            .Should().ThrowAsync<InvalidOperationException>();

        await _svc.TransitionAsync(cap.TenantCapabilityId, "DEPLOYING", null, "tester");

        // DEPLOYED requires evidence refs
        await FluentActions.Awaiting(() =>
                _svc.TransitionAsync(cap.TenantCapabilityId, "DEPLOYED", null, "tester"))
            .Should().ThrowAsync<InvalidOperationException>();

        var evidence = new JsonObject
        {
            ["refs"] = new JsonArray("evidence://deploy/rtgs/1"),
            ["verified"] = false
        };
        await _svc.TransitionAsync(cap.TenantCapabilityId, "DEPLOYED", evidence, "tester");
        await _svc.TransitionAsync(cap.TenantCapabilityId, "CONNECTED", evidence, "tester");

        // ACTIVE requires verified evidence
        await FluentActions.Awaiting(() =>
                _svc.TransitionAsync(cap.TenantCapabilityId, "ACTIVE", evidence, "tester"))
            .Should().ThrowAsync<InvalidOperationException>();

        evidence["verified"] = true;
        var active = await _svc.TransitionAsync(cap.TenantCapabilityId, "ACTIVE", evidence, "tester");
        active.State.Should().Be("ACTIVE");
        active.VerifiedAt.Should().NotBeNull();
        (await _db.AuditEvents.CountAsync(e => e.EntityRef == cap.CanonicalId))
            .Should().BeGreaterThan(0);
    }

    [Fact]
    public async Task Service_Assemble_WorksEndToEnd()
    {
        await _svc.SeedAsync("tester");
        var plan = await _svc.AssembleAsync("central-bank", "CENTRAL-BANK/FULL",
            new JsonObject { ["operates_cbdc"] = true });
        plan.Products.Select(p => p.Code).Should().Contain("CENTRAL-BANK");
        plan.Modules.Select(m => m.Code).Should().Contain("rtgs", "cbdc");
        ((JsonObject)(await _svc.CoverageAsync())["objects"]!)["total"]!
            .GetValue<int>().Should().BeGreaterThan(1000);
        (await _svc.SearchAsync("liquidity saving", default))
            .Select(h => h.Object.Code).Should().Contain("liquidity-saving");
    }
}
