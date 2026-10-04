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
/// Kore Academy (§50): curriculum resolution, idempotent assignment,
/// 70-point pass gate, and the pre-activation blocking check.
/// InMemory EF store verifies persistence logic only — production store is MSSQL.
/// </summary>
public class AcademyTests : IDisposable
{
    private readonly OnboardingDbContext _db;
    private readonly OnboardingService _onboarding;
    private readonly AcademyService _academy;
    private readonly AcademyCurriculumEngine _engine = new();

    public AcademyTests()
    {
        var options = new DbContextOptionsBuilder<OnboardingDbContext>()
            .UseInMemoryDatabase($"academy-test-{Guid.NewGuid()}")
            .Options;
        _db = new OnboardingDbContext(options);
        _db.Capabilities.AddRange(CatalogueSeed.Capabilities());
        _db.ModuleCatalog.AddRange(CatalogueSeed.Modules());
        _db.Templates.AddRange(CatalogueSeed.Templates());
        _db.SaveChanges();

        var hasher = new DsmHasher();
        var audit = new AuditFabric(_db, hasher);
        var registry = new RegistryQueryService(_db);
        _onboarding = new OnboardingService(_db, new OnboardingStateMachine(),
            new TemplateResolver(), new CapabilityResolver(), new PolicyEngine(), audit, registry);
        _academy = new AcademyService(_db, _onboarding, audit);
    }

    public void Dispose() => _db.Dispose();

    private Task<OnboardingApplicationEntity> InitiateBankAsync(JsonObject? payload = null)
        => _onboarding.InitiateAsync(new OnboardingService.InitiateRequest(
            Kind: "BANK", Subtype: "commercial-bank", EntityName: "Academy Test Bank",
            Jurisdiction: "ZA", EntryChannel: "admin", TemplateKey: null,
            Payload: payload, ParentOnboardingId: null, IdempotencyKey: null, Actor: "tester"));

    // ---------- engine: role curriculum resolution ----------

    [Fact]
    public void ResolveCourses_BankAdmin_ReturnsRoleCurriculum()
    {
        var courses = _engine.ResolveCourses("bank_admin", null, null);
        courses.Should().Equal(
            "koreid-fundamentals", "security-baseline", "banking-operations",
            "iso20022", "operations-runbooks");
    }

    [Fact]
    public void ResolveCourses_UnknownRole_FallsBackToDefault()
    {
        _engine.ResolveCourses("wizard", null, null).Should().Equal("koreid-fundamentals");
        _engine.ResolveCourses(null, null, null).Should().Equal("koreid-fundamentals");
        _engine.ResolveCourses("BankAdmin", null, null)
            .Should().Equal(_engine.ResolveCourses("bank_admin", null, null));
    }

    [Fact]
    public void ResolveCourses_CapabilityAndModuleExtras_AppendOrderedDistinct()
    {
        // bank_admin already includes iso20022 — payments capability must not duplicate it.
        var courses = _engine.ResolveCourses("bank_admin",
            new[] { "payments", "aml" }, new[] { "sanctions-screening" });

        courses.Should().Equal(
            "koreid-fundamentals", "security-baseline", "banking-operations",
            "iso20022", "operations-runbooks",
            "aml-foundations", "sanctions-screening");
        courses.Should().OnlyHaveUniqueItems();
    }

    [Fact]
    public void ResolveCourses_TreasuryAndCompliance_MatchSpec()
    {
        _engine.ResolveCourses("treasury_officer", null, null)
            .Should().Equal("treasury-ops", "settlement-flows", "reconciliation");
        _engine.ResolveCourses("compliance_officer", null, null)
            .Should().Equal("aml-foundations", "kyb-practice", "sanctions-screening");
        _engine.ResolveCourses("admin", null, null)
            .Should().Equal("security-baseline", "platform-operations");
    }

    // ---------- service: assignment ----------

    [Fact]
    public async Task Assign_BankKind_DefaultsToBankAdmin_AndIsIdempotent()
    {
        var app = await InitiateBankAsync();

        var first = await _academy.AssignForOnboardingAsync(app.OnboardingId, "tester");
        first.Assigned.Should().Be(5); // full bank_admin curriculum
        first.Skipped.Should().Be(0);

        var second = await _academy.AssignForOnboardingAsync(app.OnboardingId, "tester");
        second.Assigned.Should().Be(0);
        second.Skipped.Should().Be(5);

        var rows = await _academy.AssignmentsForAsync(app.OnboardingId);
        rows.Should().HaveCount(5);
        rows.Should().OnlyContain(r => r.State == "ASSIGNED"
                                       && r.Source == "template"
                                       && r.Role == "bank_admin"
                                       && r.TraineeRef == app.KoreId);

        var audit = await _db.AuditEvents
            .Where(e => e.OnboardingId == app.OnboardingId && e.Action == "TrainingAssigned")
            .ToListAsync();
        audit.Should().HaveCount(2); // every call audited, even idempotent no-ops
    }

