using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreNet.AccountsOrchestrator.Module.Handlers;

public class Phase11LedgerSyncHandler : IPhase11LedgerSyncHandler
{
    private readonly ILogger<Phase11LedgerSyncHandler> _logger;
    private readonly IBankCaseRepository _bankCaseRepository;
    private readonly IUVEventService _uvEventService;
    private readonly ILedgerSyncService _ledgerSyncService;
    private readonly IBroadcastService _broadcastService;
    private readonly BroadcastConfig _broadcastConfig;

    public BankCasePhase Phase => BankCasePhase.Phase11_LedgerSyncMergeReconcileBroadcast;

    public Phase11LedgerSyncHandler(
        ILogger<Phase11LedgerSyncHandler> logger,
        IBankCaseRepository bankCaseRepository,
        IUVEventService uvEventService,
        ILedgerSyncService ledgerSyncService,
        IBroadcastService broadcastService,
        IOptions<BroadcastConfig> broadcastConfig)
    {
        _logger = logger;
        _bankCaseRepository = bankCaseRepository;
        _uvEventService = uvEventService;
        _ledgerSyncService = ledgerSyncService;
        _broadcastService = broadcastService;
        _broadcastConfig = broadcastConfig.Value;
    }

    public Task<bool> CanExecuteAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        var canExecute = bankCase.State == BankCaseState.LIQUIDITY_POOL_SETUP_COMPLETE ||
                         bankCase.State == BankCaseState.LEDGER_SYNC_IN_PROGRESS ||
                         bankCase.State == BankCaseState.RECONCILED ||
                         bankCase.State == BankCaseState.BROADCAST_IN_PROGRESS;
        return Task.FromResult(canExecute); // Production: sync result wrapped
    }

    public async Task<BankCase> ExecuteAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Phase 11: Starting ledger sync/merge/reconcile/broadcast for bank {BankName}", bankCase.BankName);

        bankCase.State = BankCaseState.LEDGER_SYNC_IN_PROGRESS;
        bankCase.CurrentPhase = BankCasePhase.Phase11_LedgerSyncMergeReconcileBroadcast;
        await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);

        try
        {
            var hasActiveAccounts = bankCase.VerifiedAccounts.Any(a => a.State == AccountState.ACTIVE_CUSTOMER_FACING);
            if (!hasActiveAccounts)
            {
                _logger.LogWarning("Phase 11: No active customer-facing accounts for bank {BankName}, cannot sync ledgers", 
                    bankCase.BankName);
                
                bankCase.State = BankCaseState.HOLD;
                bankCase.HoldReason = "No active customer-facing accounts for ledger sync";
                await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
                return bankCase;
            }

            var hasStatementEvidence = bankCase.VerifiedAccounts.Any(a => 
                !string.IsNullOrEmpty(a.StatementEvidenceHash) || !string.IsNullOrEmpty(a.PortalEvidenceHash));

            if (!hasStatementEvidence && _broadcastConfig.Gating.RequireReconciledStatementEvidence)
            {
                _logger.LogWarning("Phase 11: No statement evidence for bank {BankName}, cannot reconcile", 
                    bankCase.BankName);
                
                bankCase.State = BankCaseState.HOLD;
                bankCase.HoldReason = "Statement evidence required for reconciliation";
                await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
                return bankCase;
            }

            _logger.LogInformation("Phase 11: Syncing and reconciling ledgers for bank {BankName}", bankCase.BankName);
            var reconciliationReport = await _ledgerSyncService.SyncAndReconcileAsync(bankCase, cancellationToken);
            bankCase.ReconciliationReport = reconciliationReport;

            if (!reconciliationReport.IsReconciled && reconciliationReport.Discrepancies.Count > 0)
            {
                _logger.LogWarning("Phase 11: Reconciliation found {Count} discrepancies for bank {BankName}", 
                    reconciliationReport.Discrepancies.Count, bankCase.BankName);
            }

            bankCase.State = BankCaseState.RECONCILED;
            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
            await _uvEventService.EmitReconciledAsync(bankCase, cancellationToken);

            _logger.LogInformation("Phase 11: Broadcasting to ULL/UBL/UAL for bank {BankName}", bankCase.BankName);
            bankCase.State = BankCaseState.BROADCAST_IN_PROGRESS;
            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);

            var broadcastReport = await _broadcastService.BroadcastAsync(bankCase, cancellationToken);
            bankCase.BroadcastReport = broadcastReport;

            if (!broadcastReport.AllTargetsSuccessful)
            {
                var failedTargets = broadcastReport.Targets.Where(t => !t.Success).Select(t => t.TargetName);
                _logger.LogWarning("Phase 11: Broadcast failed for targets: {Targets}", string.Join(", ", failedTargets));
            }

            bankCase.State = BankCaseState.BROADCAST_COMPLETE;
            bankCase.CurrentPhase = BankCasePhase.Phase12_KoreChainAnchoring;
            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
            await _uvEventService.EmitBroadcastCompleteAsync(bankCase, cancellationToken);

            _logger.LogInformation("Phase 11: Ledger sync/merge/reconcile/broadcast complete for bank {BankName}", bankCase.BankName);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Phase 11: Error during ledger sync for bank {BankName}", bankCase.BankName);
            bankCase.State = BankCaseState.ERROR;
            bankCase.ErrorMessage = ex.Message;
            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
            await _uvEventService.EmitErrorAsync(bankCase, ex.Message, cancellationToken);
        }

        return bankCase;
    }
}
