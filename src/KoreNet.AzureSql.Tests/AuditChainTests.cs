using FluentAssertions;
using Grpc.Core;
using KoreNet.AzureSql.Entities.Evidence;
using KoreNet.AzureSql.Grpc;
using KoreNet.AzureSql.Services;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.AzureSql.Tests;

public class AuditChainTests
{
    private static KoreNetDataGrpcService Service(out KoreNetSqlDbContext db)
    {
        var options = new DbContextOptionsBuilder<KoreNetSqlDbContext>()
            .UseInMemoryDatabase($"audit-{Guid.NewGuid()}")
            .Options;
        db = new KoreNetSqlDbContext(options);
        return new KoreNetDataGrpcService(db, NullLogger<KoreNetDataGrpcService>.Instance);
    }

    private static AuditEventRequest Request(string entityId, string action, string? eventId = null)
    {
        var r = new AuditEventRequest
        {
            EventType = "TEST",
            EntityType = "artefact",
            EntityId = entityId,
            Action = action,
            UserId = "tester",
        };
        if (eventId is not null)
        {
            r.Details.Add("event_id", eventId);
        }

        return r;
    }

    [Fact]
    public async Task First_event_has_no_predecessor()
    {
        var svc = Service(out var db);
        await svc.CreateAuditEvent(Request("e1", "CREATED", "id-1"), TestServerCallContext.Create());

        var stored = await db.AuditEvents.SingleAsync();
        stored.PreviousHash.Should().BeNull();
        stored.EntryHash.Should().HaveLength(64);
    }

    [Fact]
    public async Task Each_event_chains_to_the_one_before_it()
    {
        var svc = Service(out var db);
        var ctx = TestServerCallContext.Create();
        await svc.CreateAuditEvent(Request("e1", "CREATED", "id-1"), ctx);
        await svc.CreateAuditEvent(Request("e1", "UPDATED", "id-2"), ctx);
        await svc.CreateAuditEvent(Request("e1", "CLOSED", "id-3"), ctx);

        var chain = await db.AuditEvents.OrderBy(x => x.EventPk).ToListAsync();
        chain.Should().HaveCount(3);
        chain[1].PreviousHash.Should().Be(chain[0].EntryHash);
        chain[2].PreviousHash.Should().Be(chain[1].EntryHash);
    }

    [Fact]
    public async Task The_hash_is_computed_here_not_supplied_by_the_caller()
    {
        var svc = Service(out var db);
        var request = Request("e1", "CREATED", "id-1");
        request.Details.Add("entry_hash", new string('f', 64));

        await svc.CreateAuditEvent(request, TestServerCallContext.Create());

        var stored = await db.AuditEvents.SingleAsync();
        stored.EntryHash.Should().NotBe(new string('f', 64),
            "a chain hash supplied by the party being audited proves nothing");
        stored.EntryHash.Should().Be(KoreNetDataGrpcService.ComputeEntryHash(stored));
    }

    [Fact]
    public async Task Altering_any_field_changes_the_hash()
    {
        var svc = Service(out var db);
        await svc.CreateAuditEvent(Request("e1", "CREATED", "id-1"), TestServerCallContext.Create());

        var stored = await db.AuditEvents.SingleAsync();
        var original = stored.EntryHash;

        stored.Action = "SOMETHING_ELSE";
        KoreNetDataGrpcService.ComputeEntryHash(stored).Should().NotBe(original);
    }

    [Fact]
    public async Task Replaying_the_same_event_id_records_once()
    {
        var svc = Service(out var db);
        var ctx = TestServerCallContext.Create();
        var first = await svc.CreateAuditEvent(Request("e1", "CREATED", "dup"), ctx);
        var second = await svc.CreateAuditEvent(Request("e1", "CREATED", "dup"), ctx);

        (await db.AuditEvents.CountAsync()).Should().Be(1);
        first.Message.Should().HaveLength(64);
        second.Message.Should().Be("already recorded");
    }

    [Fact]
    public async Task An_event_without_a_user_falls_back_to_the_calling_service()
    {
        var svc = Service(out var db);
        var request = Request("e1", "CREATED", "id-1");
        request.UserId = string.Empty;

        await svc.CreateAuditEvent(request, TestServerCallContext.Create());

        // Never blank: the actor check constraint would reject it at the database.
        (await db.AuditEvents.SingleAsync()).Actor.Should().NotBeNullOrWhiteSpace();
    }

    [Fact]
    public async Task Audit_is_no_longer_pending_migration()
    {
        KoreNetDataGrpcService.PendingMigration.Keys.Should().NotContain("audit");
        KoreNetDataGrpcService.PendingMigration.Keys
            .Should().BeEquivalentTo(["compliance", "krpt"]);
        await Task.CompletedTask;
    }

    [Fact]
    public void Only_external_provenance_can_corroborate_a_posting()
    {
        EvidenceProvenance.External.Should()
            .BeEquivalentTo([EvidenceProvenance.ExternalBank, EvidenceProvenance.ExternalProvider]);
        EvidenceProvenance.External.Should()
            .NotContain([EvidenceProvenance.InternalGenerated, EvidenceProvenance.Derived]);
    }

    [Fact]
    public void The_six_reporting_states_are_all_present_and_distinct()
    {
        ReportingState.All.Should().HaveCount(6);
        ReportingState.All.Should().OnlyHaveUniqueItems();
        ReportingState.All.Should().Contain(ReportingState.BlockedByExternalDependency);
    }
}
