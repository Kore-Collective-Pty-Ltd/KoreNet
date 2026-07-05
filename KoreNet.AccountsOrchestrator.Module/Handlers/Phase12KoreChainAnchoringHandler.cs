using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreNet.AccountsOrchestrator.Module.Handlers;

public class Phase12KoreChainAnchoringHandler : IPhase12KoreChainAnchoringHandler
{
    private readonly ILogger<Phase12KoreChainAnchoringHandler> _logger;
    private readonly IBankCaseRepository _bankCaseRepository;
    private readonly IUVEventService _uvEventService;
    private readonly IKoreChainAnchorService _koreChainAnchorService;
    private readonly KoreChainAnchorConfig _anchorConfig;

    public BankCasePhase Phase => BankCasePhase.Phase12_KoreChainAnchoring;

    public Phase12KoreChainAnchoringHandler(
        ILogger<Phase12KoreChainAnchoringHandler> logger,
        IBankCaseRepository bankCaseRepository,
        IUVEventService uvEventService,
        IKoreChainAnchorService koreChainAnchorService,
        IOptions<KoreChainAnchorConfig> anchorConfig)
    {
        _logger = logger;
        _bankCaseRepository = bankCaseRepository;
        _uvEventService = uvEventService;
        _koreChainAnchorService = koreChainAnchorService;
        _anchorConfig = anchorConfig.Value;
    }

    public Task<bool> CanExecuteAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        var canExecute = bankCase.State == BankCaseState.BROADCAST_COMPLETE ||
                         bankCase.State == BankCaseState.ANCHORING_IN_PROGRESS;
        return Task.FromResult(canExecute); // Production: sync result wrapped
    }

    public async Task<BankCase> ExecuteAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Phase 12: Starting KoreChain anchoring for bank {BankName}", bankCase.BankName);

        bankCase.State = BankCaseState.ANCHORING_IN_PROGRESS;
        bankCase.CurrentPhase = BankCasePhase.Phase12_KoreChainAnchoring;
        await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);

        try
        {
            if (!_anchorConfig.Enabled)
            {
                _logger.LogInformation("Phase 12: KoreChain anchoring disabled, skipping for bank {BankName}", bankCase.BankName);
                bankCase.State = BankCaseState.COMPLETED;
                await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
                return bankCase;
            }

            var canAnchor = await _koreChainAnchorService.CanAnchorAsync(bankCase, cancellationToken);
            if (!canAnchor)
            {
                _logger.LogWarning("Phase 12: Bank case {BankCaseId} in prohibited state for anchoring", bankCase.Id);
                bankCase.State = BankCaseState.HOLD;
                bankCase.HoldReason = "Bank case in prohibited state for KoreChain anchoring";
                await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
                return bankCase;
            }

            if (bankCase.CapabilityProof != null && bankCase.CapabilityProof.IsValid)
            {
                var capabilityReceipt = await _koreChainAnchorService.AnchorCapabilityProofAsync(
                    bankCase.CapabilityProof, cancellationToken);
                bankCase.AnchorReceipts.Add(capabilityReceipt);
                _logger.LogInformation("Phase 12: Anchored capability proof, tx: {TxHash}", capabilityReceipt.TransactionHash);
            }

            if (bankCase.GeneratedPack != null)
            {
                foreach (var mandate in bankCase.GeneratedPack.MandateLetters.Where(m => !m.IsDraft))
                {
                    var mandateReceipt = await _koreChainAnchorService.AnchorSignedMandateAsync(mandate, cancellationToken);
                    bankCase.AnchorReceipts.Add(mandateReceipt);
                    _logger.LogInformation("Phase 12: Anchored mandate {MandateId}, tx: {TxHash}", 
                        mandate.Id, mandateReceipt.TransactionHash);
                }
            }

            if (bankCase.ReconciliationReport != null && bankCase.ReconciliationReport.IsReconciled)
            {
                var reconciliationReceipt = await _koreChainAnchorService.AnchorReconciliationAsync(
                    bankCase.ReconciliationReport, cancellationToken);
                bankCase.AnchorReceipts.Add(reconciliationReceipt);
                _logger.LogInformation("Phase 12: Anchored reconciliation report, tx: {TxHash}", 
                    reconciliationReceipt.TransactionHash);
            }

            if (bankCase.BroadcastReport != null && bankCase.BroadcastReport.AllTargetsSuccessful)
            {
                var broadcastReceipt = await _koreChainAnchorService.AnchorBroadcastReceiptAsync(
                    bankCase.BroadcastReport, cancellationToken);
                bankCase.AnchorReceipts.Add(broadcastReceipt);
                _logger.LogInformation("Phase 12: Anchored broadcast receipt, tx: {TxHash}", 
                    broadcastReceipt.TransactionHash);
            }

            bankCase.State = BankCaseState.ANCHORED;
            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
            await _uvEventService.EmitAnchoredAsync(bankCase, cancellationToken);

            bankCase.State = BankCaseState.COMPLETED;
            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);

            _logger.LogInformation("Phase 12: KoreChain anchoring complete for bank {BankName}. Receipts: {Count}", 
                bankCase.BankName, bankCase.AnchorReceipts.Count);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Phase 12: Error during KoreChain anchoring for bank {BankName}", bankCase.BankName);
            bankCase.State = BankCaseState.ERROR;
            bankCase.ErrorMessage = ex.Message;
            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
            await _uvEventService.EmitErrorAsync(bankCase, ex.Message, cancellationToken);
        }

        return bankCase;
    }
}
