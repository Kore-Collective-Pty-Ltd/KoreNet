using KoreNet.Config.Services;
using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using KoreNet.Shared.Contracts.Models;

namespace KoreNet.GenesisFinalization.Tests;

/// <summary>
/// In-memory implementations of every Genesis persistence port.
/// These stand in for the EF Core repositories so the full 18-section chain
/// can be exercised end-to-end without a database — the "shadow run" used to
/// prove the genesis code path executes and fails closed where evidence is
/// unreachable (gap G-P1-008).
/// </summary>
internal static class ShadowStore
{
    public sealed class RunRepo : IGenesisRunRepository
    {
        public readonly List<GenesisRun> Runs = new();
        public Task AddAsync(GenesisRun run, CancellationToken ct = default) { Runs.Add(run); return Task.CompletedTask; }
        public Task UpdateAsync(GenesisRun run, CancellationToken ct = default) => Task.CompletedTask;
        public Task<GenesisRun?> GetByIdAsync(Guid id, CancellationToken ct = default)
            => Task.FromResult(Runs.FirstOrDefault(r => r.Id == id));
        public Task<GenesisRun?> GetLatestAsync(CancellationToken ct = default)
            => Task.FromResult(Runs.OrderByDescending(r => r.StartedAt).FirstOrDefault());
        public Task<IReadOnlyList<GenesisRun>> GetAllAsync(int limit = 50, CancellationToken ct = default)
            => Task.FromResult<IReadOnlyList<GenesisRun>>(Runs.OrderByDescending(r => r.StartedAt).Take(limit).ToList());
        public Task SaveChangesAsync(CancellationToken ct = default) => Task.CompletedTask;
    }

    public sealed class SectionResultRepo : IGenesisSectionResultRepository
    {
        public readonly List<GenesisSectionResult> Results = new();
        public Task AddAsync(GenesisSectionResult result, CancellationToken ct = default) { Results.Add(result); return Task.CompletedTask; }
        public Task AddRangeAsync(IEnumerable<GenesisSectionResult> results, CancellationToken ct = default)
        { Results.AddRange(results); return Task.CompletedTask; }
        public Task UpdateAsync(GenesisSectionResult result, CancellationToken ct = default) => Task.CompletedTask;
        public Task<IReadOnlyList<GenesisSectionResult>> GetByRunIdAsync(Guid runId, CancellationToken ct = default)
            => Task.FromResult<IReadOnlyList<GenesisSectionResult>>(Results.Where(r => r.RunId == runId).ToList());
        public Task SaveChangesAsync(CancellationToken ct = default) => Task.CompletedTask;
    }

    public sealed class InstitutionRepo : IInstitutionRepository
    {
        public readonly List<InstitutionRecord> Items = new();
        public Task AddAsync(InstitutionRecord record, CancellationToken ct = default) { Items.Add(record); return Task.CompletedTask; }
        public Task UpdateAsync(InstitutionRecord record, CancellationToken ct = default) => Task.CompletedTask;
        public Task<InstitutionRecord?> GetByIdAsync(Guid id, CancellationToken ct = default)
            => Task.FromResult(Items.FirstOrDefault(i => i.Id == id));
        public Task<InstitutionRecord?> GetByNameAsync(string name, CancellationToken ct = default)
            => Task.FromResult(Items.FirstOrDefault(i => i.InstitutionName == name));
        public Task SaveChangesAsync(CancellationToken ct = default) => Task.CompletedTask;
    }

    public sealed class SignatoryRepo : ISignatoryRepository
    {
        public readonly List<SignatoryRecord> Items = new();
        public Task AddAsync(SignatoryRecord record, CancellationToken ct = default) { Items.Add(record); return Task.CompletedTask; }
        public Task UpdateAsync(SignatoryRecord record, CancellationToken ct = default) => Task.CompletedTask;
        public Task<SignatoryRecord?> GetByIdAsync(Guid id, CancellationToken ct = default)
            => Task.FromResult(Items.FirstOrDefault(s => s.Id == id));
        public Task<SignatoryRecord?> GetByInstitutionIdAsync(Guid institutionId, CancellationToken ct = default)
            => Task.FromResult(Items.FirstOrDefault(s => s.InstitutionId == institutionId));
        public Task SaveChangesAsync(CancellationToken ct = default) => Task.CompletedTask;
    }

