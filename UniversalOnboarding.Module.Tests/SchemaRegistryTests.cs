using FluentAssertions;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Services;
using Xunit;

namespace UniversalOnboarding.Module.Tests;

/// <summary>
/// Schema Registry (§52): monotonic versioned registration, compatibility
/// gating (backward | forward | full | none), payload instance validation,
/// deprecation, and the idempotent canonical schema seed.
/// InMemory EF store verifies persistence logic only — production store is MSSQL.
/// </summary>
public class SchemaRegistryTests : IDisposable
{
    private readonly OnboardingDbContext _db;
    private readonly SchemaRegistryService _svc;

    public SchemaRegistryTests()
    {
        var options = new DbContextOptionsBuilder<OnboardingDbContext>()
            .UseInMemoryDatabase($"schema-registry-test-{Guid.NewGuid()}")
            .Options;
        _db = new OnboardingDbContext(options);
        _svc = new SchemaRegistryService(_db, new AuditFabric(_db, new DsmHasher()));
    }

    public void Dispose() => _db.Dispose();

    private const string WidgetV1 = """
        {"type":"object","required":["name"],
         "properties":{"name":{"type":"string"}}}
        """;

    // v2 keeps every v1 property declared + required, adds optional "tier" → backward-compatible.
    private const string WidgetV2Compatible = """
        {"type":"object","required":["name"],
         "properties":{"name":{"type":"string"},"tier":{"type":"string"}}}
        """;

    // v2 drops "name" entirely → property_removed + required_property_not_retained.
    private const string WidgetV2Breaking = """
        {"type":"object",
         "properties":{"tier":{"type":"string"}}}
        """;

    [Fact]
    public async Task Register_CompatibleEvolution_ProducesMonotonicPublishedVersions()
    {
        var v1 = await _svc.RegisterAsync("widget", "api", WidgetV1, "backward", "tester");
        v1.Version.Should().Be(1);
        v1.Status.Should().Be("PUBLISHED");
        v1.PublishedBy.Should().Be("tester");

        var v2 = await _svc.RegisterAsync("widget", "api", WidgetV2Compatible, "backward", "tester");
        v2.Version.Should().Be(2);
        v2.Status.Should().Be("PUBLISHED");

        var latest = await _svc.GetAsync("widget");
        latest!.Version.Should().Be(2);
        (await _svc.GetAsync("widget", 1))!.Version.Should().Be(1);
        (await _svc.ListAsync("api")).Should().HaveCount(2);
    }

    [Fact]
    public async Task Register_IncompatibleEvolution_RejectedWithBreakList()
    {
        await _svc.RegisterAsync("widget", "api", WidgetV1, "backward", "tester");

        var act = () => _svc.RegisterAsync("widget", "api", WidgetV2Breaking, "backward", "tester");
        var ex = await act.Should().ThrowAsync<ArgumentException>();
        ex.WithMessage("*property_removed:name*");
        ex.WithMessage("*required_property_not_retained:name*");

        // Rejected registration must not consume a version slot.
        (await _svc.ListAsync("api")).Should().ContainSingle(s => s.SchemaKey == "widget");
    }

    [Fact]
    public async Task ValidateInstance_CatchesMissingRequiredAndWrongType()
    {
        await _svc.RegisterAsync("widget", "api", WidgetV2Compatible, "backward", "tester");

        var missing = await _svc.ValidateInstanceAsync("widget", """{"tier":"gold"}""");
        missing.Valid.Should().BeFalse();
        missing.Errors.Should().Contain(e => e.Contains("required property 'name' missing"));

        var wrongType = await _svc.ValidateInstanceAsync("widget", """{"name":5}""");
        wrongType.Valid.Should().BeFalse();
        wrongType.Errors.Should().Contain(e => e.Contains("expected type 'string'"));

        var ok = await _svc.ValidateInstanceAsync("widget", """{"name":"n","tier":"gold"}""");
        ok.Valid.Should().BeTrue();
        ok.Errors.Should().BeEmpty();
    }

    [Fact]
    public async Task ValidateInstance_UnknownKey_FailsClosed()
    {
        var act = () => _svc.ValidateInstanceAsync("nope", "{}");
        await act.Should().ThrowAsync<KeyNotFoundException>();
    }

