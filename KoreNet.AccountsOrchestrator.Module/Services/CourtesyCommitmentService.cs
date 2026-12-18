using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.AccountsOrchestrator.Module.Services;

public class CourtesyCommitmentService : ICourtesyCommitmentService
{
    private readonly ILogger<CourtesyCommitmentService> _logger;

    public CourtesyCommitmentService(ILogger<CourtesyCommitmentService> logger)
    {
        _logger = logger;
    }

    public Task<CourtesyCommitment> CreateCommitmentAsync(
        BankCase bankCase,
        string sourceAccountId,
        string targetAccountId,
        decimal amount,
        string currency,
        CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Creating courtesy commitment from {Source} to {Target} for {Amount} {Currency}",
            sourceAccountId, targetAccountId, amount, currency);

        var commitment = new CourtesyCommitment
        {
            BankCaseId = bankCase.Id,
            SourceAccountId = sourceAccountId,
            TargetAccountId = targetAccountId,
            CommittedAmount = amount,
            Currency = currency,
            State = CourtesyDepositState.COMMITMENT_DECLARED,
            DeclaredAt = DateTime.UtcNow
        };

        return Task.FromResult(commitment); // Production: sync result wrapped
    }

    public Task<CourtesyCommitment> UpdateCommitmentStateAsync(
        CourtesyCommitment commitment,
        CourtesyDepositState newState,
        CancellationToken cancellationToken = default)
    {
        var oldState = commitment.State;
        
        if (!IsValidStateTransition(oldState, newState))
        {
            throw new InvalidOperationException(
                $"Invalid state transition from {oldState} to {newState}");
        }

        commitment.State = newState;
        commitment.UpdatedAt = DateTime.UtcNow;

        if (newState == CourtesyDepositState.COMMITMENT_ACCEPTED_BY_BANK)
        {
            commitment.AcceptedAt = DateTime.UtcNow;
        }
        else if (newState == CourtesyDepositState.FUNDED)
        {
            commitment.FundedAt = DateTime.UtcNow;
        }

        _logger.LogInformation("Updated commitment {CommitmentId} state from {OldState} to {NewState}",
            commitment.Id, oldState, newState);

        return Task.FromResult(commitment); // Production: sync result wrapped
    }

    public Task<CourtesyCommitment> MarkAsFundedAsync(
        CourtesyCommitment commitment,
        string evidenceHash,
        CancellationToken cancellationToken = default)
    {
        if (commitment.State != CourtesyDepositState.COMMITMENT_ACCEPTED_BY_BANK)
        {
            throw new InvalidOperationException(
                "Commitment must be in COMMITMENT_ACCEPTED_BY_BANK state before marking as FUNDED");
        }

        commitment.State = CourtesyDepositState.FUNDED;
        commitment.FundedAt = DateTime.UtcNow;
        commitment.FundingEvidenceHash = evidenceHash;
        commitment.UpdatedAt = DateTime.UtcNow;

        _logger.LogInformation("Marked commitment {CommitmentId} as FUNDED with evidence {Hash}",
            commitment.Id, evidenceHash);

        return Task.FromResult(commitment); // Production: sync result wrapped
    }

    public Task<bool> ValidateCommitmentAsync(
        CourtesyCommitment commitment,
        CancellationToken cancellationToken = default)
    {
        var isValid = !string.IsNullOrEmpty(commitment.SourceAccountId) &&
                      !string.IsNullOrEmpty(commitment.TargetAccountId) &&
                      commitment.CommittedAmount >= 0 &&
                      !string.IsNullOrEmpty(commitment.Currency);

        return Task.FromResult(isValid); // Production: sync result wrapped
    }

    private bool IsValidStateTransition(CourtesyDepositState from, CourtesyDepositState to)
    {
        return (from, to) switch
        {
            (CourtesyDepositState.COMMITMENT_DECLARED, CourtesyDepositState.COMMITMENT_ACCEPTED_BY_BANK) => true,
            (CourtesyDepositState.COMMITMENT_ACCEPTED_BY_BANK, CourtesyDepositState.FUNDED) => true,
            _ => false
        };
    }
}
