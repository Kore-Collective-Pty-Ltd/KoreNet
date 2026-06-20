using KoreNet.Payments.SA.Core.Entities;
using KoreNet.Payments.SA.Core.Enums;

namespace KoreNet.Payments.SA.Core.Interfaces;

public interface ITransactionRepository
{
    Task<Transaction?> GetByIdAsync(Guid id, CancellationToken ct = default);
    Task<Transaction?> GetByKoreIdAsync(string koreId, CancellationToken ct = default);
    Task<Transaction?> GetByUetrAsync(string uetr, CancellationToken ct = default);
    Task<Transaction?> GetByUipAsync(string uip, CancellationToken ct = default);
    Task<Transaction?> GetByExternalReferenceAsync(string externalReference, CancellationToken ct = default);
    Task<IReadOnlyList<Transaction>> SearchByBeneficiaryAsync(Guid tenantId, string beneficiary, CancellationToken ct = default);
    Task<IReadOnlyList<Transaction>> SearchByBeneficiaryAccountAsync(Guid tenantId, string accountNumber, CancellationToken ct = default);
    Task<IReadOnlyList<Transaction>> GetAllAsync(CancellationToken ct = default);
    Task<IReadOnlyList<Guid>> GetAllIdsAsync(CancellationToken ct = default);
    Task<Dictionary<string, int>> GetVisibilityStateCountsAsync(CancellationToken ct = default);
    Task<Dictionary<string, int>> GetBeneficiaryCountsAsync(CancellationToken ct = default);
    Task<IReadOnlyList<Transaction>> GetByTenantAsync(Guid tenantId, int skip = 0, int take = 50, CancellationToken ct = default);
    Task<IReadOnlyList<Transaction>> GetByVisibilityStateAsync(Guid tenantId, VisibilityState state, CancellationToken ct = default);
    Task<IReadOnlyList<Transaction>> GetByStatusAsync(Guid tenantId, TransactionStatus status, CancellationToken ct = default);
    Task<IReadOnlyList<Transaction>> GetPendingSettlementAsync(Guid tenantId, CancellationToken ct = default);
    Task<int> CountByTenantAsync(Guid tenantId, CancellationToken ct = default);
    Task<IReadOnlyList<Guid>> GetIdsForSweepAsync(
        DateTime? fromDate,
        DateTime? toDate,
        string? bankFilter,
        ClearingRail? railFilter,
        Guid? tenantFilter,
        VisibilityState? excludeState,
        CancellationToken ct = default);
    Task AddAsync(Transaction transaction, CancellationToken ct = default);
    void Update(Transaction transaction);
    Task<int> SaveChangesAsync(CancellationToken ct = default);
}

public interface IClearingConfirmationRepository
{
    Task<ClearingConfirmation?> GetByIdAsync(Guid id, CancellationToken ct = default);
    Task<IReadOnlyList<ClearingConfirmation>> GetByTransactionIdAsync(Guid transactionId, CancellationToken ct = default);
    Task AddAsync(ClearingConfirmation confirmation, CancellationToken ct = default);
}

public interface IComplianceEventRepository
{
    Task<IReadOnlyList<ComplianceEvent>> GetByTransactionIdAsync(Guid transactionId, CancellationToken ct = default);
    Task<bool> HasPassedAllChecksAsync(Guid transactionId, CancellationToken ct = default);
    Task AddAsync(ComplianceEvent complianceEvent, CancellationToken ct = default);
}

public interface IVisibilityStateLogRepository
{
    Task<IReadOnlyList<VisibilityStateLog>> GetByTransactionIdAsync(Guid transactionId, CancellationToken ct = default);
    Task<VisibilityStateLog?> GetLatestAsync(Guid transactionId, CancellationToken ct = default);
    Task AddAsync(VisibilityStateLog log, CancellationToken ct = default);
}
