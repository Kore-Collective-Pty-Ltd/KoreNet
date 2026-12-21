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
/// User onboarding domain layer (§21): SoD detection matrix, MFA forcing,
/// privileged-access fail-closed semantics, role-update conflict handling and
/// the Academy training auto-assignment flag.
/// InMemory EF store verifies persistence logic only — production store is MSSQL.
/// </summary>
public class UserOnboardingTests : IDisposable
{
    private readonly OnboardingDbContext _db;
    private readonly UserOnboardingService _svc;

    public UserOnboardingTests()
    {
        var options = new DbContextOptionsBuilder<OnboardingDbContext>()
            .UseInMemoryDatabase($"user-onboarding-test-{Guid.NewGuid()}")
            .Options;
        _db = new OnboardingDbContext(options);
        var audit = new AuditFabric(_db, new DsmHasher());
        var onboarding = new OnboardingService(_db, new OnboardingStateMachine(),
            new TemplateResolver(), new CapabilityResolver(), new PolicyEngine(),
            audit, new RegistryQueryService(_db));
        _svc = new UserOnboardingService(_db, onboarding, audit);
    }

    public void Dispose() => _db.Dispose();

    private static JsonObject Payload(string userType, params string[] roles)
        => new()
        {
            ["userType"] = userType,
            ["displayName"] = "Test User",
            ["upn"] = "test.user@korenet.cloud",
            ["koreIdRef"] = "KID-EXT-1",
            ["roles"] = new JsonArray(roles.Select(r => (JsonNode?)JsonValue.Create(r)).ToArray())
        };

    // ---------- SoD detection matrix ----------

    [Theory]
    [InlineData("initiator", "approver")]
    [InlineData("payer", "reconciler")]
    [InlineData("admin", "auditor")]
    public void SodMatrix_DetectsConflictingPairs(string first, string second)
    {
        var conflicts = UserAccessEngine.EvaluateSod(new[] { first, second, "viewer" });
        conflicts.Should().ContainSingle();
        conflicts[0].Should().Be(new UserAccessEngine.SodConflict(first, second));
    }

    [Fact]
    public void SodMatrix_NoConflict_WhenOnlyOneSideHeld()
        => UserAccessEngine.EvaluateSod(new[] { "initiator", "payer", "admin" })
            .Should().BeEmpty();

    [Fact]
    public void SodMatrix_IsDeterministic_AndCaseInsensitive()
    {
        var conflicts = UserAccessEngine.EvaluateSod(
            new[] { "APPROVER", "Reconciler", "INITIATOR", "Payer" });
        conflicts.Select(c => c.First).Should()
            .Equal("initiator", "payer"); // matrix order, not input order
    }

    // ---------- MFA forcing ----------

    [Theory]
    [InlineData("administrator", false, false, false)]
    [InlineData("employee", true, false, false)]
    [InlineData("officer", false, true, false)]
    [InlineData("director", false, false, true)]
    public void RequireMfa_ForcesForElevatedProfiles(
        string userType, bool privileged, bool signing, bool approval)
        => UserAccessEngine.RequireMfa(userType, privileged, signing, approval).Should().BeTrue();

    [Fact]
    public void RequireMfa_NotForced_ForPlainEmployee()
        => UserAccessEngine.RequireMfa("employee", false, false, false).Should().BeFalse();

    // ---------- initiate ----------

    [Fact]
    public async Task Initiate_CreatesApplicationAndProfile()
    {
        var (app, profile) = await _svc.InitiateAsync(Payload("employee", "viewer"), "tester");

        app.Kind.Should().Be("USER");
        app.Subtype.Should().Be("employee");
        app.State.Should().Be("STARTED");
        profile.OnboardingId.Should().Be(app.OnboardingId);
        profile.KoreIdRef.Should().Be("KID-EXT-1");
        profile.MfaRequired.Should().BeFalse();
        profile.TrainingAssigned.Should().BeTrue();
        (await _db.AuditEvents.AnyAsync(e => e.Action == "UserProfileCreated")).Should().BeTrue();
    }

    [Fact]
    public async Task Initiate_RejectsUnknownUserType()
    {
        var act = () => _svc.InitiateAsync(Payload("superuser"), "tester");
        await act.Should().ThrowAsync<ArgumentException>().WithMessage("*superuser*");
    }

    [Fact]
    public async Task Initiate_SodConflicts_WritePayloadAndRaiseRiskTier()
    {
        var (app, profile) = await _svc.InitiateAsync(
            Payload("employee", "initiator", "approver"), "tester");

        app.RiskTier.Should().Be("MEDIUM");
        profile.SodConflictsJson.Should().Contain("initiator").And.Contain("approver");
        app.PayloadJson.Should().Contain("sodConflicts");
        (await _db.AuditEvents.AnyAsync(e => e.Action == "SoDConflictDetected")).Should().BeTrue();
    }

