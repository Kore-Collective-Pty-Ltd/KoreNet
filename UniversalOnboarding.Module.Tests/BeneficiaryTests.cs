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
/// Beneficiary onboarding (§22): payload validation, instrument fingerprint
/// duplicate detection, risk tiering (sanctions → CRITICAL, duplicates → HIGH),
/// and the domain action mapping onto the universal FSM.
/// InMemory EF store verifies persistence logic only — production store is MSSQL.
/// </summary>
public class BeneficiaryTests : IDisposable
{
    private readonly OnboardingDbContext _db;
    private readonly OnboardingService _onboarding;
    private readonly BeneficiaryService _beneficiaries;

    public BeneficiaryTests()
    {
        var options = new DbContextOptionsBuilder<OnboardingDbContext>()
            .UseInMemoryDatabase($"beneficiary-test-{Guid.NewGuid()}")
            .Options;
        _db = new OnboardingDbContext(options);

        var hasher = new DsmHasher();
        var audit = new AuditFabric(_db, hasher);
        _onboarding = new OnboardingService(_db, new OnboardingStateMachine(),
            new TemplateResolver(), new CapabilityResolver(), new PolicyEngine(),
            audit, new RegistryQueryService(_db));
        _beneficiaries = new BeneficiaryService(_db, _onboarding, audit);
    }

    public void Dispose() => _db.Dispose();

    private static JsonObject ValidPayload() => new()
    {
        ["name"] = "Jane Dlamini",
        ["type"] = "individual",
        ["jurisdiction"] = "ZA",
        ["iban"] = "DE89370400440532013000",
        ["bic"] = "DEUTDEFF",
        ["currency"] = "ZAR",
        ["purpose"] = "family support",
        ["relationship"] = "sister",
        ["limits"] = new JsonObject { ["daily"] = 50000, ["currency"] = "ZAR" }
    };

    // ---------- validation ----------

    [Fact]
    public void Validate_EmptyPayload_ReturnsAllRequiredErrors()
    {
        var errors = BeneficiaryRulesEngine.ValidatePayload(new JsonObject());
        errors.Should().Contain(e => e.Contains("name"));
        errors.Should().Contain(e => e.Contains("currency"));
        errors.Should().Contain(e => e.Contains("purpose"));
        errors.Should().Contain(e => e.Contains("instrument"));
    }

    [Fact]
    public void Validate_AccountWithoutBic_FailsInstrumentRule()
    {
        var payload = ValidPayload();
        payload.Remove("iban");
        payload.Remove("bic");
        payload["accountNumber"] = "1234567890"; // no bic/swift
        var errors = BeneficiaryRulesEngine.ValidatePayload(payload);
        errors.Should().Contain(e => e.Contains("instrument"));
    }

    [Fact]
    public void Validate_WalletOnly_Passes()
    {
        var payload = ValidPayload();
        payload.Remove("iban");
        payload.Remove("bic");
        payload["wallet"] = "0xabc123";
        BeneficiaryRulesEngine.ValidatePayload(payload).Should().BeEmpty();
    }

    [Fact]
    public void LegacySwiftCode_UsesTheSameFingerprintAndRequiresPurpose()
    {
        var p = ValidPayload();
        p.Remove("iban");
        p["accountNumber"] = "test-account";
        var expected = BeneficiaryRulesEngine.Fingerprint(p);
        p.Remove("bic");
        p["swiftCode"] = " deutdeff ";
        BeneficiaryRulesEngine.ValidatePayload(p).Should().BeEmpty();
        BeneficiaryRulesEngine.Fingerprint(p).Should().Be(expected);
        p["bic"] = "DEUTDEFFXXX";
        BeneficiaryRulesEngine.ValidatePayload(p).Should().BeEmpty();
        BeneficiaryRulesEngine.Fingerprint(p).Should().Be(expected);
        p["bic"] = "DEUTDEFF123";
        BeneficiaryRulesEngine.ValidatePayload(p).Should().Contain("conflicting bank identifier codes");
        p["bic"] = "TESTUS33";
        BeneficiaryRulesEngine.ValidatePayload(p).Should().Contain("conflicting bank identifier codes");
        p.Remove("bic");
        p["swiftCode"] = "123456789";
        p.Remove("purpose");
        var errors = BeneficiaryRulesEngine.ValidatePayload(p);
        errors.Should().Contain("purpose is required");
        errors.Should().Contain(e => e.Contains("swiftCode"));
    }

