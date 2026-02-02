using FluentAssertions;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Sentinel.LedgerFinality.Data;
using Sentinel.LedgerFinality.Entities;
using Sentinel.LedgerFinality.Enums;
using Sentinel.LedgerFinality.Services;
using Xunit;
using System.Security.Cryptography;

namespace Sentinel.LedgerFinality.Tests.Services;

public class RegulatorBundleServiceTests : IDisposable
{
    private readonly LedgerFinalityDbContext _dbContext;
    private readonly ILickSignatureService _lickService;
    private readonly ILedgerStateMachineService _stateMachineService;
    private readonly IRegulatorBundleService _service;
    private readonly ILoggerFactory _loggerFactory;
    private readonly IConfiguration _configuration;

    public RegulatorBundleServiceTests()
    {
        var options = new DbContextOptionsBuilder<LedgerFinalityDbContext>()
            .UseInMemoryDatabase(databaseName: $"LedgerFinality_RegulatorBundle_{new Guid(RandomNumberGenerator.GetBytes(16))}")
            .Options;

        _dbContext = new LedgerFinalityDbContext(options);
        _dbContext.Database.EnsureCreated();

        _loggerFactory = LoggerFactory.Create(builder => builder.AddConsole());
        _configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["Lick:MasterSecret"] = "test-master-secret-for-unit-tests-only"
            })
            .Build();
        _lickService = new LickSignatureService(_configuration, _loggerFactory.CreateLogger<LickSignatureService>());
        _stateMachineService = new LedgerStateMachineService(
            _dbContext,
            _lickService,
            _loggerFactory.CreateLogger<LedgerStateMachineService>());
        _service = new RegulatorBundleService(
            _dbContext,
            _lickService,
            _loggerFactory.CreateLogger<RegulatorBundleService>());
    }

    public void Dispose()
    {
        _dbContext.Database.EnsureDeleted();
        _dbContext.Dispose();
        _loggerFactory.Dispose();
    }

    [Fact]
    public async Task GenerateBundleAsync_ShouldCreateCompleteBundleWithAllSections()
    {
        var transaction = await CreateSettledTransaction();

        var bundle = await _service.GenerateBundleAsync(transaction.Id);

        bundle.Should().NotBeNull();
        bundle.TransactionId.Should().Be(transaction.Id);
        bundle.Status.Should().Be(RegulatorBundleStatus.READY);
        bundle.BundleReference.Should().StartWith("REB-");
        bundle.TransactionTimelineJson.Should().NotBeNullOrEmpty();
        bundle.SettlementProofJson.Should().NotBeNullOrEmpty();
        bundle.BankAcknowledgementsJson.Should().NotBeNullOrEmpty();
        bundle.MissingLedgerStepJson.Should().NotBeNullOrEmpty();
        bundle.CanonicalJson.Should().NotBeNullOrEmpty();
        bundle.SignedPdfBase64.Should().NotBeNullOrEmpty();
    }

    [Fact]
    public async Task GenerateBundleAsync_ShouldSetCorrectRegulatorForUSD()
    {
        var transaction = await CreateSettledTransaction("USD");

        var bundle = await _service.GenerateBundleAsync(transaction.Id);

        bundle.RegulatorCode.Should().NotBeNullOrEmpty();
    }

    [Fact]
    public async Task GenerateBundleAsync_ShouldSetCorrectRegulatorForGBP()
    {
        var transaction = await CreateSettledTransaction("GBP");

        var bundle = await _service.GenerateBundleAsync(transaction.Id);

        bundle.RegulatorCode.Should().Be("FCA");
    }

    [Fact]
    public async Task GenerateBundleAsync_ShouldGenerateLegalFraming()
    {
        var transaction = await CreateSettledTransaction();

        var bundle = await _service.GenerateBundleAsync(transaction.Id);

        bundle.LegalFraming.Should().NotBeNullOrEmpty();
        bundle.LegalFraming.Should().Contain("LEGAL FRAMING");
        bundle.LegalFraming.Should().Contain("Funds settled; posting withheld without justification");
    }

    [Fact]
    public async Task GenerateBundleAsync_ShouldComputeBundleHash()
    {
        var transaction = await CreateSettledTransaction();

        var bundle = await _service.GenerateBundleAsync(transaction.Id);

        bundle.BundleHash.Should().NotBeNullOrEmpty();
        bundle.PdfHash.Should().NotBeNullOrEmpty();
    }

    [Fact]
    public async Task GenerateBundleAsync_ShouldGenerateLickSignature()
    {
        var transaction = await CreateSettledTransaction();

        var bundle = await _service.GenerateBundleAsync(transaction.Id);

        bundle.LickSignature.Should().NotBeNullOrEmpty();
    }

    [Fact]
    public async Task SubmitBundleAsync_ShouldUpdateStatusToSubmitted()
    {
        var transaction = await CreateSettledTransaction();
        var bundle = await _service.GenerateBundleAsync(transaction.Id);

        var result = await _service.SubmitBundleAsync(bundle.Id);

        result.Status.Should().Be(RegulatorBundleStatus.SUBMITTED);
        result.SubmittedAt.Should().NotBeNull();
        result.SubmissionReference.Should().NotBeNullOrEmpty();
        result.AutoSubmissionAttempted.Should().BeTrue();
    }

    [Fact]
    public async Task SubmitBundleAsync_ShouldThrowForNonReadyBundle()
    {
        var transaction = await CreateSettledTransaction();
        var bundle = await _service.GenerateBundleAsync(transaction.Id);
        bundle.Status = RegulatorBundleStatus.COMPILING;
        await _dbContext.SaveChangesAsync();

        var act = async () => await _service.SubmitBundleAsync(bundle.Id);

        await act.Should().ThrowAsync<InvalidOperationException>()
            .WithMessage("*not ready for submission*");
    }

    [Fact]
    public async Task GetBundleAsync_ShouldReturnBundleWithTransaction()
    {
        var transaction = await CreateSettledTransaction();
        var bundle = await _service.GenerateBundleAsync(transaction.Id);

        var result = await _service.GetBundleAsync(bundle.Id);

        result.Should().NotBeNull();
        result!.Transaction.Should().NotBeNull();
        result.Transaction!.Id.Should().Be(transaction.Id);
    }

    [Fact]
    public async Task GetPendingBundlesAsync_ShouldReturnOnlyReadyBundles()
    {
        var transaction1 = await CreateSettledTransaction();
        var transaction2 = await CreateSettledTransaction();

        var bundle1 = await _service.GenerateBundleAsync(transaction1.Id);
        var bundle2 = await _service.GenerateBundleAsync(transaction2.Id);
        await _service.SubmitBundleAsync(bundle2.Id);

        var pending = await _service.GetPendingBundlesAsync();

        pending.Should().ContainSingle();
        pending.First().Id.Should().Be(bundle1.Id);
    }

    [Fact]
    public async Task GetBundlesForTransactionAsync_ShouldReturnAllBundlesForTransaction()
    {
        var transaction = await CreateSettledTransaction();

        await _service.GenerateBundleAsync(transaction.Id);
        await _service.GenerateBundleAsync(transaction.Id);

        var bundles = await _service.GetBundlesForTransactionAsync(transaction.Id);

        bundles.Should().HaveCount(2);
    }

    [Fact]
    public async Task GenerateBundleAsync_ShouldIncludeTransactionTimeline()
    {
        var transaction = await CreateSettledTransaction();

        var bundle = await _service.GenerateBundleAsync(transaction.Id);

        bundle.TransactionTimelineJson.Should().Contain("STATE_TRANSITION");
        bundle.TransactionTimelineJson.Should().Contain("INITIATED");
    }

    [Fact]
    public async Task GenerateBundleAsync_ShouldIncludeSettlementProof()
    {
        var transaction = await CreateSettledTransaction();

        var bundle = await _service.GenerateBundleAsync(transaction.Id);

        bundle.SettlementProofJson.Should().Contain(transaction.KoreId);
        bundle.SettlementProofJson.Should().Contain("SWIFT");
    }

    [Fact]
    public async Task GenerateBundleAsync_ShouldIncludeMissingLedgerStep()
    {
        var transaction = await CreateSettledTransaction();

        var bundle = await _service.GenerateBundleAsync(transaction.Id);

        bundle.MissingLedgerStepJson.Should().Contain("CurrentState");
        bundle.MissingLedgerStepJson.Should().Contain("ExpectedState");
    }

    [Fact]
    public async Task GenerateBundleAsync_ShouldSetCompilationCompletedAt()
    {
        var transaction = await CreateSettledTransaction();

        var bundle = await _service.GenerateBundleAsync(transaction.Id);

        bundle.CompilationCompletedAt.Should().NotBeNull();
        bundle.CompilationCompletedAt.Should().BeCloseTo(DateTime.UtcNow, TimeSpan.FromMinutes(1));
    }

    [Fact]
    public async Task GenerateBundleAsync_ShouldSetAutoSubmissionHookUrl()
    {
        var transaction = await CreateSettledTransaction();

        var bundle = await _service.GenerateBundleAsync(transaction.Id);

        bundle.AutoSubmissionHookUrl.Should().NotBeNullOrEmpty();
    }

    private async Task<LedgerFinalityTransaction> CreateTestTransaction(string currency = "USD")
    {
        return await _stateMachineService.CreateTransactionAsync(new CreateTransactionRequest
        {
            KoreId = $"KORE-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
            Uetr = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
            Imad = $"IMAD-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
            Omad = $"OMAD-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
            AmountMinorUnits = 100000,
            Currency = currency,
            SenderBankCode = "SENDER001",
            ReceiverBankCode = "RECEIVER001",
            Corridor = "US-EU",
            AccountType = "TREASURY",
            RailType = "SWIFT"
        });
    }

    private async Task<LedgerFinalityTransaction> CreateSettledTransaction(string currency = "USD")
    {
        var transaction = await CreateTestTransaction(currency);
        await _stateMachineService.TransitionStateAsync(transaction.Id, LedgerState.ACKNOWLEDGED,
            new StateTransitionEvidence { EvidenceType = "ACK", TriggerEvidence = "Test" });
        return await _stateMachineService.TransitionStateAsync(transaction.Id, LedgerState.SETTLED,
            new StateTransitionEvidence { EvidenceType = "SETTLEMENT", TriggerEvidence = "Test" });
    }
}
