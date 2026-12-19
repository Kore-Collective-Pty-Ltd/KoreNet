using System.Net;
using System.Text;
using Common.Fabric.SettlementTruth;
using KoreNet.API.Infrastructure;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.API.Tests;

public class PasaRailEscrowWiringTests
{
    private sealed class FakeEscrow : ICrossingEscrowClient
    {
        public bool GrantLock { get; set; } = true;
        public List<string> Rollbacks { get; } = new();
        public int Releases { get; private set; }
        public Task<EscrowLockReceipt> LockAsync(CrossingEscrowRequest r, TimeSpan d, CancellationToken ct = default) =>
            Task.FromResult(GrantLock
                ? new EscrowLockReceipt(true, "LOCK-7", 0, r.Currency, DateTime.UtcNow.AddHours(1), "Locked", null)
                : new EscrowLockReceipt(false, null, 0, "", default, "NotConfigured", "Fail closed"));
        public Task<EscrowLockReceipt> VerifyAsync(string id, string c, CancellationToken ct = default) =>
            Task.FromResult(new EscrowLockReceipt(true, id, 250m, "ZAR", DateTime.UtcNow.AddHours(1), "Locked", null));
        public Task<EscrowReleaseReceipt> ReleaseAsync(string id, string h, string c, CancellationToken ct = default)
        { Releases++; return Task.FromResult(new EscrowReleaseReceipt(true, "STL-7", 250m, "ZAR", DateTime.UtcNow, null)); }
        public Task<bool> RollbackAsync(string id, string reason, string c, CancellationToken ct = default)
        { Rollbacks.Add(id); return Task.FromResult(true); }
    }

    private sealed class GatewayHandler : HttpMessageHandler
    {
        public HttpStatusCode Status { get; set; } = HttpStatusCode.OK;
        public List<string> Bodies { get; } = new();
        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken ct)
        {
            Bodies.Add(request.Content is null ? "" : await request.Content.ReadAsStringAsync(ct));
            return new HttpResponseMessage(Status)
            { Content = new StringContent("{\"railReference\":\"RTC-REF-1\"}", Encoding.UTF8, "application/json") };
        }
    }

    private static (PasaRailExecutionServiceHost Host, FakeEscrow Escrow, GatewayHandler Gateway) NewHost()
    {
        var escrow = new FakeEscrow();
        var gateway = new GatewayHandler();
        var config = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?> { ["PasaRails:RTC:GatewayUrl"] = "http://rtc.test/submit" })
            .Build();
        var gate = new CrossingEscrowGate(escrow, new CrossingEscrowEvidenceStore(), NullLogger<CrossingEscrowGate>.Instance);
        return (new PasaRailExecutionServiceHost(new HttpClient(gateway), config,
            NullLogger<PasaRailExecutionServiceHost>.Instance, gate), escrow, gateway);
    }

    private static PasaRailCrossingRequest Request(string koreId = "KORE-ESC-1") => new()
    {
        KoreId = koreId, Uetr = "uetr-1", Rail = PasaRail.RTC, Amount = 250m, Currency = "ZAR",
        SourceBank = "SRC", SourceAccount = "111", BeneficiaryBank = "BEN", BeneficiaryAccount = "222", BeneficiaryName = "Ben"
    };

    [Fact]
    public async Task NoEscrowLock_NoRailSubmission()
    {
        var (host, escrow, gateway) = NewHost();
        escrow.GrantLock = false;
        var result = await host.ExecuteRailCrossingAsync(Request());
        Assert.False(result.Success);
        Assert.Equal(PasaRailCrossingStatusEnum.FAILED, result.Status);
        Assert.Contains("Escrow lock required", result.ErrorMessage);
        Assert.Empty(gateway.Bodies);
    }

    [Fact]
    public async Task EscrowLock_IsCarriedToRailAndSubmissionIsNotSettlement()
    {
        var (host, _, gateway) = NewHost();
        var result = await host.ExecuteRailCrossingAsync(Request());
        Assert.True(result.Success);
        Assert.Equal(PasaRailCrossingStatusEnum.SUBMITTED_TO_RAIL, result.Status);
        Assert.Contains("\"escrowLockId\":\"LOCK-7\"", gateway.Bodies.Single());
    }

    [Fact]
    public async Task GatewayRejection_RollsBackEscrowLock()
    {
        var (host, escrow, gateway) = NewHost();
        gateway.Status = HttpStatusCode.BadRequest;
        var result = await host.ExecuteRailCrossingAsync(Request());
        Assert.False(result.Success);
        Assert.Equal(new[] { "LOCK-7" }, escrow.Rollbacks);
    }

    [Fact]
    public async Task Callbacks_CannotCompleteWithoutEscrowRelease()
    {
        var (host, escrow, _) = NewHost();
        var unlocked = await host.HandleRailCallbackAsync(new PasaRailCallback
        { KoreId = "KORE-NONE", RailReference = "R", CallbackType = PasaRailCallbackType.SETTLED });
        Assert.False(unlocked.Success);
        Assert.False(unlocked.NodeDeskCrossed);

        await host.ExecuteRailCrossingAsync(Request());
        var early = await host.HandleRailCallbackAsync(new PasaRailCallback
        { KoreId = "KORE-ESC-1", RailReference = "RTC-REF-1", CallbackType = PasaRailCallbackType.COMPLETED });
        Assert.False(early.Success);
        Assert.NotEqual(PasaRailCrossingStatusEnum.COMPLETED, early.NewStatus);

        var settled = await host.HandleRailCallbackAsync(new PasaRailCallback
        { KoreId = "KORE-ESC-1", RailReference = "RTC-REF-1", CallbackType = PasaRailCallbackType.SETTLED });
        Assert.True(settled.Success);
        Assert.Equal(1, escrow.Releases);

        var completed = await host.HandleRailCallbackAsync(new PasaRailCallback
        { KoreId = "KORE-ESC-1", RailReference = "RTC-REF-1", CallbackType = PasaRailCallbackType.COMPLETED });
        Assert.True(completed.Success);
        Assert.Equal(PasaRailCrossingStatusEnum.COMPLETED, completed.NewStatus);
    }
}
