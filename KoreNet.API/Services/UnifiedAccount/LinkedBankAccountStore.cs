using Common.Fabric.Services.UnifiedAccount;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.API.Services.UnifiedAccount;

public sealed class LinkedBankAccountStore : ILinkedBankAccountStore
{
    private readonly FabricDbContext _db;

    public LinkedBankAccountStore(FabricDbContext db)
    {
        _db = db;
    }

    public async Task<LinkedBankAccountEntry?> GetByVaultIdAsync(
        string vaultId,
        CancellationToken ct = default)
    {
        var entity = await _db.LinkedBankAccounts
            .FirstOrDefaultAsync(account => account.VaultId == vaultId, ct);
        return entity is null ? null : Map(entity);
    }

    public async Task<List<LinkedBankAccountEntry>> GetAllByKoreIdAsync(
        string koreId,
        CancellationToken ct = default)
    {
        var entities = await _db.LinkedBankAccounts
            .Where(account => account.KoreId == koreId)
            .ToListAsync(ct);
        return entities.Select(Map).ToList();
    }

    public async Task<string> CreateAsync(
        LinkedBankAccountEntry entry,
        CancellationToken ct = default)
    {
        var id = string.IsNullOrWhiteSpace(entry.Id) ? Guid.NewGuid().ToString() : entry.Id;
        _db.LinkedBankAccounts.Add(new LinkedBankAccountEntity
        {
            Id = id,
            VaultId = entry.VaultId,
            KoreId = entry.KoreId,
            Role = entry.Role.ToString(),
            AccountName = entry.AccountName,
            BankName = entry.BankName,
            SwiftCode = entry.SwiftCode,
            AccountNumber = entry.AccountNumber,
            Currency = entry.Currency,
            Jurisdiction = entry.Jurisdiction,
            AvailableBalance = entry.AvailableBalance,
            PendingBalance = entry.PendingBalance,
            IsReconciled = entry.IsReconciled,
            LinkedAt = entry.LinkedAt == default ? DateTime.UtcNow : entry.LinkedAt,
            LinkedBy = entry.LinkedBy,
        });
        await _db.SaveChangesAsync(ct);
        return id;
    }

    public async Task UpdateBalancesAsync(
        string vaultId,
        decimal availableBalance,
        decimal pendingBalance,
        bool isReconciled,
        CancellationToken ct = default)
    {
        var entity = await _db.LinkedBankAccounts
            .FirstOrDefaultAsync(account => account.VaultId == vaultId, ct);
        if (entity is null)
        {
            return;
        }

        entity.AvailableBalance = availableBalance;
        entity.PendingBalance = pendingBalance;
        entity.IsReconciled = isReconciled;
        await _db.SaveChangesAsync(ct);
    }

    private static LinkedBankAccountEntry Map(LinkedBankAccountEntity entity) => new()
    {
        Id = entity.Id,
        VaultId = entity.VaultId,
        KoreId = entity.KoreId,
        Role = Enum.TryParse<AccountRole>(entity.Role, true, out var role)
            ? role
            : AccountRole.Internal,
        AccountName = entity.AccountName,
        BankName = entity.BankName,
        SwiftCode = entity.SwiftCode,
        AccountNumber = entity.AccountNumber,
        Currency = entity.Currency,
        Jurisdiction = entity.Jurisdiction,
        AvailableBalance = entity.AvailableBalance,
        PendingBalance = entity.PendingBalance,
        IsReconciled = entity.IsReconciled,
        LinkedAt = entity.LinkedAt,
        LinkedBy = entity.LinkedBy,
    };
}