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

namespace Sentinel.LedgerFinality.Tests.Integration;

public class StateMachineIntegrationTests : IDisposable
{
    private readonly LedgerFinalityDbContext _dbContext;
    private readonly ILickSignatureService _lickService;
    private readonly ILedgerStateMachineService _stateMachineService;
    private readonly IPostingAttestationService _attestationService;
    private readonly INarrativeLockService _narrativeService;
    private readonly ISpendabilityAssertionService _spendabilityService;
    private readonly IRegulatorBundleService _regulatorBundleService;
    private readonly IHardSlaClockService _slaClockService;
    private readonly IReplaySettlementService _replayService;
    private readonly IPatternCorrelationService _patternService;
    private readonly ISentinelAutoExecutionService _sentinelService;
    private readonly ILoggerFactory _loggerFactory;
    private readonly IConfiguration _configuration;

    public StateMachineIntegrationTests()
    {
        var options = new DbContextOptionsBuilder<LedgerFinalityDbContext>()
            .UseInMemoryDatabase(databaseName: $"LedgerFinality_Integration_{new Guid(RandomNumberGenerator.GetBytes(16))}")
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
        
        _attestationService = new PostingAttestationService(
            _dbContext,
            _lickService,
            _stateMachineService,
            _loggerFactory.CreateLogger<PostingAttestationService>());
        
        _narrativeService = new NarrativeLockService(
            _dbContext,
            _lickService,
            _loggerFactory.CreateLogger<NarrativeLockService>());
        
        _spendabilityService = new SpendabilityAssertionService(
            _dbContext,
            _lickService,
            _stateMachineService,
            _loggerFactory.CreateLogger<SpendabilityAssertionService>());
        
        _regulatorBundleService = new RegulatorBundleService(
            _dbContext,
            _lickService,
            _loggerFactory.CreateLogger<RegulatorBundleService>());
        
        _slaClockService = new HardSlaClockService(
            _dbContext,
            _lickService,
            _regulatorBundleService,
            _loggerFactory.CreateLogger<HardSlaClockService>());
        
        _replayService = new ReplaySettlementService(
            _dbContext,
            _lickService,
            _loggerFactory.CreateLogger<ReplaySettlementService>());
        
        _patternService = new PatternCorrelationService(
            _dbContext,
            _lickService,
            _loggerFactory.CreateLogger<PatternCorrelationService>());
        
        _sentinelService = new SentinelAutoExecutionService(
            _dbContext,
            _lickService,
            _regulatorBundleService,
            _patternService,
            _loggerFactory.CreateLogger<SentinelAutoExecutionService>());
    }

    public void Dispose()
    {
        _dbContext.Database.EnsureDeleted();
        _dbContext.Dispose();
        _loggerFactory.Dispose();
    }

    [Fact]
    public async Task FullHappyPath_ShouldTransitionToSpendable()
    {
        var transaction = await _stateMachineService.CreateTransactionAsync(new CreateTransactionRequest
        {
            KoreId = $"KORE-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
            Uetr = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
            AmountMinorUnits = 1000000,
            Currency = "USD",
            SenderBankCode = "JPMORGAN",
            ReceiverBankCode = "CITIBANK",
            Corridor = "US-US",
            AccountType = "TREASURY",
            RailType = "FEDWIRE"
        });

        transaction.CurrentState.Should().Be(LedgerState.INITIATED);

        await _stateMachineService.TransitionStateAsync(transaction.Id, LedgerState.ACKNOWLEDGED,
            new StateTransitionEvidence { EvidenceType = "BANK_ACK", TriggerEvidence = "Bank acknowledged" });

        await _stateMachineService.TransitionStateAsync(transaction.Id, LedgerState.SETTLED,
            new StateTransitionEvidence { EvidenceType = "SETTLEMENT_PROOF", TriggerEvidence = "UETR confirmed" });

        var attestation = await _attestationService.RequestAttestationAsync(transaction.Id, "CITIBANK", "Citibank NA");
        await _attestationService.RecordAttestationResponseAsync(attestation.Id, new PostingAttestationResponse
        {
            Status = PostingAttestationStatus.CONFIRMED,
            Statement = "Funds posted and available",
            IssuerType = "OFFICER",
            IssuerName = "Treasury Operations"
        });

        var updated = await _stateMachineService.GetTransactionAsync(transaction.Id);
        updated!.CurrentState.Should().Be(LedgerState.POSTED);

        await _stateMachineService.TransitionStateAsync(transaction.Id, LedgerState.AVAILABLE,
            new StateTransitionEvidence { EvidenceType = "AVAILABILITY_CONFIRMED", TriggerEvidence = "Funds available" });

        await _stateMachineService.TransitionStateAsync(transaction.Id, LedgerState.SPENDABLE,
            new StateTransitionEvidence { EvidenceType = "SPENDABILITY_TEST", TriggerEvidence = "All tests passed" });

        var final = await _stateMachineService.GetTransactionAsync(transaction.Id);
        final!.CurrentState.Should().Be(LedgerState.SPENDABLE);
        final.SpendableAt.Should().NotBeNull();
        final.StateTransitions.Should().HaveCount(6);
    }

