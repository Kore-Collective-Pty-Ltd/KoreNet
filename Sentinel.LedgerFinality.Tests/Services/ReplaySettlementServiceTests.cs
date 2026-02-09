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

public class ReplaySettlementServiceTests : IDisposable
{
    private readonly LedgerFinalityDbContext _dbContext;
    private readonly ILickSignatureService _lickService;
    private readonly ILedgerStateMachineService _stateMachineService;
    private readonly IReplaySettlementService _service;
    private readonly ILoggerFactory _loggerFactory;
    private readonly IConfiguration _configuration;

    public ReplaySettlementServiceTests()
    {
        var options = new DbContextOptionsBuilder<LedgerFinalityDbContext>()
            .UseInMemoryDatabase(databaseName: $"LedgerFinality_Replay_{new Guid(RandomNumberGenerator.GetBytes(16))}")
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
        _service = new ReplaySettlementService(
            _dbContext,
            _lickService,
            _loggerFactory.CreateLogger<ReplaySettlementService>());
    }

    public void Dispose()
    {
        _dbContext.Database.EnsureDeleted();
        _dbContext.Dispose();
        _loggerFactory.Dispose();
    }

    [Fact]
    public async Task InitiateReplayAsync_ShouldCreateReplayRecord()
    {
        var transaction = await CreateTestTransaction();

        var replay = await _service.InitiateReplayAsync(
            transaction.Id,
            new ReplayRequest
            {
                Mode = ReplayMode.RECONCILIATION_ONLY,
                SettlementProof = "UETR-12345",
                SettlementProofType = "UETR",
                InitiatedBy = "test@korenet.cloud"
            });

        replay.Should().NotBeNull();
        replay.TransactionId.Should().Be(transaction.Id);
        replay.Mode.Should().Be(ReplayMode.RECONCILIATION_ONLY);
        replay.SettlementProof.Should().Be("UETR-12345");
        replay.ReplayReference.Should().StartWith("REPLAY-");
        replay.LickSignature.Should().NotBeNullOrEmpty();
    }

    [Fact]
    public async Task InitiateReplayAsync_ShouldThrowWithoutSettlementProof()
    {
        var transaction = await CreateTestTransaction();

        var act = async () => await _service.InitiateReplayAsync(
            transaction.Id,
            new ReplayRequest
            {
                Mode = ReplayMode.FULL,
                SettlementProof = "",
                SettlementProofType = "UETR",
                InitiatedBy = "test@korenet.cloud"
            });

        await act.Should().ThrowAsync<ArgumentException>()
            .WithMessage("*Settlement proof is required*");
    }

    [Fact]
    public async Task ExecuteReconciliationAsync_ShouldReconcileAllAccountsForFullMode()
    {
        var transaction = await CreateTestTransaction();
        var replay = await _service.InitiateReplayAsync(transaction.Id, new ReplayRequest
        {
            Mode = ReplayMode.FULL,
            SettlementProof = "UETR-12345",
            SettlementProofType = "UETR",
            InitiatedBy = "test@korenet.cloud"
        });

        var result = await _service.ExecuteReconciliationAsync(replay.Id);

        result.IsSuccessful.Should().BeTrue();
        result.CompletedAt.Should().NotBeNull();
        result.SuspenseLedgerReconciled.Should().BeTrue();
        result.NostroReconciled.Should().BeTrue();
        result.ClearingAccountsReconciled.Should().BeTrue();
        result.EvidenceCollectedJson.Should().NotBeNullOrEmpty();
    }

    [Fact]
    public async Task ExecuteReconciliationAsync_ShouldReconcileOnlyLedgerForLedgerSyncMode()
    {
        var transaction = await CreateTestTransaction();
        var replay = await _service.InitiateReplayAsync(transaction.Id, new ReplayRequest
        {
            Mode = ReplayMode.LEDGER_SYNC,
            SettlementProof = "UETR-12345",
            SettlementProofType = "UETR",
            InitiatedBy = "test@korenet.cloud"
        });

        var result = await _service.ExecuteReconciliationAsync(replay.Id);

        result.IsSuccessful.Should().BeTrue();
        result.SuspenseLedgerReconciled.Should().BeTrue();
        result.NostroReconciled.Should().BeFalse();
        result.ClearingAccountsReconciled.Should().BeFalse();
    }

    [Fact]
    public async Task ExecuteReconciliationAsync_ShouldCollectEvidenceForEvidenceMode()
    {
        var transaction = await CreateTestTransaction();
        var replay = await _service.InitiateReplayAsync(transaction.Id, new ReplayRequest
        {
            Mode = ReplayMode.EVIDENCE_COLLECTION,
            SettlementProof = "UETR-12345",
            SettlementProofType = "UETR",
            InitiatedBy = "test@korenet.cloud"
        });

        var result = await _service.ExecuteReconciliationAsync(replay.Id);

        result.IsSuccessful.Should().BeTrue();
        result.EvidenceCollectedJson.Should().NotBeNullOrEmpty();
        result.SuspenseLedgerReconciled.Should().BeFalse();
    }

