using KoreNet.Cases.Core.Entities;
using KoreNet.Cases.Core.Enums;

namespace KoreNet.Cases.Core.Interfaces;

public interface ICaseRepository
{
    Task<Case?> GetByIdAsync(Guid id, CancellationToken ct = default);
    Task<IReadOnlyList<Case>> GetByTransactionIdAsync(Guid transactionId, CancellationToken ct = default);
    Task<IReadOnlyList<Case>> SearchAsync(CaseType? caseType, CaseStatus? status, CaseSeverity? severity, int limit = 100, int offset = 0, CancellationToken ct = default);
    Task<IReadOnlyList<Case>> GetAgedAsync(CaseType caseType, TimeSpan agedOver, int limit = 100, CancellationToken ct = default);
    Task AddAsync(Case c, CancellationToken ct = default);
    Task UpdateAsync(Case entity, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface ICaseEventRepository
{
    Task<IReadOnlyList<CaseEvent>> GetByCaseIdAsync(Guid caseId, CancellationToken ct = default);
    Task AddAsync(CaseEvent evt, CancellationToken ct = default);
}

public interface IEvidenceExportRepository
{
    Task<IReadOnlyList<EvidenceExport>> GetByCaseIdAsync(Guid caseId, CancellationToken ct = default);
    Task AddAsync(EvidenceExport export, CancellationToken ct = default);
}