    [Fact]
    public async Task SlaBreachPath_ShouldTriggerEscalation()
    {
        var transaction = await _stateMachineService.CreateTransactionAsync(new CreateTransactionRequest
        {
            KoreId = $"KORE-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
            Uetr = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
            AmountMinorUnits = 5000000,
            Currency = "EUR",
            SenderBankCode = "DEUTSCHE",
            ReceiverBankCode = "ABNAMRO",
            Corridor = "DE-NL",
            AccountType = "TREASURY",
            RailType = "SEPA_INSTANT"
        });

        await _stateMachineService.TransitionStateAsync(transaction.Id, LedgerState.ACKNOWLEDGED,
            new StateTransitionEvidence { EvidenceType = "BANK_ACK", TriggerEvidence = "Acknowledged" });

        await _stateMachineService.TransitionStateAsync(transaction.Id, LedgerState.SETTLED,
            new StateTransitionEvidence { EvidenceType = "SETTLEMENT", TriggerEvidence = "Settled" });

        var slaEntries = await _slaClockService.CreateSlaEntriesForTransactionAsync(transaction.Id);
        slaEntries.Should().NotBeEmpty();

        var preNoticeEntry = slaEntries.First(e => e.ActionType == HardSlaAction.PRE_NOTICE);
        preNoticeEntry.Deadline = DateTime.UtcNow.AddHours(-1);
        await _dbContext.SaveChangesAsync();

        await _slaClockService.ProcessBreachedEntriesAsync();

        var actionLogs = await _dbContext.AutoActionLogs
            .Where(a => a.TransactionId == transaction.Id)
            .ToListAsync();
        actionLogs.Should().NotBeEmpty();
    }

    [Fact]
    public async Task NarrativeDriftPath_ShouldTriggerCredibilityBreach()
    {
        var transaction = await _stateMachineService.CreateTransactionAsync(new CreateTransactionRequest
        {
            KoreId = $"KORE-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
            Uetr = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
            AmountMinorUnits = 2500000,
            Currency = "ZAR",
            SenderBankCode = "FNB",
            ReceiverBankCode = "CAPITEC",
            Corridor = "ZA-ZA",
            AccountType = "RETAIL",
            RailType = "RTGS"
        });

        await _narrativeService.RecordNarrativeAsync(transaction.Id, new NarrativeInput
        {
            BankCode = "CAPITEC",
            NarrativeText = "Funds have been credited and are available for withdrawal",
            NarrativeSource = "EMAIL"
        });

        var driftNarrative = await _narrativeService.RecordNarrativeAsync(transaction.Id, new NarrativeInput
        {
            BankCode = "CAPITEC",
            NarrativeText = "Funds were rejected and returned to sender due to compliance issues",
            NarrativeSource = "PHONE"
        });

        driftNarrative.DriftDetected.Should().BeTrue();
        driftNarrative.CredibilityBreachTriggered.Should().BeTrue();

        var violations = await _dbContext.ViolationEvents
            .Where(v => v.TransactionId == transaction.Id)
            .ToListAsync();
        violations.Should().ContainSingle(v => v.ViolationType == LedgerViolationType.NARRATIVE_DRIFT);
    }

    [Fact]
    public async Task AttestationRefusalPath_ShouldTriggerViolation()
    {
        var transaction = await _stateMachineService.CreateTransactionAsync(new CreateTransactionRequest
        {
            KoreId = $"KORE-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
            Uetr = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
            AmountMinorUnits = 750000,
            Currency = "GBP",
            SenderBankCode = "BARCLAYS",
            ReceiverBankCode = "HSBC",
            Corridor = "UK-UK",
            AccountType = "CORPORATE",
            RailType = "CHAPS"
        });

        await _stateMachineService.TransitionStateAsync(transaction.Id, LedgerState.ACKNOWLEDGED,
            new StateTransitionEvidence { EvidenceType = "ACK", TriggerEvidence = "Acknowledged" });

        await _stateMachineService.TransitionStateAsync(transaction.Id, LedgerState.SETTLED,
            new StateTransitionEvidence { EvidenceType = "SETTLEMENT", TriggerEvidence = "Settled" });

        var attestation = await _attestationService.RequestAttestationAsync(transaction.Id, "HSBC", "HSBC UK");
        await _attestationService.RecordAttestationResponseAsync(attestation.Id, new PostingAttestationResponse
        {
            Status = PostingAttestationStatus.REFUSED,
            Statement = "Unable to post due to internal compliance review"
        });

        var violations = await _dbContext.ViolationEvents
            .Where(v => v.TransactionId == transaction.Id)
            .ToListAsync();
        violations.Should().ContainSingle(v => v.ViolationType == LedgerViolationType.ATTESTATION_REFUSED);

        var updatedAttestation = await _dbContext.PostingAttestations.FindAsync(attestation.Id);
        updatedAttestation!.HasTriggeredEscalation.Should().BeTrue();
    }

