using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.AccountsOrchestrator.Module.Handlers;

public class Phase0CapabilityProofHandler : IPhase0CapabilityProofHandler
{
    private readonly ILogger<Phase0CapabilityProofHandler> _logger;
    private readonly IBankConnectorService _bankConnectorService;
    private readonly IBankCaseRepository _bankCaseRepository;
    private readonly IUVEventService _uvEventService;

    public BankCasePhase Phase => BankCasePhase.Phase0_CapabilityProof;

    public Phase0CapabilityProofHandler(
        ILogger<Phase0CapabilityProofHandler> logger,
        IBankConnectorService bankConnectorService,
        IBankCaseRepository bankCaseRepository,
        IUVEventService uvEventService)
    {
        _logger = logger;
        _bankConnectorService = bankConnectorService;
        _bankCaseRepository = bankCaseRepository;
        _uvEventService = uvEventService;
    }

    public Task<bool> CanExecuteAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        var canExecute = bankCase.State == BankCaseState.PENDING ||
                         bankCase.State == BankCaseState.CAPABILITY_PROOF_IN_PROGRESS;
        return Task.FromResult(canExecute); // Production: sync result wrapped
    }

    public async Task<BankCase> ExecuteAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Phase 0: Starting capability proof for bank {BankName}", bankCase.BankName);

        bankCase.State = BankCaseState.CAPABILITY_PROOF_IN_PROGRESS;
        bankCase.CurrentPhase = BankCasePhase.Phase0_CapabilityProof;
        await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);

        try
        {
            var capabilityProof = await _bankConnectorService.ProbeCapabilitiesAsync(
                bankCase.BankName, cancellationToken);

            bankCase.CapabilityProof = capabilityProof;

            if (!capabilityProof.IsValid)
            {
                _logger.LogWarning("Capability proof failed for bank {BankName}: {Reason}", 
                    bankCase.BankName, capabilityProof.FailureReason);

                if (capabilityProof.FailureReason?.Contains("permission", StringComparison.OrdinalIgnoreCase) == true ||
                    capabilityProof.FailureReason?.Contains("unauthorized", StringComparison.OrdinalIgnoreCase) == true)
                {
                    bankCase.State = BankCaseState.PERMISSION_INSUFFICIENT;
                    bankCase.ErrorMessage = capabilityProof.FailureReason;
                }
                else
                {
                    bankCase.State = BankCaseState.MANUAL_ONLY;
                    bankCase.ErrorMessage = capabilityProof.FailureReason;
                }

                await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
                await _uvEventService.EmitErrorAsync(bankCase, capabilityProof.FailureReason ?? "Capability proof failed", cancellationToken);
                return bankCase;
            }

            bankCase.State = BankCaseState.CAPABILITY_PROOF_COMPLETE;
            bankCase.CurrentPhase = BankCasePhase.Phase1_ProfileLink;
            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
            await _uvEventService.EmitCapabilityProofCompleteAsync(bankCase, cancellationToken);

            _logger.LogInformation("Phase 0: Capability proof complete for bank {BankName}, hash: {Hash}", 
                bankCase.BankName, capabilityProof.Hash);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Phase 0: Error during capability proof for bank {BankName}", bankCase.BankName);
            bankCase.State = BankCaseState.ERROR;
            bankCase.ErrorMessage = ex.Message;
            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
            await _uvEventService.EmitErrorAsync(bankCase, ex.Message, cancellationToken);
        }

        return bankCase;
    }
}
