using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Entities;

namespace Fabric.Data.Repositories
{
    public interface IVaultForcedCreditRepository
    {
        Task<VaultForcedCreditEntity> CreateAsync(VaultForcedCreditEntity entity, CancellationToken ct = default);
        Task<VaultForcedCreditEntity?> GetAsync(Guid id, CancellationToken ct = default);
        Task<VaultForcedCreditEntity?> GetByCorrelationIdAsync(string correlationId, CancellationToken ct = default);
        Task<VaultForcedCreditEntity?> GetByUetrAsync(string uetr, CancellationToken ct = default);
        Task<List<VaultForcedCreditEntity>> GetByVaultIdAsync(string vaultId, CancellationToken ct = default);
        Task<List<VaultForcedCreditEntity>> GetByLookbackAsync(int lookbackHours, CancellationToken ct = default);
        Task<List<VaultForcedCreditEntity>> GetByLookbackAndCurrencyAsync(int lookbackHours, string currency, CancellationToken ct = default);
        Task<List<VaultForcedCreditEntity>> GetByLookbackAndBankAsync(int lookbackHours, string bankName, CancellationToken ct = default);
        Task<List<VaultForcedCreditEntity>> GetByStatusAsync(string status, CancellationToken ct = default);
        Task<List<VaultForcedCreditEntity>> GetByClassificationAsync(string classification, CancellationToken ct = default);
        Task<List<VaultForcedCreditEntity>> GetPendingAsync(int limit = 100, CancellationToken ct = default);
        Task<List<VaultForcedCreditEntity>> GetStuckInVaultAsync(int lookbackHours, CancellationToken ct = default);
        Task<List<VaultForcedCreditEntity>> GetStuckInSettlementAsync(int lookbackHours, CancellationToken ct = default);
        Task<List<VaultForcedCreditEntity>> GetStuckInBankAsync(int lookbackHours, CancellationToken ct = default);
        Task<List<VaultForcedCreditEntity>> GetNotVisibleAsync(int lookbackHours, CancellationToken ct = default);
        Task<bool> UpdateAsync(VaultForcedCreditEntity entity, CancellationToken ct = default);
        Task<bool> UpdateStatusAsync(Guid id, string status, string? classification, CancellationToken ct = default);
        Task<bool> UpdateLickSignaturesAsync(Guid id, string? sovereignLick, string? standardLick, string? universalLick, CancellationToken ct = default);
        Task<bool> MarkAsSettledAsync(Guid id, DateTime settledAt, CancellationToken ct = default);
        Task<bool> MarkAsPostedAsync(Guid id, DateTime postedAt, CancellationToken ct = default);
        Task<bool> MarkAsVisibleAsync(Guid id, DateTime visibleAt, CancellationToken ct = default);
        Task<bool> MarkAsSpendableAsync(Guid id, CancellationToken ct = default);
        Task<bool> RecordErrorAsync(Guid id, string error, CancellationToken ct = default);
        Task<int> GetCountByStatusAsync(string status, CancellationToken ct = default);
        Task<decimal> GetTotalAmountByStatusAsync(string status, string currency, CancellationToken ct = default);
    }
}
