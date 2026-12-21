using System.Text.Json;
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
/// §63 Bulk onboarding — per-record validation, idempotent replay, CSV path,
/// totals. InMemory EF store verifies persistence logic only — production
/// store is MSSQL.
/// </summary>
public class BulkOnboardingTests : IDisposable
{
    private readonly OnboardingDbContext _db;
    private readonly BulkOnboardingService _bulk;

    public BulkOnboardingTests()
    {
        var options = new DbContextOptionsBuilder<OnboardingDbContext>()
            .UseInMemoryDatabase($"bulk-test-{Guid.NewGuid()}")
            .Options;
        _db = new OnboardingDbContext(options);

        var hasher = new DsmHasher();
        var audit = new AuditFabric(_db, hasher);
        var onboarding = new OnboardingService(_db, new OnboardingStateMachine(),
            new TemplateResolver(), new CapabilityResolver(), new PolicyEngine(),
            audit, new RegistryQueryService(_db));
        _bulk = new BulkOnboardingService(_db, onboarding, audit);
    }

    public void Dispose() => _db.Dispose();

    private static JsonObject Rec(params (string Key, string Value)[] fields)
    {
        var o = new JsonObject();
        foreach (var (k, v) in fields) o[k] = v;
        return o;
    }

    private static JsonArray Results(BulkBatchEntity b)
        => JsonNode.Parse(b.ResultsJson)!.AsArray();

    [Fact]
    public async Task Process_MixedValidInvalid_ProducesPerRecordResults()
    {
        var records = new List<JsonObject>
        {
            Rec(("displayName", "Ada Lovelace"), ("email", "ada@kore.test")),
            Rec(("upn", "no-display@kore.test")),                    // missing displayName
            Rec(("displayName", "Bob Smith"), ("upn", "bob@kore.test")),
            new JsonObject()                                          // missing everything
        };

        var batch = await _bulk.ProcessAsync("USER", records, "tester");

        batch.Total.Should().Be(4);
        batch.Succeeded.Should().Be(2);
        batch.Failed.Should().Be(2);
        batch.CompletedAt.Should().NotBeNull();
        batch.CorrelationId.Should().StartWith("COR-");
        batch.EntryChannel.Should().Be("bulk");

        var results = Results(batch);
        results.Should().HaveCount(4);
        results[0]!["status"]!.GetValue<string>().Should().Be("succeeded");
        results[0]!["onboardingId"]!.GetValue<string>().Should().StartWith("OB-");
        results[1]!["status"]!.GetValue<string>().Should().Be("failed");
        results[1]!["error"]!.GetValue<string>().Should().Contain("displayName");
        results[2]!["status"]!.GetValue<string>().Should().Be("succeeded");
        results[3]!["status"]!.GetValue<string>().Should().Be("failed");

        // Engine integration: records flow through OnboardingService with
        // EntryChannel "bulk", per-record idempotency keys, payload preserved.
        var apps = await _db.Applications
            .Where(a => a.IdempotencyKey != null && a.IdempotencyKey.StartsWith(batch.BatchId.ToString("N")))
            .ToListAsync();
        apps.Should().HaveCount(2);
        apps.Should().OnlyContain(a => a.EntryChannel == "bulk" && a.Kind == "USER" && a.State == "STARTED");
        apps.Should().Contain(a => a.EntityName == "Ada Lovelace"
            && a.PayloadJson.Contains("ada@kore.test"));

        // Batch-level audit event with counts.
        var evt = await _db.AuditEvents.SingleAsync(e => e.Action == "BulkBatchProcessed");
        evt.CorrelationId.Should().Be(batch.CorrelationId);
        evt.DetailJson.Should().Contain("\"succeeded\":2").And.Contain("\"failed\":2");
    }

    [Fact]
    public async Task Process_Beneficiary_RespectsAlternativeFieldGroups()
    {
        var records = new List<JsonObject>
        {
            Rec(("name", "Ben One"), ("iban", "DE89370400440532013000")),
            Rec(("name", "Ben Two"), ("account", "123456")),            // no bic → fail
            Rec(("name", "Ben Three"), ("account", "123456"), ("bic", "DEUTDEFF")),
            Rec(("name", "Ben Four"), ("wallet", "0xabc")),
            Rec(("iban", "DE89370400440532013000"))                     // no name → fail
        };

        var batch = await _bulk.ProcessAsync("BENEFICIARY", records, "tester");

        batch.Total.Should().Be(5);
        batch.Succeeded.Should().Be(3);
        batch.Failed.Should().Be(2);
        var results = Results(batch);
        results[1]!["error"]!.GetValue<string>().Should().Contain("iban");
        results[4]!["error"]!.GetValue<string>().Should().Contain("name");
    }

