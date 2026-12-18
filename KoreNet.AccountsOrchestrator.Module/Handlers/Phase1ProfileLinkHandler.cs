using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.AccountsOrchestrator.Module.Handlers;

public class Phase1ProfileLinkHandler : IPhase1ProfileLinkHandler
{
    private readonly ILogger<Phase1ProfileLinkHandler> _logger;
    private readonly IBankConnectorService _bankConnectorService;
    private readonly IBankCaseRepository _bankCaseRepository;
    private readonly IUVEventService _uvEventService;
    private readonly IPackGenerationService _packGenerationService;

    public BankCasePhase Phase => BankCasePhase.Phase1_ProfileLink;

    public Phase1ProfileLinkHandler(
        ILogger<Phase1ProfileLinkHandler> logger,
        IBankConnectorService bankConnectorService,
        IBankCaseRepository bankCaseRepository,
        IUVEventService uvEventService,
        IPackGenerationService packGenerationService)
    {
        _logger = logger;
        _bankConnectorService = bankConnectorService;
        _bankCaseRepository = bankCaseRepository;
        _uvEventService = uvEventService;
        _packGenerationService = packGenerationService;
    }

    public Task<bool> CanExecuteAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        var canExecute = bankCase.State == BankCaseState.CAPABILITY_PROOF_COMPLETE ||
                         bankCase.State == BankCaseState.PROFILE_LINK_IN_PROGRESS;
        return Task.FromResult(canExecute); // Production: sync result wrapped
    }

    public async Task<BankCase> ExecuteAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Phase 1: Starting profile link for bank {BankName}", bankCase.BankName);

        bankCase.State = BankCaseState.PROFILE_LINK_IN_PROGRESS;
        bankCase.CurrentPhase = BankCasePhase.Phase1_ProfileLink;
        await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);

        try
        {
            var profileLink = await _bankConnectorService.LinkProfileAsync(bankCase.BankName, cancellationToken);
            bankCase.ProfileLink = profileLink;

            if (profileLink.ProfileFound)
            {
                _logger.LogInformation("Phase 1: Profile found for bank {BankName}, CIF: {CIF}, Accounts: {AccountCount}", 
                    bankCase.BankName, profileLink.CIF, profileLink.ExistingAccounts.Count);

                foreach (var existingAccount in profileLink.ExistingAccounts)
                {
                    bankCase.VerifiedAccounts.Add(new VerifiedAccount
                    {
                        AccountNumber = existingAccount.AccountNumber,
                        IBAN = existingAccount.IBAN,
                        Type = existingAccount.Type,
                        Currency = existingAccount.Currency,
                        State = AccountState.VERIFIED,
                        BankName = bankCase.BankName,
                        BIC = bankCase.BIC,
                        VerifiedAt = DateTime.UtcNow
                    });
                }
            }
            else if (profileLink.RequiresProfileCreation)
            {
                _logger.LogInformation("Phase 1: Profile not found for bank {BankName}, generating creation pack", 
                    bankCase.BankName);

                if (bankCase.CapabilityProof?.Introspection.SupportsAccountOpening != true)
                {
                    profileLink.CreationPack = await _packGenerationService.GenerateProfileCreationPackAsync(
                        bankCase, cancellationToken);
                    
                    bankCase.State = BankCaseState.AWAITING_BANK_ISSUANCE;
                    bankCase.HoldReason = "Profile creation pack generated - awaiting bank issuance";
                    await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
                    await _uvEventService.EmitProfileLinkCompleteAsync(bankCase, cancellationToken);
                    return bankCase;
                }
            }

            bankCase.State = BankCaseState.PROFILE_LINK_COMPLETE;
            bankCase.CurrentPhase = BankCasePhase.Phase2_AccountPlan;
            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
            await _uvEventService.EmitProfileLinkCompleteAsync(bankCase, cancellationToken);

            _logger.LogInformation("Phase 1: Profile link complete for bank {BankName}", bankCase.BankName);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Phase 1: Error during profile link for bank {BankName}", bankCase.BankName);
            bankCase.State = BankCaseState.ERROR;
            bankCase.ErrorMessage = ex.Message;
            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
            await _uvEventService.EmitErrorAsync(bankCase, ex.Message, cancellationToken);
        }

        return bankCase;
    }
}
