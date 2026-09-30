using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using Fabric.Data.Gates;

namespace Fabric.Data.Repositories.Impl
{
    public class NostroRepository : INostroRepository
    {
        private readonly FabricDbContext _context;

        public NostroRepository(FabricDbContext context)
        {
            _context = context;
        }

        public async Task<NostroAccountEntity> GetByIdAsync(string nostroAccountId)
        {
            return await _context.NostroAccounts.FirstOrDefaultAsync(n => n.NostroAccountId == nostroAccountId);
        }

        public async Task<NostroAccountEntity> GetByVaultIdAsync(string vaultId)
        {
            return await _context.NostroAccounts.FirstOrDefaultAsync(n => n.VaultId == vaultId);
        }

        public async Task<NostroAccountEntity> CreateAsync(NostroAccountEntity account)
        {
            NostroAccountIntegrity.ValidateForInsert(account);
            account.CreatedAt = DateTime.UtcNow;
            account.UpdatedAt = DateTime.UtcNow;
            _context.NostroAccounts.Add(account);
            await _context.SaveChangesAsync();
            return account;
        }

        public async Task UpdateAsync(NostroAccountEntity account)
        {
            NostroAccountIntegrity.ValidateForUpdate(account);
            account.UpdatedAt = DateTime.UtcNow;
            var entry = _context.NostroAccounts.Update(account);
            // The reconciliation flag is not writable through the general update path; it moves
            // only via MarkReconciledAsync, which requires the bank statement it agreed against.
            entry.Property(a => a.IsReconciled).IsModified = false;
            entry.Property(a => a.LastReconciliationDate).IsModified = false;
            await _context.SaveChangesAsync();
        }

        /// <summary>
        /// The only path that may set is_reconciled=true. Requires the bank statement the ledger
        /// was agreed against, so the flag can never be derived from an insert.
        /// </summary>
        public async Task MarkReconciledAsync(string nostroAccountId, string bankStatementReference, DateTime reconciledAtUtc)
        {
            await AutonomyLatch.RequireAutonomyAsync(_context, "nostro_mark_reconciled");
            NostroAccountIntegrity.ValidateReconciliationFlag(true, bankStatementReference);

            var account = await _context.NostroAccounts.FirstOrDefaultAsync(n => n.NostroAccountId == nostroAccountId);
            if (account == null)
            {
                throw new NostroAccountIntegrityException(
                    $"Nostro account '{nostroAccountId}' does not exist and cannot be marked reconciled.");
            }

            account.IsReconciled = true;
            account.LastReconciliationDate = reconciledAtUtc;
            account.UpdatedAt = DateTime.UtcNow;
            await _context.SaveChangesAsync();
        }

        public async Task<bool> ExistsAsync(string nostroAccountId)
        {
            return await _context.NostroAccounts.AnyAsync(n => n.NostroAccountId == nostroAccountId);
        }

        public async Task<List<NostroAccountEntity>> GetAllAsync()
        {
            return await _context.NostroAccounts.ToListAsync();
        }

        public async Task<NostroPaymentAuthorizationEntity> GetAuthorizationByIdAsync(string authorizationId)
        {
            return await _context.NostroPaymentAuthorizations.FirstOrDefaultAsync(a => a.AuthorizationId == authorizationId);
        }

        public async Task<NostroPaymentAuthorizationEntity> GetAuthorizationByVaultIdAsync(string vaultId, string nostroAccountId)
        {
            return await _context.NostroPaymentAuthorizations
                .FirstOrDefaultAsync(a => a.VaultId == vaultId && a.NostroAccountId == nostroAccountId && a.IsActive);
        }

        public async Task<NostroPaymentAuthorizationEntity> CreateAuthorizationAsync(NostroPaymentAuthorizationEntity authorization)
        {
            authorization.CreatedAt = DateTime.UtcNow;
            authorization.UpdatedAt = DateTime.UtcNow;
            _context.NostroPaymentAuthorizations.Add(authorization);
            await _context.SaveChangesAsync();
            return authorization;
        }

        public async Task UpdateAuthorizationAsync(NostroPaymentAuthorizationEntity authorization)
        {
            authorization.UpdatedAt = DateTime.UtcNow;
            _context.NostroPaymentAuthorizations.Update(authorization);
            await _context.SaveChangesAsync();
        }

        public async Task<NostroTransactionEntity> GetTransactionByIdAsync(string transactionId)
        {
            return await _context.NostroTransactions.FirstOrDefaultAsync(t => t.TransactionId == transactionId);
        }

        public async Task<NostroTransactionEntity> CreateTransactionAsync(NostroTransactionEntity transaction)
        {
            transaction.CreatedAt = DateTime.UtcNow;
            _context.NostroTransactions.Add(transaction);
            await _context.SaveChangesAsync();
            return transaction;
        }

        public async Task UpdateTransactionAsync(NostroTransactionEntity transaction)
        {
            _context.NostroTransactions.Update(transaction);
            await _context.SaveChangesAsync();
        }

        public async Task<List<NostroTransactionEntity>> GetTransactionsByNostroAccountIdAsync(string nostroAccountId)
        {
            return await _context.NostroTransactions
                .Where(t => t.TargetNostroAccountId == nostroAccountId)
                .OrderByDescending(t => t.CreatedAt)
                .ToListAsync();
        }
    }
}
