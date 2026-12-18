using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreNet.AccountsOrchestrator.Module.Orchestrator;

public class AccountsOrchestrator : IAccountsOrchestrator
{
    private readonly ILogger<AccountsOrchestrator> _logger;
    private readonly OrchestratorConfig _config;
    private readonly IBankCaseRepository _bankCaseRepository;
    private readonly IParallelWorkerPool _workerPool;
    private readonly IUVEventService _uvEventService;
    private readonly IDeltaProcessor _deltaProcessor;
    private readonly IPhase0CapabilityProofHandler _phase0Handler;
    private readonly IPhase1ProfileLinkHandler _phase1Handler;
    private readonly IPhase2AccountPlanHandler _phase2Handler;
    private readonly IPhase3PackGenerationHandler _phase3Handler;
    private readonly IPhase4LickHumanAckHandler _phase4Handler;
    private readonly IPhase5SubmissionHandler _phase5Handler;
    private readonly IPhase6BankConfirmationIngestHandler _phase6Handler;
    private readonly IPhase7CustomerFacingVerificationHandler _phase7Handler;
    private readonly IPhase8CourtesyDepositCommitmentsHandler _phase8Handler;
    private readonly IPhase9CreditFacilitiesHandler _phase9Handler;
    private readonly IPhase10LiquidityPoolsHandler _phase10Handler;
    private readonly IPhase11LedgerSyncHandler _phase11Handler;
    private readonly IPhase12KoreChainAnchoringHandler _phase12Handler;

    public AccountsOrchestrator(
        ILogger<AccountsOrchestrator> logger,
        IOptions<OrchestratorConfig> config,
        IBankCaseRepository bankCaseRepository,
        IParallelWorkerPool workerPool,
        IUVEventService uvEventService,
        IDeltaProcessor deltaProcessor,
        IPhase0CapabilityProofHandler phase0Handler,
        IPhase1ProfileLinkHandler phase1Handler,
        IPhase2AccountPlanHandler phase2Handler,
        IPhase3PackGenerationHandler phase3Handler,
        IPhase4LickHumanAckHandler phase4Handler,
        IPhase5SubmissionHandler phase5Handler,
        IPhase6BankConfirmationIngestHandler phase6Handler,
        IPhase7CustomerFacingVerificationHandler phase7Handler,
        IPhase8CourtesyDepositCommitmentsHandler phase8Handler,
        IPhase9CreditFacilitiesHandler phase9Handler,
        IPhase10LiquidityPoolsHandler phase10Handler,
        IPhase11LedgerSyncHandler phase11Handler,
        IPhase12KoreChainAnchoringHandler phase12Handler)
    {
        _logger = logger;
        _config = config.Value;
        _bankCaseRepository = bankCaseRepository;
        _workerPool = workerPool;
        _uvEventService = uvEventService;
        _deltaProcessor = deltaProcessor;
        _phase0Handler = phase0Handler;
        _phase1Handler = phase1Handler;
        _phase2Handler = phase2Handler;
        _phase3Handler = phase3Handler;
        _phase4Handler = phase4Handler;
        _phase5Handler = phase5Handler;
        _phase6Handler = phase6Handler;
        _phase7Handler = phase7Handler;
        _phase8Handler = phase8Handler;
        _phase9Handler = phase9Handler;
        _phase10Handler = phase10Handler;
        _phase11Handler = phase11Handler;
        _phase12Handler = phase12Handler;
    }

    public async Task<BankCase> CreateBankCaseAsync(string bankName, string bic, string connectorName, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Creating bank case for {BankName} ({BIC})", bankName, bic);

        var bankCase = new BankCase
        {
            BankName = bankName,
            BIC = bic,
            ConnectorName = connectorName,
            State = BankCaseState.PENDING,
            CurrentPhase = BankCasePhase.Phase0_CapabilityProof
        };

        bankCase = await _bankCaseRepository.CreateAsync(bankCase, cancellationToken);
        await _uvEventService.EmitBankCaseStartedAsync(bankCase, cancellationToken);

        return bankCase;
    }

