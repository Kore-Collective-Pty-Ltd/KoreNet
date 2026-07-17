using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.AccountsOrchestrator.Module.Handlers;

public class Phase4LickHumanAckHandler : IPhase4LickHumanAckHandler
{
    private readonly ILogger<Phase4LickHumanAckHandler> _logger;
    private readonly IBankCaseRepository _bankCaseRepository;
    private readonly IUVEventService _uvEventService;
    private readonly ILickSigningService _lickSigningService;
    private readonly IHumanAckService _humanAckService;
    private readonly IKycGatingService _kycGatingService;
    private readonly IAuthorityModelService _authorityModelService;

    public BankCasePhase Phase => BankCasePhase.Phase4_LickHumanAck;

    public Phase4LickHumanAckHandler(
        ILogger<Phase4LickHumanAckHandler> logger,
        IBankCaseRepository bankCaseRepository,
        IUVEventService uvEventService,
        ILickSigningService lickSigningService,
        IHumanAckService humanAckService,
        IKycGatingService kycGatingService,
        IAuthorityModelService authorityModelService)
    {
        _logger = logger;
        _bankCaseRepository = bankCaseRepository;
        _uvEventService = uvEventService;
        _lickSigningService = lickSigningService;
        _humanAckService = humanAckService;
        _kycGatingService = kycGatingService;
        _authorityModelService = authorityModelService;
    }

    public Task<bool> CanExecuteAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        var canExecute = bankCase.State == BankCaseState.PACK_READY_FOR_SIGNATURE ||
                         bankCase.State == BankCaseState.AWAITING_HUMAN_ACK;
        return Task.FromResult(canExecute); // Production: sync result wrapped
    }

    public async Task<BankCase> ExecuteAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Phase 4: Starting LICK + HUMAN_ACK for bank {BankName}", bankCase.BankName);

        bankCase.CurrentPhase = BankCasePhase.Phase4_LickHumanAck;

        try
        {
            var canProceed = await _kycGatingService.CanProceedWithPhaseAsync(
                bankCase, BankCasePhase.Phase4_LickHumanAck, cancellationToken);

            if (!canProceed)
            {
                var pendingKyc = await _kycGatingService.GetPendingKycSignatoriesAsync(bankCase, cancellationToken);
                bankCase.State = BankCaseState.KYC_PENDING_HOLD;
                bankCase.HoldReason = $"KYC pending for required signatories: {string.Join(", ", pendingKyc)}";
                await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
                
                _logger.LogWarning("Phase 4: KYC hold for bank {BankName}: {Reason}", 
                    bankCase.BankName, bankCase.HoldReason);
                return bankCase;
            }

            var requiredSignatories = await _authorityModelService.GetRequiredSignatoriesAsync(
                "Kore Collective Pty Ltd", cancellationToken);
            
            var isQuorumValid = await _authorityModelService.ValidateQuorumAsync(
                "Kore Collective Pty Ltd", requiredSignatories.Take(2).ToList(), cancellationToken);

            if (!isQuorumValid)
            {
                bankCase.State = BankCaseState.HOLD;
                bankCase.HoldReason = "Quorum validation failed";
                await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
                return bankCase;
            }

            if (bankCase.GeneratedPack != null)
            {
                var signature = await _lickSigningService.SignBankPackageAsync(
                    bankCase.GeneratedPack, cancellationToken);
                bankCase.GeneratedPack.LickSignature = signature;
                bankCase.LickSignature = signature;
                
                _logger.LogInformation("Phase 4: LICK signature generated for bank {BankName}", bankCase.BankName);
            }

            var ackRequired = await _humanAckService.IsAckRequiredAsync(
                bankCase, BankCasePhase.Phase4_LickHumanAck, cancellationToken);

            if (ackRequired && !bankCase.HumanAckReceived)
            {
                await _humanAckService.RequestAckAsync(
                    bankCase, 
                    "HUMAN_ACK required before submission to bank", 
                    cancellationToken);
                
                _logger.LogInformation("Phase 4: HUMAN_ACK requested for bank {BankName}", bankCase.BankName);
                return bankCase;
            }

            bankCase.State = BankCaseState.SUBMISSION_IN_PROGRESS;
            bankCase.CurrentPhase = BankCasePhase.Phase5_Submission;
            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);

            _logger.LogInformation("Phase 4: LICK + HUMAN_ACK complete for bank {BankName}", bankCase.BankName);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Phase 4: Error during LICK + HUMAN_ACK for bank {BankName}", bankCase.BankName);
            bankCase.State = BankCaseState.ERROR;
            bankCase.ErrorMessage = ex.Message;
            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
            await _uvEventService.EmitErrorAsync(bankCase, ex.Message, cancellationToken);
        }

        return bankCase;
    }
}
