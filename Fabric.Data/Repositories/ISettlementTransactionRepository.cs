using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Entities;

namespace Fabric.Data.Repositories
{
    public interface ISettlementTransactionRepository
    {
        Task<SettlementTransactionEntity> CreateAsync(SettlementTransactionEntity entity, CancellationToken ct = default);
        Task<SettlementTransactionEntity?> GetAsync(Guid id, CancellationToken ct = default);
        Task<SettlementTransactionEntity?> GetByPaymentIdAsync(string paymentId, CancellationToken ct = default);
        Task<List<SettlementTransactionEntity>> GetPendingForPostAsync(int limit = 100, CancellationToken ct = default);
        Task<bool> UpdateAsync(SettlementTransactionEntity entity, CancellationToken ct = default);
        Task<bool> MarkAsPostedAsync(Guid id, DateTime postedAt, CancellationToken ct = default);
        Task<bool> MarkAsReconciledAsync(Guid id, DateTime reconciledAt, CancellationToken ct = default);
        Task<bool> RecordErrorAsync(Guid id, string error, CancellationToken ct = default);
    }
}