    public sealed class AccountRepo : IAccountRepository
    {
        public readonly List<AccountRecord> Items = new();
        public Task AddAsync(AccountRecord record, CancellationToken ct = default) { Items.Add(record); return Task.CompletedTask; }
        public Task AddRangeAsync(IEnumerable<AccountRecord> records, CancellationToken ct = default)
        { Items.AddRange(records); return Task.CompletedTask; }
        public Task UpdateAsync(AccountRecord record, CancellationToken ct = default) => Task.CompletedTask;
        public Task<IReadOnlyList<AccountRecord>> GetByInstitutionIdAsync(Guid institutionId, CancellationToken ct = default)
            => Task.FromResult<IReadOnlyList<AccountRecord>>(Items.Where(a => a.InstitutionId == institutionId).ToList());
        public Task SaveChangesAsync(CancellationToken ct = default) => Task.CompletedTask;
    }

    public sealed class TreasuryRepo : ITreasuryProfileRepository
    {
        public readonly List<TreasuryProfile> Items = new();
        public Task AddAsync(TreasuryProfile profile, CancellationToken ct = default) { Items.Add(profile); return Task.CompletedTask; }
        public Task AddRangeAsync(IEnumerable<TreasuryProfile> profiles, CancellationToken ct = default)
        { Items.AddRange(profiles); return Task.CompletedTask; }
        public Task UpdateAsync(TreasuryProfile profile, CancellationToken ct = default) => Task.CompletedTask;
        public Task<TreasuryProfile?> GetRootByInstitutionIdAsync(Guid institutionId, CancellationToken ct = default)
            => Task.FromResult(Items.FirstOrDefault(t => t.InstitutionId == institutionId && t.ParentTreasuryId is null));
        public Task<IReadOnlyList<TreasuryProfile>> GetByInstitutionIdAsync(Guid institutionId, CancellationToken ct = default)
            => Task.FromResult<IReadOnlyList<TreasuryProfile>>(Items.Where(t => t.InstitutionId == institutionId).ToList());
        public Task SaveChangesAsync(CancellationToken ct = default) => Task.CompletedTask;
    }

    public sealed class VaultRepo : IVaultRepository
    {
        public readonly List<VaultRecord> Items = new();
        public Task AddAsync(VaultRecord record, CancellationToken ct = default) { Items.Add(record); return Task.CompletedTask; }
        public Task AddRangeAsync(IEnumerable<VaultRecord> records, CancellationToken ct = default)
        { Items.AddRange(records); return Task.CompletedTask; }
        public Task UpdateAsync(VaultRecord record, CancellationToken ct = default) => Task.CompletedTask;
        public Task<IReadOnlyList<VaultRecord>> GetByInstitutionIdAsync(Guid institutionId, CancellationToken ct = default)
            => Task.FromResult<IReadOnlyList<VaultRecord>>(Items.Where(v => v.InstitutionId == institutionId).ToList());
        public Task SaveChangesAsync(CancellationToken ct = default) => Task.CompletedTask;
    }

    public sealed class CorridorRepo : ICorridorRepository
    {
        public readonly List<CorridorRecord> Items = new();
        public Task AddAsync(CorridorRecord record, CancellationToken ct = default) { Items.Add(record); return Task.CompletedTask; }
        public Task AddRangeAsync(IEnumerable<CorridorRecord> records, CancellationToken ct = default)
        { Items.AddRange(records); return Task.CompletedTask; }
        public Task UpdateAsync(CorridorRecord record, CancellationToken ct = default) => Task.CompletedTask;
        public Task<IReadOnlyList<CorridorRecord>> GetByInstitutionIdAsync(Guid institutionId, CancellationToken ct = default)
            => Task.FromResult<IReadOnlyList<CorridorRecord>>(Items.Where(c => c.InstitutionId == institutionId).ToList());
        public Task SaveChangesAsync(CancellationToken ct = default) => Task.CompletedTask;
    }

    public sealed class ToggleRepo : IToggleRepository
    {
        public readonly List<ToggleRecord> Items = new();
        public Task AddAsync(ToggleRecord record, CancellationToken ct = default) { Items.Add(record); return Task.CompletedTask; }
        public Task AddRangeAsync(IEnumerable<ToggleRecord> records, CancellationToken ct = default)
        { Items.AddRange(records); return Task.CompletedTask; }
        public Task UpdateAsync(ToggleRecord record, CancellationToken ct = default) => Task.CompletedTask;
        public Task<IReadOnlyList<ToggleRecord>> GetByInstitutionIdAsync(Guid institutionId, CancellationToken ct = default)
            => Task.FromResult<IReadOnlyList<ToggleRecord>>(Items.Where(t => t.InstitutionId == institutionId).ToList());
        public Task SaveChangesAsync(CancellationToken ct = default) => Task.CompletedTask;
    }

