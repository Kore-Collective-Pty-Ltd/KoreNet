using System.Data;
using System.Text.Json;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.API.Services;

public sealed record AtomicVaultTransferRequest(
    string TransferId,
    string SourceVaultId,
    string DestinationVaultId,
    decimal Amount,
    string Currency,
    string Reference,
    double ExpectedSourceBalance,
    double ExpectedDestinationBalance);

public sealed record AtomicVaultTransferResult(
    string TransferId,
    string SourceVaultId,
    string DestinationVaultId,
    decimal Amount,
    string Currency,
    double SourceBalance,
    double DestinationBalance,
    bool AlreadyCompleted);

public interface IAtomicVaultTransferService
{
    Task<AtomicVaultTransferResult> TransferAsync(
        AtomicVaultTransferRequest request,
        string initiatedBy,
        CancellationToken cancellationToken);
}

public sealed class AtomicVaultTransferService : IAtomicVaultTransferService
{
    private readonly FabricDbContext _context;

    public AtomicVaultTransferService(FabricDbContext context)
    {
        _context = context;
    }

    public async Task<AtomicVaultTransferResult> TransferAsync(
        AtomicVaultTransferRequest request,
        string initiatedBy,
        CancellationToken cancellationToken)
    {
        ValidateRequest(request);

        await using var transaction = await _context.Database.BeginTransactionAsync(
            IsolationLevel.Serializable,
            cancellationToken);

        var existing = await _context.TreasuryTransfers.SingleOrDefaultAsync(
            transfer => transfer.TransferId == request.TransferId,
            cancellationToken);
        if (existing is not null)
        {
            ValidateReplay(existing, request);
            var replaySource = await GetVaultAsync(request.SourceVaultId, cancellationToken);
            var replayDestination = await GetVaultAsync(request.DestinationVaultId, cancellationToken);
            await transaction.CommitAsync(cancellationToken);
            return BuildResult(request, replaySource.Balance, replayDestination.Balance, true);
        }

        var source = await GetVaultAsync(request.SourceVaultId, cancellationToken);
        var destination = await GetVaultAsync(request.DestinationVaultId, cancellationToken);

        ValidateVaults(source, destination, request);
        await ValidateLimitsAsync(source, request, cancellationToken);

        source.Balance -= (double)request.Amount;
        source.LastModified = DateTime.UtcNow;
        destination.Balance += (double)request.Amount;
        destination.LastModified = DateTime.UtcNow;

        _context.TreasuryTransfers.Add(new TreasuryTransfer
        {
            TransferId = request.TransferId,
            FromVaultId = request.SourceVaultId,
            ToRecipientCode = request.DestinationVaultId,
            Amount = request.Amount,
            Currency = request.Currency,
            TransferType = "INTERNAL_VAULT_HYDRATION",
            Status = TransferStatus.Completed,
            Provider = "KoreNet Fabric",
            Method = "ATOMIC_VAULT_TRANSFER",
            DestinationDetails = JsonSerializer.Serialize(new
            {
                destinationVaultId = request.DestinationVaultId
            }),
            Metadata = JsonSerializer.Serialize(new
            {
                request.Reference,
                request.ExpectedSourceBalance,
                request.ExpectedDestinationBalance
            }),
            CreatedAt = DateTime.UtcNow,
            CompletedAt = DateTime.UtcNow,
            InitiatedBy = initiatedBy,
            AttemptCount = 1,
            MovementStatus = TransferStatus.Completed
        });

        await _context.SaveChangesAsync(cancellationToken);
        await transaction.CommitAsync(cancellationToken);

        return BuildResult(request, source.Balance, destination.Balance, false);
    }

    private async Task<VaultRecord> GetVaultAsync(string vaultId, CancellationToken cancellationToken) =>
        await _context.Vaults.SingleOrDefaultAsync(
            vault => vault.Id == vaultId,
            cancellationToken)
        ?? throw new InvalidOperationException($"Vault {vaultId} was not found.");