    // ---------- fingerprint + duplicates ----------

    [Fact]
    public void Fingerprint_IsCaseAndWhitespaceInsensitive()
    {
        var a = ValidPayload();
        var b = ValidPayload();
        b["iban"] = "  de89370400440532013000 ";
        b["bic"] = "deutdeff";
        BeneficiaryRulesEngine.Fingerprint(a).Should().Be(BeneficiaryRulesEngine.Fingerprint(b));
    }

    [Fact]
    public async Task DuplicateFingerprint_IsFlagged_AndRiskHigh()
    {
        var first = await _beneficiaries.InitiateAsync(ValidPayload(), "tester");
        var dup = ValidPayload();
        dup["name"] = "J. Dlamini"; // same instrument, different display name
        var second = await _beneficiaries.InitiateAsync(dup, "tester");

        second.RiskTier.Should().Be("HIGH");
        var stored = JsonNode.Parse(second.PayloadJson) as JsonObject;
        stored!["duplicateOf"].AsArray().Select(x => x!.GetValue<string>())
            .Should().Contain(first.OnboardingId);
        (await _db.AuditEvents.AnyAsync(e =>
            e.OnboardingId == second.OnboardingId && e.Action == "BeneficiaryDuplicateDetected"))
            .Should().BeTrue();
    }

    // ---------- risk / sanctions ----------

    [Fact]
    public async Task SanctionedJurisdiction_IsCritical_AtInitiation()
    {
        var payload = ValidPayload();
        payload["jurisdiction"] = "KP";
        var app = await _beneficiaries.InitiateAsync(payload, "tester");
        app.RiskTier.Should().Be("CRITICAL");
    }

    [Fact]
    public async Task SanctionsHits_ForceCritical_AndAreRecorded()
    {
        var app = await _beneficiaries.InitiateAsync(ValidPayload(), "tester");
        app = await _beneficiaries.SanctionsScreenAsync(app.OnboardingId, 2, "screener");

        app.RiskTier.Should().Be("CRITICAL");
        var payload = JsonNode.Parse(app.PayloadJson) as JsonObject;
        payload!["sanctions"]!["hits"]!.GetValue<int>().Should().Be(2);
        payload["sanctions"]!["result"]!.GetValue<string>().Should().Be("HIT");
        (await _db.AuditEvents.AnyAsync(e =>
            e.OnboardingId == app.OnboardingId && e.Action == "BeneficiarySanctionsScreened"))
            .Should().BeTrue();
    }

    [Fact]
    public void RiskScore_Medium_OnHighRiskPurpose_OrMissingRelationship()
    {
        var p1 = ValidPayload();
        p1["purpose"] = "cash withdrawal";
        BeneficiaryRulesEngine.RiskScore(p1, false, 0).Should().Be("MEDIUM");

        var p2 = ValidPayload();
        p2.Remove("relationship");
        BeneficiaryRulesEngine.RiskScore(p2, false, 0).Should().Be("MEDIUM");

        BeneficiaryRulesEngine.RiskScore(ValidPayload(), false, 0).Should().Be("LOW");
    }

    // ---------- lifecycle ----------

    [Fact]
    public async Task Verify_Approve_Activate_Flow()
    {
        var app = await _beneficiaries.InitiateAsync(ValidPayload(), "tester");
        app.Kind.Should().Be("BENEFICIARY");
        app.State.Should().Be("STARTED");

        app = await _beneficiaries.UpdateStateAsync(app.OnboardingId, "verify", "tester");
        app.State.Should().Be("VERIFYING"); // domain PENDING_VERIFICATION

        app = await _beneficiaries.UpdateStateAsync(app.OnboardingId, "approve", "compliance");
        app.State.Should().Be("APPROVED");

        app = await _beneficiaries.UpdateStateAsync(app.OnboardingId, "activate", "tester");
        app.State.Should().Be("ACTIVE");
        app.ActivatedAt.Should().NotBeNull();
    }

