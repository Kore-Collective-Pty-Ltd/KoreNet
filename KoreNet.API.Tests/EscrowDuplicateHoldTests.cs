using System.Security.Claims;
using KoreNet.API.Data;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Http;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;
using EscrowSettlementEntity = global::Fabric.Data.Data.Models.EscrowSettlementEntity;
using FabricDbContext = global::Fabric.Data.Data.FabricDbContext;
using IAuditTrail = global::Common.Fabric.Audit.IAuditTrail;

namespace KoreNet.API.Tests;

public sealed class EscrowDuplicateHoldTests : IDisposable
{
    private const string Held = "Possible duplicate escrow";
    private readonly string _roster = Path.GetTempFileName();
    private readonly Mock<IAuditTrail> _audit = new();
    private readonly KoreNetDbContext _db = new(new DbContextOptionsBuilder<KoreNetDbContext>()
        .UseInMemoryDatabase(Guid.NewGuid().ToString("N")).Options);
    private readonly FabricDbContext _fabric = new(new DbContextOptionsBuilder<FabricDbContext>()
        .UseInMemoryDatabase(Guid.NewGuid().ToString("N")).Options);

    public EscrowDuplicateHoldTests() => File.WriteAllText(_roster,
        """{"signers":[{"signerId":"owner@example.test","role":"owner"},{"signerId":"treasury@example.test","role":"treasury"}]}""");

    public void Dispose()
    {
        File.Delete(_roster);
        _db.Dispose();
        _fabric.Dispose();
    }

    [Theory]
    [InlineData("owner@example.test", false)]
    [InlineData("treasury@example.test", true)]
    [InlineData(null, true)]
    public async Task DispatchIsRefusedUnlessTheOwnerConfirms(string? caller, bool confirm)
    {
        await SeedAsync(twinStatus: "SETTLED");

        var error = await Assert.ThrowsAsync<InvalidOperationException>(() =>
            Service(caller).DispatchBankLegAsync("open", default, confirm));

        Assert.StartsWith(Held, error.Message);
        VerifyAudit("EscrowDuplicateHoldRefused", Times.Once());
    }

    [Fact]
    public async Task OwnerConfirmationLiftsTheHoldAndIsAudited()
    {
        await SeedAsync(twinStatus: "SETTLED");

        // The fixture has no bank connector, so dispatch still fails after the hold.
        var error = await Record.ExceptionAsync(() =>
            Service("owner@example.test").DispatchBankLegAsync("open", default, true));

        Assert.False(error?.Message.StartsWith(Held) ?? false);
        VerifyAudit("EscrowDuplicateReviewConfirmed", Times.Once());
    }

    [Fact]
    public async Task RolledBackTwinDoesNotHoldTheSurvivor()
    {
        await SeedAsync(twinStatus: "ROLLED_BACK");

        var error = await Record.ExceptionAsync(() =>
            Service("owner@example.test").DispatchBankLegAsync("open"));

        Assert.False(error?.Message.StartsWith(Held) ?? false);
        VerifyAudit("EscrowDuplicateHoldRefused", Times.Never());
    }

    [Fact]
    public async Task OwnerBulkReleaseSkipsAFlaggedEscrowWithoutSigningIt()
    {
        await SeedAsync(twinStatus: "RELEASED_PENDING_CREDIT");

        var result = await Service("owner@example.test").ExecuteOwnerReleaseAllAsync(null, "Owner");

        var item = Assert.Single(result.Items);
        Assert.False(item.Success);
        Assert.False(item.Dispatched);
        Assert.StartsWith(Held, item.Error);
        var stored = await _db.EscrowSettlements.AsNoTracking().SingleAsync(e => e.EscrowId == "open");
        Assert.True(string.IsNullOrEmpty(stored.TreasurySignature));
        Assert.True(string.IsNullOrEmpty(stored.LegalSignature));
    }

    private void VerifyAudit(string action, Times times) =>
        _audit.Verify(a => a.LogAsync(action, It.IsAny<object>()), times);

    private async Task SeedAsync(string twinStatus)
    {
        var now = DateTime.UtcNow.AddMinutes(-10);
        EscrowSettlementEntity Row(string id, string status, int seconds) => new()
        {
            EscrowId = id,
            Uetr = "test-uetr-" + id,
            Amount = 100m,
            Currency = "AED",
            BeneficiaryBankName = "Test Bank",
            BeneficiaryAccountNumber = "00001234",
            BeneficiaryRoutingNumber = "TEST01",
            InitiatedAt = now.AddSeconds(seconds),
            CreatedAt = now.AddSeconds(seconds),
            FinalStatus = status
        };
        _db.EscrowSettlements.AddRange(
            Row("open", "INITIATED_AWAITING_BANK_CONFIRMATION", 0), Row("twin", twinStatus, 40));
        await _db.SaveChangesAsync();
    }

    private EscrowSettlementService Service(string? caller)
    {
        var user = caller is null
            ? new ClaimsPrincipal(new ClaimsIdentity())
            : new ClaimsPrincipal(new ClaimsIdentity(new[] { new Claim("email", caller) }, "test"));
        var accessor = Mock.Of<IHttpContextAccessor>(a => a.HttpContext == new DefaultHttpContext { User = user });
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(
            new Dictionary<string, string?> { [EscrowSignerRoster.ConfigKey] = _roster }).Build();
        return new EscrowSettlementService(
            logger: NullLogger<EscrowSettlementService>.Instance, auditTrail: _audit.Object,
            escrowService: null!, settlementService: null!, koreIdService: null!, lickKeyService: null!,
            complianceEngine: null!, pdfService: null!, swiftService: null!, notificationService: null!,
            atomicSettlementService: null!, koreChainEscrow: null!, h2hOrchestration: null!,
            eventPublisher: null!, httpClientFactory: Mock.Of<IHttpClientFactory>(), configuration: configuration,
            dbContext: _db, fabricContext: _fabric, httpContextAccessor: accessor);
    }
}
