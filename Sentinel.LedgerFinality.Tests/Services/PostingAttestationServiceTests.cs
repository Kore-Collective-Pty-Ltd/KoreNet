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

public class PostingAttestationServiceTests : IDisposable
{
    private readonly LedgerFinalityDbContext _dbContext;
    private readonly ILickSignatureService _lickService;
    private readonly ILedgerStateMachineService _stateMachineService;
    private readonly IPostingAttestationService _service;
    private readonly ILoggerFactory _loggerFactory;
    private readonly IConfiguration _configuration;

    public PostingAttestationServiceTests()
    {
        var options = new DbContextOptionsBuilder<LedgerFinalityDbContext>()
            .UseInMemoryDatabase(databaseName: $"LedgerFinality_Attestation_{new Guid(RandomNumberGenerator.GetBytes(16))}")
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
        _service = new PostingAttestationService(
            _dbContext,
            _lickService,
            _stateMachineService,
            _loggerFactory.CreateLogger<PostingAttestationService>());
    }

    public void Dispose()
    {
        _dbContext.Database.EnsureDeleted();
        _dbContext.Dispose();
        _loggerFactory.Dispose();
    }

    [Fact]
    public async Task RequestAttestationAsync_ShouldCreatePendingAttestation()
    {
        var transaction = await CreateTestTransaction();

        var attestation = await _service.RequestAttestationAsync(
            transaction.Id,
            "BANK001",
            "Test Bank");

        attestation.Should().NotBeNull();
        attestation.TransactionId.Should().Be(transaction.Id);
        attestation.BankCode.Should().Be("BANK001");
        attestation.BankName.Should().Be("Test Bank");
        attestation.Status.Should().Be(PostingAttestationStatus.PENDING);
        attestation.SlaDeadline.Should().BeAfter(DateTime.UtcNow);
        attestation.LickSignature.Should().NotBeNullOrEmpty();
    }

    [Fact]
    public async Task RequestAttestationAsync_ShouldSetCorrectSlaForSwift()
    {
        var transaction = await CreateTestTransaction("SWIFT");

        var attestation = await _service.RequestAttestationAsync(
            transaction.Id,
            "BANK001",
            "Test Bank");

        var expectedDeadline = DateTime.UtcNow.AddHours(24);
        attestation.SlaDeadline.Should().BeCloseTo(expectedDeadline, TimeSpan.FromMinutes(1));
    }

    [Fact]
    public async Task RequestAttestationAsync_ShouldSetCorrectSlaForFedwire()
    {
        var transaction = await CreateTestTransaction("FEDWIRE");

        var attestation = await _service.RequestAttestationAsync(
            transaction.Id,
            "BANK001",
            "Test Bank");

        var expectedDeadline = DateTime.UtcNow.AddHours(4);
        attestation.SlaDeadline.Should().BeCloseTo(expectedDeadline, TimeSpan.FromMinutes(1));
    }

    [Fact]
    public async Task RecordAttestationResponseAsync_ShouldUpdateStatusToConfirmed()
    {
        var transaction = await CreateSettledTransaction();
        var attestation = await _service.RequestAttestationAsync(transaction.Id, "BANK001", "Test Bank");

        var result = await _service.RecordAttestationResponseAsync(
            attestation.Id,
            new PostingAttestationResponse
            {
                Status = PostingAttestationStatus.CONFIRMED,
                Statement = "Funds posted and available",
                IssuerType = "OFFICER",
                IssuerName = "John Doe"
            });

        result.Status.Should().Be(PostingAttestationStatus.CONFIRMED);
        result.Statement.Should().Be("Funds posted and available");
        result.RespondedAt.Should().NotBeNull();
    }

    [Fact]
    public async Task RecordAttestationResponseAsync_ShouldTriggerEscalationOnRefusal()
    {
        var transaction = await CreateSettledTransaction();
        var attestation = await _service.RequestAttestationAsync(transaction.Id, "BANK001", "Test Bank");

        var result = await _service.RecordAttestationResponseAsync(
            attestation.Id,
            new PostingAttestationResponse
            {
                Status = PostingAttestationStatus.REFUSED,
                Statement = "Unable to post funds"
            });

        result.Status.Should().Be(PostingAttestationStatus.REFUSED);
        result.HasTriggeredEscalation.Should().BeTrue();
        result.EscalationTriggeredAt.Should().NotBeNull();

        var violations = await _dbContext.ViolationEvents
            .Where(v => v.TransactionId == transaction.Id)
            .ToListAsync();
        violations.Should().ContainSingle(v => v.ViolationType == LedgerViolationType.ATTESTATION_REFUSED);
    }

    [Fact]
    public async Task GetPendingAttestationsAsync_ShouldReturnOnlyPendingAttestations()
    {
        var transaction1 = await CreateTestTransaction();
        var transaction2 = await CreateTestTransaction();

        await _service.RequestAttestationAsync(transaction1.Id, "BANK001", "Bank 1");
        var attestation2 = await _service.RequestAttestationAsync(transaction2.Id, "BANK002", "Bank 2");

        await _service.RecordAttestationResponseAsync(attestation2.Id, new PostingAttestationResponse
        {
            Status = PostingAttestationStatus.CONFIRMED,
            Statement = "Confirmed"
        });

        var pending = await _service.GetPendingAttestationsAsync();

        pending.Should().HaveCount(1);
        pending.First().BankCode.Should().Be("BANK001");
    }

