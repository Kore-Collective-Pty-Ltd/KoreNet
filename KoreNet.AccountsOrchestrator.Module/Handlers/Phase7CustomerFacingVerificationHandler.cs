using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.AccountsOrchestrator.Module.Handlers;

public class Phase7CustomerFacingVerificationHandler : IPhase7CustomerFacingVerificationHandler
{
    private readonly ILogger<Phase7CustomerFacingVerificationHandler> _logger;
    private readonly IBankCaseRepository _bankCaseRepository;
    private readonly IUVEventService _uvEventService;
    private readonly IBankConnectorService _bankConnectorService;
    private readonly IEvidenceIngestionService _evidenceIngestionService;

    public BankCasePhase Phase => BankCasePhase.Phase7_CustomerFacingVerification;

    public Phase7CustomerFacingVerificationHandler(
        ILogger<Phase7CustomerFacingVerificationHandler> logger,
        IBankCaseRepository bankCaseRepository,
        IUVEventService uvEventService,
        IBankConnectorService bankConnectorService,
        IEvidenceIngestionService evidenceIngestionService)
    {
        _logger = logger;
        _bankCaseRepository = bankCaseRepository;
        _uvEventService = uvEventService;
        _bankConnectorService = bankConnectorService;
        _evidenceIngestionService = evidenceIngestionService;
    }

    public Task<bool> CanExecuteAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        var canExecute = bankCase.State == BankCaseState.BANK_CONFIRMATION_RECEIVED ||
                         bankCase.State == BankCaseState.CUSTOMER_FACING_VERIFICATION_IN_PROGRESS;
        return Task.FromResult(canExecute); // Production: sync result wrapped
    }

    public async Task<BankCase> ExecuteAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Phase 7: Starting customer-facing verification for bank {BankName}", bankCase.BankName);

        bankCase.State = BankCaseState.CUSTOMER_FACING_VERIFICATION_IN_PROGRESS;
        bankCase.CurrentPhase = BankCasePhase.Phase7_CustomerFacingVerification;
        await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);

        try
        {
            var allAccountsVerified = true;

            foreach (var account in bankCase.VerifiedAccounts.Where(a => a.State == AccountState.VERIFIED))
            {
                var hasStatementEvidence = await VerifyAccountWithStatementAsync(bankCase, account, cancellationToken);

                if (hasStatementEvidence)
                {
                    account.State = AccountState.ACTIVE_CUSTOMER_FACING;
                    _logger.LogInformation("Phase 7: Account {AccountNumber} marked as ACTIVE_CUSTOMER_FACING", 
                        account.AccountNumber);
                }
                else
                {
                    allAccountsVerified = false;
                    _logger.LogWarning("Phase 7: Account {AccountNumber} awaiting statement evidence", 
                        account.AccountNumber);
                }
            }

            if (!allAccountsVerified)
            {
                var verifiedCount = bankCase.VerifiedAccounts.Count(a => a.State == AccountState.ACTIVE_CUSTOMER_FACING);
                var totalCount = bankCase.VerifiedAccounts.Count;

                if (verifiedCount == 0)
                {
                    bankCase.State = BankCaseState.HOLD;
                    bankCase.HoldReason = "No accounts have statement/portal evidence for customer-facing verification";
                    await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
                    return bankCase;
                }

                _logger.LogWarning("Phase 7: Partial verification for bank {BankName}: {Verified}/{Total} accounts verified", 
                    bankCase.BankName, verifiedCount, totalCount);
            }

            bankCase.State = BankCaseState.VERIFIED;
            bankCase.CurrentPhase = BankCasePhase.Phase8_CourtesyDepositCommitments;
            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
            await _uvEventService.EmitVerifiedAsync(bankCase, cancellationToken);

            _logger.LogInformation("Phase 7: Customer-facing verification complete for bank {BankName}", bankCase.BankName);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Phase 7: Error during customer-facing verification for bank {BankName}", bankCase.BankName);
            bankCase.State = BankCaseState.ERROR;
            bankCase.ErrorMessage = ex.Message;
            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
            await _uvEventService.EmitErrorAsync(bankCase, ex.Message, cancellationToken);
        }

        return bankCase;
    }

    private async Task<bool> VerifyAccountWithStatementAsync(BankCase bankCase, VerifiedAccount account, CancellationToken cancellationToken)
    {
        try
        {
            var fromDate = DateTime.UtcNow.AddDays(-30);
            var toDate = DateTime.UtcNow;

            var confirmation = await _bankConnectorService.FetchStatementsAsync(
                bankCase.BankName,
                account.AccountNumber,
                fromDate,
                toDate,
                cancellationToken);

            if (confirmation != null && !string.IsNullOrEmpty(confirmation.RawEvidenceHash))
            {
                account.StatementEvidenceHash = confirmation.RawEvidenceHash;
                return true;
            }

            if (!string.IsNullOrEmpty(bankCase.BankConfirmation?.RawEvidenceHash))
            {
                account.PortalEvidenceHash = bankCase.BankConfirmation.RawEvidenceHash;
                return true;
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Phase 7: Failed to fetch statement for account {AccountNumber}", account.AccountNumber);
        }

        return false;
    }
}
