using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.AccountsOrchestrator.Module.Handlers;

public class Phase6BankConfirmationIngestHandler : IPhase6BankConfirmationIngestHandler
{
    private readonly ILogger<Phase6BankConfirmationIngestHandler> _logger;
    private readonly IBankCaseRepository _bankCaseRepository;
    private readonly IUVEventService _uvEventService;
    private readonly IEvidenceIngestionService _evidenceIngestionService;
    private readonly IBankConnectorService _bankConnectorService;

    public BankCasePhase Phase => BankCasePhase.Phase6_BankConfirmationIngest;

    public Phase6BankConfirmationIngestHandler(
        ILogger<Phase6BankConfirmationIngestHandler> logger,
        IBankCaseRepository bankCaseRepository,
        IUVEventService uvEventService,
        IEvidenceIngestionService evidenceIngestionService,
        IBankConnectorService bankConnectorService)
    {
        _logger = logger;
        _bankCaseRepository = bankCaseRepository;
        _uvEventService = uvEventService;
        _evidenceIngestionService = evidenceIngestionService;
        _bankConnectorService = bankConnectorService;
    }

    public Task<bool> CanExecuteAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        var canExecute = bankCase.State == BankCaseState.SUBMITTED ||
                         bankCase.State == BankCaseState.AWAITING_BANK_CONFIRMATION ||
                         bankCase.State == BankCaseState.BANK_CONFIRMATION_RECEIVED;
        return Task.FromResult(canExecute); // Production: sync result wrapped
    }

    public async Task<BankCase> ExecuteAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Phase 6: Starting bank confirmation ingest for bank {BankName}", bankCase.BankName);

        bankCase.CurrentPhase = BankCasePhase.Phase6_BankConfirmationIngest;

        try
        {
            if (bankCase.BankConfirmation == null)
            {
                var confirmation = await TryFetchBankConfirmationAsync(bankCase, cancellationToken);

                if (confirmation == null)
                {
                    bankCase.State = BankCaseState.AWAITING_BANK_CONFIRMATION;
                    bankCase.HoldReason = "Awaiting bank confirmation with real identifiers (CIF, account numbers, mandate IDs)";
                    await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
                    
                    _logger.LogInformation("Phase 6: Bank {BankName} awaiting confirmation", bankCase.BankName);
                    return bankCase;
                }

                bankCase.BankConfirmation = confirmation;
            }

            var hasRequiredIdentifiers = ValidateRequiredIdentifiers(bankCase.BankConfirmation);

            if (!hasRequiredIdentifiers)
            {
                bankCase.State = BankCaseState.AWAITING_BANK_CONFIRMATION;
                bankCase.HoldReason = "Bank confirmation received but missing required identifiers";
                await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
                
                _logger.LogWarning("Phase 6: Bank {BankName} confirmation missing required identifiers", bankCase.BankName);
                return bankCase;
            }

            foreach (var confirmedAccount in bankCase.BankConfirmation.ConfirmedAccounts)
            {
                var existingVerified = bankCase.VerifiedAccounts.FirstOrDefault(a => 
                    a.AccountNumber == confirmedAccount.AccountNumber ||
                    (a.IBAN != null && a.IBAN == confirmedAccount.IBAN));

                if (existingVerified != null)
                {
                    existingVerified.State = AccountState.VERIFIED;
                    existingVerified.VerifiedAt = DateTime.UtcNow;
                }
                else
                {
                    bankCase.VerifiedAccounts.Add(new VerifiedAccount
                    {
                        AccountNumber = confirmedAccount.AccountNumber,
                        IBAN = confirmedAccount.IBAN,
                        Type = confirmedAccount.Type,
                        Currency = confirmedAccount.Currency,
                        State = AccountState.VERIFIED,
                        BankName = bankCase.BankName,
                        BIC = bankCase.BIC,
                        VerifiedAt = DateTime.UtcNow
                    });
                }
            }

            bankCase.State = BankCaseState.BANK_CONFIRMATION_RECEIVED;
            bankCase.CurrentPhase = BankCasePhase.Phase7_CustomerFacingVerification;
            bankCase.HoldReason = null;
            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);

            _logger.LogInformation("Phase 6: Bank confirmation ingest complete for bank {BankName}. CIF: {CIF}, Accounts: {AccountCount}", 
                bankCase.BankName, bankCase.BankConfirmation.CIF, bankCase.BankConfirmation.ConfirmedAccounts.Count);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Phase 6: Error during bank confirmation ingest for bank {BankName}", bankCase.BankName);
            bankCase.State = BankCaseState.ERROR;
            bankCase.ErrorMessage = ex.Message;
            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
            await _uvEventService.EmitErrorAsync(bankCase, ex.Message, cancellationToken);
        }

        return bankCase;
    }

    private async Task<BankConfirmation?> TryFetchBankConfirmationAsync(BankCase bankCase, CancellationToken cancellationToken)
    {
        if (bankCase.Submission?.Channel == SubmissionChannel.API && 
            !string.IsNullOrEmpty(bankCase.Submission.ApiResponseId))
        {
            var fromDate = bankCase.Submission.SubmittedAt.AddDays(-1);
            var toDate = DateTime.UtcNow;

            foreach (var account in bankCase.VerifiedAccounts.Where(a => !string.IsNullOrEmpty(a.AccountNumber)))
            {
                var confirmation = await _bankConnectorService.FetchStatementsAsync(
                    bankCase.BankName,
                    account.AccountNumber,
                    fromDate,
                    toDate,
                    cancellationToken);

                if (confirmation != null)
                {
                    return confirmation;
                }
            }
        }

        return null;
    }

    private bool ValidateRequiredIdentifiers(BankConfirmation confirmation)
    {
        var hasAccountIdentifiers = confirmation.ConfirmedAccounts.Count > 0 &&
            confirmation.ConfirmedAccounts.All(a => 
                !string.IsNullOrEmpty(a.AccountNumber) || !string.IsNullOrEmpty(a.IBAN));

        var hasCIF = !string.IsNullOrEmpty(confirmation.CIF) || 
                     !string.IsNullOrEmpty(confirmation.CustomerProfileId);

        return hasAccountIdentifiers && hasCIF;
    }
}
