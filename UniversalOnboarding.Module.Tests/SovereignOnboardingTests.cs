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
/// Sovereign hierarchy tests (§16–§17): COUNTRY/KINGDOM roots auto-initiate
/// child applications for declared institution slots; children link via
/// ParentOnboardingId; tree + summary reflect slot completeness.
/// InMemory EF store verifies persistence logic only — production store is MSSQL.
/// </summary>
public class SovereignOnboardingTests : IDisposable
{
    private readonly OnboardingDbContext _db;
    private readonly OnboardingService _onboarding;
    private readonly SovereignOnboardingService _svc;

    public SovereignOnboardingTests()
    {
        var options = new DbContextOptionsBuilder<OnboardingDbContext>()
            .UseInMemoryDatabase($"sovereign-test-{Guid.NewGuid()}")
            .Options;
        _db = new OnboardingDbContext(options);

        var audit = new AuditFabric(_db, new DsmHasher());
        var registry = new RegistryQueryService(_db);
        _onboarding = new OnboardingService(_db, new OnboardingStateMachine(),
            new TemplateResolver(), new CapabilityResolver(), new PolicyEngine(),
            audit, registry);
        _svc = new SovereignOnboardingService(_db, _onboarding, audit);
    }

    public void Dispose() => _db.Dispose();

    private static JsonObject CountryPayload() => new()
    {
        ["entityName"] = "Republic of Testland",
        ["jurisdiction"] = "KE",
        ["sovereignAuthority"] = new JsonObject
        {
            ["name"] = "Government of Testland",
            ["constitutionRef"] = "CONST-2020",
            ["governmentStructure"] = "unitary_republic"
        },
        ["currencies"] = new JsonArray("TST"),
        ["dataSovereignty"] = new JsonObject
        {
            ["residency"] = "KE", ["classification"] = "sovereign", ["amlFramework"] = "FATF-aligned"
        },
        ["institutions"] = new JsonObject
        {
            ["centralBank"] = new JsonObject { ["name"] = "Central Bank of Testland" },
            ["ministries"] = new JsonArray(
                new JsonObject { ["name"] = "Ministry of Finance" },
                new JsonObject { ["name"] = "Ministry of Digital Affairs" }),
            ["regulators"] = new JsonArray(
                new JsonObject { ["name"] = "Financial Services Authority" })
        }
    };

    private static JsonObject KingdomPayload() => new()
    {
        ["entityName"] = "Kingdom of Testor",
        ["jurisdiction"] = "BH",
        ["houseName"] = "House of Testor",
        ["institutions"] = new JsonObject
        {
            ["royalHouse"] = new JsonObject { ["name"] = "Royal House of Testor" },
            ["royalTreasury"] = new JsonObject { ["name"] = "Royal Treasury of Testor" },
            ["sovereignFunds"] = new JsonArray(
                new JsonObject { ["name"] = "Testor Sovereign Wealth Fund" }),
            ["foundations"] = new JsonArray(
                new JsonObject { ["name"] = "Testor Royal Foundation" }),
            ["projects"] = new JsonArray(
                new JsonObject { ["name"] = "Royal Port Development" }),
            ["ministries"] = new JsonArray(
                new JsonObject { ["name"] = "Ministry of Works" })
        }
    };

