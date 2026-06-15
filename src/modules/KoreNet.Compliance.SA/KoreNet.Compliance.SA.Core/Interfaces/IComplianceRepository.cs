using KoreNet.Compliance.SA.Core.Entities;
using KoreNet.Compliance.SA.Core.Enums;

namespace KoreNet.Compliance.SA.Core.Interfaces;

public interface IComplianceFlagRepository
{
    Task<ComplianceFlag?> GetByIdAsync(Guid id, CancellationToken ct = default);
    Task<ComplianceFlag?> GetActiveByTransactionIdAsync(Guid transactionId, CancellationToken ct = default);
    Task<IReadOnlyList<ComplianceFlag>> GetByStatusAsync(ComplianceFlagStatus status, int limit = 100, CancellationToken ct = default);
    Task<IReadOnlyList<ComplianceFlag>> SearchAsync(ComplianceFlagType? flagType, ComplianceFlagStatus? status, int limit = 100, CancellationToken ct = default);
    Task AddAsync(ComplianceFlag flag, CancellationToken ct = default);
    Task UpdateAsync(ComplianceFlag entity, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface IComplianceBasisRepository
{
    Task<ComplianceBasis?> GetByFlagIdAsync(Guid flagId, CancellationToken ct = default);
    Task AddAsync(ComplianceBasis basis, CancellationToken ct = default);
    Task UpdateAsync(ComplianceBasis entity, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}