    public sealed class HydrationRepo : IVaultHydrationEventRepository
    {
        public readonly List<VaultHydrationEvent> Items = new();
        public Task AddAsync(VaultHydrationEvent evt, CancellationToken ct = default) { Items.Add(evt); return Task.CompletedTask; }
        public Task AddRangeAsync(IEnumerable<VaultHydrationEvent> events, CancellationToken ct = default)
        { Items.AddRange(events); return Task.CompletedTask; }
        public Task<IReadOnlyList<VaultHydrationEvent>> GetByRunIdAsync(Guid runId, CancellationToken ct = default)
            => Task.FromResult<IReadOnlyList<VaultHydrationEvent>>(Items.Where(e => e.RunId == runId).ToList());
        public Task SaveChangesAsync(CancellationToken ct = default) => Task.CompletedTask;
    }

    public sealed class LiquidityRouteRepo : ILiquidityRouteRepository
    {
        public readonly List<LiquidityRoute> Items = new();
        public Task AddAsync(LiquidityRoute route, CancellationToken ct = default) { Items.Add(route); return Task.CompletedTask; }
        public Task AddRangeAsync(IEnumerable<LiquidityRoute> routes, CancellationToken ct = default)
        { Items.AddRange(routes); return Task.CompletedTask; }
        public Task<IReadOnlyList<LiquidityRoute>> GetByInstitutionIdAsync(Guid institutionId, CancellationToken ct = default)
            => Task.FromResult<IReadOnlyList<LiquidityRoute>>(Items.Where(r => r.InstitutionId == institutionId).ToList());
        public Task SaveChangesAsync(CancellationToken ct = default) => Task.CompletedTask;
    }

    public sealed class MergeJobRepo : ILedgerMergeJobRepository
    {
        public readonly List<LedgerMergeJob> Items = new();
        public Task AddAsync(LedgerMergeJob job, CancellationToken ct = default) { Items.Add(job); return Task.CompletedTask; }
        public Task AddRangeAsync(IEnumerable<LedgerMergeJob> jobs, CancellationToken ct = default)
        { Items.AddRange(jobs); return Task.CompletedTask; }
        public Task UpdateAsync(LedgerMergeJob job, CancellationToken ct = default) => Task.CompletedTask;
        public Task<IReadOnlyList<LedgerMergeJob>> GetByRunIdAsync(Guid runId, CancellationToken ct = default)
            => Task.FromResult<IReadOnlyList<LedgerMergeJob>>(Items.Where(j => j.RunId == runId).ToList());
        public Task SaveChangesAsync(CancellationToken ct = default) => Task.CompletedTask;
    }

    public sealed class SyncEventRepo : ILedgerSyncEventRepository
    {
        public readonly List<LedgerSyncEvent> Items = new();
        public Task AddAsync(LedgerSyncEvent evt, CancellationToken ct = default) { Items.Add(evt); return Task.CompletedTask; }
        public Task AddRangeAsync(IEnumerable<LedgerSyncEvent> events, CancellationToken ct = default)
        { Items.AddRange(events); return Task.CompletedTask; }
        public Task UpdateAsync(LedgerSyncEvent evt, CancellationToken ct = default) => Task.CompletedTask;
        public Task<IReadOnlyList<LedgerSyncEvent>> GetByRunIdAsync(Guid runId, CancellationToken ct = default)
            => Task.FromResult<IReadOnlyList<LedgerSyncEvent>>(Items.Where(e => e.RunId == runId).ToList());
        public Task SaveChangesAsync(CancellationToken ct = default) => Task.CompletedTask;
    }

    public sealed class TopologyRepo : ITopologyGraphEntryRepository
    {
        public readonly List<TopologyGraphEntry> Items = new();
        public Task AddAsync(TopologyGraphEntry entry, CancellationToken ct = default) { Items.Add(entry); return Task.CompletedTask; }
        public Task AddRangeAsync(IEnumerable<TopologyGraphEntry> entries, CancellationToken ct = default)
        { Items.AddRange(entries); return Task.CompletedTask; }
        public Task<IReadOnlyList<TopologyGraphEntry>> GetByRunIdAsync(Guid runId, CancellationToken ct = default)
            => Task.FromResult<IReadOnlyList<TopologyGraphEntry>>(Items.Where(e => e.RunId == runId).ToList());
        public Task<IReadOnlyList<TopologyGraphEntry>> GetByGraphTypeAsync(Guid runId, TopologyGraphType graphType, CancellationToken ct = default)
            => Task.FromResult<IReadOnlyList<TopologyGraphEntry>>(Items.Where(e => e.RunId == runId && e.GraphType == graphType).ToList());
        public Task SaveChangesAsync(CancellationToken ct = default) => Task.CompletedTask;
    }

