using System;
using System.Linq;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.Sentinel;
using KoreNet.API.Data;
using KoreNet.Sentinel.Enums;
using KoreNet.Sentinel.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class FabricDataAnomalyRepositoryTests
{
    private static (FabricDataAnomalyRepository Repo, ServiceProvider Sp) Create()
    {
        var name = Guid.NewGuid().ToString("N");
        var sp = new ServiceCollection()
            .AddDbContext<FabricDbContext>(o => o.UseInMemoryDatabase(name))
            .BuildServiceProvider();
        return (new FabricDataAnomalyRepository(sp.GetRequiredService<IServiceScopeFactory>(),
            NullLogger<FabricDataAnomalyRepository>.Instance), sp);
    }

    private static DetectedAnomaly Anomaly(string id, string epoch, AnomalyStatus status, DateTime at) => new()
    {
        AnomalyId = id,
        EpochId = epoch,
        VaultId = "V-1",
        Status = status,
        Description = "test",
        DetectedAtUtc = at,
    };

    [Fact]
    public async Task Insert_assigns_id_and_round_trips_through_fabric_data()
    {
        var (repo, sp) = Create();
        var a = Anomaly("A-1", "E-1", AnomalyStatus.Detected, DateTime.UtcNow);

        await repo.InsertAnomalyAsync(a);

        Assert.True(a.Id > 0);
        var loaded = await repo.GetAnomalyByIdAsync("A-1");
        Assert.NotNull(loaded);
        Assert.Equal("E-1", loaded!.EpochId);
        using var scope = sp.CreateScope();
        var row = scope.ServiceProvider.GetRequiredService<FabricDbContext>().SentinelAnomalies.Single();
        Assert.Equal("Detected", row.Status);
        Assert.Equal("V-1", row.VaultId);
    }

    [Fact]
    public async Task Update_changes_status_and_evidence()
    {
        var (repo, _) = Create();
        var a = Anomaly("A-2", "E-1", AnomalyStatus.Detected, DateTime.UtcNow);
        await repo.InsertAnomalyAsync(a);

        a.Status = AnomalyStatus.Resolved;
        a.Resolution = "checked";
        await repo.UpdateAnomalyAsync(a);

        var loaded = await repo.GetAnomalyByIdAsync("A-2");
        Assert.Equal(AnomalyStatus.Resolved, loaded!.Status);
        Assert.Equal("checked", loaded.Resolution);
        Assert.Empty(await repo.GetActiveAnomaliesAsync());
    }

    [Fact]
    public async Task Update_of_unknown_anomaly_does_not_create_a_row()
    {
        var (repo, sp) = Create();
        await repo.UpdateAnomalyAsync(Anomaly("missing", "E-1", AnomalyStatus.Resolved, DateTime.UtcNow));
        using var scope = sp.CreateScope();
        Assert.Empty(scope.ServiceProvider.GetRequiredService<FabricDbContext>().SentinelAnomalies);
    }

    [Fact]
    public async Task Active_anomalies_exclude_closed_filter_by_epoch_and_order_newest_first()
    {
        var (repo, _) = Create();
        var t = DateTime.UtcNow;
        await repo.InsertAnomalyAsync(Anomaly("old", "E-1", AnomalyStatus.Detected, t.AddMinutes(-5)));
        await repo.InsertAnomalyAsync(Anomaly("new", "E-1", AnomalyStatus.Detected, t));
        await repo.InsertAnomalyAsync(Anomaly("other-epoch", "E-2", AnomalyStatus.Detected, t));
        await repo.InsertAnomalyAsync(Anomaly("closed", "E-1", AnomalyStatus.Resolved, t));

        var active = await repo.GetActiveAnomaliesAsync("E-1");

        Assert.Equal(new[] { "new", "old" }, active.Select(a => a.AnomalyId));
        Assert.Equal(3, (await repo.GetActiveAnomaliesAsync()).Count);
    }

    [Fact]
    public async Task State_lookups_read_fabric_sentinel_tables()
    {
        var (repo, sp) = Create();
        using (var scope = sp.CreateScope())
        {
            var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
            db.SentinelPendingTransactions.Add(new SentinelPendingTransactionEntity
                { VaultId = "V-1", EpochId = "E-1", EvidenceJson = "{\"TransactionId\":\"T-1\"}" });
            db.SentinelPendingTransactions.Add(new SentinelPendingTransactionEntity
                { VaultId = "V-1", EpochId = "E-2", EvidenceJson = "{\"TransactionId\":\"T-2\"}" });
            db.SentinelTransactionStates.Add(new SentinelTransactionStateEntity { TransactionId = "T-1", StateJson = "{}" });
            db.SentinelLockStates.Add(new SentinelLockStateEntity { TransactionId = "T-1", VaultId = "V-1", StateJson = "{}" });
            db.SentinelBalanceStates.Add(new SentinelBalanceStateEntity { VaultId = "V-1", RecordedAt = DateTime.UtcNow, StateJson = "{}" });
            await db.SaveChangesAsync();
        }

        var pending = await repo.GetPendingTransactionsForVaultAsync("V-1", "E-1");
        Assert.Equal("T-1", Assert.Single(pending).TransactionId);
        Assert.NotNull(await repo.GetTransactionStateAsync("T-1"));
        Assert.Null(await repo.GetTransactionStateAsync("T-9"));
        Assert.NotNull(await repo.GetLockStateAsync("T-1", "V-1"));
        Assert.Null(await repo.GetLockStateAsync("T-1", "V-2"));
        Assert.NotNull(await repo.GetBalanceStateAsync("V-1"));
        Assert.Null(await repo.GetBalanceStateAsync("V-2"));
    }
}
