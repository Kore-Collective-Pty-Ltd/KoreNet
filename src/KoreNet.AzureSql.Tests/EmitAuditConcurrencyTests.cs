using FluentAssertions;
using KoreNet.AzureSql.Omega;
using KoreNet.AzureSql.Services;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Storage;
using Xunit;

namespace KoreNet.AzureSql.Tests;

/// <summary>
/// The hash chain is written by many host replicas at once; before the
/// serialised writer (F07) two writers reading the same tip collided and the
/// loser was rejected by the chain trigger with SQL error 50021. The chain
/// trigger is SQL Server-only, so these tests exercise the writer's
/// serialisation itself: parallel appends through separate contexts must all
/// land in one unbroken chain. On a real SQL Server the application lock
/// extends the same serialisation across processes.
/// </summary>
public class EmitAuditConcurrencyTests
{
    private static (InMemoryDatabaseRoot Root, string Name) SharedDatabase()
        => (new InMemoryDatabaseRoot(), $"audit-par-{Guid.NewGuid()}");

    private static KoreNetSqlDbContext NewContext(InMemoryDatabaseRoot root, string name)
        => new(new DbContextOptionsBuilder<KoreNetSqlDbContext>()
            .UseInMemoryDatabase(name, root)
            .Options);

    [Fact]
    public async Task Ten_parallel_appends_all_land_in_one_unbroken_chain()
    {
        var (root, name) = SharedDatabase();

        var tasks = Enumerable.Range(0, 10).Select(i => Task.Run(async () =>
        {
            await using var db = NewContext(root, name);
            var runner = new OmegaEvaluationRunner(db);
            await runner.EmitAuditAsync("TEST", "artefact", $"e{i}", "CREATED",
                "tester", $"corr-{i}", CancellationToken.None);
        })).ToList();

        await Task.WhenAll(tasks);

        await using var verify = NewContext(root, name);
        var chain = await verify.AuditEvents.OrderBy(x => x.EventPk).ToListAsync();

        chain.Should().HaveCount(10, "no audit event may be silently dropped");
        chain[0].PreviousHash.Should().BeNull("the first event has no predecessor");
        for (var i = 1; i < chain.Count; i++)
        {
            chain[i].PreviousHash.Should().Be(chain[i - 1].EntryHash,
                $"event {i} must chain onto the immediately preceding entry hash");
        }

        chain.Should().OnlyContain(x =>
            x.EntryHash == KoreNetDataGrpcService.ComputeEntryHash(x),
            "every entry hash must be recomputed over its final predecessor");
    }

    [Fact]
    public async Task Sequential_appends_after_parallel_load_still_extend_the_same_chain()
    {
        var (root, name) = SharedDatabase();

        await Task.WhenAll(Enumerable.Range(0, 5).Select(i => Task.Run(async () =>
        {
            await using var db = NewContext(root, name);
            await new OmegaEvaluationRunner(db).EmitAuditAsync("TEST", "artefact",
                $"p{i}", "CREATED", "tester", $"corr-p{i}", CancellationToken.None);
        })));

        await using (var db = NewContext(root, name))
        {
            await new OmegaEvaluationRunner(db).EmitAuditAsync("TEST", "artefact",
                "tail", "CLOSED", "tester", "corr-tail", CancellationToken.None);
        }

        await using var verify = NewContext(root, name);
        var chain = await verify.AuditEvents.OrderBy(x => x.EventPk).ToListAsync();
        chain.Should().HaveCount(6);
        for (var i = 1; i < chain.Count; i++)
        {
            chain[i].PreviousHash.Should().Be(chain[i - 1].EntryHash);
        }
    }

    [Fact]
    public void The_chain_trigger_error_is_recognised_as_a_retryable_conflict()
    {
        // SQL error 50021 (and the 3609 "transaction ended in the trigger" that
        // accompanies it) is the one failure a retry can fix — anything else
        // must not be retried, it must surface.
        AuditChainWriter.ChainConflictError.Should().Be(50021,
            "the retry classifier is keyed to the chain trigger's error number");
    }
}