    public async Task<BankCase> ProcessBankCaseAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Processing bank case {BankCaseId} at phase {Phase}", 
            bankCase.Id, bankCase.CurrentPhase);

        while (!IsTerminalState(bankCase.State) && !cancellationToken.IsCancellationRequested)
        {
            var handler = GetHandlerForPhase(bankCase.CurrentPhase);
            
            if (handler == null)
            {
                _logger.LogError("No handler found for phase {Phase}", bankCase.CurrentPhase);
                break;
            }

            var canExecute = await handler.CanExecuteAsync(bankCase, cancellationToken);
            if (!canExecute)
            {
                _logger.LogInformation("Cannot execute phase {Phase} for bank case {BankCaseId}, state: {State}",
                    bankCase.CurrentPhase, bankCase.Id, bankCase.State);
                break;
            }

            bankCase = await handler.ExecuteAsync(bankCase, cancellationToken);

            if (IsHoldState(bankCase.State))
            {
                _logger.LogInformation("Bank case {BankCaseId} on hold: {Reason}", 
                    bankCase.Id, bankCase.HoldReason);
                break;
            }

            if (RequiresSerialExecution(bankCase.CurrentPhase))
            {
                _logger.LogDebug("Phase {Phase} requires serial execution, pausing parallel processing",
                    bankCase.CurrentPhase);
                break;
            }
        }

        return bankCase;
    }

    public async Task<List<BankCase>> RunParallelAsync(OrchestratorMode mode, int maxParallel, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Running parallel orchestration in {Mode} mode with max {MaxParallel} workers",
            mode, maxParallel);

        await _workerPool.StartAsync(cancellationToken);

        var bankCases = await GetBankCasesForModeAsync(mode, cancellationToken);
        
        _logger.LogInformation("Found {Count} bank cases to process", bankCases.Count);

        var results = await _workerPool.ExecuteBatchAsync(
            bankCases,
            async (bc, ct) => await ProcessBankCaseAsync(bc, ct),
            cancellationToken);

        var successCount = results.Count(r => r.Success);
        var failCount = results.Count(r => !r.Success);

        _logger.LogInformation("Parallel orchestration complete. Success: {Success}, Failed: {Failed}",
            successCount, failCount);

        await _workerPool.StopAsync(cancellationToken);

        return results.Where(r => r.UpdatedBankCase != null).Select(r => r.UpdatedBankCase!).ToList();
    }

    public async Task<List<BankCase>> ResumeAsync(int maxParallel, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Resuming orchestration with max {MaxParallel} workers", maxParallel);

        var pendingCases = await _bankCaseRepository.GetPendingAsync(cancellationToken);
        var inProgressCases = await _bankCaseRepository.GetInProgressAsync(cancellationToken);
        var holdCases = await _bankCaseRepository.GetOnHoldAsync(cancellationToken);

        var resumableCases = pendingCases
            .Concat(inProgressCases)
            .Concat(holdCases.Where(h => h.State != BankCaseState.MANUAL_ONLY && 
                                         h.State != BankCaseState.PERMISSION_INSUFFICIENT))
            .ToList();

        _logger.LogInformation("Found {Count} resumable bank cases", resumableCases.Count);

        return await RunParallelAsync(OrchestratorMode.Resume, maxParallel, cancellationToken);
    }

    public async Task<OrchestratorStatus> GetStatusAsync(CancellationToken cancellationToken = default)
    {
        var allCases = await _bankCaseRepository.GetAllAsync(cancellationToken);
        var workerStatus = await _workerPool.GetStatusAsync(cancellationToken);

        var status = new OrchestratorStatus
        {
            TotalBankCases = allCases.Count,
            CompletedCases = allCases.Count(c => c.State == BankCaseState.COMPLETED),
            PendingCases = allCases.Count(c => c.State == BankCaseState.PENDING),
            InProgressCases = allCases.Count(c => !IsTerminalState(c.State) && !IsHoldState(c.State)),
            OnHoldCases = allCases.Count(c => IsHoldState(c.State)),
            ErrorCases = allCases.Count(c => c.State == BankCaseState.ERROR),
            WorkerPoolStatus = workerStatus,
            CasesByPhase = allCases.GroupBy(c => c.CurrentPhase)
                .ToDictionary(g => g.Key.ToString(), g => g.Count()),
            CasesByState = allCases.GroupBy(c => c.State)
                .ToDictionary(g => g.Key.ToString(), g => g.Count())
        };

        return status;
    }

    public async Task<DeltaImpactReport> ApplyDeltaAsync(Delta delta, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Applying delta {DeltaId} of type {DeltaType}", delta.Id, delta.Type);
        return await _deltaProcessor.ProcessDeltaAsync(delta, cancellationToken);
    }

    public async Task<BankCase> ProvideHumanAckAsync(string bankCaseId, string acknowledgedBy, CancellationToken cancellationToken = default)
    {
        var bankCase = await _bankCaseRepository.GetByIdAsync(bankCaseId, cancellationToken);
        
        if (bankCase == null)
        {
            throw new InvalidOperationException($"Bank case {bankCaseId} not found");
        }

        bankCase.HumanAckReceived = true;
        bankCase.HumanAckBy = acknowledgedBy;
        bankCase.HumanAckAt = DateTime.UtcNow;

        if (bankCase.State == BankCaseState.AWAITING_HUMAN_ACK)
        {
            bankCase.State = BankCaseState.SUBMISSION_IN_PROGRESS;
        }

        await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);

        _logger.LogInformation("Human ACK received for bank case {BankCaseId} from {AcknowledgedBy}",
            bankCaseId, acknowledgedBy);

        return bankCase;
    }

    public async Task<BankCase> IngestEvidenceAsync(string bankCaseId, ParsedEvidence evidence, CancellationToken cancellationToken = default)
    {
        var bankCase = await _bankCaseRepository.GetByIdAsync(bankCaseId, cancellationToken);
        
        if (bankCase == null)
        {
            throw new InvalidOperationException($"Bank case {bankCaseId} not found");
        }

        var confirmation = new BankConfirmation
        {
            SourceType = evidence.SourceType,
            ReceivedAt = DateTime.UtcNow,
            RawEvidenceHash = evidence.RawHash,
            Provenance = evidence.Provenance,
            CIF = evidence.Identifiers.CIF,
            CustomerProfileId = evidence.Identifiers.CustomerProfileId
        };

        foreach (var accountNumber in evidence.Identifiers.AccountNumbers)
        {
            confirmation.ConfirmedAccounts.Add(new ConfirmedAccount
            {
                AccountNumber = accountNumber,
                Status = "CONFIRMED"
            });
        }

        foreach (var iban in evidence.Identifiers.IBANs)
        {
            confirmation.ConfirmedAccounts.Add(new ConfirmedAccount
            {
                IBAN = iban,
                Status = "CONFIRMED"
            });
        }

        bankCase.BankConfirmation = confirmation;

        if (bankCase.State == BankCaseState.AWAITING_BANK_CONFIRMATION)
        {
            bankCase.State = BankCaseState.BANK_CONFIRMATION_RECEIVED;
        }

        await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);

        _logger.LogInformation("Evidence ingested for bank case {BankCaseId}, accounts: {Count}",
            bankCaseId, confirmation.ConfirmedAccounts.Count);

        return bankCase;
    }

    private IPhaseHandler? GetHandlerForPhase(BankCasePhase phase)
    {
        return phase switch
        {
            BankCasePhase.Phase0_CapabilityProof => _phase0Handler,
            BankCasePhase.Phase1_ProfileLink => _phase1Handler,
            BankCasePhase.Phase2_AccountPlan => _phase2Handler,
            BankCasePhase.Phase3_PackGeneration => _phase3Handler,
            BankCasePhase.Phase4_LickHumanAck => _phase4Handler,
            BankCasePhase.Phase5_Submission => _phase5Handler,
            BankCasePhase.Phase6_BankConfirmationIngest => _phase6Handler,
            BankCasePhase.Phase7_CustomerFacingVerification => _phase7Handler,
            BankCasePhase.Phase8_CourtesyDepositCommitments => _phase8Handler,
            BankCasePhase.Phase9_CreditFacilities => _phase9Handler,
            BankCasePhase.Phase10_LiquidityPools => _phase10Handler,
            BankCasePhase.Phase11_LedgerSyncMergeReconcileBroadcast => _phase11Handler,
            BankCasePhase.Phase12_KoreChainAnchoring => _phase12Handler,
            _ => null
        };
    }

    private async Task<List<BankCase>> GetBankCasesForModeAsync(OrchestratorMode mode, CancellationToken cancellationToken)
    {
        return mode switch
        {
            OrchestratorMode.Discover => await _bankCaseRepository.GetByPhaseAsync(
                BankCasePhase.Phase0_CapabilityProof, cancellationToken),
            OrchestratorMode.Plan => await _bankCaseRepository.GetByPhaseAsync(
                BankCasePhase.Phase2_AccountPlan, cancellationToken),
            OrchestratorMode.Generate => await _bankCaseRepository.GetByPhaseAsync(
                BankCasePhase.Phase3_PackGeneration, cancellationToken),
            OrchestratorMode.Submit => await _bankCaseRepository.GetByPhaseAsync(
                BankCasePhase.Phase5_Submission, cancellationToken),
            OrchestratorMode.Resume => await _bankCaseRepository.GetPendingAsync(cancellationToken),
            _ => await _bankCaseRepository.GetAllAsync(cancellationToken)
        };
    }

    private bool IsTerminalState(BankCaseState state)
    {
        return state == BankCaseState.COMPLETED ||
               state == BankCaseState.MANUAL_ONLY ||
               state == BankCaseState.PERMISSION_INSUFFICIENT;
    }

    private bool IsHoldState(BankCaseState state)
    {
        return state == BankCaseState.HOLD ||
               state == BankCaseState.AWAITING_HUMAN_ACK ||
               state == BankCaseState.KYC_PENDING_HOLD ||
               state == BankCaseState.AWAITING_BANK_CONFIRMATION ||
               state == BankCaseState.AWAITING_BANK_ISSUANCE ||
               state == BankCaseState.ERROR;
    }

    private bool RequiresSerialExecution(BankCasePhase phase)
    {
        return phase == BankCasePhase.Phase4_LickHumanAck ||
               phase == BankCasePhase.Phase5_Submission;
    }
}
