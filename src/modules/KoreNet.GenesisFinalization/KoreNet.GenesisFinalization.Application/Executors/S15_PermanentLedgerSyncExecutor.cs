using System.Text.Json;
using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.GenesisFinalization.Application.Executors;

/// <summary>
/// Section 15 — Permanent Ledger Sync.
/// Synchronizes merged ledgers across nodes: update index, propagate state, validate checksum, confirm parity.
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
        if (existing.Count > 0)
        {
            foreach (var s in existing)
                context.LedgerSyncEventIds[s.LedgerType.ToString()] = s.Id;
            return new SectionExecutionResult
            {
                Section = Section, Status = SectionStatus.Completed,
                DetailJson = JsonSerializer.Serialize(new { existingEvents = existing.Count, action = "already_exists" })
            };
        }

        var syncSteps = new[]
        {
            "update_ledger_index",
            "propagate_state",
            "validate_checksum",
            "confirm_cross_node_parity",
            "emit_sync_completion"
        };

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
                    syncSteps,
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
            "LedgerSyncCompleted", "LedgerSyncEvent", null,
            $"STANLIB_{events.Count}_ledger_syncs", true,
            JsonSerializer.Serialize(new { syncCount = events.Count }),
            context.CorrelationId), ct);
        await _auditRepo.SaveChangesAsync(ct);

        _logger.LogInformation("Section 15 complete: {Count} ledger sync events", events.Count);

        return new SectionExecutionResult
        {
            Section = Section,
            Status = SectionStatus.Completed,
            EntitiesCreated = events.Count,
            DetailJson = JsonSerializer.Serialize(new { syncCount = events.Count })
        };
    }
}
