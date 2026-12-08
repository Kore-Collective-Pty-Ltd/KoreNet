using System.Net;
using System.Text;
using Common.Fabric.SettlementTruth;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace Common.Fabric.Tests.SettlementTruth;

internal sealed class FakeEscrowClient : ICrossingEscrowClient
{
    public Func<CrossingEscrowRequest, EscrowLockReceipt> Lock { get; set; } =
        r => new(true, "LOCK-1", 0, r.Currency, DateTime.UtcNow.AddHours(1), "Locked", null);
    public Func<string, EscrowLockReceipt> Verify { get; set; } =
        id => new(true, id, 100m, "ZAR", DateTime.UtcNow.AddHours(1), "Locked", null);
    public Func<string, string, EscrowReleaseReceipt> Release { get; set; } =
        (id, _) => new(true, "STL-1", 100m, "ZAR", DateTime.UtcNow, null);
    public bool RollbackResult { get; set; } = true;
    public List<string> Rollbacks { get; } = new();
    public List<string> ReleaseHashes { get; } = new();
    public int LockCalls { get; private set; }

    public Task<EscrowLockReceipt> LockAsync(CrossingEscrowRequest request, TimeSpan duration, CancellationToken ct = default)
    { LockCalls++; return Task.FromResult(Lock(request)); }
    public Task<EscrowLockReceipt> VerifyAsync(string lockId, string correlationId, CancellationToken ct = default) =>
        Task.FromResult(Verify(lockId));
    public Task<EscrowReleaseReceipt> ReleaseAsync(string lockId, string hash, string correlationId, CancellationToken ct = default)
    { ReleaseHashes.Add(hash); return Task.FromResult(Release(lockId, hash)); }
    public Task<bool> RollbackAsync(string lockId, string reason, string correlationId, CancellationToken ct = default)
    { Rollbacks.Add(lockId); return Task.FromResult(RollbackResult); }
}

public class CrossingEscrowGateTests
{
    private static CrossingEscrowRequest Req(string id = "KORE-1", decimal amount = 100m) =>
        new(id, amount, "ZAR", "SRC-ACC", "BEN-ACC", "corr-1");

    private static (CrossingEscrowGate Gate, FakeEscrowClient Client) NewGate()
    {
        var client = new FakeEscrowClient();
        return (new CrossingEscrowGate(client, new CrossingEscrowEvidenceStore(), NullLogger<CrossingEscrowGate>.Instance), client);
    }

    [Fact]
    public async Task UnconfiguredAtomicSettlementClient_DeniesLock()
    {
        var gate = new CrossingEscrowGate(
            new AtomicSettlementEscrowClient(new HttpClient(new ThrowingHandler()), new ConfigurationBuilder().Build()),
            new CrossingEscrowEvidenceStore(), NullLogger<CrossingEscrowGate>.Instance);
        var d = await gate.LockBeforeSubmissionAsync(Req());
        Assert.False(d.Allowed);
        Assert.Contains("not configured", d.Error);
    }

    [Fact]
    public async Task RefusedLock_Denies()
    {
        var (gate, client) = NewGate();
        client.Lock = r => new(false, "", 0, "", default, "NotConfigured", "Fail closed");
        var d = await gate.LockBeforeSubmissionAsync(Req());
        Assert.False(d.Allowed);
        Assert.False(gate.HasSettlementEvidence("KORE-1"));
    }

    [Fact]
    public async Task LockThatDoesNotHoldTheAmount_IsDeniedAndRolledBack()
    {
        var (gate, client) = NewGate();
        client.Verify = id => new(true, id, 99m, "ZAR", DateTime.UtcNow.AddHours(1), "Locked", null);
        var d = await gate.LockBeforeSubmissionAsync(Req());
        Assert.False(d.Allowed);
        Assert.Equal(new[] { "LOCK-1" }, client.Rollbacks);
    }

