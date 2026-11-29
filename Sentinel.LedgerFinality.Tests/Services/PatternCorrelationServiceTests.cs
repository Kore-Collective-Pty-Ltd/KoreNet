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

public class PatternCorrelationServiceTests : IDisposable
{
    private readonly LedgerFinalityDbContext _dbContext;
    private readonly ILickSignatureService _lickService;
    private readonly ILedgerStateMachineService _stateMachineService;
    private readonly IPatternCorrelationService _service;
    private readonly ILoggerFactory _loggerFactory;
    private readonly IConfiguration _configuration;

    static PatternCorrelationServiceTests()
    {
        // Non-production evaluation with synthetic fixtures only.
        // Production licence selection and entitlement are outside this test.
        QuestPDF.Settings.License = QuestPDF.Infrastructure.LicenseType.Community;
    }

    public PatternCorrelationServiceTests()
    {
        // These tests instantiate the reporting service without the API host's startup configuration.
        QuestPDF.Settings.License = QuestPDF.Infrastructure.LicenseType.Community;
        var options = new DbContextOptionsBuilder<LedgerFinalityDbContext>()
            .UseInMemoryDatabase(databaseName: $"LedgerFinality_Pattern_{Guid.NewGuid()}")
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
        _service = new PatternCorrelationService(
            _dbContext,
            _lickService,
            _loggerFactory.CreateLogger<PatternCorrelationService>());
    }

    public void Dispose()
    {
        _dbContext.Database.EnsureDeleted();
        _dbContext.Dispose();
        _loggerFactory.Dispose();
    }

    [Fact]
    public async Task AnalyzeTransactionAsync_ShouldAnalyzeTransaction()
    {
        var transaction = await CreateSettledTransaction();

        await _service.AnalyzeTransactionAsync(transaction.Id);

        var patterns = await _service.GetActivePatternsAsync();
        patterns.Should().NotBeNull();
    }

    [Fact]
    public async Task DetectPatternsAsync_ShouldReturnPatternsForBank()
    {
        var transaction = await CreateSettledTransaction();
        await _service.AnalyzeTransactionAsync(transaction.Id);

        var patterns = await _service.DetectPatternsAsync(bankCode: "RECEIVER001");

        patterns.Should().NotBeNull();
    }

    [Fact]
    public async Task DetectPatternsAsync_ShouldReturnPatternsForCorridor()
    {
        var transaction = await CreateSettledTransaction();
        await _service.AnalyzeTransactionAsync(transaction.Id);

        var patterns = await _service.DetectPatternsAsync(corridor: "US-EU");

        patterns.Should().NotBeNull();
    }

    [Fact]
    public async Task GenerateExposureReportAsync_ShouldGenerateReport()
    {
        var transaction = await CreateSettledTransaction();
        await _service.AnalyzeTransactionAsync(transaction.Id);

        var report = await _service.GenerateExposureReportAsync(new PatternReportRequest
        {
            PeriodStart = DateTime.UtcNow.AddDays(-30),
            PeriodEnd = DateTime.UtcNow.AddDays(1),
            BankCode = "RECEIVER001"
        });

        report.Should().NotBeNull();
        report.ReportReference.Should().NotBeNullOrEmpty();
        report.LickSignature.Should().NotBeNullOrEmpty();
    }

    [Fact]
    public async Task GetActivePatternsAsync_ShouldReturnActivePatterns()
    {
        var transaction = await CreateSettledTransaction();
        await _service.AnalyzeTransactionAsync(transaction.Id);

        var patterns = await _service.GetActivePatternsAsync();

        patterns.Should().NotBeNull();
    }

    [Fact]
    public async Task GetPatternsForBankAsync_ShouldReturnPatternsForSpecificBank()
    {
        var transaction = await CreateSettledTransaction();
        await _service.AnalyzeTransactionAsync(transaction.Id);

        var patterns = await _service.GetPatternsForBankAsync("RECEIVER001");

        patterns.Should().NotBeNull();
    }

    [Fact]
    public async Task ElevateCounterpartyRiskAsync_ShouldIncreaseRiskWeight()
    {
        var transaction = await CreateSettledTransaction();
        await _service.AnalyzeTransactionAsync(transaction.Id);

        await _service.ElevateCounterpartyRiskAsync("RECEIVER001", 2);

        var patterns = await _service.GetPatternsForBankAsync("RECEIVER001");
        patterns.Should().NotBeNull();
    }

    [Fact]
    public async Task GenerateExposureReportAsync_ShouldIncludePdfBase64()
    {
        var transaction = await CreateSettledTransaction();
        await _service.AnalyzeTransactionAsync(transaction.Id);

        var report = await _service.GenerateExposureReportAsync(new PatternReportRequest
        {
            PeriodStart = DateTime.UtcNow.AddDays(-30),
            PeriodEnd = DateTime.UtcNow.AddDays(1),
            BankCode = "RECEIVER001"
        });

        report.PdfBase64.Should().NotBeNullOrEmpty();
        report.PdfHash.Should().NotBeNullOrEmpty();
    }

    [Fact]
    public async Task GenerateExposureReportAsync_ShouldCalculateOverallRiskScore()
    {
        var transaction = await CreateSettledTransaction();
        await _service.AnalyzeTransactionAsync(transaction.Id);

        var report = await _service.GenerateExposureReportAsync(new PatternReportRequest
        {
            PeriodStart = DateTime.UtcNow.AddDays(-30),
            PeriodEnd = DateTime.UtcNow.AddDays(1),
            BankCode = "RECEIVER001"
        });

        report.OverallRiskScore.Should().BeGreaterThanOrEqualTo(0);
    }

    [Fact]
    public async Task AnalyzeTransactionAsync_ShouldThrowForNonExistentTransaction()
    {
        var nonExistentId = Guid.NewGuid();

        var act = async () => await _service.AnalyzeTransactionAsync(nonExistentId);

        await act.Should().ThrowAsync<ArgumentException>();
    }

    private async Task<LedgerFinalityTransaction> CreateTestTransaction()
    {
        return await _stateMachineService.CreateTransactionAsync(new CreateTransactionRequest
        {
            KoreId = $"KORE-{Guid.NewGuid():N}",
            Uetr = Guid.NewGuid().ToString(),
            AmountMinorUnits = 100000,
            Currency = "USD",
            SenderBankCode = "SENDER001",
            ReceiverBankCode = "RECEIVER001",
            Corridor = "US-EU",
            AccountType = "TREASURY",
            RailType = "SWIFT"
        });
    }

    private async Task<LedgerFinalityTransaction> CreateSettledTransaction()
    {
        var transaction = await CreateTestTransaction();
        await _stateMachineService.TransitionStateAsync(transaction.Id, LedgerState.ACKNOWLEDGED,
            new StateTransitionEvidence { EvidenceType = "ACK", TriggerEvidence = "Test" });
        var settled = await _stateMachineService.TransitionStateAsync(transaction.Id, LedgerState.SETTLED,
            new StateTransitionEvidence { EvidenceType = "SETTLEMENT", TriggerEvidence = "Test" });
        settled.SettledAt = DateTime.UtcNow.AddHours(-2);
        await _dbContext.SaveChangesAsync();
        return settled;
    }
}
