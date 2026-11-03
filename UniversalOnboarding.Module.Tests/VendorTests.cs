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
/// Vendor onboarding domain layer (§19): engine tier classification matrix,
/// required-review mapping, payload validation, completeness scoring, plus the
/// EF-backed VendorService initiation (public_portal AND internal channels)
/// and review recording lifecycle.
/// </summary>
public class VendorTests : IDisposable
{
    private readonly OnboardingDbContext _db;
    private readonly OnboardingService _onboarding;
    private readonly VendorService _vendors;
    private readonly VendorAssessmentEngine _engine = new();

    public VendorTests()
    {
        var options = new DbContextOptionsBuilder<OnboardingDbContext>()
            .UseInMemoryDatabase($"vendor-test-{Guid.NewGuid()}")
            .Options;
        _db = new OnboardingDbContext(options);

        var hasher = new DsmHasher();
        var audit = new AuditFabric(_db, hasher);
        _onboarding = new OnboardingService(_db, new OnboardingStateMachine(),
            new TemplateResolver(), new CapabilityResolver(), new PolicyEngine(),
            audit, new RegistryQueryService(_db));
        _vendors = new VendorService(_db, _onboarding, new OnboardingStateMachine(), audit);
    }

    public void Dispose() => _db.Dispose();

    private static JsonObject ValidPayload()
        => new()
        {
            ["legalName"] = "Acme Supplies (Pty) Ltd",
            ["registrationNumber"] = "2019/123456/07",
            ["country"] = "ZA",
            ["jurisdictions"] = new JsonArray("ZA", "GB"),
            ["services"] = new JsonArray("logistics"),
            ["owners"] = new JsonArray(
                new JsonObject { ["name"] = "Jane Doe", ["ownershipPct"] = 60 },
                new JsonObject { ["name"] = "John Doe", ["ownershipPct"] = 40 }),
            ["contact"] = new JsonObject { ["name"] = "Joe Ops", ["email"] = "joe@acme.example" },
            ["tax"] = new JsonObject { ["vatNumber"] = "4012345678" }
        };

    // ---------- engine: tier classification matrix ----------

    [Theory]
    [InlineData(12_000_000, false, false, null, "Strategic")]  // spend ≥ 10M
    [InlineData(5_500_000, false, false, null, "Critical")]    // spend ≥ 5M
    [InlineData(2_000_000, true, false, null, "Critical")]     // PII && spend > 1M
    [InlineData(50_000, false, true, null, "Critical")]        // criticalService flag
    [InlineData(2_000_000, false, false, null, "High")]        // spend > 1M
    [InlineData(10_000, true, false, null, "High")]            // handlesPII only
    [InlineData(50_000, false, false, "confidential", "High")] // dataAccess confidential
    [InlineData(200_000, false, false, null, "Medium")]        // spend > 100K
    [InlineData(0, false, false, "internal", "Medium")]        // dataAccess internal
    [InlineData(0, false, false, null, "Low")]                 // nothing notable
    public void ClassifyTier_Matrix(double spend, bool pii, bool critical,
        string? dataAccess, string expected)
    {
        var p = ValidPayload();
        p["annualSpend"] = spend;
        if (pii) p["handlesPII"] = true;
        if (critical) p["criticalService"] = true;
        if (dataAccess is not null) p["dataAccess"] = dataAccess;

        _engine.ClassifyTier(p).ToString().Should().Be(expected);
    }

    [Fact]
    public void ClassifyTier_StrategicFlag_Wins()
    {
        var p = ValidPayload();
        p["strategic"] = true;
        _engine.ClassifyTier(p).Should().Be(VendorAssessmentEngine.VendorTier.Strategic);
    }

    [Fact]
    public void ClassifyTier_PaymentRelevant_IsMedium()
    {
        var p = ValidPayload();
        p["paymentRelevant"] = true;
        p["banking"] = new JsonObject
        {
            ["bankName"] = "ABSA", ["accountHolder"] = "Acme", ["accountNumber"] = "123"
        };
        _engine.ClassifyTier(p).Should().Be(VendorAssessmentEngine.VendorTier.Medium);
    }

    [Fact]
    public void ClassifyTier_ReviewScores_Escalate_NeverDowngrade()
    {
        var p = ValidPayload(); // Low baseline
        var scores = new JsonObject { ["sanctionsHits"] = 1 };
        _engine.ClassifyTier(p, scores).Should().Be(VendorAssessmentEngine.VendorTier.High);

        scores = new JsonObject { ["overallRisk"] = "critical" };
        _engine.ClassifyTier(p, scores).Should().Be(VendorAssessmentEngine.VendorTier.Critical);

        // review scores can never pull a classified tier down
        p["criticalService"] = true;
        _engine.ClassifyTier(p, new JsonObject { ["overallRisk"] = "low" })
            .Should().Be(VendorAssessmentEngine.VendorTier.Critical);
    }

    // ---------- engine: required reviews per tier ----------