    [Fact]
    public async Task Country_CreatesChildren_WithParentLinks()
    {
        var result = await _svc.InitiateAsync("COUNTRY", CountryPayload(), "tester", "admin");
        var root = result.Root;

        root.Kind.Should().Be("COUNTRY");
        root.State.Should().Be("STARTED");
        root.RiskTier.Should().Be("LOW");

        // databaseTopologyHint forced to dedicated on the sovereign root.
        var rootPayload = JsonNode.Parse(root.PayloadJson)!.AsObject();
        rootPayload["databaseTopologyHint"]!.GetValue<string>().Should().Be("dedicated");

        // Children: central bank + 2 ministries + 1 regulator.
        result.Children.Should().HaveCount(4);

        var cb = result.Children.Single(c => c.Slot == "CENTRAL_BANK");
        cb.Kind.Should().Be("BANK");
        cb.Subtype.Should().Be("central_bank");
        cb.EntityName.Should().Be("Central Bank of Testland");

        var ministries = result.Children.Where(c => c.Slot == "MINISTRIES").ToList();
        ministries.Should().HaveCount(2);
        ministries.Should().OnlyContain(c => c.Kind == "ENTITY" && c.Subtype == "ministry");

        var regulator = result.Children.Single(c => c.Slot == "REGULATORS");
        regulator.Kind.Should().Be("REGULATOR");

        // Parent links persisted.
        var children = await _db.Applications
            .Where(a => a.ParentOnboardingId == root.OnboardingId).ToListAsync();
        children.Should().HaveCount(4);
        children.Select(c => c.OnboardingId).Should()
            .BeEquivalentTo(result.Children.Select(c => c.OnboardingId));

        // Child payload carries slot + parent + dedicated topology hint.
        var cbEntity = children.Single(c => c.Subtype == "central_bank");
        var cbPayload = JsonNode.Parse(cbEntity.PayloadJson)!.AsObject();
        cbPayload["sovereignSlot"]!.GetValue<string>().Should().Be("CENTRAL_BANK");
        cbPayload["parentSovereign"]!.GetValue<string>().Should().Be(root.OnboardingId);
        cbPayload["databaseTopologyHint"]!.GetValue<string>().Should().Be("dedicated");
        cbEntity.EntryChannel.Should().Be("sovereign_invitation");
        cbEntity.Jurisdiction.Should().Be("KE");

        // Resolved children map stored on root payload.
        var childrenMap = rootPayload["children"]!.AsObject();
        ((JsonArray)childrenMap["CENTRAL_BANK"]!).Should().HaveCount(1);
        ((JsonArray)childrenMap["MINISTRIES"]!).Should().HaveCount(2);
        ((JsonArray)childrenMap["REGULATORS"]!).Should().HaveCount(1);

        // Undeclared slots reported as missing recommendations, not errors.
        result.MissingRecommendedSlots.Should().Contain("TREASURY");
        result.MissingRecommendedSlots.Should().NotContain("CENTRAL_BANK");

        // Audit coverage: root initiation + hierarchy linkage.
        var actions = await _db.AuditEvents
            .Where(e => e.OnboardingId == root.OnboardingId)
            .Select(e => e.Action).ToListAsync();
        actions.Should().Contain(new[] { "OnboardingStarted", "SovereignHierarchyInitiated" });
        actions.Count(a => a == "SovereignChildLinked").Should().Be(4);
    }

    [Fact]
    public async Task Kingdom_CreatesHouseTreasuryFundChildren()
    {
        var result = await _svc.InitiateAsync("KINGDOM", KingdomPayload(), "tester", "admin");
        var root = result.Root;

        root.Kind.Should().Be("KINGDOM");
        result.Children.Should().HaveCount(6);

        result.Children.Should().Contain(c =>
            c.Slot == "ROYAL_HOUSE" && c.Kind == "ENTITY" && c.Subtype == "royal_house");
        result.Children.Should().Contain(c =>
            c.Slot == "SOVEREIGN_TREASURY" && c.Subtype == "sovereign_treasury");
        result.Children.Should().Contain(c =>
            c.Slot == "SOVEREIGN_FUNDS" && c.Subtype == "sovereign_fund");
        result.Children.Should().Contain(c =>
            c.Slot == "FOUNDATIONS" && c.Subtype == "foundation");
        result.Children.Should().Contain(c =>
            c.Slot == "PROJECTS" && c.Subtype == "project");
        // Ministries sit under the GOVERNMENT slot in a kingdom hierarchy.
        result.Children.Should().Contain(c =>
            c.Slot == "GOVERNMENT" && c.Subtype == "ministry");

        var children = await _db.Applications
            .Where(a => a.ParentOnboardingId == root.OnboardingId).ToListAsync();
        children.Should().HaveCount(6);
        children.Should().OnlyContain(c => c.EntryChannel == "sovereign_invitation");

        // Undeclared kingdom slots remain advisory.
        result.MissingRecommendedSlots.Should().Contain("CENTRAL_BANK");
        result.MissingRecommendedSlots.Should().NotContain("ROYAL_HOUSE");
    }

