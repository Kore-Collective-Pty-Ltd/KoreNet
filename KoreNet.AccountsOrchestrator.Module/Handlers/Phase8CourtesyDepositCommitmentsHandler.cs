using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.AccountsOrchestrator.Module.Handlers;

public class Phase8CourtesyDepositCommitmentsHandler : IPhase8CourtesyDepositCommitmentsHandler
{
    private readonly ILogger<Phase8CourtesyDepositCommitmentsHandler> _logger;
    private readonly IBankCaseRepository _bankCaseRepository;
    private readonly IUVEventService _uvEventService;
    private readonly ICourtesyCommitmentService _courtesyCommitmentService;
    private readonly IHumanAckService _humanAckService;

    public BankCasePhase Phase => BankCasePhase.Phase8_CourtesyDepositCommitments;

    public Phase8CourtesyDepositCommitmentsHandler(
        ILogger<Phase8CourtesyDepositCommitmentsHandler> logger,
        IBankCaseRepository bankCaseRepository,
        IUVEventService uvEventService,
        ICourtesyCommitmentService courtesyCommitmentService,
        IHumanAckService humanAckService)
    {
        _logger = logger;
        _bankCaseRepository = bankCaseRepository;
        _uvEventService = uvEventService;
        _courtesyCommitmentService = courtesyCommitmentService;
        _humanAckService = humanAckService;
    }

    public Task<bool> CanExecuteAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        var canExecute = bankCase.State == BankCaseState.VERIFIED ||
                         bankCase.State == BankCaseState.COURTESY_COMMITMENT_IN_PROGRESS;
        return Task.FromResult(canExecute); // Production: sync result wrapped
    }

    public async Task<BankCase> ExecuteAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Phase 8: Starting courtesy deposit commitments for bank {BankName}", bankCase.BankName);

        bankCase.State = BankCaseState.COURTESY_COMMITMENT_IN_PROGRESS;
        bankCase.CurrentPhase = BankCasePhase.Phase8_CourtesyDepositCommitments;
        await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);

        try
        {
            var activeAccounts = bankCase.VerifiedAccounts
                .Where(a => a.State == AccountState.ACTIVE_CUSTOMER_FACING)
                .ToList();

            if (activeAccounts.Count == 0)
            {
                _logger.LogInformation("Phase 8: No active customer-facing accounts for bank {BankName}, skipping courtesy deposits", 
                    bankCase.BankName);
                
                bankCase.State = BankCaseState.COURTESY_COMMITMENT_COMPLETE;
                bankCase.CurrentPhase = BankCasePhase.Phase9_CreditFacilities;
                await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
                return bankCase;
            }

            var treasuryAccount = activeAccounts.FirstOrDefault(a => a.Type == AccountType.Treasury);
            var settlementAccount = activeAccounts.FirstOrDefault(a => a.Type == AccountType.Settlement);

            if (treasuryAccount != null && settlementAccount != null)
            {
                var existingCommitment = bankCase.CourtesyCommitments.FirstOrDefault(c => 
                    c.SourceAccountId == treasuryAccount.Id && 
                    c.TargetAccountId == settlementAccount.Id);

                if (existingCommitment == null)
                {
                    var commitment = await _courtesyCommitmentService.CreateCommitmentAsync(
                        bankCase,
                        treasuryAccount.Id,
                        settlementAccount.Id,
                        0,
                        treasuryAccount.Currency,
                        cancellationToken);

                    bankCase.CourtesyCommitments.Add(commitment);

                    _logger.LogInformation("Phase 8: Created courtesy commitment {CommitmentId} from {Source} to {Target}", 
                        commitment.Id, treasuryAccount.AccountNumber, settlementAccount.AccountNumber);
                }
            }

            foreach (var commitment in bankCase.CourtesyCommitments)
            {
                if (commitment.State == CourtesyDepositState.COMMITMENT_DECLARED)
                {
                    _logger.LogInformation("Phase 8: Commitment {CommitmentId} is COMMITMENT_DECLARED, awaiting bank acceptance", 
                        commitment.Id);
                }
            }

            bankCase.State = BankCaseState.COURTESY_COMMITMENT_COMPLETE;
            bankCase.CurrentPhase = BankCasePhase.Phase9_CreditFacilities;
            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);

            _logger.LogInformation("Phase 8: Courtesy deposit commitments complete for bank {BankName}. Commitments: {Count}", 
                bankCase.BankName, bankCase.CourtesyCommitments.Count);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Phase 8: Error during courtesy deposit commitments for bank {BankName}", bankCase.BankName);
            bankCase.State = BankCaseState.ERROR;
            bankCase.ErrorMessage = ex.Message;
            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
            await _uvEventService.EmitErrorAsync(bankCase, ex.Message, cancellationToken);
        }

        return bankCase;
    }
}
