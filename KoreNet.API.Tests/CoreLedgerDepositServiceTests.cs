using Common.Fabric.Audit;
using Common.Fabric.Services.TreasuryTransfer;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using KoreNet.API.Controllers;
using KoreNet.API.Services;
using KoreNet.API.Services.CoreLedger;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class CoreLedgerDepositServiceTests
{
    private static FabricDbContext CreateDatabase() =>
        new(new DbContextOptionsBuilder<FabricDbContext>()
            .UseInMemoryDatabase(Guid.NewGuid().ToString("N"))
            .Options);

    private static (CoreLedgerDepositService Service, Mock<IWorkflowEngineService> Workflow) CreateService(FabricDbContext context)
    {
        var workflow = new Mock<IWorkflowEngineService>();
        workflow.Setup(w => w.StartWorkflowAsync(It.IsAny<WorkflowEngineDefinition>())).ReturnsAsync("WF-TEST-1");
        return (new CoreLedgerDepositService(context, workflow.Object, NullLogger<CoreLedgerDepositService>.Instance), workflow);
    }

    private static CreateDepositRequest Request(decimal amount = 1_000m, string? reference = "REF-1") => new()
    {
        BankId = "CITIUS33",
        BankSwift = "CITIUS33",
        Amount = amount,
        Currency = "usd",
        DepositType = "NOSTRO",
        Reference = reference,
    };

    [Fact]
    public async Task CreateAsync_RecordsUnverifiedDepositWithEventsAndWorkflow()
    {
        await using var context = CreateDatabase();
        var (service, workflow) = CreateService(context);

        var result = await service.CreateAsync(Request(), "operator-1", "corr-1");

        Assert.True(result.Accepted);
        Assert.Equal(CoreLedgerDeposits.StatusAwaitingBankEvidence, result.Status);
        Assert.Equal(CoreLedgerDeposits.EvidenceUnverified, result.EvidenceState);
        Assert.Equal("WF-TEST-1", result.WorkflowId);
        var row = await context.TreasuryTransfers.SingleAsync();
        Assert.Equal("USD", row.Currency);
        Assert.Null(row.MovementStatus);
        Assert.Null(row.Uetr);
        var steps = await context.TreasuryTransferEvents.Select(e => e.Step).ToListAsync();
        Assert.Equal(new[] { "LICK_VERIFIED", "LEDGER_RECORDED", "BPM_STARTED", "AWAITING_EVIDENCE", "VAULT_LINK" }.OrderBy(s => s), steps.OrderBy(s => s));
        workflow.Verify(w => w.StartWorkflowAsync(It.Is<WorkflowEngineDefinition>(d => d.WorkflowType == CoreLedgerDeposits.WorkflowType)), Times.Once);
    }

    [Fact]
    public async Task CreateAsync_SameReferenceIsIdempotent()
    {
        await using var context = CreateDatabase();
        var (service, _) = CreateService(context);

        var first = await service.CreateAsync(Request(), "operator-1", "corr-1");
        var replay = await service.CreateAsync(Request(), "operator-1", "corr-2");

        Assert.True(replay.AlreadyExists);
        Assert.Equal(first.TransferId, replay.TransferId);
        Assert.Single(context.TreasuryTransfers);
    }

    [Fact]
    public async Task CreateAsync_SameReferenceUsesDeterministicTransferId()
    {
        await using var first = CreateDatabase();
        await using var second = CreateDatabase();

        var a = await CreateService(first).Service.CreateAsync(Request(), "op", "c1");
        var b = await CreateService(second).Service.CreateAsync(Request(), "op", "c2");

        Assert.Equal(a.TransferId, b.TransferId);
    }

    [Fact]
    public async Task CreateAsync_ComplianceReviewIsAWaitStep()
    {
        await using var context = CreateDatabase();
        var (service, workflow) = CreateService(context);

        await service.CreateAsync(Request(), "op", "c1");

        workflow.Verify(w => w.StartWorkflowAsync(It.Is<WorkflowEngineDefinition>(d =>
            d.Steps.Single(s => s.StepName == "COMPLIANCE_REVIEW").StepType == "WAIT")), Times.Once);
    }

    private static Mock<IBankTreasuryConnectorFactory> BankAdapter(BankConnectorStatusResult status)
    {
        var connector = new Mock<IBankTreasuryConnector>();
        connector.SetupGet(c => c.BankIdentifier).Returns("CITI-NY");
        connector.SetupGet(c => c.BankBic).Returns("CITIUS33");
        connector.Setup(c => c.QueryStatusAsync(It.IsAny<string>(), It.IsAny<string?>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(status);
        var factory = new Mock<IBankTreasuryConnectorFactory>();
        factory.Setup(f => f.GetConnector("CITIUS33")).Returns(connector.Object);
        return factory;
    }

    private static CoreLedgerDepositService ServiceWithAdapter(FabricDbContext context, Mock<IBankTreasuryConnectorFactory> factory)
    {
        var workflow = new Mock<IWorkflowEngineService>();
        workflow.Setup(w => w.StartWorkflowAsync(It.IsAny<WorkflowEngineDefinition>())).ReturnsAsync("WF-1");
        return new CoreLedgerDepositService(context, workflow.Object, NullLogger<CoreLedgerDepositService>.Instance,
            bankConnectors: factory.Object);
    }

    [Fact]
    public async Task CreateAsync_MatchingBankConfirmationRecordsUetrPendingReconciliation()
    {
        await using var context = CreateDatabase();
        var factory = BankAdapter(new BankConnectorStatusResult
        {
            Success = true, IsCompleted = true, BankReference = "REF-1", UETR = "8a562c67-ca16-48ba-b074-65581be6f001", Status = "ACSC",
        });

        var result = await ServiceWithAdapter(context, factory).CreateAsync(Request(), "op", "c1");

        Assert.Equal(CoreLedgerDeposits.StatusBankConfirmedUnreconciled, result.Status);
        Assert.Equal(CoreLedgerDeposits.EvidenceUetrRecorded, result.EvidenceState);
        factory.Verify(f => f.GetConnector("CITIUS33"), Times.Once);
        Assert.Contains(context.TreasuryTransferEvents, e => e.Step == "BANK_CONFIRMED");
    }

    [Fact]
    public async Task CreateAsync_BankConfirmationForDifferentReferenceIsIgnored()
    {
        await using var context = CreateDatabase();
        var factory = BankAdapter(new BankConnectorStatusResult
        {
            Success = true, IsCompleted = true, BankReference = "OTHER-PAYMENT", UETR = "8a562c67-ca16-48ba-b074-65581be6f002",
        });

        var result = await ServiceWithAdapter(context, factory).CreateAsync(Request(), "op", "c1");

        Assert.Equal(CoreLedgerDeposits.StatusAwaitingBankEvidence, result.Status);
        Assert.Equal(CoreLedgerDeposits.EvidenceUnverified, result.EvidenceState);
    }

    [Fact]
    public async Task CreateAsync_PendingBankAdapterKeepsDepositAwaitingEvidence()
    {
        await using var context = CreateDatabase();
        var factory = BankAdapter(new BankConnectorStatusResult { Success = true, IsPending = true, Status = "MANUAL_CHECK_REQUIRED" });
        var service = ServiceWithAdapter(context, factory);

        var result = await service.CreateAsync(Request(), "op", "c1");
        var verified = await service.VerifyAsync(result.TransferId!, "c2");

        Assert.Equal(CoreLedgerDeposits.StatusAwaitingBankEvidence, verified!.Status);
        Assert.Equal(CoreLedgerDeposits.EvidenceUnverified, verified.EvidenceState);
        Assert.Contains(context.TreasuryTransferEvents, e => e.Step == "BANK_ADAPTER");
    }

    private static CoreLedgerVaultPairingResolver Pairings(params CoreLedgerVaultPairing[] pairings) =>
        new(() => pairings, NullLogger<CoreLedgerVaultPairingResolver>.Instance);

    [Fact]
    public void VaultResolver_PrefersBankOwnedPairingFile()
    {
        var resolver = Pairings(
            new CoreLedgerVaultPairing("CITIUS33_CORRIDOR", "USD", "CITIUS33", "CITIBANK-NY-VAULT-PAIRING-001", "CITIUS33", "citibank-ny-vault-pairing.yaml"),
            new CoreLedgerVaultPairing("CITIUS33_USD_CORRIDOR", "USD", "CITIUS33", null, null, "barclays-treasury-vault-pairing.yaml"));

        var link = resolver.Resolve("CITIUS33", "usd");

        Assert.Equal(CoreLedgerVaultLink.Linked, link.Status);
        Assert.Equal("CITIUS33_CORRIDOR", link.VaultId);
    }

    [Fact]
    public void VaultResolver_AmbiguousWithoutBankOwnedFileIsNotLinked()
    {
        var resolver = Pairings(
            new CoreLedgerVaultPairing("A_EUR", "EUR", "CITIUS33", null, null, "a.yaml"),
            new CoreLedgerVaultPairing("B_EUR", "EUR", "CITIUS33", null, null, "b.yaml"));

        var link = resolver.Resolve("CITIUS33", "EUR");

        Assert.Equal(CoreLedgerVaultLink.Ambiguous, link.Status);
        Assert.Null(link.VaultId);
        Assert.Equal(new[] { "A_EUR", "B_EUR" }, link.Candidates);
    }

    [Fact]
    public void VaultResolver_ReportsUnreadablePairingFiles()
    {
        var dir = Directory.CreateTempSubdirectory("cl-vaults-").FullName;
        try
        {
            File.WriteAllText(Path.Combine(dir, "broken-vault-pairing.yaml"), "vaults: [\n  - vault_id: X\n    : :");
            var errors = new List<string>();

            var pairings = CoreLedgerVaultPairingResolver.Load(dir, NullLogger.Instance, errors);

            Assert.Empty(pairings);
            Assert.Single(errors);
            Assert.StartsWith("broken-vault-pairing.yaml", errors[0]);
        }
        finally
        {
            Directory.Delete(dir, true);
        }
    }

    [Fact]
    public void VaultResolver_LoadsRepositoryCitiPairing()
    {
        var dir = Path.Combine(AppContext.BaseDirectory, "..", "..", "..", "..", "config", "vaults");
        if (!Directory.Exists(dir))
            return;
        var pairings = CoreLedgerVaultPairingResolver.Load(dir, NullLogger.Instance);
        var resolver = new CoreLedgerVaultPairingResolver(() => pairings, NullLogger<CoreLedgerVaultPairingResolver>.Instance);

        Assert.Equal("CITIUS33_CORRIDOR", resolver.Resolve("CITIUS33", "USD").VaultId);
    }

    [Fact]
    public async Task CreateAsync_RecordsReferenceOnlyVaultLinkWithoutVaultState()
    {
        await using var context = CreateDatabase();
        var workflow = new Mock<IWorkflowEngineService>();
        workflow.Setup(w => w.StartWorkflowAsync(It.IsAny<WorkflowEngineDefinition>())).ReturnsAsync("WF-1");
        var service = new CoreLedgerDepositService(context, workflow.Object, NullLogger<CoreLedgerDepositService>.Instance,
            vaultPairings: Pairings(new CoreLedgerVaultPairing("CITIUS33_CORRIDOR", "USD", "CITIUS33", "CITIBANK-NY-VAULT-PAIRING-001", "CITIUS33", "citi.yaml")));

        var result = await service.CreateAsync(Request(), "op", "c1");
        var view = await service.GetAsync(result.TransferId!);

        Assert.Equal("CITIUS33_CORRIDOR", view!.Parties!.Value.GetProperty("pairedVaultId").GetString());
        Assert.Equal(CoreLedgerDeposits.VaultLinkReferenceOnly, view.Parties.Value.GetProperty("vaultLinkMode").GetString());
        Assert.Contains(context.TreasuryTransferEvents, e => e.Step == "VAULT_LINK" && e.Success);
        Assert.Equal("CITIUS33", view.BankId);
    }

    [Theory]
    [InlineData(0, "USD", "Amount must be greater than zero.")]
    [InlineData(-5, "USD", "Amount must be greater than zero.")]
    [InlineData(10, "US", "Currency must be a 3-letter ISO 4217 code.")]
    [InlineData(10, null, "Currency must be a 3-letter ISO 4217 code.")]
    public async Task CreateAsync_RejectsInvalidRequestsWithoutWriting(int amount, string? currency, string error)
    {
        await using var context = CreateDatabase();
        var (service, _) = CreateService(context);
        var request = Request(amount);
        request.Currency = currency;

        var result = await service.CreateAsync(request, "operator-1", "corr-1");

        Assert.False(result.Accepted);
        Assert.Equal(error, result.Error);
        Assert.Empty(context.TreasuryTransfers);
        Assert.Empty(context.TreasuryTransferEvents);
    }

    [Fact]
    public async Task CreateAsync_WorkflowFailureStillRecordsLedgerEntryAndFailureEvent()
    {
        await using var context = CreateDatabase();
        var workflow = new Mock<IWorkflowEngineService>();
        workflow.Setup(w => w.StartWorkflowAsync(It.IsAny<WorkflowEngineDefinition>())).ThrowsAsync(new InvalidOperationException("redis down"));
        var service = new CoreLedgerDepositService(context, workflow.Object, NullLogger<CoreLedgerDepositService>.Instance);

        var result = await service.CreateAsync(Request(), "operator-1", "corr-1");

        Assert.True(result.Accepted);
        Assert.Null(result.WorkflowId);
        Assert.Contains(context.TreasuryTransferEvents, e => e.Step == "BPM_FAILED" && !e.Success);
    }

    [Fact]
    public async Task GetAndList_ReturnOnlyCoreLedgerDepositsWithTotals()
    {
        await using var context = CreateDatabase();
        var (service, _) = CreateService(context);
        var created = await service.CreateAsync(Request(1_000m, "REF-1"), "op", "c1");
        await service.CreateAsync(Request(500m, "REF-2"), "op", "c2");
        context.TreasuryTransfers.Add(new TreasuryTransfer
        {
            TransferId = "TX-OTHER", FromVaultId = "CITIUS33", ToRecipientCode = "R", Amount = 9m, Currency = "USD",
            TransferType = "standard", Status = TransferStatus.Pending,
        });
        await context.SaveChangesAsync();

        var view = await service.GetAsync(created.TransferId!);
        Assert.NotNull(view);
        Assert.Equal(5, view!.Events.Count);
        Assert.Null(await service.GetAsync("TX-OTHER"));

        var page = await service.ListAsync("CITIUS33", null, 1, 1);
        Assert.Equal(2, page.Total);
        Assert.Single(page.Items);
        var total = Assert.Single(page.Totals);
        Assert.Equal(1_500m, total.Amount);
        Assert.Equal(2, total.Count);
    }

    [Fact]
    public async Task CreateBulkAsync_EnforcesSizeLimit()
    {
        await using var context = CreateDatabase();
        var (service, _) = CreateService(context);
        var tooMany = Enumerable.Range(0, CoreLedgerDeposits.MaxBulk + 1).Select(i => Request(1m, $"R-{i}")).ToList();

        await Assert.ThrowsAsync<ArgumentException>(() => service.CreateBulkAsync(tooMany, "op", "c"));
        await Assert.ThrowsAsync<ArgumentException>(() => service.CreateBulkAsync(new List<CreateDepositRequest>(), "op", "c"));
        var results = await service.CreateBulkAsync(new[] { Request(1m, "A"), Request(0m, "B") }, "op", "c");
        Assert.Equal(new[] { true, false }, results.Select(r => r.Accepted));
    }

    [Fact]
    public async Task ClaimPendingTransfers_NeverClaimsCoreLedgerDeposits()
    {
        await using var context = CreateDatabase();
        context.TreasuryTransfers.Add(new TreasuryTransfer
        {
            TransferId = "CLDEP-LEGACY", FromVaultId = "CITIUS33", ToRecipientCode = CoreLedgerDeposits.Recipient,
            Amount = 10m, Currency = "USD", TransferType = CoreLedgerDeposits.TransferType,
            Status = "processing", MovementStatus = "PENDING",
        });
        await context.SaveChangesAsync();
        var transfers = new TreasuryTransferService(context, new Mock<IAuditTrail>().Object);

        var claimed = await transfers.ClaimPendingTransfersAsync(10, TimeSpan.FromMinutes(2));

        Assert.Empty(claimed);
    }
}
