using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Enums;

namespace KoreNet.GenesisFinalization.Core.Interfaces;

public interface IGenesisRunRepository
{
    Task AddAsync(GenesisRun run, CancellationToken ct = default);
    Task UpdateAsync(GenesisRun run, CancellationToken ct = default);
    Task<GenesisRun?> GetByIdAsync(Guid id, CancellationToken ct = default);
    Task<GenesisRun?> GetLatestAsync(CancellationToken ct = default);
    Task<IReadOnlyList<GenesisRun>> GetAllAsync(int limit = 50, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface IGenesisSectionResultRepository
{
    Task AddAsync(GenesisSectionResult result, CancellationToken ct = default);
    Task AddRangeAsync(IEnumerable<GenesisSectionResult> results, CancellationToken ct = default);
    Task UpdateAsync(GenesisSectionResult result, CancellationToken ct = default);
    Task<IReadOnlyList<GenesisSectionResult>> GetByRunIdAsync(Guid runId, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface IInstitutionRepository
{
    Task AddAsync(InstitutionRecord record, CancellationToken ct = default);
    Task UpdateAsync(InstitutionRecord record, CancellationToken ct = default);
    Task<InstitutionRecord?> GetByIdAsync(Guid id, CancellationToken ct = default);
    Task<InstitutionRecord?> GetByNameAsync(string name, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface ISignatoryRepository
{
    Task AddAsync(SignatoryRecord record, CancellationToken ct = default);
    Task UpdateAsync(SignatoryRecord record, CancellationToken ct = default);
    Task<SignatoryRecord?> GetByIdAsync(Guid id, CancellationToken ct = default);
    Task<SignatoryRecord?> GetByInstitutionIdAsync(Guid institutionId, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface IAccountRepository
{
    Task AddAsync(AccountRecord record, CancellationToken ct = default);
    Task AddRangeAsync(IEnumerable<AccountRecord> records, CancellationToken ct = default);
    Task UpdateAsync(AccountRecord record, CancellationToken ct = default);
    Task<IReadOnlyList<AccountRecord>> GetByInstitutionIdAsync(Guid institutionId, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface ITreasuryProfileRepository
{
    Task AddAsync(TreasuryProfile profile, CancellationToken ct = default);
    Task AddRangeAsync(IEnumerable<TreasuryProfile> profiles, CancellationToken ct = default);
    Task UpdateAsync(TreasuryProfile profile, CancellationToken ct = default);
    Task<TreasuryProfile?> GetRootByInstitutionIdAsync(Guid institutionId, CancellationToken ct = default);
    Task<IReadOnlyList<TreasuryProfile>> GetByInstitutionIdAsync(Guid institutionId, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface IVaultRepository
{
    Task AddAsync(VaultRecord record, CancellationToken ct = default);
    Task AddRangeAsync(IEnumerable<VaultRecord> records, CancellationToken ct = default);
    Task UpdateAsync(VaultRecord record, CancellationToken ct = default);
    Task<IReadOnlyList<VaultRecord>> GetByInstitutionIdAsync(Guid institutionId, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface ICorridorRepository
{
    Task AddAsync(CorridorRecord record, CancellationToken ct = default);
    Task AddRangeAsync(IEnumerable<CorridorRecord> records, CancellationToken ct = default);
    Task UpdateAsync(CorridorRecord record, CancellationToken ct = default);
    Task<IReadOnlyList<CorridorRecord>> GetByInstitutionIdAsync(Guid institutionId, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface IToggleRepository
{
    Task AddAsync(ToggleRecord record, CancellationToken ct = default);
    Task AddRangeAsync(IEnumerable<ToggleRecord> records, CancellationToken ct = default);
    Task UpdateAsync(ToggleRecord record, CancellationToken ct = default);
    Task<IReadOnlyList<ToggleRecord>> GetByInstitutionIdAsync(Guid institutionId, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface IVaultHydrationEventRepository
{
    Task AddAsync(VaultHydrationEvent evt, CancellationToken ct = default);
    Task AddRangeAsync(IEnumerable<VaultHydrationEvent> events, CancellationToken ct = default);
    Task<IReadOnlyList<VaultHydrationEvent>> GetByRunIdAsync(Guid runId, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface ILiquidityRouteRepository
{
    Task AddAsync(LiquidityRoute route, CancellationToken ct = default);
    Task AddRangeAsync(IEnumerable<LiquidityRoute> routes, CancellationToken ct = default);
    Task<IReadOnlyList<LiquidityRoute>> GetByInstitutionIdAsync(Guid institutionId, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface ILedgerMergeJobRepository
{
    Task AddAsync(LedgerMergeJob job, CancellationToken ct = default);
    Task AddRangeAsync(IEnumerable<LedgerMergeJob> jobs, CancellationToken ct = default);
    Task UpdateAsync(LedgerMergeJob job, CancellationToken ct = default);
    Task<IReadOnlyList<LedgerMergeJob>> GetByRunIdAsync(Guid runId, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface ILedgerSyncEventRepository
{
    Task AddAsync(LedgerSyncEvent evt, CancellationToken ct = default);
    Task AddRangeAsync(IEnumerable<LedgerSyncEvent> events, CancellationToken ct = default);
    Task UpdateAsync(LedgerSyncEvent evt, CancellationToken ct = default);
    Task<IReadOnlyList<LedgerSyncEvent>> GetByRunIdAsync(Guid runId, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface ITopologyGraphEntryRepository
{
    Task AddAsync(TopologyGraphEntry entry, CancellationToken ct = default);
    Task AddRangeAsync(IEnumerable<TopologyGraphEntry> entries, CancellationToken ct = default);
    Task<IReadOnlyList<TopologyGraphEntry>> GetByRunIdAsync(Guid runId, CancellationToken ct = default);
    Task<IReadOnlyList<TopologyGraphEntry>> GetByGraphTypeAsync(Guid runId, TopologyGraphType graphType, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface IPaymentRemediationTaskRepository
{
    Task AddAsync(PaymentRemediationTask task, CancellationToken ct = default);
    Task AddRangeAsync(IEnumerable<PaymentRemediationTask> tasks, CancellationToken ct = default);
    Task UpdateAsync(PaymentRemediationTask task, CancellationToken ct = default);
    Task<IReadOnlyList<PaymentRemediationTask>> GetByRunIdAsync(Guid runId, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface IGenesisAuditRepository
{
    Task AddAsync(GenesisAuditEntry entry, CancellationToken ct = default);
    Task AddRangeAsync(IEnumerable<GenesisAuditEntry> entries, CancellationToken ct = default);
    Task<IReadOnlyList<GenesisAuditEntry>> GetByRunIdAsync(Guid runId, CancellationToken ct = default);
    Task<IReadOnlyList<GenesisAuditEntry>> GetBySectionAsync(Guid runId, GenesisSection section, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface IGenesisReportRepository
{
    Task AddAsync(GenesisReport report, CancellationToken ct = default);
    Task AddRangeAsync(IEnumerable<GenesisReport> reports, CancellationToken ct = default);
    Task<GenesisReport?> GetByRunAndTypeAsync(Guid runId, string reportType, CancellationToken ct = default);
    Task<IReadOnlyList<GenesisReport>> GetByRunIdAsync(Guid runId, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}