    [Fact]
    public async Task ExecuteReconciliationAsync_ShouldGenerateReconciliationReport()
    {
        var transaction = await CreateTestTransaction();
        var replay = await _service.InitiateReplayAsync(transaction.Id, new ReplayRequest
        {
            Mode = ReplayMode.RECONCILIATION_ONLY,
            SettlementProof = "UETR-12345",
            SettlementProofType = "UETR",
            InitiatedBy = "test@korenet.cloud"
        });

        var result = await _service.ExecuteReconciliationAsync(replay.Id);

        result.ReportGenerated.Should().BeTrue();
        result.ReportHash.Should().NotBeNullOrEmpty();
        result.DiscrepanciesJson.Should().NotBeNullOrEmpty();
    }

    [Fact]
    public async Task GetReplayRecordAsync_ShouldReturnReplayWithTransaction()
    {
        var transaction = await CreateTestTransaction();
        var replay = await _service.InitiateReplayAsync(transaction.Id, new ReplayRequest
        {
            Mode = ReplayMode.FULL,
            SettlementProof = "UETR-12345",
            SettlementProofType = "UETR",
            InitiatedBy = "test@korenet.cloud"
        });

        var result = await _service.GetReplayRecordAsync(replay.Id);

        result.Should().NotBeNull();
        result!.Transaction.Should().NotBeNull();
        result.Transaction!.Id.Should().Be(transaction.Id);
    }

    [Fact]
    public async Task GetReplayHistoryAsync_ShouldReturnAllReplaysForTransaction()
    {
        var transaction = await CreateTestTransaction();

        await _service.InitiateReplayAsync(transaction.Id, new ReplayRequest
        {
            Mode = ReplayMode.LEDGER_SYNC,
            SettlementProof = "UETR-1",
            SettlementProofType = "UETR",
            InitiatedBy = "test1@korenet.cloud"
        });

        await _service.InitiateReplayAsync(transaction.Id, new ReplayRequest
        {
            Mode = ReplayMode.FULL,
            SettlementProof = "UETR-2",
            SettlementProofType = "UETR",
            InitiatedBy = "test2@korenet.cloud"
        });

        var history = await _service.GetReplayHistoryAsync(transaction.Id);

        history.Should().HaveCount(2);
    }

    [Fact]
    public async Task InitiateReplayAsync_ShouldSupportDifferentProofTypes()
    {
        var transaction = await CreateTestTransaction();

        var uetrReplay = await _service.InitiateReplayAsync(transaction.Id, new ReplayRequest
        {
            Mode = ReplayMode.RECONCILIATION_ONLY,
            SettlementProof = "UETR-12345",
            SettlementProofType = "UETR",
            InitiatedBy = "test@korenet.cloud"
        });

        var imadReplay = await _service.InitiateReplayAsync(transaction.Id, new ReplayRequest
        {
            Mode = ReplayMode.RECONCILIATION_ONLY,
            SettlementProof = "IMAD-67890",
            SettlementProofType = "IMAD",
            InitiatedBy = "test@korenet.cloud"
        });

        uetrReplay.SettlementProofType.Should().Be("UETR");
        imadReplay.SettlementProofType.Should().Be("IMAD");
    }

    [Fact]
    public async Task ExecuteReconciliationAsync_ShouldPopulateSuspenseLedgerDetails()
    {
        var transaction = await CreateTestTransaction();
        var replay = await _service.InitiateReplayAsync(transaction.Id, new ReplayRequest
        {
            Mode = ReplayMode.RECONCILIATION_ONLY,
            SettlementProof = "UETR-12345",
            SettlementProofType = "UETR",
            InitiatedBy = "test@korenet.cloud"
        });

        var result = await _service.ExecuteReconciliationAsync(replay.Id);

        result.SuspenseLedgerDetailsJson.Should().NotBeNullOrEmpty();
        result.SuspenseLedgerDetailsJson.Should().Contain("RECONCILED");
    }

    [Fact]
    public async Task ExecuteReconciliationAsync_ShouldPopulateNostroDetails()
    {
        var transaction = await CreateTestTransaction();
        var replay = await _service.InitiateReplayAsync(transaction.Id, new ReplayRequest
        {
            Mode = ReplayMode.RECONCILIATION_ONLY,
            SettlementProof = "UETR-12345",
            SettlementProofType = "UETR",
            InitiatedBy = "test@korenet.cloud"
        });

        var result = await _service.ExecuteReconciliationAsync(replay.Id);

        result.NostroDetailsJson.Should().NotBeNullOrEmpty();
        result.NostroDetailsJson.Should().Contain("NOSTRO");
        result.NostroDetailsJson.Should().Contain("VOSTRO");
    }

    private async Task<LedgerFinalityTransaction> CreateTestTransaction()
    {
        return await _stateMachineService.CreateTransactionAsync(new CreateTransactionRequest
        {
            KoreId = $"KORE-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
            Uetr = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
            Imad = $"IMAD-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
            Omad = $"OMAD-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
            AmountMinorUnits = 100000,
            Currency = "USD",
            SenderBankCode = "SENDER001",
            ReceiverBankCode = "RECEIVER001",
            Corridor = "US-EU",
            AccountType = "TREASURY",
            RailType = "SWIFT"
        });
    }
}
