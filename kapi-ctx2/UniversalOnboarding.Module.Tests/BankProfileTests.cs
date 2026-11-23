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
/// Bank profile + integration provenance tests (§18, §59).
/// InMemory EF store verifies persistence logic only — production store is MSSQL.
/// </summary>
public class BankProfileTests : IDisposable
{
    private readonly OnboardingDbContext _db;
    private readonly OnboardingService _onboarding;
    private readonly BankProfileService _svc;

    public BankProfileTests()
    {
        var options = new DbContextOptionsBuilder<OnboardingDbContext>()
            .UseInMemoryDatabase($"bank-profile-test-{Guid.NewGuid()}")
            .Options;
        _db = new OnboardingDbContext(options);

        var hasher = new DsmHasher();
        var audit = new AuditFabric(_db, hasher);
        var registry = new RegistryQueryService(_db);
        _onboarding = new OnboardingService(_db, new OnboardingStateMachine(),
            new TemplateResolver(), new CapabilityResolver(), new PolicyEngine(), audit, registry);
        _svc = new BankProfileService(_db, _onboarding, audit);
    }

    public void Dispose() => _db.Dispose();

    private async Task<string> InitiateBankAsync()
    {
        var app = await _onboarding.InitiateAsync(new OnboardingService.InitiateRequest(
            Kind: "BANK", Subtype: "commercial-bank", EntityName: "Provenance Bank",
            Jurisdiction: "ZA", EntryChannel: "admin", TemplateKey: null,
            Payload: null, ParentOnboardingId: null, IdempotencyKey: null, Actor: "tester"));
        return app.OnboardingId;
    }

    private static BankProfilePayload ValidPayload() => new()
    {
        LegalName = "Provenance Bank Ltd",
        LicenceNumber = "BANK-2024-001",
        Regulator = "SARB",
        Bic = "PROVZAJJ",
        Lei = "549300ABCDEFGHIJ1234",
        Jurisdictions = new List<string> { "ZA" },
        Currencies = new List<string> { "ZAR", "USD" },
        RtgsMemberships = new JsonArray("SAMOS"),
        Contacts = new JsonObject { ["treasury"] = "t@bank.example" }
    };

    // ---------- BIC / LEI shape ----------

    [Theory]
    [InlineData("DEUTDEFF")]      // 8-char primary office
    [InlineData("DEUTDEFF500")]   // 11-char with branch
    [InlineData("SARNZAJJ")]
    public void ValidateBic_AcceptsIsoShapes(string bic)
        => BankProfileEngine.ValidateBic(bic).Should().BeTrue();

    [Theory]
    [InlineData("DEUTDEF")]       // 7 chars
    [InlineData("DEUTDEFF50")]    // 10 chars
    [InlineData("DEUTDEFF5000")]  // 12 chars
    [InlineData("DE1TDEFF")]      // digit in institution code
    [InlineData("")]              // empty
    [InlineData(null)]            // missing
    public void ValidateBic_RejectsNonIsoShapes(string? bic)
        => BankProfileEngine.ValidateBic(bic).Should().BeFalse();

    [Theory]
    [InlineData("549300ABCDEFGHIJ1234")]
    [InlineData("ABCDEFGHIJ1234567890")]
    public void ValidateLei_Accepts20Alnum(string lei)
        => BankProfileEngine.ValidateLei(lei).Should().BeTrue();

    [Theory]
    [InlineData("549300ABCDEFGHIJ123")]   // 19 chars
    [InlineData("549300ABCDEFGHIJ12345")] // 21 chars
    [InlineData("549300ABCDEFGHIJ123-")]  // non-alnum
    [InlineData("")]
    [InlineData(null)]
    public void ValidateLei_RejectsNonIsoShapes(string? lei)
        => BankProfileEngine.ValidateLei(lei).Should().BeFalse();

    [Fact]
    public void ValidateProfile_ReportsMissingRequiredFields()
    {
        var errors = BankProfileEngine.ValidateProfile(new BankProfilePayload());
        errors.Should().Contain(e => e.Contains("licence_number"));
        errors.Should().Contain(e => e.Contains("regulator"));
        errors.Should().Contain(e => e.Contains("bic"));
        errors.Should().Contain(e => e.Contains("jurisdiction"));
        errors.Should().Contain(e => e.Contains("currency"));
    }

    [Fact]
    public void ValidateProfile_AcceptsCompletePayload()
        => BankProfileEngine.ValidateProfile(ValidPayload()).Should().BeEmpty();

    // ---------- profile persistence ----------

    [AzureSqlFact]
    public async Task UpsertProfile_PersistsAndIsIdempotent()
    {
        var id = await InitiateBankAsync();
        await using var sql = await BankProfileSqlFixture.CreateAsync(await _db.Applications.AsNoTracking().SingleAsync(app => app.OnboardingId == id));

        var created = await sql.Service.UpsertProfileAsync(id, ValidPayload(), "tester");
        created.Bic.Should().Be("PROVZAJJ");
        created.Regulator.Should().Be("SARB");

        var fetched = await sql.Service.GetProfileAsync(id);
        fetched.Should().NotBeNull();
        fetched!.ProfileId.Should().Be(created.ProfileId);
        fetched.LicenceNumber.Should().Be("BANK-2024-001");

        // Second upsert updates in place — still one profile per onboarding.
        var updated = await sql.Service.UpsertProfileAsync(id,
            ValidPayload() with { Regulator = "SARB / PA" }, "tester");
        updated.ProfileId.Should().Be(created.ProfileId);
        (await sql.Db.Set<BankProfileEntity>().CountAsync(p => p.OnboardingId == id)).Should().Be(1);
    }