    private async Task ValidateLimitsAsync(
        VaultRecord source,
        AtomicVaultTransferRequest request,
        CancellationToken cancellationToken)
    {
        if ((double)request.Amount > source.PerTxLimit)
        {
            throw new InvalidOperationException(
                $"Amount {request.Amount} exceeds source per-transaction limit {source.PerTxLimit}.");
        }

        var now = DateTime.UtcNow;
        var dayStart = now.Date;
        var weekStart = dayStart.AddDays(-((7 + (int)dayStart.DayOfWeek - (int)DayOfWeek.Monday) % 7));
        var completed = _context.TreasuryTransfers.Where(transfer =>
            transfer.FromVaultId == request.SourceVaultId
            && transfer.Status == TransferStatus.Completed);
        var dailyTotal = await completed
            .Where(transfer => transfer.CompletedAt >= dayStart)
            .SumAsync(transfer => (decimal?)transfer.Amount, cancellationToken) ?? 0m;
        var weeklyTotal = await completed
            .Where(transfer => transfer.CompletedAt >= weekStart)
            .SumAsync(transfer => (decimal?)transfer.Amount, cancellationToken) ?? 0m;

        if (dailyTotal + request.Amount > (decimal)source.DailyLimit)
        {
            throw new InvalidOperationException("Transfer would exceed the source daily limit.");
        }
        if (weeklyTotal + request.Amount > (decimal)source.WeeklyLimit)
        {
            throw new InvalidOperationException("Transfer would exceed the source weekly limit.");
        }
    }

    private static void ValidateRequest(AtomicVaultTransferRequest request)
    {
        if (string.IsNullOrWhiteSpace(request.TransferId)
            || request.TransferId.Length > 50
            || string.IsNullOrWhiteSpace(request.SourceVaultId)
            || string.IsNullOrWhiteSpace(request.DestinationVaultId)
            || request.SourceVaultId == request.DestinationVaultId
            || request.Amount <= 0
            || string.IsNullOrWhiteSpace(request.Currency)
            || string.IsNullOrWhiteSpace(request.Reference))
        {
            throw new ArgumentException("A valid transfer ID, distinct vaults, positive amount, currency, and reference are required.");
        }
    }

    private static void ValidateVaults(
        VaultRecord source,
        VaultRecord destination,
        AtomicVaultTransferRequest request)
    {
        if (source.IsLocked || destination.IsLocked)
        {
            throw new InvalidOperationException("Source and destination vaults must be unlocked.");
        }
        if (!string.Equals(source.Currency, request.Currency, StringComparison.OrdinalIgnoreCase)
            || !string.Equals(destination.Currency, request.Currency, StringComparison.OrdinalIgnoreCase))
        {
            throw new InvalidOperationException("Source, destination, and transfer currencies must match.");
        }
        if (source.Balance != request.ExpectedSourceBalance)
        {
            throw new InvalidOperationException(
                $"Source balance mismatch. Expected {request.ExpectedSourceBalance}, found {source.Balance}.");
        }
        if (destination.Balance != request.ExpectedDestinationBalance)
        {
            throw new InvalidOperationException(
                $"Destination balance mismatch. Expected {request.ExpectedDestinationBalance}, found {destination.Balance}.");
        }
        if (source.Balance < (double)request.Amount)
        {
            throw new InvalidOperationException("Source vault has insufficient funds.");
        }
    }

    private static void ValidateReplay(TreasuryTransfer existing, AtomicVaultTransferRequest request)
    {
        if (existing.Status != TransferStatus.Completed
            || existing.FromVaultId != request.SourceVaultId
            || existing.ToRecipientCode != request.DestinationVaultId
            || existing.Amount != request.Amount
            || !string.Equals(existing.Currency, request.Currency, StringComparison.OrdinalIgnoreCase)
            || existing.TransferType != "INTERNAL_VAULT_HYDRATION")
        {
            throw new InvalidOperationException("Transfer ID is already bound to a different operation.");
        }
    }

    private static AtomicVaultTransferResult BuildResult(
        AtomicVaultTransferRequest request,
        double sourceBalance,
        double destinationBalance,
        bool alreadyCompleted) => new(
            request.TransferId,
            request.SourceVaultId,
            request.DestinationVaultId,
            request.Amount,
            request.Currency,
            sourceBalance,
            destinationBalance,
            alreadyCompleted);
}