    [Fact]
    public async Task Suspend_ThenReactivate()
    {
        var app = await _beneficiaries.InitiateAsync(ValidPayload(), "tester");
        await _beneficiaries.UpdateStateAsync(app.OnboardingId, "verify", "tester");
        await _beneficiaries.UpdateStateAsync(app.OnboardingId, "approve", "compliance");
        await _beneficiaries.UpdateStateAsync(app.OnboardingId, "activate", "tester");

        app = await _beneficiaries.UpdateStateAsync(app.OnboardingId, "suspend", "ops");
        app.State.Should().Be("SUSPENDED");

        app = await _beneficiaries.UpdateStateAsync(app.OnboardingId, "activate", "ops");
        app.State.Should().Be("ACTIVE");
    }

    [Fact]
    public async Task Block_MapsToRestricted_WithBlockedReason()
    {
        var app = await _beneficiaries.InitiateAsync(ValidPayload(), "tester");
        await _beneficiaries.UpdateStateAsync(app.OnboardingId, "verify", "tester");
        await _beneficiaries.UpdateStateAsync(app.OnboardingId, "approve", "compliance");
        await _beneficiaries.UpdateStateAsync(app.OnboardingId, "activate", "tester");

        app = await _beneficiaries.UpdateStateAsync(app.OnboardingId, "block", "compliance");
        app.State.Should().Be("RESTRICTED");

        var evt = await _db.StateEvents
            .Where(e => e.OnboardingId == app.OnboardingId && e.ToState == "RESTRICTED")
            .OrderByDescending(e => e.TransitionedAt).FirstAsync();
        evt.Reason.Should().Be("blocked");
        evt.FromState.Should().Be("ACTIVE");
    }

    [Fact]
    public async Task UnknownAction_AndIllegalState_FailClosed()
    {
        var app = await _beneficiaries.InitiateAsync(ValidPayload(), "tester");
        var bad = () => _beneficiaries.UpdateStateAsync(app.OnboardingId, "explode", "tester");
        await bad.Should().ThrowAsync<ArgumentException>();

        var illegal = () => _beneficiaries.UpdateStateAsync(app.OnboardingId, "activate", "tester");
        await illegal.Should().ThrowAsync<InvalidOperationException>();
    }

    [Fact]
    public async Task ListByTenant_FiltersByParentOnboarding()
    {
        var parent = await _onboarding.InitiateAsync(new OnboardingService.InitiateRequest(
            "TENANT", null, "Parent Tenant", "ZA", "tenant_admin", null, null, null, null, "tester"));

        await _beneficiaries.InitiateAsync(ValidPayload(), "tester", parent.OnboardingId);
        var other = ValidPayload();
        other["iban"] = "FR7630006000011234567890189";
        await _beneficiaries.InitiateAsync(other, "tester");

        var scoped = await _beneficiaries.ListByTenantAsync(parent.OnboardingId);
        scoped.Should().HaveCount(1);
        scoped[0].ParentOnboardingId.Should().Be(parent.OnboardingId);

        // TEN-… candidate tenant id resolves to the same scope.
        var byTenantId = await _beneficiaries.ListByTenantAsync(parent.CandidateTenantId);
        byTenantId.Should().HaveCount(1);
    }

    [Fact]
    public async Task InvalidPayload_IsRejectedBeforeCreation()
    {
        var act = () => _beneficiaries.InitiateAsync(new JsonObject(), "tester");
        await act.Should().ThrowAsync<ArgumentException>().WithMessage("*name*");
        (await _db.Applications.CountAsync(a => a.Kind == "BENEFICIARY")).Should().Be(0);
    }
}
