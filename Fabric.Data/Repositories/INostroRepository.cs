using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Fabric.Data.Entities;

namespace Fabric.Data.Repositories
{
    public interface INostroRepository
    {
        Task<NostroAccountEntity> GetByIdAsync(string nostroAccountId);
        Task<NostroAccountEntity> GetByVaultIdAsync(string vaultId);
        Task<NostroAccountEntity> CreateAsync(NostroAccountEntity account);
        Task UpdateAsync(NostroAccountEntity account);

        /// <summary>Only path that may set is_reconciled=true; requires the bank statement agreed against.</summary>
        Task MarkReconciledAsync(string nostroAccountId, string bankStatementReference, DateTime reconciledAtUtc);

        Task<bool> ExistsAsync(string nostroAccountId);
        Task<List<NostroAccountEntity>> GetAllAsync();
        
        Task<NostroPaymentAuthorizationEntity> GetAuthorizationByIdAsync(string authorizationId);
        Task<NostroPaymentAuthorizationEntity> GetAuthorizationByVaultIdAsync(string vaultId, string nostroAccountId);
        Task<NostroPaymentAuthorizationEntity> CreateAuthorizationAsync(NostroPaymentAuthorizationEntity authorization);
        Task UpdateAuthorizationAsync(NostroPaymentAuthorizationEntity authorization);
        
        Task<NostroTransactionEntity> GetTransactionByIdAsync(string transactionId);
        Task<NostroTransactionEntity> CreateTransactionAsync(NostroTransactionEntity transaction);
        Task UpdateTransactionAsync(NostroTransactionEntity transaction);
        Task<List<NostroTransactionEntity>> GetTransactionsByNostroAccountIdAsync(string nostroAccountId);
    }
}