    [Fact]
    public async Task Process_VendorAndTenantValidation()
    {
        var vendors = new List<JsonObject>
        {
            Rec(("legalName", "Acme Ltd"), ("jurisdiction", "GB")),
            Rec(("jurisdiction", "GB")),                                 // no legalName
            Rec(("legalName", "NoJurisdiction Inc"))                     // no jurisdiction
        };
        var batch = await _bulk.ProcessAsync("VENDOR", vendors, "tester");
        batch.Succeeded.Should().Be(1);
        batch.Failed.Should().Be(2);

        var tenant = await _bulk.ProcessAsync("TENANT",
            new List<JsonObject> { Rec(("entityName", "Tenant Co")) }, "tester");
        tenant.Succeeded.Should().Be(1);
    }

    [Fact]
    public async Task Process_Branch_RidesEntityEngineKind()
    {
        var batch = await _bulk.ProcessAsync("BRANCH",
            new List<JsonObject> { Rec(("branchName", "Sandton Branch")) }, "tester");

        batch.Kind.Should().Be("BRANCH");
        batch.Succeeded.Should().Be(1);
        var app = await _db.Applications.SingleAsync(
            a => a.IdempotencyKey == $"{batch.BatchId:N}:0");
        app.Kind.Should().Be("ENTITY");
        app.Subtype.Should().Be("branch");
        app.EntityName.Should().Be("Sandton Branch");
    }

    [Fact]
    public async Task Replay_ReturnsSameBatchAndOnboardingIds()
    {
        var batchId = Guid.NewGuid();
        var records = new List<JsonObject>
        {
            Rec(("displayName", "Replay One"), ("email", "r1@kore.test")),
            Rec(("displayName", "Replay Two"), ("upn", "r2@kore.test"))
        };

        var first = await _bulk.ProcessAsync("USER", records, "tester", batchId: batchId);
        var second = await _bulk.ProcessAsync("USER", records, "tester", batchId: batchId);

        second.BatchId.Should().Be(first.BatchId);
        second.ResultsJson.Should().Be(first.ResultsJson);
        (await _db.Set<BulkBatchEntity>().CountAsync()).Should().Be(1);
        (await _db.Applications.CountAsync()).Should().Be(2);

        var firstIds = Results(first).Select(e => e!["onboardingId"]!.GetValue<string>()).ToList();
        var secondIds = Results(second).Select(e => e!["onboardingId"]!.GetValue<string>()).ToList();
        secondIds.Should().Equal(firstIds);
    }

    [Fact]
    public async Task Csv_ParsesQuotedCommasAndEscapedQuotes()
    {
        var csv = "displayName,email\n" +
                  "\"Doe, Jane\",jane@kore.test\n" +
                  "\"Bob \"\"Bobby\"\" Ray\",bob@kore.test\n" +
                  "Plain User,plain@kore.test\n";

        var batch = await _bulk.ProcessCsvAsync("USER", csv, "tester");

        batch.Total.Should().Be(3);
        batch.Succeeded.Should().Be(3);
        batch.Failed.Should().Be(0);
        batch.EntryChannel.Should().Be("bulk_csv");

        var names = await _db.Applications.Select(a => a.EntityName).ToListAsync();
        names.Should().Contain("Doe, Jane");
        names.Should().Contain("Bob \"Bobby\" Ray");
        names.Should().Contain("Plain User");
    }

    [Fact]
    public async Task Csv_InvalidRows_StillCounted()
    {
        var csv = "displayName,email\n" +
                  "Ok User,ok@kore.test\n" +
                  ",orphan@kore.test\n";   // no displayName

        var batch = await _bulk.ProcessCsvAsync("USER", csv, "tester");
        batch.Total.Should().Be(2);
        batch.Succeeded.Should().Be(1);
        batch.Failed.Should().Be(1);
    }

    [Fact]
    public async Task Process_UnknownKind_Throws()
    {
        var act = () => _bulk.ProcessAsync("WIZARD",
            new List<JsonObject> { Rec(("entityName", "X")) }, "tester");
        await act.Should().ThrowAsync<ArgumentException>();
    }

    [Fact]
    public async Task GetAndListBatches_Work()
    {
        var batch = await _bulk.ProcessAsync("TENANT",
            new List<JsonObject> { Rec(("entityName", "Listed Tenant")) }, "tester");
        await _bulk.ProcessAsync("USER",
            new List<JsonObject> { Rec(("displayName", "U"), ("email", "u@x.io")) }, "tester");

        (await _bulk.GetBatchAsync(batch.BatchId)).Should().NotBeNull();
        (await _bulk.GetBatchAsync(Guid.NewGuid())).Should().BeNull();

        var all = await _bulk.ListBatchesAsync();
        all.Should().HaveCount(2);
        var tenants = await _bulk.ListBatchesAsync("tenant");
        tenants.Should().HaveCount(1);
        tenants[0].BatchId.Should().Be(batch.BatchId);
    }
}
