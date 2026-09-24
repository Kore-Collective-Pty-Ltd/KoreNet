using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.AccountsOrchestrator.Module.Handlers;

public class Phase2AccountPlanHandler : IPhase2AccountPlanHandler
{
    private readonly ILogger<Phase2AccountPlanHandler> _logger;
    private readonly IBankCaseRepository _bankCaseRepository;
    private readonly IUVEventService _uvEventService;

    public BankCasePhase Phase => BankCasePhase.Phase2_AccountPlan;

    public Phase2AccountPlanHandler(
        ILogger<Phase2AccountPlanHandler> logger,
        IBankCaseRepository bankCaseRepository,
        IUVEventService uvEventService)
    {
        _logger = logger;
        _bankCaseRepository = bankCaseRepository;
        _uvEventService = uvEventService;
    }

    public Task<bool> CanExecuteAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        var canExecute = bankCase.State == BankCaseState.PROFILE_LINK_COMPLETE ||
                         bankCase.State == BankCaseState.ACCOUNT_PLAN_IN_PROGRESS;
        return Task.FromResult(canExecute); // Production: sync result wrapped
    }

    public async Task<BankCase> ExecuteAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Phase 2: Starting account plan for bank {BankName}", bankCase.BankName);

        bankCase.State = BankCaseState.ACCOUNT_PLAN_IN_PROGRESS;
        bankCase.CurrentPhase = BankCasePhase.Phase2_AccountPlan;
        await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);

        try
        {
            var accountPlan = new AccountPlan();
            var existingAccounts = bankCase.ProfileLink?.ExistingAccounts ?? new List<ExistingAccount>();

            var requiredAccountTypes = new[]
            {
                (AccountType.Treasury, "ZAR", "Treasury operations"),
                (AccountType.Custodial, "ZAR", "Custodial/Omnibus account"),
                (AccountType.Settlement, "ZAR", "Settlement/Clearing account"),
                (AccountType.Treasury, "USD", "USD Treasury operations"),
                (AccountType.Treasury, "EUR", "EUR Treasury operations")
            };

            foreach (var (type, currency, purpose) in requiredAccountTypes)
            {
                var existingAccount = existingAccounts.FirstOrDefault(a => 
                    a.Type == type && a.Currency == currency);

                if (existingAccount != null)
                {
                    accountPlan.Amendments.Add(new AccountAmendment
                    {
                        AccountNumber = existingAccount.AccountNumber,
                        AmendmentType = "UPDATE_CONTACTS_BENEFICIARIES",
                        Changes = new Dictionary<string, string>
                        {
                            { "Purpose", purpose },
                            { "UpdatedAt", DateTime.UtcNow.ToString("O") }
                        }
                    });

                    _logger.LogInformation("Phase 2: Planning amendment for existing {Type} account {AccountNumber}", 
                        type, existingAccount.AccountNumber);
                }
                else
                {
                    accountPlan.PlannedAccounts.Add(new PlannedAccount
                    {
                        Type = type,
                        Currency = currency,
                        Purpose = purpose,
                        IsNew = true
                    });

                    _logger.LogInformation("Phase 2: Planning new {Type} account in {Currency}", type, currency);
                }
            }

            if (bankCase.CapabilityProof?.Introspection.SupportsMandates == true)
            {
                var correspondentAccount = existingAccounts.FirstOrDefault(a => 
                    a.Type == AccountType.Correspondent || a.Type == AccountType.Nostro);

                if (correspondentAccount == null)
                {
                    accountPlan.PlannedAccounts.Add(new PlannedAccount
                    {
                        Type = AccountType.Correspondent,
                        Currency = "USD",
                        Purpose = "Correspondent/Nostro account for international settlements",
                        IsNew = true
                    });
                }
            }

            bankCase.AccountPlan = accountPlan;
            bankCase.State = BankCaseState.ACCOUNT_PLAN_COMPLETE;
            bankCase.CurrentPhase = BankCasePhase.Phase3_PackGeneration;
            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);

            _logger.LogInformation("Phase 2: Account plan complete for bank {BankName}. New: {NewCount}, Amendments: {AmendCount}", 
                bankCase.BankName, accountPlan.PlannedAccounts.Count, accountPlan.Amendments.Count);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Phase 2: Error during account plan for bank {BankName}", bankCase.BankName);
            bankCase.State = BankCaseState.ERROR;
            bankCase.ErrorMessage = ex.Message;
            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
            await _uvEventService.EmitErrorAsync(bankCase, ex.Message, cancellationToken);
        }

        return bankCase;
    }
}