    [Fact]
    public async Task ReplaySettlementPath_ShouldReconcileAccounts()
    {
        var transaction = await _stateMachineService.CreateTransactionAsync(new CreateTransactionRequest
        {
            KoreId = $"KORE-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
            Uetr = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
            Imad = $"IMAD-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
            Omad = $"OMAD-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
            AmountMinorUnits = 10000000,
            Currency = "USD",
            SenderBankCode = "WELLSFARGO",
            ReceiverBankCode = "BANKOFAMERICA",
            Corridor = "US-US",
            AccountType = "TREASURY",
            RailType = "FEDWIRE"
        });

        var replay = await _replayService.InitiateReplayAsync(transaction.Id, new ReplayRequest
        {
            Mode = ReplayMode.FULL,
            SettlementProof = transaction.Uetr!,
            SettlementProofType = "UETR",
            InitiatedBy = "bryan@korenet.cloud"
        });

        var result = await _replayService.ExecuteReconciliationAsync(replay.Id);

        result.IsSuccessful.Should().BeTrue();
        result.SuspenseLedgerReconciled.Should().BeTrue();
        result.NostroReconciled.Should().BeTrue();
        result.ClearingAccountsReconciled.Should().BeTrue();
        result.ReportGenerated.Should().BeTrue();
    }

    [Fact]
    public async Task RegulatorBundlePath_ShouldGenerateCompleteBundle()
    {
        var transaction = await _stateMachineService.CreateTransactionAsync(new CreateTransactionRequest
        {
            KoreId = $"KORE-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
            Uetr = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
            AmountMinorUnits = 25000000,
            Currency = "USD",
            SenderBankCode = "GOLDMAN",
            ReceiverBankCode = "MORGANSTANLEY",
            Corridor = "US-US",
            AccountType = "INSTITUTIONAL",
            RailType = "FEDWIRE"
        });

        await _stateMachineService.TransitionStateAsync(transaction.Id, LedgerState.ACKNOWLEDGED,
            new StateTransitionEvidence { EvidenceType = "ACK", TriggerEvidence = "Acknowledged" });

        await _stateMachineService.TransitionStateAsync(transaction.Id, LedgerState.SETTLED,
            new StateTransitionEvidence { EvidenceType = "SETTLEMENT", TriggerEvidence = "Settled" });

        var bundle = await _regulatorBundleService.GenerateBundleAsync(transaction.Id);

        bundle.Status.Should().Be(RegulatorBundleStatus.READY);
        bundle.TransactionTimelineJson.Should().NotBeNullOrEmpty();
        bundle.SettlementProofJson.Should().NotBeNullOrEmpty();
        bundle.LegalFraming.Should().Contain("LEGAL FRAMING");
        bundle.SignedPdfBase64.Should().NotBeNullOrEmpty();
        bundle.CanonicalJson.Should().NotBeNullOrEmpty();
    }

    [Fact]
    public async Task PatternCorrelationPath_ShouldTrackDelayPatterns()
    {
        for (int i = 0; i < 5; i++)
        {
            var transaction = await _stateMachineService.CreateTransactionAsync(new CreateTransactionRequest
            {
                KoreId = $"KORE-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
                Uetr = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
                AmountMinorUnits = 100000 * (i + 1),
                Currency = "ZAR",
                SenderBankCode = "STANDARDBANK",
                ReceiverBankCode = "FNB",
                Corridor = "ZA-ZA",
                AccountType = "CORPORATE",
                RailType = "RTGS"
            });

            await _stateMachineService.TransitionStateAsync(transaction.Id, LedgerState.ACKNOWLEDGED,
                new StateTransitionEvidence { EvidenceType = "ACK", TriggerEvidence = "Acknowledged" });
            var settled = await _stateMachineService.TransitionStateAsync(transaction.Id, LedgerState.SETTLED,
                new StateTransitionEvidence { EvidenceType = "SETTLEMENT", TriggerEvidence = "Settled" });
            settled.SettledAt = DateTime.UtcNow.AddHours(-2);
            await _dbContext.SaveChangesAsync();

            await _patternService.AnalyzeTransactionAsync(transaction.Id);
        }

        var patterns = await _patternService.GetPatternsForBankAsync("FNB");
        patterns.Should().NotBeNull();
    }