    public sealed class RemediationRepo : IPaymentRemediationTaskRepository
    {
        public readonly List<PaymentRemediationTask> Items = new();
        public Task AddAsync(PaymentRemediationTask task, CancellationToken ct = default) { Items.Add(task); return Task.CompletedTask; }
        public Task AddRangeAsync(IEnumerable<PaymentRemediationTask> tasks, CancellationToken ct = default)
        { Items.AddRange(tasks); return Task.CompletedTask; }
        public Task UpdateAsync(PaymentRemediationTask task, CancellationToken ct = default) => Task.CompletedTask;
        public Task<IReadOnlyList<PaymentRemediationTask>> GetByRunIdAsync(Guid runId, CancellationToken ct = default)
            => Task.FromResult<IReadOnlyList<PaymentRemediationTask>>(Items.Where(t => t.RunId == runId).ToList());
        public Task SaveChangesAsync(CancellationToken ct = default) => Task.CompletedTask;
    }

    public sealed class AuditRepo : IGenesisAuditRepository
    {
        public readonly List<GenesisAuditEntry> Items = new();
        public Task AddAsync(GenesisAuditEntry entry, CancellationToken ct = default) { Items.Add(entry); return Task.CompletedTask; }
        public Task AddRangeAsync(IEnumerable<GenesisAuditEntry> entries, CancellationToken ct = default)
        { Items.AddRange(entries); return Task.CompletedTask; }
        public Task<IReadOnlyList<GenesisAuditEntry>> GetByRunIdAsync(Guid runId, CancellationToken ct = default)
            => Task.FromResult<IReadOnlyList<GenesisAuditEntry>>(Items.Where(e => e.RunId == runId).ToList());
        public Task<IReadOnlyList<GenesisAuditEntry>> GetBySectionAsync(Guid runId, GenesisSection section, CancellationToken ct = default)
            => Task.FromResult<IReadOnlyList<GenesisAuditEntry>>(Items.Where(e => e.RunId == runId && e.Section == section).ToList());
        public Task SaveChangesAsync(CancellationToken ct = default) => Task.CompletedTask;
    }

    public sealed class ReportRepo : IGenesisReportRepository
    {
        public readonly List<GenesisReport> Items = new();
        public Task AddAsync(GenesisReport report, CancellationToken ct = default) { Items.Add(report); return Task.CompletedTask; }
        public Task AddRangeAsync(IEnumerable<GenesisReport> reports, CancellationToken ct = default)
        { Items.AddRange(reports); return Task.CompletedTask; }
        public Task<GenesisReport?> GetByRunAndTypeAsync(Guid runId, string reportType, CancellationToken ct = default)
            => Task.FromResult(Items.FirstOrDefault(r => r.RunId == runId && r.ReportType == reportType));
        public Task<IReadOnlyList<GenesisReport>> GetByRunIdAsync(Guid runId, CancellationToken ct = default)
            => Task.FromResult<IReadOnlyList<GenesisReport>>(Items.Where(r => r.RunId == runId).ToList());
        public Task SaveChangesAsync(CancellationToken ct = default) => Task.CompletedTask;
    }
}

/// <summary>
/// Configurable ledger-evidence stub. Returning null simulates an unreachable
/// evidence source so sections 13-15 must fail closed.
/// </summary>
internal sealed class FakeLedgerEvidence : IGenesisLedgerEvidence
{
    private readonly LedgerEvidence? _evidence;
    public FakeLedgerEvidence(LedgerEvidence? evidence) => _evidence = evidence;
    public Task<LedgerEvidence?> GetEvidenceAsync(CancellationToken ct = default)
        => Task.FromResult(_evidence);

    public static LedgerEvidence Healthy() => new()
    {
        EntryCount = 42,
        OrphanChainLinks = 0,
        DuplicateEntryHashes = 0,
        Checksum = new string('a', 64),
        Source = "[fabric].[ShadowLedgerEntries]",
        ObservedAtUtc = DateTime.UtcNow
    };
}

/// <summary>Empty BIC directory — S01 still registers STANLIB.</summary>
internal sealed class EmptyBankProfileRegistry : IBankProfileRegistry
{
    public IReadOnlyList<BankProfile> GetAllProfiles() => Array.Empty<BankProfile>();
    public BankProfile? GetByCode(string bankCode) => null;
    public BankProfile? GetBySwiftCode(string swiftCode) => null;
    public IReadOnlyList<BankProfile> GetByRegion(string region) => Array.Empty<BankProfile>();
    public IReadOnlyList<BankProfile> GetByCountry(string countryCode) => Array.Empty<BankProfile>();
    public bool Exists(string bankCode) => false;
    public BankProfile? GetSelectedProfile() => null;
    public Task ReloadAsync(CancellationToken ct = default) => Task.CompletedTask;
}
