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
        if (entity is null)
        {
            return null;
        }

        var nostro = await _db.NostroAccounts
            .Where(account =>
                account.IsActive &&
                account.AccountNumber == entity.AccountNumber &&
                account.SwiftCode == entity.SwiftCode &&
                account.Currency == entity.Currency)
            .OrderByDescending(account => account.UpdatedAt)
            .FirstOrDefaultAsync(ct);
        return Map(entity, nostro);
    }

    public async Task<List<LinkedBankAccountEntry>> GetAllByKoreIdAsync(
        string koreId,
        CancellationToken ct = default)
    {
        var entities = await _db.LinkedBankAccounts
            .Where(account => account.KoreId == koreId)
            .ToListAsync(ct);
        var accountNumbers = entities
            .Select(account => account.AccountNumber)
            .Distinct()
            .ToList();
        var nostros = await _db.NostroAccounts
            .Where(account => account.IsActive && accountNumbers.Contains(account.AccountNumber))
            .ToListAsync(ct);

        return entities
            .Select(entity => Map(entity, FindMatchingNostro(entity, nostros)))
            .ToList();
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

    private static NostroAccountEntity? FindMatchingNostro(
        LinkedBankAccountEntity entity,
        IEnumerable<NostroAccountEntity> nostros) =>
        nostros
            .Where(account =>
                string.Equals(account.AccountNumber, entity.AccountNumber, StringComparison.Ordinal) &&
                string.Equals(account.SwiftCode, entity.SwiftCode, StringComparison.OrdinalIgnoreCase) &&
                string.Equals(account.Currency, entity.Currency, StringComparison.OrdinalIgnoreCase))
            .OrderByDescending(account => account.UpdatedAt)
            .FirstOrDefault();

    private static LinkedBankAccountEntry Map(
        LinkedBankAccountEntity entity,
        NostroAccountEntity? nostro = null) => new()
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
        AvailableBalance = nostro is null
            ? entity.AvailableBalance
            : Convert.ToDecimal(nostro.CurrentBalance),
        PendingBalance = nostro is null
            ? entity.PendingBalance
            : Convert.ToDecimal(nostro.PendingAmount),
        IsReconciled = nostro?.IsReconciled ?? entity.IsReconciled,
        LinkedAt = entity.LinkedAt,
        LinkedBy = entity.LinkedBy,
    };
}