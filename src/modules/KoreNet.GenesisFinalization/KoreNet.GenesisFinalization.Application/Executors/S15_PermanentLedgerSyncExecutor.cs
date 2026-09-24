using System.Text.Json;
using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.GenesisFinalization.Application.Executors;

/// <summary>
/// Section 15 — Permanent Ledger Sync.
/// Records measured ledger checksums without asserting unobserved cross-node synchronization.
/// </summary>
public sealed class S15_PermanentLedgerSyncExecutor : ISectionExecutor
{
    public GenesisSection Section => GenesisSection.PermanentLedgerSync;
    public int Order => 15;

    private readonly ILedgerSyncEventRepository _syncRepo;
    private readonly IGenesisAuditRepository _auditRepo;
    private readonly IGenesisLedgerEvidence _evidence;
    private readonly ILogger<S15_PermanentLedgerSyncExecutor> _logger;

    public S15_PermanentLedgerSyncExecutor(
        ILedgerSyncEventRepository syncRepo,
        IGenesisAuditRepository auditRepo,
        IGenesisLedgerEvidence evidence,
        ILogger<S15_PermanentLedgerSyncExecutor> logger)
    {
        _syncRepo = syncRepo;
        _auditRepo = auditRepo;
        _evidence = evidence;
        _logger = logger;
    }

    public async Task<SectionExecutionResult> ExecuteAsync(GenesisExecutionContext context, CancellationToken ct = default)
    {
        _logger.LogInformation("Section 15: Executing permanent ledger sync across KoreNet");

        var existing = await _syncRepo.GetByRunIdAsync(context.RunId, ct);

        var evidence = await _evidence.GetEvidenceAsync(ct);
        if (evidence is null || !evidence.ChainIntact)
        {
            _logger.LogError("Section 15 failed: ledger evidence unavailable or chain not intact");
            await _auditRepo.AddAsync(GenesisAuditEntry.Create(
                context.TenantId, context.RunId, Section,
                "LedgerSyncBlocked", "LedgerSyncEvent", null,
                "ledger_evidence_unavailable_or_broken", false,
                JsonSerializer.Serialize(new { hasEvidence = evidence is not null, chainIntact = evidence?.ChainIntact }),
                context.CorrelationId), ct);
            await _auditRepo.SaveChangesAsync(ct);

            return new SectionExecutionResult
            {
                Section = Section,
                Status = SectionStatus.Failed,
                ErrorCount = 1,
                ErrorJson = JsonSerializer.Serialize(new { error = "ledger_evidence_unavailable_or_broken" })
            };
        }

        if (existing.Count > 0)
        {
            var ledgerTypes = Enum.GetValues<LedgerType>();
            if (existing.Count != ledgerTypes.Length || ledgerTypes.Any(ledgerType => existing.Count(sync =>
                sync.LedgerType == ledgerType && sync.TenantId == context.TenantId && sync.RunId == context.RunId
                && sync.Status == LedgerSyncStatus.Completed && sync.ChecksumValue == evidence.Checksum) != 1))
            {
                _logger.LogError("Section 15: conflicting sync records for {CorrelationId}", context.CorrelationId);
                await _auditRepo.AddAsync(GenesisAuditEntry.Create(
                    context.TenantId, context.RunId, Section, "LedgerSyncRetryBlocked",
                    "LedgerSyncEvent", null, "existing_sync_incomplete_or_conflicting", false,
                    null, context.CorrelationId), ct);
                await _auditRepo.SaveChangesAsync(ct);
                return new SectionExecutionResult
                {
                    Section = Section, Status = SectionStatus.Failed, ErrorCount = 1,
                    ErrorJson = JsonSerializer.Serialize(new { error = "existing_sync_incomplete_or_conflicting" })
                };
            }
            foreach (var sync in existing)
                context.LedgerSyncEventIds[sync.LedgerType.ToString()] = sync.Id;
            return new SectionExecutionResult
            {
                Section = Section, Status = SectionStatus.Completed,
                DetailJson = JsonSerializer.Serialize(new { existingEvents = existing.Count, action = "already_exists",
                    crossNodeParityConfirmed = existing.All(sync => sync.CrossNodeParityConfirmed) })
            };
        }

        var events = new List<LedgerSyncEvent>();

        foreach (var ledgerType in Enum.GetValues<LedgerType>())
        {
            var syncEvent = LedgerSyncEvent.Create(
                context.TenantId, context.RunId,
                ledgerType);

            // Cross-node parity needs a second node to compare against; none is wired, so it is
            // recorded as unverified rather than asserted.
            syncEvent.Complete(evidence.Checksum, false,
                JsonSerializer.Serialize(new
                {
                    ledgerType = ledgerType.ToString(),
                    syncExecuted = false,
                    evidenceSource = evidence.Source,
                    entryCount = evidence.EntryCount,
                    checksumValue = evidence.Checksum,
                    crossNodeParityConfirmed = "not_verified_no_peer_node",
                    observedAt = evidence.ObservedAtUtc
                }));
            events.Add(syncEvent);
            context.LedgerSyncEventIds[ledgerType.ToString()] = syncEvent.Id;
        }

        await _syncRepo.AddRangeAsync(events, ct);
        await _syncRepo.SaveChangesAsync(ct);

        await _auditRepo.AddAsync(GenesisAuditEntry.Create(
            context.TenantId, context.RunId, Section,
            "LedgerChecksumSnapshotsRecorded", "LedgerSyncEvent", null,
            "checksum_snapshots_recorded_no_cross_node_sync", true,
            JsonSerializer.Serialize(new { snapshotCount = events.Count, syncExecuted = false }),
            context.CorrelationId), ct);
        await _auditRepo.SaveChangesAsync(ct);

        _logger.LogInformation("Section 15 recorded {Count} ledger checksum snapshots for {CorrelationId}",
            events.Count, context.CorrelationId);

        return new SectionExecutionResult
        {
            Section = Section,
            Status = SectionStatus.Completed,
            EntitiesCreated = events.Count,
            DetailJson = JsonSerializer.Serialize(new { snapshotCount = events.Count, syncExecuted = false,
                crossNodeParityConfirmed = false })
        };
    }
}