    [Fact]
    public async Task Initiate_PrivilegedWithConflicts_IsCriticalRisk()
    {
        var payload = Payload("employee", "admin", "auditor");
        payload["privilegedAccess"] = true;
        var (app, _) = await _svc.InitiateAsync(payload, "tester");
        app.RiskTier.Should().Be("CRITICAL");
    }

    // ---------- privileged access — fail closed ----------

    [Fact]
    public async Task Initiate_PrivilegedAccess_FailsClosed_WithoutMfa()
    {
        var payload = Payload("employee");
        payload["privilegedAccess"] = true;
        payload["mfaRequired"] = false; // explicit downgrade attempt

        var act = () => _svc.InitiateAsync(payload, "tester");
        await act.Should().ThrowAsync<InvalidOperationException>().WithMessage("*fail open*");
        (await _db.Set<UserProfileEntity>().CountAsync()).Should().Be(0);
        (await _db.Applications.CountAsync()).Should().Be(0);
    }

    [Fact]
    public async Task Initiate_PrivilegedAccess_ForcesMfa()
    {
        var payload = Payload("employee");
        payload["privilegedAccess"] = true;
        var (_, profile) = await _svc.InitiateAsync(payload, "tester");

        profile.PrivilegedAccess.Should().BeTrue();
        profile.MfaRequired.Should().BeTrue();
        (await _db.AuditEvents.AnyAsync(e => e.Action == "PrivilegedAccessGranted")).Should().BeTrue();
    }

    [Fact]
    public async Task Initiate_Administrator_ForcesMfa()
    {
        var (_, profile) = await _svc.InitiateAsync(Payload("administrator"), "tester");
        profile.MfaRequired.Should().BeTrue();
    }

    [Fact]
    public async Task Initiate_TrainingNotAssigned_WhenOptedOut()
    {
        var payload = Payload("employee");
        payload["autoAssignTraining"] = false;
        var (_, profile) = await _svc.InitiateAsync(payload, "tester");
        profile.TrainingAssigned.Should().BeFalse();
    }

    // ---------- role updates ----------

    [Fact]
    public async Task UpdateRoles_ReevaluatesSod_AndAudits()
    {
        var (app, _) = await _svc.InitiateAsync(Payload("employee", "initiator"), "tester");

        var profile = await _svc.UpdateRolesAsync(app.OnboardingId,
            new JsonObject { ["roles"] = new JsonArray("initiator", "approver") }, "tester");

        profile.SodConflictsJson.Should().Contain("approver");
        app.RiskTier.Should().Be("MEDIUM");
        (await _db.AuditEvents.AnyAsync(e =>
            e.Action == "SoDConflictDetected" && e.DetailJson.Contains("approver"))).Should().BeTrue();
    }

    [Fact]
    public async Task UpdateRoles_PrivilegedEscalation_RequiresApprover()
    {
        var (app, _) = await _svc.InitiateAsync(Payload("employee", "viewer"), "tester");

        var request = new JsonObject
        {
            ["roles"] = new JsonArray("viewer"),
            ["privilegedAccess"] = true
        };
        var act = () => _svc.UpdateRolesAsync(app.OnboardingId, request, "tester");
        await act.Should().ThrowAsync<InvalidOperationException>().WithMessage("*approvedBy*");

        request["approvedBy"] = "security.officer";
        var profile = await _svc.UpdateRolesAsync(app.OnboardingId, request, "tester");
        profile.PrivilegedAccess.Should().BeTrue();
        profile.MfaRequired.Should().BeTrue();
        (await _db.AuditEvents.AnyAsync(e => e.Action == "PrivilegedAccessGranted")).Should().BeTrue();
    }

    // ---------- queries ----------

    [Fact]
    public async Task Profile_FetchesByOnboardingId()
    {
        var (app, _) = await _svc.InitiateAsync(Payload("customer"), "tester");
        var profile = await _svc.ProfileAsync(app.OnboardingId);
        profile.Should().NotBeNull();
        profile!.UserType.Should().Be("customer");
        (await _svc.ProfileAsync("OB-does-not-exist")).Should().BeNull();
    }

    [Fact]
    public async Task List_FiltersByUserType()
    {
        await _svc.InitiateAsync(Payload("customer"), "tester");
        await _svc.InitiateAsync(Payload("administrator"), "tester");

        var admins = await _svc.ListAsync("administrator");
        admins.Should().ContainSingle().Which.UserType.Should().Be("administrator");
        (await _svc.ListAsync()).Count.Should().Be(2);
    }

    // ---------- access review projection ----------

    [Fact]
    public async Task AccessReview_ProjectsFullPosture()
    {
        var (_, profile) = await _svc.InitiateAsync(Payload("officer", "approver"), "tester");
        var review = UserAccessEngine.BuildAccessReview(profile);

        review["upn"]!.GetValue<string>().Should().Be("test.user@korenet.cloud");
        review["koreIdRef"]!.GetValue<string>().Should().Be("KID-EXT-1");
        ((JsonArray)review["roles"]!).Select(n => n!.GetValue<string>()).Should().Contain("approver");
        review["privilegedAccess"]!.GetValue<bool>().Should().BeFalse();
    }
}