    [Fact]
    public async Task GetOverdueAttestationsAsync_ShouldReturnOverdueAttestations()
    {
        var transaction = await CreateTestTransaction();
        var attestation = await _service.RequestAttestationAsync(transaction.Id, "BANK001", "Test Bank");

        attestation.SlaDeadline = DateTime.UtcNow.AddHours(-1);
        await _dbContext.SaveChangesAsync();

        var overdue = await _service.GetOverdueAttestationsAsync();

        overdue.Should().ContainSingle();
        overdue.First().Id.Should().Be(attestation.Id);
    }

    [Fact]
    public async Task ProcessOverdueAttestationsAsync_ShouldMarkAsSilentAndTriggerEscalation()
    {
        var transaction = await CreateTestTransaction();
        var attestation = await _service.RequestAttestationAsync(transaction.Id, "BANK001", "Test Bank");

        attestation.SlaDeadline = DateTime.UtcNow.AddHours(-1);
        await _dbContext.SaveChangesAsync();

        await _service.ProcessOverdueAttestationsAsync();

        var updated = await _dbContext.PostingAttestations.FindAsync(attestation.Id);
        updated!.Status.Should().Be(PostingAttestationStatus.SILENT);
        updated.HasTriggeredEscalation.Should().BeTrue();

        var violations = await _dbContext.ViolationEvents
            .Where(v => v.TransactionId == transaction.Id)
            .ToListAsync();
        violations.Should().ContainSingle(v => v.ViolationType == LedgerViolationType.ATTESTATION_MISSING);
    }

    [Fact]
    public async Task SendAttestationReminderAsync_ShouldIncrementReminderCount()
    {
        var transaction = await CreateTestTransaction();
        var attestation = await _service.RequestAttestationAsync(transaction.Id, "BANK001", "Test Bank");

        await _service.SendAttestationReminderAsync(attestation.Id);

        var updated = await _dbContext.PostingAttestations.FindAsync(attestation.Id);
        updated!.ReminderCount.Should().Be(1);
        updated.LastReminderAt.Should().NotBeNull();
    }

    [Fact]
    public async Task SendAttestationReminderAsync_ShouldMarkAsSilentAfterMaxReminders()
    {
        var transaction = await CreateTestTransaction();
        var attestation = await _service.RequestAttestationAsync(transaction.Id, "BANK001", "Test Bank");

        attestation.ReminderCount = 3;
        await _dbContext.SaveChangesAsync();

        await _service.SendAttestationReminderAsync(attestation.Id);

        var updated = await _dbContext.PostingAttestations.FindAsync(attestation.Id);
        updated!.Status.Should().Be(PostingAttestationStatus.SILENT);
    }

    [Fact]
    public async Task RecordAttestationResponseAsync_ShouldTrackWithinSla()
    {
        var transaction = await CreateTestTransaction();
        var attestation = await _service.RequestAttestationAsync(transaction.Id, "BANK001", "Test Bank");

        var result = await _service.RecordAttestationResponseAsync(
            attestation.Id,
            new PostingAttestationResponse
            {
                Status = PostingAttestationStatus.CONFIRMED,
                Statement = "Confirmed"
            });

        result.WithinSla.Should().BeTrue();
    }

    [Fact]
    public async Task RecordAttestationResponseAsync_ShouldTrackOutsideSla()
    {
        var transaction = await CreateTestTransaction();
        var attestation = await _service.RequestAttestationAsync(transaction.Id, "BANK001", "Test Bank");

        attestation.SlaDeadline = DateTime.UtcNow.AddHours(-1);
        await _dbContext.SaveChangesAsync();

        var result = await _service.RecordAttestationResponseAsync(
            attestation.Id,
            new PostingAttestationResponse
            {
                Status = PostingAttestationStatus.CONFIRMED,
                Statement = "Confirmed late"
            });

        result.WithinSla.Should().BeFalse();
    }

    private async Task<LedgerFinalityTransaction> CreateTestTransaction(string railType = "SWIFT")
    {
        return await _stateMachineService.CreateTransactionAsync(new CreateTransactionRequest
        {
            KoreId = $"KORE-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
            Uetr = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
            AmountMinorUnits = 100000,
            Currency = "USD",
            SenderBankCode = "SENDER001",
            ReceiverBankCode = "RECEIVER001",
            Corridor = "US-EU",
            AccountType = "TREASURY",
            RailType = railType
        });
    }

    private async Task<LedgerFinalityTransaction> CreateSettledTransaction()
    {
        var transaction = await CreateTestTransaction();
        await _stateMachineService.TransitionStateAsync(transaction.Id, LedgerState.ACKNOWLEDGED,
            new StateTransitionEvidence { EvidenceType = "ACK", TriggerEvidence = "Test" });
        return await _stateMachineService.TransitionStateAsync(transaction.Id, LedgerState.SETTLED,
            new StateTransitionEvidence { EvidenceType = "SETTLEMENT", TriggerEvidence = "Test" });
    }
}
