using Common.Fabric.Genesis;
using Common.Fabric.Genesis.Activation;
using KoreNet.Posting.Data;
using ActivationPostingType = Common.Fabric.Genesis.Activation.PostingType;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Posting.Services;

/// <summary>
/// SqlServer-backed IVaultPostingRepository for the posting service.
///
/// Replaces the Common.Fabric GenesisServiceExtensions registration, whose
/// VaultPostingRepository cannot activate (bare DbContext is unresolvable).
/// Registered after AddActivationServices in Program.cs so this wins for
/// single-service resolution while leaving Common.Fabric untouched for other hosts.
/// </summary>
public class PostingVaultRepository : IVaultPostingRepository
{
    private readonly PostingDbContext _context;

    public PostingVaultRepository(PostingDbContext context)
    {
        _context = context;
    }

    public async Task InsertPostingAsync(VaultPostingEntry posting, CancellationToken ct = default)
    {
        var entity = new VaultPostingEntity
        {
            PostingId = posting.PostingId,
            VaultId = posting.VaultId,
            EpochId = posting.EpochId,
            TransactionId = posting.TransactionId,
            Type = posting.Type.ToString(),
            Amount = posting.Amount,
            Currency = posting.Currency,
            BalanceBefore = posting.BalanceBefore,
            BalanceAfter = posting.BalanceAfter,
            Admissibility = posting.Admissibility.ToString(),
            PostedAtUtc = posting.PostedAtUtc,
            PostedBy = posting.PostedBy,
            Narrative = posting.Narrative,
            CounterpartyVaultId = posting.CounterpartyVaultId,
            ExternalReference = posting.ExternalReference,
            Hash = posting.Hash,
            PreviousPostingHash = posting.PreviousPostingHash
        };
        _context.VaultPostings.Add(entity);
        await _context.SaveChangesAsync(ct);
    }

    public async Task<VaultPostingEntry?> GetLastPostingAsync(string vaultId, string epochId, CancellationToken ct = default)
    {
        var entity = await _context.VaultPostings
            .Where(e => e.VaultId == vaultId && e.EpochId == epochId)
            .OrderByDescending(e => e.PostedAtUtc)
            .FirstOrDefaultAsync(ct);
        return entity == null ? null : ToEntry(entity);
    }

    public async Task<VaultBalanceSnapshot?> GetBalanceSnapshotAsync(string vaultId, string epochId, CancellationToken ct = default)
    {
        var entity = await _context.VaultBalanceSnapshots
            .FirstOrDefaultAsync(e => e.VaultId == vaultId && e.EpochId == epochId, ct);
        return entity == null ? null : new VaultBalanceSnapshot
        {
            VaultId = entity.VaultId,
            EpochId = entity.EpochId,
            LedgerBalance = entity.LedgerBalance,
            AvailableBalance = entity.AvailableBalance,
            PendingDebits = entity.PendingDebits,
            PendingCredits = entity.PendingCredits,
            HeldAmount = entity.HeldAmount,
            Currency = entity.Currency,
            SnapshotAtUtc = entity.SnapshotAtUtc,
            LastPostingId = entity.LastPostingId,
            BalanceHash = entity.BalanceHash
        };
    }

    public async Task UpdateBalanceSnapshotAsync(string vaultId, string epochId, decimal newBalance, string lastPostingId, string? currency = null, string? balanceHash = null, CancellationToken ct = default)
    {
        var entity = await _context.VaultBalanceSnapshots
            .FirstOrDefaultAsync(e => e.VaultId == vaultId && e.EpochId == epochId, ct);

        if (entity == null)
        {
            entity = new VaultBalanceSnapshotEntity
            {
                VaultId = vaultId,
                EpochId = epochId,
                Currency = currency ?? "USD"
            };
            _context.VaultBalanceSnapshots.Add(entity);
        }
        else if (!string.IsNullOrWhiteSpace(currency))
        {
            entity.Currency = currency;
        }

        entity.LedgerBalance = newBalance;
        entity.AvailableBalance = newBalance;
        entity.LastPostingId = lastPostingId;
        if (!string.IsNullOrWhiteSpace(balanceHash))
        {
            entity.BalanceHash = balanceHash;
        }
        entity.SnapshotAtUtc = DateTime.UtcNow;

        await _context.SaveChangesAsync(ct);
    }

    public async Task<List<VaultPostingEntry>> GetPostingHistoryAsync(string vaultId, string epochId, int limit = 100, CancellationToken ct = default)
    {
        var entities = await _context.VaultPostings
            .Where(e => e.VaultId == vaultId && e.EpochId == epochId)
            .OrderByDescending(e => e.PostedAtUtc)
            .Take(limit)
            .ToListAsync(ct);
        return entities.Select(ToEntry).ToList();
    }

    public async Task<VaultPostingEntry?> FindPostingByExternalReferenceAsync(string vaultId, string epochId, string externalReference, CancellationToken ct = default)
    {
        var entity = await _context.VaultPostings
            .Where(e => e.VaultId == vaultId && e.EpochId == epochId && e.ExternalReference == externalReference)
            .OrderByDescending(e => e.PostedAtUtc)
            .FirstOrDefaultAsync(ct);
        return entity == null ? null : ToEntry(entity);
    }

    private static VaultPostingEntry ToEntry(VaultPostingEntity e) => new()
    {
        Id = e.Id,
        PostingId = e.PostingId,
        VaultId = e.VaultId,
        EpochId = e.EpochId,
        TransactionId = e.TransactionId,
        Type = Enum.TryParse<ActivationPostingType>(e.Type, out var t) ? t : ActivationPostingType.ADJUSTMENT,
        Amount = e.Amount,
        Currency = e.Currency,
        BalanceBefore = e.BalanceBefore,
        BalanceAfter = e.BalanceAfter,
        Admissibility = Enum.TryParse<PostingAdmissibility>(e.Admissibility, out var a) ? a : PostingAdmissibility.REJECTED,
        PostedAtUtc = e.PostedAtUtc,
        PostedBy = e.PostedBy,
        Narrative = e.Narrative,
        CounterpartyVaultId = e.CounterpartyVaultId,
        ExternalReference = e.ExternalReference,
        Hash = e.Hash,
        PreviousPostingHash = e.PreviousPostingHash
    };
}