    [Fact]
    public async Task SentinelAutoExecutionPath_ShouldProcessViolations()
    {
        var transaction = await _stateMachineService.CreateTransactionAsync(new CreateTransactionRequest
        {
            KoreId = $"KORE-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
            Uetr = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
            AmountMinorUnits = 50000000,
            Currency = "EUR",
            SenderBankCode = "BNPPARIBAS",
            ReceiverBankCode = "SOCIETEGENERALE",
            Corridor = "FR-FR",
            AccountType = "INSTITUTIONAL",
            RailType = "TARGET2"
        });

        await _stateMachineService.TransitionStateAsync(transaction.Id, LedgerState.ACKNOWLEDGED,
            new StateTransitionEvidence { EvidenceType = "ACK", TriggerEvidence = "Acknowledged" });

        await _stateMachineService.TransitionStateAsync(transaction.Id, LedgerState.SETTLED,
            new StateTransitionEvidence { EvidenceType = "SETTLEMENT", TriggerEvidence = "Settled" });

        var violation = new LedgerViolationEvent
        {
            TransactionId = transaction.Id,
            ViolationType = LedgerViolationType.SETTLED_TO_POSTED_SLA_BREACH,
            ViolationCode = "SLA-BREACH-POSTING",
            Description = "Posting SLA breached - funds settled but not posted within 24 hours",
            Severity = 4,
            ResponsibleBankCode = "SOCIETEGENERALE",
            HasTriggeredAutoEscalation = false,
            RecordHash = new Guid(RandomNumberGenerator.GetBytes(16)).ToString()
        };
        _dbContext.ViolationEvents.Add(violation);
        await _dbContext.SaveChangesAsync();

        await _sentinelService.ProcessViolationAsync(violation.Id);

        var actions = await _sentinelService.GetActionLogsAsync(transaction.Id);
        actions.Should().NotBeEmpty();
    }

    [Fact]
    public async Task EndToEndWithAllServices_ShouldMaintainDataIntegrity()
    {
        var transaction = await _stateMachineService.CreateTransactionAsync(new CreateTransactionRequest
        {
            KoreId = $"KORE-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
            Uetr = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
            Imad = $"IMAD-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
            Omad = $"OMAD-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
            AmountMinorUnits = 100000000,
            Currency = "USD",
            SenderBankCode = "JPMORGAN",
            ReceiverBankCode = "CITIBANK",
            Corridor = "US-US",
            AccountType = "TREASURY",
            RailType = "FEDWIRE"
        });

        await _stateMachineService.TransitionStateAsync(transaction.Id, LedgerState.ACKNOWLEDGED,
            new StateTransitionEvidence { EvidenceType = "ACK", TriggerEvidence = "Acknowledged" });

        await _stateMachineService.TransitionStateAsync(transaction.Id, LedgerState.SETTLED,
            new StateTransitionEvidence { EvidenceType = "SETTLEMENT", TriggerEvidence = "Settled" });

        await _slaClockService.CreateSlaEntriesForTransactionAsync(transaction.Id);

        await _narrativeService.RecordNarrativeAsync(transaction.Id, new NarrativeInput
        {
            BankCode = "CITIBANK",
            NarrativeText = "Funds received and processing",
            NarrativeSource = "API"
        });

        var attestation = await _attestationService.RequestAttestationAsync(transaction.Id, "CITIBANK", "Citibank NA");
        await _attestationService.RecordAttestationResponseAsync(attestation.Id, new PostingAttestationResponse
        {
            Status = PostingAttestationStatus.CONFIRMED,
            Statement = "Funds posted"
        });

        await _slaClockService.MarkSlaMetAsync(transaction.Id, "T+X");

        await _replayService.InitiateReplayAsync(transaction.Id, new ReplayRequest
        {
            Mode = ReplayMode.EVIDENCE_COLLECTION,
            SettlementProof = transaction.Uetr!,
            SettlementProofType = "UETR",
            InitiatedBy = "system"
        });

        await _patternService.AnalyzeTransactionAsync(transaction.Id);

        var finalTransaction = await _stateMachineService.GetTransactionAsync(transaction.Id);
        finalTransaction.Should().NotBeNull();
        finalTransaction!.StateTransitions.Should().HaveCountGreaterThan(2);
        finalTransaction.PostingAttestations.Should().NotBeEmpty();
        finalTransaction.NarrativeLocks.Should().NotBeEmpty();

        var slaEntries = await _dbContext.HardSlaClockEntries
            .Where(e => e.TransactionId == transaction.Id)
            .ToListAsync();
        slaEntries.Should().NotBeEmpty();

        var replays = await _replayService.GetReplayHistoryAsync(transaction.Id);
        replays.Should().NotBeEmpty();
    }
}