    [Fact]
    public async Task Assign_PayloadRoles_DriveTraineeAndCurriculum()
    {
        var payload = new JsonObject
        {
            ["roles"] = new JsonArray(
                "compliance_officer",
                JsonNode.Parse("{\"role\":\"treasury_officer\",\"traineeRef\":\"treasurer@bank.example\"}"))
        };
        var app = await InitiateBankAsync(payload);

        var result = await _academy.AssignForOnboardingAsync(app.OnboardingId, "tester");
        result.Assigned.Should().Be(6); // 3 compliance + 3 treasury courses

        var rows = await _academy.AssignmentsForAsync(app.OnboardingId);
        rows.Where(r => r.TraineeRef == "treasurer@bank.example")
            .Select(r => r.CourseKey)
            .Should().BeEquivalentTo("treasury-ops", "settlement-flows", "reconciliation");
        rows.Where(r => r.TraineeRef == app.KoreId)
            .Select(r => r.CourseKey)
            .Should().BeEquivalentTo("aml-foundations", "kyb-practice", "sanctions-screening");
    }

    // ---------- service: progress gate ----------

    [Fact]
    public async Task RecordProgress_CompletedRequiresScoreOfSeventy()
    {
        var app = await InitiateBankAsync();
        await _academy.AssignForOnboardingAsync(app.OnboardingId, "tester");
        var rows = await _academy.AssignmentsForAsync(app.OnboardingId);

        var failing = await _academy.RecordProgressAsync(rows[0].AssignmentId, "COMPLETED", 69, "tester");
        failing.State.Should().Be("FAILED");
        failing.CompletedAt.Should().NotBeNull();

        var noScore = await _academy.RecordProgressAsync(rows[1].AssignmentId, "COMPLETED", null, "tester");
        noScore.State.Should().Be("FAILED");

        var passing = await _academy.RecordProgressAsync(rows[2].AssignmentId, "COMPLETED", 70, "tester");
        passing.State.Should().Be("COMPLETED");
        passing.Score.Should().Be(70);
    }

    [Fact]
    public async Task RecordProgress_RejectsUnknownState()
    {
        var app = await InitiateBankAsync();
        await _academy.AssignForOnboardingAsync(app.OnboardingId, "tester");
        var rows = await _academy.AssignmentsForAsync(app.OnboardingId);
        var act = () => _academy.RecordProgressAsync(rows[0].AssignmentId, "PASSED", 100, "tester");
        await act.Should().ThrowAsync<ArgumentException>();
    }

    // ---------- service: blocking check ----------

    [Fact]
    public async Task BlockingCheck_BlocksUntilAllComplete()
    {
        var app = await InitiateBankAsync();
        await _academy.AssignForOnboardingAsync(app.OnboardingId, "tester");

        var blocked = await _academy.BlockingCheckAsync(app.OnboardingId);
        blocked.Complete.Should().BeFalse();
        blocked.AllPassed.Should().BeFalse();
        blocked.Outstanding.Should().HaveCount(5);
        blocked.Outstanding.Should().OnlyContain(o => o.Trainee == app.KoreId);

        var rows = await _academy.AssignmentsForAsync(app.OnboardingId);
        foreach (var row in rows)
            await _academy.RecordProgressAsync(row.AssignmentId, "COMPLETED", 90, "tester");

        var cleared = await _academy.BlockingCheckAsync(app.OnboardingId);
        cleared.Complete.Should().BeTrue();
        cleared.AllPassed.Should().BeTrue();
        cleared.Outstanding.Should().BeEmpty();
    }

    [Fact]
    public async Task BlockingCheck_FailedAssignment_StaysBlocked()
    {
        var app = await InitiateBankAsync();
        await _academy.AssignForOnboardingAsync(app.OnboardingId, "tester");
        var rows = await _academy.AssignmentsForAsync(app.OnboardingId);

        await _academy.RecordProgressAsync(rows[0].AssignmentId, "COMPLETED", 10, "tester"); // → FAILED
        foreach (var row in rows.Skip(1))
            await _academy.RecordProgressAsync(row.AssignmentId, "COMPLETED", 95, "tester");

        var check = await _academy.BlockingCheckAsync(app.OnboardingId);
        check.Complete.Should().BeFalse();
        check.AllPassed.Should().BeFalse();
        check.Outstanding.Should().ContainSingle(o => o.Course == rows[0].CourseKey);
    }

    [Fact]
    public async Task BlockingCheck_NoAssignments_Completes()
    {
        var app = await InitiateBankAsync(); // never assigned
        var check = await _academy.BlockingCheckAsync(app.OnboardingId);
        check.Complete.Should().BeTrue();
        check.Outstanding.Should().BeEmpty();
    }

    // ---------- service: catalogue ----------

    [Fact]
    public async Task SeedCatalog_UpsertsEngineCatalog_Idempotent()
    {
        var added = await _academy.SeedCatalogAsync("admin");
        added.Should().Be(AcademyCurriculumEngine.Catalog.Count);

        var again = await _academy.SeedCatalogAsync("admin");
        again.Should().Be(0);

        var catalog = await _academy.CatalogAsync();
        catalog.Should().HaveCount(AcademyCurriculumEngine.Catalog.Count);
        catalog.Select(c => c.CourseKey).Should().Contain("iso20022");
        catalog.Should().OnlyContain(c => c.Active);
    }
}