    [Fact]
    public void RequiredReviews_StrategicAndCritical_GetAllSix()
    {
        foreach (var tier in new[]
        {
            VendorAssessmentEngine.VendorTier.Strategic,
            VendorAssessmentEngine.VendorTier.Critical
        })
        {
            _engine.RequiredReviews(tier, ValidPayload()).Should().BeEquivalentTo(
                "kyv", "sanctions", "compliance", "security_review",
                "third_party_risk", "privacy_review");
        }
    }

    [Fact]
    public void RequiredReviews_High_PrivacyIsConditional()
    {
        var clean = ValidPayload();
        _engine.RequiredReviews(VendorAssessmentEngine.VendorTier.High, clean).Should()
            .BeEquivalentTo("kyv", "sanctions", "compliance", "security_review", "third_party_risk");

        var pii = ValidPayload();
        pii["handlesPII"] = true;
        _engine.RequiredReviews(VendorAssessmentEngine.VendorTier.High, pii).Should()
            .Contain("privacy_review");

        // fail closed: unknown payload ⇒ privacy review required
        _engine.RequiredReviews(VendorAssessmentEngine.VendorTier.High, null).Should()
            .Contain("privacy_review");
    }

    [Fact]
    public void RequiredReviews_MediumAndLow()
    {
        _engine.RequiredReviews(VendorAssessmentEngine.VendorTier.Medium, ValidPayload())
            .Should().BeEquivalentTo("kyv", "sanctions", "compliance", "third_party_risk");
        _engine.RequiredReviews(VendorAssessmentEngine.VendorTier.Low, ValidPayload())
            .Should().BeEquivalentTo("kyv", "sanctions");
    }

    // ---------- engine: validation ----------

    [Fact]
    public void ValidatePayload_Valid_ReturnsNoErrors()
        => _engine.ValidatePayload(ValidPayload()).Should().BeEmpty();

    [Fact]
    public void ValidatePayload_MissingRequiredSections_Errors()
    {
        var errors = _engine.ValidatePayload(new JsonObject());
        errors.Should().Contain(e => e.Contains("legalName"));
        errors.Should().Contain(e => e.Contains("jurisdictions"));
        errors.Should().Contain(e => e.Contains("services"));
        errors.Should().Contain(e => e.Contains("ownership"));
    }

    [Fact]
    public void ValidatePayload_PaymentRelevant_RequiresBanking()
    {
        var p = ValidPayload();
        p["paymentRelevant"] = true;
        _engine.ValidatePayload(p).Should()
            .Contain(e => e.Contains("banking") && e.Contains("paymentRelevant"));

        p["banking"] = new JsonObject
        {
            ["bankName"] = "ABSA", ["accountHolder"] = "Acme", ["iban"] = "ZA123"
        };
        _engine.ValidatePayload(p).Should().BeEmpty();
    }

    // ---------- engine: completeness ----------

    [Fact]
    public void CompletenessScore_ScalesWithSections()
    {
        _engine.CompletenessScore(new JsonObject()).Should().Be(10); // banking N/A → full marks
        var valid = _engine.CompletenessScore(ValidPayload());
        valid.Should().BeGreaterThan(50);

        var full = ValidPayload();
        full["website"] = "https://acme.example";
        full["contracts"] = new JsonArray(new JsonObject { ["ref"] = "MSA-1" });
        full["insurance"] = new JsonObject
        {
            ["provider"] = "Santam", ["policyNumber"] = "P-1", ["coverageAmount"] = 5_000_000
        };
        full["security"] = new JsonObject
        {
            ["certifications"] = new JsonArray("ISO27001"),
            ["securityContact"] = "sec@acme.example", ["mfaEnforced"] = true
        };
        full["privacy"] = new JsonObject { ["dpaSigned"] = true, ["dpo"] = "dpo@acme.example" };
        full["certifications"] = new JsonArray("ISO9001");
        full["integrations"] = new JsonArray("sap");
        _engine.CompletenessScore(full).Should().Be(100);
    }

    // ---------- service: initiation ----------

    [Theory]
    [InlineData("public_portal")]
    [InlineData("admin")]
    [InlineData("superadmin")]
    [InlineData("crm")]
    [InlineData("tenant_admin")]
    public async Task Initiate_AllowsPublicPortalAndInternalChannels(string channel)
    {
        var app = await _vendors.InitiateAsync(ValidPayload(), "tester", channel);
        app.Kind.Should().Be("VENDOR");
        app.EntryChannel.Should().Be(channel);
        app.Subtype.Should().Be("low");
        app.RiskTier.Should().Be("LOW");

        var payload = JsonNode.Parse(app.PayloadJson)!.AsObject();
        payload["vendorTier"]!.GetValue<string>().Should().Be("low");
        payload["requiredReviews"]!.AsArray().Select(r => r!.GetValue<string>())
            .Should().BeEquivalentTo("kyv", "sanctions");
    }

    [Fact]
    public async Task Initiate_ClassifiesTier_AndMapsRiskTier()
    {
        var p = ValidPayload();
        p["criticalService"] = true; // → Critical → risk HIGH
        var app = await _vendors.InitiateAsync(p, "tester", "admin");
        app.Subtype.Should().Be("critical");
        app.RiskTier.Should().Be("HIGH");

        var payload = JsonNode.Parse(app.PayloadJson)!.AsObject();
        payload["requiredReviews"]!.AsArray().Count.Should().Be(6);
    }