    [Fact]
    public async Task ExpiredOrInvalidLock_IsDenied()
    {
        var (gate, client) = NewGate();
        client.Verify = id => new(true, id, 100m, "ZAR", DateTime.UtcNow.AddMinutes(-1), "Locked", null);
        Assert.False((await gate.LockBeforeSubmissionAsync(Req())).Allowed);

        client.Verify = id => new(false, id, 100m, "ZAR", DateTime.UtcNow.AddHours(1), "Released", null);
        Assert.False((await gate.LockBeforeSubmissionAsync(Req("KORE-2"))).Allowed);
    }

    [Fact]
    public async Task ClientFailure_Denies()
    {
        var (gate, client) = NewGate();
        client.Lock = _ => throw new HttpRequestException("down");
        var d = await gate.LockBeforeSubmissionAsync(Req());
        Assert.False(d.Allowed);
        Assert.Contains("unavailable", d.Error);
    }

    [Fact]
    public async Task SecondLockForSameCrossing_IsDenied()
    {
        var (gate, client) = NewGate();
        Assert.True((await gate.LockBeforeSubmissionAsync(Req())).Allowed);
        Assert.False((await gate.LockBeforeSubmissionAsync(Req())).Allowed);
        Assert.Equal(1, client.LockCalls);
    }

    [Fact]
    public async Task Release_RequiresLockRailReferenceAndMatchingSettlement()
    {
        var (gate, client) = NewGate();
        Assert.False((await gate.ReleaseForSettlementAsync("KORE-1", "RAIL-1", "c")).Allowed); // no lock

        Assert.True((await gate.LockBeforeSubmissionAsync(Req())).Allowed);
        Assert.False((await gate.ReleaseForSettlementAsync("KORE-1", null, "c")).Allowed);   // no rail ref

        client.Release = (_, _) => new(true, "STL-1", 50m, "ZAR", DateTime.UtcNow, null);
        Assert.False((await gate.ReleaseForSettlementAsync("KORE-1", "RAIL-1", "c")).Allowed); // amount mismatch

        client.Release = (_, _) => new(false, null, 0, "", default, "Not configured. Fail closed.");
        Assert.False((await gate.ReleaseForSettlementAsync("KORE-1", "RAIL-1", "c")).Allowed); // refused
        Assert.False(gate.HasSettlementEvidence("KORE-1"));
    }

    [Fact]
    public async Task Release_HappyPathRecordsEvidenceAndIsIdempotent()
    {
        var (gate, client) = NewGate();
        await gate.LockBeforeSubmissionAsync(Req());
        var d = await gate.ReleaseForSettlementAsync("KORE-1", "RAIL-1", "c");
        Assert.True(d.Allowed);
        Assert.Equal("STL-1", d.Release!.SettlementId);
        Assert.Equal(CrossingEscrowGate.ReleaseEvidenceHash("KORE-1", "LOCK-1", "RAIL-1"), client.ReleaseHashes.Single());
        Assert.True(gate.HasSettlementEvidence("KORE-1"));

        Assert.True((await gate.ReleaseForSettlementAsync("KORE-1", "RAIL-1", "c")).Allowed);
        Assert.Single(client.ReleaseHashes);
        Assert.False((await gate.ReleaseForSettlementAsync("KORE-1", "RAIL-OTHER", "c")).Allowed);
        Assert.False(await gate.AbortAsync("KORE-1", "late failure", "c"));
    }

    [Fact]
    public async Task Abort_RollsBackLockOnlyWhenEscrowConfirms()
    {
        var (gate, client) = NewGate();
        await gate.LockBeforeSubmissionAsync(Req());
        client.RollbackResult = false;
        Assert.False(await gate.AbortAsync("KORE-1", "rejected", "c"));
        Assert.False((await gate.LockBeforeSubmissionAsync(Req())).Allowed); // lock retained

        client.RollbackResult = true;
        Assert.True(await gate.AbortAsync("KORE-1", "rejected", "c"));
        Assert.True((await gate.LockBeforeSubmissionAsync(Req())).Allowed);
    }