    [AzureSqlFact]
    public async Task UpsertProfile_RejectsInvalidBic()
    {
        var id = await InitiateBankAsync();
        await using var sql = await BankProfileSqlFixture.CreateAsync(await _db.Applications.AsNoTracking().SingleAsync(app => app.OnboardingId == id));
        var act = () => sql.Service.UpsertProfileAsync(id, ValidPayload() with { Bic = "BAD" }, "tester");
        await act.Should().ThrowAsync<ArgumentException>().WithMessage("*bic*");
    }

    [AzureSqlFact]
    public async Task UpsertProfile_RejectsMalformedLei()
    {
        var id = await InitiateBankAsync();
        await using var sql = await BankProfileSqlFixture.CreateAsync(await _db.Applications.AsNoTracking().SingleAsync(app => app.OnboardingId == id));
        var act = () => sql.Service.UpsertProfileAsync(id,
            ValidPayload() with { Lei = "SHORT" }, "tester");
        await act.Should().ThrowAsync<ArgumentException>().WithMessage("*lei*");
    }

    // ---------- provenance (§59) ----------

    private static BankProfileService.ProvenanceInput Prov(
        string provenance, DateTime? verifiedAt = null, string? method = null) =>
        new(Owner: "bank-it", HostingLocation: "bank dc jhb", Endpoint: "https://swift.bank.example",
            AuthMethod: "mtls", Environment: "production", Provenance: provenance,
            AuthoritativeParty: "bank", VerificationMethod: method, VerifiedAt: verifiedAt);

    [Fact]
    public async Task RecordProvenance_RejectsUnknownProvenance()
    {
        var id = await InitiateBankAsync();
        var act = () => _svc.RecordProvenanceAsync(id, "swift", Prov("GALACTIC_HOSTED"), "tester");
        await act.Should().ThrowAsync<ArgumentException>().WithMessage("*provenance*");
    }

    [Fact]
    public async Task RecordProvenance_FailsClosed_WhenProductionUnverified()
    {
        var id = await InitiateBankAsync();
        var act = () => _svc.RecordProvenanceAsync(id, "core-ledger", Prov("PRODUCTION"), "tester");
        await act.Should().ThrowAsync<InvalidOperationException>()
            .WithMessage("*PRODUCTION*verification*");
        (await _db.Set<IntegrationProvenanceEntity>().CountAsync()).Should().Be(0);
    }

    [Fact]
    public async Task RecordProvenance_PersistsVerifiedProduction()
    {
        var id = await InitiateBankAsync();
        var verifiedAt = DateTime.UtcNow;
        var rec = await _svc.RecordProvenanceAsync(id, "core-ledger",
            Prov("PRODUCTION", verifiedAt, "mutual-attestation"), "tester");

        rec.Provenance.Should().Be("PRODUCTION");
        rec.VerifiedAt.Should().Be(verifiedAt);

        var list = await _svc.ListProvenanceAsync(id);
        list.Should().ContainSingle(p => p.IntegrationKey == "core-ledger");
    }

    [Fact]
    public async Task RecordProvenance_AllowsUnverifiedNonProduction()
    {
        var id = await InitiateBankAsync();
        var rec = await _svc.RecordProvenanceAsync(id, "sim-rail", Prov("SIMULATED"), "tester");
        rec.VerifiedAt.Should().BeNull();
    }

    [Fact]
    public async Task ProvenanceSummary_CountsVerifiedAndFlagsProduction()
    {
        var id = await InitiateBankAsync();
        var now = DateTime.UtcNow;

        await _svc.RecordProvenanceAsync(id, "core-ledger",
            Prov("PRODUCTION", now, "pen-test-evidence"), "tester");
        await _svc.RecordProvenanceAsync(id, "swift-lite",
            Prov("TEST"), "tester");
        await _svc.RecordProvenanceAsync(id, "sandbox-connector",
            Prov("SIMULATED"), "tester");

        var summary = await _svc.ProvenanceSummaryAsync(id);
        summary.Total.Should().Be(3);
        summary.Verified.Should().Be(1);
        summary.Unverified.Should().Be(2);
        summary.ProductionUnverified.Should().BeEmpty();

        // A verified production record re-recorded without verified_at
        // (non-production path) still must not silently drop verification —
        // only PRODUCTION-without-verified_at is rejected. Re-verify instead:
        await _svc.RecordProvenanceAsync(id, "sim", Prov("SIMULATED"), "tester");
        summary = await _svc.ProvenanceSummaryAsync(id);
        summary.Total.Should().Be(4);
        summary.Unverified.Should().Be(3);
    }
}