    [Fact]
    public async Task Initiate_RejectsBadChannelAndBadPayload()
    {
        await ((Func<Task>)(() => _vendors.InitiateAsync(ValidPayload(), "tester", "carrier_pigeon")))
            .Should().ThrowAsync<ArgumentException>().WithMessage("*channel*");

        await ((Func<Task>)(() => _vendors.InitiateAsync(new JsonObject(), "tester", "admin")))
            .Should().ThrowAsync<ArgumentException>().WithMessage("*legalName*");
    }

    // ---------- service: review recording ----------

    private async Task<OnboardingApplicationEntity> InitiateCriticalAsync()
    {
        var p = ValidPayload();
        p["criticalService"] = true;
        return await _vendors.InitiateAsync(p, "tester", "public_portal");
    }

    private static readonly string[] SixReviews =
        { "kyv", "sanctions", "compliance", "security_review", "third_party_risk", "privacy_review" };

    [Fact]
    public async Task RecordReview_AllPass_AuditsVendorReviewsComplete()
    {
        var app = await InitiateCriticalAsync();

        var status = await _vendors.ReviewsStatusAsync(app.OnboardingId);
        status.Required.Should().BeEquivalentTo(SixReviews);
        status.Missing.Should().BeEquivalentTo(SixReviews);
        status.AllPassed.Should().BeFalse();

        for (var i = 0; i < SixReviews.Length; i++)
        {
            status = await _vendors.RecordReviewAsync(
                app.OnboardingId, SixReviews[i], "pass", "reviewer-1", $"ok {i}");
        }

        status.AllPassed.Should().BeTrue();
        status.Missing.Should().BeEmpty();
        status.Completed.Should().BeEquivalentTo(SixReviews);

        var actions = await _db.AuditEvents
            .Where(e => e.OnboardingId == app.OnboardingId)
            .Select(e => e.Action).ToListAsync();
        actions.Should().Contain("VendorInitiated");
        actions.Should().Contain("VendorReviewsComplete");
        actions.Where(a => a == "VendorReviewsComplete").Should().HaveCount(1);
    }

    [Fact]
    public async Task RecordReview_Fail_RecordsAndAudits_AndRemediatesWhenReviewable()
    {
        var app = await InitiateCriticalAsync();
        await _onboarding.SubmitAsync(app.OnboardingId, "tester"); // → VERIFYING

        var status = await _vendors.RecordReviewAsync(
            app.OnboardingId, "sanctions", "fail", "compliance-officer", "ofac hit");

        status.AllPassed.Should().BeFalse();

        var actions = await _db.AuditEvents
            .Where(e => e.OnboardingId == app.OnboardingId)
            .Select(e => e.Action).ToListAsync();
        actions.Should().Contain("VendorReviewFailed");

        var stored = await _vendors.GetAsync(app.OnboardingId);
        stored!.State.Should().Be("REMEDIATION");

        // a later pass still records — payload reviews[] is the record of truth
        status = await _vendors.RecordReviewAsync(
            app.OnboardingId, "sanctions", "pass", "compliance-officer", "cleared");
        var payload = JsonNode.Parse(stored.PayloadJson)!;
        payload["reviews"]!.AsArray().Count.Should().Be(2);
        status.Completed.Should().Contain("sanctions");
    }

    [Fact]
    public async Task RecordReview_RejectsUnknownTypeAndOutcome()
    {
        var app = await InitiateCriticalAsync();
        await ((Func<Task>)(() => _vendors.RecordReviewAsync(app.OnboardingId, "vibes", "pass", "r")))
            .Should().ThrowAsync<ArgumentException>();
        await ((Func<Task>)(() => _vendors.RecordReviewAsync(app.OnboardingId, "kyv", "maybe", "r")))
            .Should().ThrowAsync<ArgumentException>();
    }

    // ---------- service: get / list ----------

    [Fact]
    public async Task GetAsync_NonVendorCase_ReturnsNull()
    {
        var bank = await _onboarding.InitiateAsync(new OnboardingService.InitiateRequest(
            "BANK", null, "Bank", "ZA", "admin", null, null, null, null, "tester"));
        (await _vendors.GetAsync(bank.OnboardingId)).Should().BeNull();
    }

    [Fact]
    public async Task ListAsync_FiltersByTier()
    {
        await _vendors.InitiateAsync(ValidPayload(), "tester", "admin");            // low
        var crit = ValidPayload();
        crit["criticalService"] = true;
        await _vendors.InitiateAsync(crit, "tester", "admin");                    // critical

        (await _vendors.ListAsync()).Should().HaveCount(2);
        (await _vendors.ListAsync("critical")).Should().HaveCount(1);
        (await _vendors.ListAsync("low")).Should().HaveCount(1);
        (await _vendors.ListAsync("strategic")).Should().BeEmpty();
    }
}