    [Theory]
    [InlineData(PasaRailCallbackType.SETTLED)]
    [InlineData(PasaRailCallbackType.NODE_DESK_CROSSED)]
    [InlineData(PasaRailCallbackType.COMPLETED)]
    public async Task Policy_RefusesTerminalCallbacksWithoutEscrowEvidence(PasaRailCallbackType type)
    {
        var (gate, _) = NewGate();
        var result = await PasaCrossingEscrowPolicy.ApplyCallbackAsync(gate,
            new PasaRailCallback { KoreId = "KORE-1", RailReference = "RAIL-1", CallbackType = type });
        Assert.NotNull(result);
        Assert.False(result!.Success);
        Assert.False(result.NodeDeskCrossed);
        Assert.NotEqual(PasaRailCrossingStatusEnum.COMPLETED, result.NewStatus);
    }

    [Fact]
    public async Task Policy_AllowsSettledThenCompletedWithEscrowEvidence()
    {
        var (gate, _) = NewGate();
        await gate.LockBeforeSubmissionAsync(Req());
        Assert.NotNull(await PasaCrossingEscrowPolicy.ApplyCallbackAsync(gate,
            new PasaRailCallback { KoreId = "KORE-1", RailReference = "RAIL-1", CallbackType = PasaRailCallbackType.COMPLETED }));
        Assert.Null(await PasaCrossingEscrowPolicy.ApplyCallbackAsync(gate,
            new PasaRailCallback { KoreId = "KORE-1", RailReference = "RAIL-1", CallbackType = PasaRailCallbackType.SETTLED }));
        Assert.Null(await PasaCrossingEscrowPolicy.ApplyCallbackAsync(gate,
            new PasaRailCallback { KoreId = "KORE-1", RailReference = "RAIL-1", CallbackType = PasaRailCallbackType.COMPLETED }));
    }

    [Fact]
    public async Task Policy_RejectedCallbackRollsBackLock()
    {
        var (gate, client) = NewGate();
        await gate.LockBeforeSubmissionAsync(Req());
        Assert.Null(await PasaCrossingEscrowPolicy.ApplyCallbackAsync(gate,
            new PasaRailCallback { KoreId = "KORE-1", CallbackType = PasaRailCallbackType.REJECTED }));
        Assert.Equal(new[] { "LOCK-1" }, client.Rollbacks);
    }

    [Fact]
    public async Task AtomicSettlementClient_CallsEscrowEndpointsAndTreatsHttpErrorsAsRefusal()
    {
        var handler = new RecordingHandler();
        var config = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?> { ["AtomicSettlement:BaseUrl"] = "http://atomic.test/" })
            .Build();
        var client = new AtomicSettlementEscrowClient(new HttpClient(handler), config);

        handler.Respond = _ => Json("{\"success\":true,\"lockId\":\"L-9\",\"expiresAt\":\"2099-01-01T00:00:00Z\",\"status\":\"Locked\"}");
        var locked = await client.LockAsync(Req(), TimeSpan.FromHours(1));
        Assert.True(locked.Success);
        Assert.Equal("L-9", locked.LockId);
        Assert.Equal("http://atomic.test/api/v1/atomic/escrow/lock", handler.Requests.Last().RequestUri!.ToString());

        handler.Respond = _ => new HttpResponseMessage(HttpStatusCode.InternalServerError);
        Assert.False((await client.VerifyAsync("L-9", "c")).Success);
        Assert.False((await client.ReleaseAsync("L-9", "h", "c")).Success);
        Assert.False(await client.RollbackAsync("L-9", "r", "c"));
        Assert.Equal("http://atomic.test/api/v1/atomic/escrow/L-9/rollback", handler.Requests.Last().RequestUri!.ToString());

        handler.Respond = _ => Json("not json");
        Assert.False((await client.ReleaseAsync("L-9", "h", "c")).Success);
    }

    private static HttpResponseMessage Json(string body) =>
        new(HttpStatusCode.OK) { Content = new StringContent(body, Encoding.UTF8, "application/json") };

    private sealed class RecordingHandler : HttpMessageHandler
    {
        public Func<HttpRequestMessage, HttpResponseMessage> Respond { get; set; } = _ => new(HttpStatusCode.OK);
        public List<HttpRequestMessage> Requests { get; } = new();
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken ct)
        { Requests.Add(request); return Task.FromResult(Respond(request)); }
    }

    private sealed class ThrowingHandler : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken ct) =>
            throw new InvalidOperationException("no HTTP call expected");
    }
}
