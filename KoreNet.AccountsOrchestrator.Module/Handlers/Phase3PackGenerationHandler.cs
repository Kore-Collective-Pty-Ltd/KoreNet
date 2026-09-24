using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.AccountsOrchestrator.Module.Handlers;

public class Phase3PackGenerationHandler : IPhase3PackGenerationHandler
{
    private readonly ILogger<Phase3PackGenerationHandler> _logger;
    private readonly IBankCaseRepository _bankCaseRepository;
    private readonly IUVEventService _uvEventService;
    private readonly IPackGenerationService _packGenerationService;
    private readonly IKycGatingService _kycGatingService;

    public BankCasePhase Phase => BankCasePhase.Phase3_PackGeneration;

    public Phase3PackGenerationHandler(
        ILogger<Phase3PackGenerationHandler> logger,
        IBankCaseRepository bankCaseRepository,
        IUVEventService uvEventService,
        IPackGenerationService packGenerationService,
        IKycGatingService kycGatingService)
    {
        _logger = logger;
        _bankCaseRepository = bankCaseRepository;
        _uvEventService = uvEventService;
        _packGenerationService = packGenerationService;
        _kycGatingService = kycGatingService;
    }

    public Task<bool> CanExecuteAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        var canExecute = bankCase.State == BankCaseState.ACCOUNT_PLAN_COMPLETE ||
                         bankCase.State == BankCaseState.PACK_GENERATION_IN_PROGRESS;
        return Task.FromResult(canExecute); // Production: sync result wrapped
    }

    public async Task<BankCase> ExecuteAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Phase 3: Starting pack generation for bank {BankName}", bankCase.BankName);

        bankCase.State = BankCaseState.PACK_GENERATION_IN_PROGRESS;
        bankCase.CurrentPhase = BankCasePhase.Phase3_PackGeneration;
        await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);

        try
        {
            var pendingKyc = await _kycGatingService.GetPendingKycSignatoriesAsync(bankCase, cancellationToken);

            var package = await _packGenerationService.GeneratePackageAsync(bankCase, cancellationToken);
            bankCase.GeneratedPack = package;

            foreach (var mandate in package.MandateLetters)
            {
                var mandateSignatories = mandate.AuthorizedSignatories;
                var pendingForMandate = pendingKyc.Where(p => mandateSignatories.Contains(p)).ToList();
                
                if (pendingForMandate.Count > 0)
                {
                    mandate.IsDraft = true;
                    mandate.DraftReason = $"KYC pending for: {string.Join(", ", pendingForMandate)}";
                    _logger.LogWarning("Phase 3: Mandate {MandateId} marked as DRAFT due to pending KYC", mandate.Id);
                }
            }

            bankCase.State = BankCaseState.PACK_READY_FOR_SIGNATURE;
            bankCase.CurrentPhase = BankCasePhase.Phase4_LickHumanAck;
            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
            await _uvEventService.EmitPackReadyForSignatureAsync(bankCase, cancellationToken);

            _logger.LogInformation("Phase 3: Pack generation complete for bank {BankName}. Package ID: {PackageId}", 
                bankCase.BankName, package.Id);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Phase 3: Error during pack generation for bank {BankName}", bankCase.BankName);
            bankCase.State = BankCaseState.ERROR;
            bankCase.ErrorMessage = ex.Message;
            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
            await _uvEventService.EmitErrorAsync(bankCase, ex.Message, cancellationToken);
        }

        return bankCase;
    }
}
