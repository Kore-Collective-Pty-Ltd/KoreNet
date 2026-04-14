using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Services.UnifiedAccount;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Repositories.Impl
{
    public class LinkedBankAccountStore : ILinkedBankAccountStore
    {
        private readonly FabricDbContext _db;

        public LinkedBankAccountStore(FabricDbContext db)
        {
            _db = db;
        }

        public async Task<LinkedBankAccountEntry?> GetByVaultIdAsync(string vaultId, CancellationToken ct = default)
        {
            var entity = await _db.LinkedBankAccounts
                .FirstOrDefaultAsync(x => x.VaultId == vaultId, ct);

            return entity is null ? null : MapToEntry(entity);
        }

        public async Task<List<LinkedBankAccountEntry>> GetAllByKoreIdAsync(string koreId, CancellationToken ct = default)
        {
            var entities = await _db.LinkedBankAccounts
                .Where(x => x.KoreId == koreId)
                .ToListAsync(ct);

            return entities.Select(MapToEntry).ToList();
        }

        public async Task<string> CreateAsync(LinkedBankAccountEntry entry, CancellationToken ct = default)
        {
            var id = string.IsNullOrWhiteSpace(entry.Id) ? Guid.NewGuid().ToString() : entry.Id;

            var entity = new LinkedBankAccountEntity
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
                LinkedBy = entry.LinkedBy
            };

            _db.LinkedBankAccounts.Add(entity);
            await _db.SaveChangesAsync(ct);
            return id;
        }

        public async Task UpdateBalancesAsync(string vaultId, decimal availableBalance, decimal pendingBalance, bool isReconciled, CancellationToken ct = default)
        {
            var entity = await _db.LinkedBankAccounts
                .FirstOrDefaultAsync(x => x.VaultId == vaultId, ct);

            if (entity is null)
                return;

            entity.AvailableBalance = availableBalance;
            entity.PendingBalance = pendingBalance;
            entity.IsReconciled = isReconciled;
            await _db.SaveChangesAsync(ct);
        }

        private static LinkedBankAccountEntry MapToEntry(LinkedBankAccountEntity e) =>
            new LinkedBankAccountEntry
            {
                Id = e.Id,
                VaultId = e.VaultId,
                KoreId = e.KoreId,
                Role = Enum.TryParse<Common.Fabric.Services.UnifiedAccount.AccountRole>(e.Role, out var role)
                    ? role
                    : Common.Fabric.Services.UnifiedAccount.AccountRole.Internal,
                AccountName = e.AccountName,
                BankName = e.BankName,
                SwiftCode = e.SwiftCode,
                AccountNumber = e.AccountNumber,
                Currency = e.Currency,
                Jurisdiction = e.Jurisdiction,
                AvailableBalance = e.AvailableBalance,
                PendingBalance = e.PendingBalance,
                IsReconciled = e.IsReconciled,
                LinkedAt = e.LinkedAt,
                LinkedBy = e.LinkedBy
            };
    }
}