    [Fact]
    public async Task Deprecate_FlipsPublishedToDeprecated_AndAudits()
    {
        var v1 = await _svc.RegisterAsync("widget", "api", WidgetV1, "backward", "tester");

        var dep = await _svc.DeprecateAsync("widget", v1.Version, "ops");
        dep.Status.Should().Be("DEPRECATED");

        // Deprecating twice is a state-machine violation, not a silent no-op.
        var act = () => _svc.DeprecateAsync("widget", v1.Version, "ops");
        await act.Should().ThrowAsync<InvalidOperationException>();

        (await _db.AuditEvents.CountAsync(e => e.Action == "SchemaDeprecated")).Should().Be(1);
        (await _db.AuditEvents.CountAsync(e => e.Action == "SchemaRegistered")).Should().Be(1);
    }

    [Fact]
    public async Task SeedCanonical_UpsertsAllSchemas_Idempotent()
    {
        var first = await _svc.SeedCanonicalAsync("seeder");
        first.Added.Should().Be(11);
        first.Keys.Should().Contain(new[]
        {
            "desired-state-manifest", "observed-state-manifest", "onboarding-initiation",
            "event.lifecycle", "event.dsm-generated", "event.tenant-activated",
            "event.drift-detected", "module-metadata", "capability-metadata",
            "template-metadata", "policy-metadata"
        });

        var second = await _svc.SeedCanonicalAsync("seeder");
        second.Added.Should().Be(0);
        second.Updated.Should().Be(0);
        second.Unchanged.Should().Be(11);

        var all = await _svc.ListAsync();
        all.Should().HaveCount(11);
        all.Should().OnlyContain(s => s.Version == 1 && s.Status == "PUBLISHED");
        all.Select(s => s.Domain).Distinct().Should().BeEquivalentTo(
            "dsm", "osm", "onboarding", "event", "module", "capability", "template", "policy");
    }

    [Fact]
    public async Task CanonicalDsmSchema_RejectsNonMssqlEngine()
    {
        await _svc.SeedCanonicalAsync("seeder");

        const string validMetadata = """
            "metadata":{"manifestId":"DSM-1","onboardingId":"OB-1","tenantId":"TEN-1",
                        "correlationId":"COR-1","templateId":"commercial-bank",
                        "version":"1.0","hash":"abc123"}
            """;

        var postgres = await _svc.ValidateInstanceAsync("desired-state-manifest", """
            {"apiVersion":"korenet/v1","kind":"DesiredStateManifest",
             META,
             "databases":{"engine":"postgres"}}
            """.Replace("META", validMetadata));
        postgres.Valid.Should().BeFalse();
        postgres.Errors.Should().Contain(e => e.Contains("value not in enum"));

        var mssql = await _svc.ValidateInstanceAsync("desired-state-manifest", """
            {"apiVersion":"korenet/v1","kind":"DesiredStateManifest",
             META,
             "databases":{"engine":"MSSQL"}}
            """.Replace("META", validMetadata));
        mssql.Valid.Should().BeTrue();
    }

    [Fact]
    public async Task CanonicalInitiationSchema_AllowsEveryKind()
    {
        await _svc.SeedCanonicalAsync("seeder");

        foreach (var kind in Enum.GetNames<OnboardingKind>())
        {
            var result = await _svc.ValidateInstanceAsync("onboarding-initiation",
                $$"""{"kind":"{{kind}}","entityName":"Test Entity"}""");
            result.Valid.Should().BeTrue($"kind {kind} must be admitted");
        }

        var bogus = await _svc.ValidateInstanceAsync("onboarding-initiation",
            """{"kind":"WIZARD","entityName":"x"}""");
        bogus.Valid.Should().BeFalse();
    }

    [Fact]
    public async Task CanonicalLifecycleSchema_EventTypeEnum_MatchesCatalogue()
    {
        await _svc.SeedCanonicalAsync("seeder");

        var schema = (await _svc.GetAsync("event.lifecycle"))!.SchemaJson;
        foreach (var eventType in LifecycleEvents.All)
        {
            var result = await _svc.ValidateInstanceAsync("event.lifecycle",
                $$"""{"eventType":"{{eventType}}","onboardingId":"OB-1"}""");
            result.Valid.Should().BeTrue($"canonical event {eventType} must validate");
        }
        schema.Should().Contain("TenantActivated");

        var unknown = await _svc.ValidateInstanceAsync("event.lifecycle",
            """{"eventType":"SomethingElse"}""");
        unknown.Valid.Should().BeFalse();
    }
}