    [Fact]
    public async Task Tree_BuildsNestedShape()
    {
        var result = await _svc.InitiateAsync("COUNTRY", CountryPayload(), "tester", "admin");

        var tree = await _svc.TreeAsync(result.Root.OnboardingId);

        tree["onboardingId"]!.GetValue<string>().Should().Be(result.Root.OnboardingId);
        tree["kind"]!.GetValue<string>().Should().Be("COUNTRY");
        tree["entityName"]!.GetValue<string>().Should().Be("Republic of Testland");

        var children = (JsonArray)tree["children"]!;
        children.Should().HaveCount(4);
        children.Select(n => n!["slot"]!.GetValue<string>()).Should()
            .BeEquivalentTo("CENTRAL_BANK", "MINISTRIES", "MINISTRIES", "REGULATORS");
        children.Should().OnlyContain(n => ((JsonArray)n!["children"]!).Count == 0);

        var cbNode = children.Single(n => n!["slot"]!.GetValue<string>() == "CENTRAL_BANK")!;
        cbNode["kind"]!.GetValue<string>().Should().Be("BANK");
        cbNode["subtype"]!.GetValue<string>().Should().Be("central_bank");
        cbNode["entityName"]!.GetValue<string>().Should().Be("Central Bank of Testland");
    }

    [Fact]
    public async Task Validation_Errors_OnMissingRequiredFields()
    {
        // COUNTRY: missing currencies + dataSovereignty → validation fails.
        var bad = CountryPayload();
        bad.Remove("currencies");
        bad.Remove("dataSovereignty");

        var check = SovereignHierarchyEngine.ValidateSovereignPayload("COUNTRY", bad);
        check.Ok.Should().BeFalse();
        check.Errors.Should().Contain(e => e.Contains("currencies"));
        check.Errors.Should().Contain(e => e.Contains("dataSovereignty"));

        var act = () => _svc.InitiateAsync("COUNTRY", bad, "tester", "admin");
        await act.Should().ThrowAsync<ArgumentException>().WithMessage("*currencies*");

        // KINGDOM: missing monarch/houseName + sovereignFunds → errors.
        var badKingdom = new JsonObject
        {
            ["entityName"] = "Nameless Kingdom",
            ["institutions"] = new JsonObject()
        };
        var kcheck = SovereignHierarchyEngine.ValidateSovereignPayload("KINGDOM", badKingdom);
        kcheck.Ok.Should().BeFalse();
        kcheck.Errors.Should().Contain(e => e.Contains("monarch"));
        kcheck.Errors.Should().Contain(e => e.Contains("sovereignFunds"));

        // Non-sovereign kind rejected at the service boundary.
        var act2 = () => _svc.InitiateAsync("VENDOR", CountryPayload(), "tester", "admin");
        await act2.Should().ThrowAsync<ArgumentException>().WithMessage("*not sovereign*");

        // Empty payload reports every recommended slot as missing.
        var empty = SovereignHierarchyEngine.ValidateSovereignPayload("COUNTRY", new JsonObject());
        empty.MissingRecommendedSlots.Should().BeEquivalentTo(
            "CENTRAL_BANK", "TREASURY", "REGULATORS", "MINISTRIES",
            "BANKS", "STATE_ENTITIES", "MUNICIPALITIES", "PROGRAMMES");
    }

    [Fact]
    public async Task Summary_GroupsBySlot_AndScoresCompleteness()
    {
        var result = await _svc.InitiateAsync("COUNTRY", CountryPayload(), "tester", "admin");

        var summary = await _svc.SovereignSummaryAsync(result.Root.OnboardingId);

        summary.Kind.Should().Be("COUNTRY");
        summary.DatabaseTopologyHint.Should().Be("dedicated");
        summary.ChildrenBySlot.Should().ContainKey("CENTRAL_BANK");
        summary.ChildrenBySlot["MINISTRIES"].Should().HaveCount(2);

        // 3 of 8 declared country slots populated → 0.375.
        summary.PopulatedSlots.Should().BeEquivalentTo("CENTRAL_BANK", "MINISTRIES", "REGULATORS");
        summary.MissingSlots.Should().Contain("TREASURY");
        summary.Completeness.Should().BeApproximately(0.375, 0.0001);
    }

    [Fact]
    public async Task Unknown_OnboardingId_Fails()
    {
        var act = () => _svc.TreeAsync("OB-does-not-exist");
        await act.Should().ThrowAsync<KeyNotFoundException>();
    }
}
