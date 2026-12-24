using System.Data;
using Fabric.Data.Data;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.API.Services;

public sealed record NostroPartialFundingRecoveryRequest(
    string SourceVaultId,
    string TargetNostroAccountId,
    double Amount,
    string Currency,
    string PaymentReference,
    double ExpectedSourceBalanceAfterDebit,
    double ExpectedTargetBalanceBeforeCredit);

public sealed record NostroPartialFundingRecoveryResult(
    string TransactionId,
    string PaymentId,
    string Uetr,
    double SourceBalance,
    double TargetBalance,
    bool AlreadyRecovered);

public interface INostroPartialFundingRecoveryService
{
    Task<NostroPartialFundingRecoveryResult> RecoverAsync(
        NostroPartialFundingRecoveryRequest request,
        CancellationToken cancellationToken);
}

public sealed class NostroPartialFundingRecoveryService : INostroPartialFundingRecoveryService
{
    private readonly FabricDbContext _context;

    public NostroPartialFundingRecoveryService(FabricDbContext context)
    {
        _context = context;
    }

    public async Task<NostroPartialFundingRecoveryResult> RecoverAsync(
        NostroPartialFundingRecoveryRequest request,
        CancellationToken cancellationToken)
    {
        Validate(request);

        await using var databaseTransaction = await _context.Database.BeginTransactionAsync(
            IsolationLevel.Serializable,
            cancellationToken);

        var matchingTransactions = await _context.NostroTransactions
            .Where(transaction =>
                transaction.SourceVaultId == request.SourceVaultId
                && transaction.TargetNostroAccountId == request.TargetNostroAccountId
                && transaction.Amount == request.Amount
                && transaction.Currency == request.Currency
                && transaction.PaymentReference == request.PaymentReference
                && transaction.Status == "COMPLETED")
            .OrderByDescending(transaction => transaction.CreatedAt)
            .Take(2)
            .ToListAsync(cancellationToken);

        if (matchingTransactions.Count != 1)
        {
            throw new InvalidOperationException(
                $"Expected exactly one matching completed transaction; found {matchingTransactions.Count}.");
        }

        var sourceVault = await _context.Vaults.SingleOrDefaultAsync(
            vault => vault.Id == request.SourceVaultId,
            cancellationToken)
            ?? throw new InvalidOperationException("Source vault was not found.");

        var targetAccount = await _context.NostroAccounts.SingleOrDefaultAsync(
            account => account.NostroAccountId == request.TargetNostroAccountId,
            cancellationToken)
            ?? throw new InvalidOperationException("Target Nostro account was not found.");

        if (sourceVault.Balance != request.ExpectedSourceBalanceAfterDebit)
        {
            throw new InvalidOperationException(
                $"Source balance mismatch. Expected {request.ExpectedSourceBalanceAfterDebit}, found {sourceVault.Balance}.");
        }

        var recoveredTargetBalance = request.ExpectedTargetBalanceBeforeCredit + request.Amount;
        if (targetAccount.CurrentBalance == recoveredTargetBalance)
        {
            await databaseTransaction.CommitAsync(cancellationToken);
            return BuildResult(matchingTransactions[0], sourceVault.Balance, targetAccount.CurrentBalance, true);
        }

        if (targetAccount.CurrentBalance != request.ExpectedTargetBalanceBeforeCredit)
        {
            throw new InvalidOperationException(
                $"Target balance mismatch. Expected {request.ExpectedTargetBalanceBeforeCredit}, found {targetAccount.CurrentBalance}.");
        }

        targetAccount.CurrentBalance = recoveredTargetBalance;
        targetAccount.LastReconciliationDate = NormalizeUtc(targetAccount.LastReconciliationDate);
        targetAccount.LastTransactionDate = DateTime.UtcNow;
        targetAccount.CreatedAt = NormalizeUtc(targetAccount.CreatedAt);
        targetAccount.UpdatedAt = DateTime.UtcNow;

        await _context.SaveChangesAsync(cancellationToken);
        await databaseTransaction.CommitAsync(cancellationToken);

        return BuildResult(matchingTransactions[0], sourceVault.Balance, targetAccount.CurrentBalance, false);
    }

    private static void Validate(NostroPartialFundingRecoveryRequest request)
    {
        if (string.IsNullOrWhiteSpace(request.SourceVaultId)
            || string.IsNullOrWhiteSpace(request.TargetNostroAccountId)
            || string.IsNullOrWhiteSpace(request.Currency)
            || string.IsNullOrWhiteSpace(request.PaymentReference)
            || request.Amount <= 0)
        {
            throw new ArgumentException("Complete transaction identity and a positive amount are required.");
        }
    }

    private static DateTime NormalizeUtc(DateTime value) => value.Kind switch
    {
        DateTimeKind.Utc => value,
        DateTimeKind.Local => value.ToUniversalTime(),
        _ => DateTime.SpecifyKind(value, DateTimeKind.Utc)
    };

    private static DateTime? NormalizeUtc(DateTime? value) =>
        value.HasValue ? NormalizeUtc(value.Value) : null;

    private static NostroPartialFundingRecoveryResult BuildResult(
        Fabric.Data.Entities.NostroTransactionEntity transaction,
        double sourceBalance,
        double targetBalance,
        bool alreadyRecovered) => new(
            transaction.TransactionId,
            transaction.PaymentId,
            transaction.UETR,
            sourceBalance,
            targetBalance,
            alreadyRecovered);
}