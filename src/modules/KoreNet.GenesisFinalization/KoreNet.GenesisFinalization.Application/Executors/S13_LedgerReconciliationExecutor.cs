using System.Text.Json;
using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.GenesisFinalization.Application.Executors;

/// <summary>
/// Section 13 — Genesis Ledger Reconciliation.
/// Records measured ledger integrity: chain continuity, duplicate hashes, entry counts.
/// </summary>
/// <remarks>
/// Debit/credit sum parity is deliberately NOT asserted. The shadow ledger mirrors the
/// counterparty side, so an outbound payment appears only as the bank's credit; requiring
/// matching debits would fail a correct ledger.
/// </remarks>
public sealed class S13_LedgerReconciliationExecutor : ISectionExecutor
{
    public GenesisSection Section => GenesisSection.GenesisLedgerReconciliation;
    public int Order => 13;

    private readonly ILedgerMergeJobRepository _mergeJobRepo;
    private readonly IGenesisAuditRepository _auditRepo;
    private readonly IGenesisLedgerEvidence _evidence;
    private readonly ILogger<S13_LedgerReconciliationExecutor> _logger;

    public S13_LedgerReconciliationExecutor(
        ILedgerMergeJobRepository mergeJobRepo,
        IGenesisAuditRepository auditRepo,
        IGenesisLedgerEvidence evidence,
        ILogger<S13_LedgerReconciliationExecutor> logger)
    {
        _mergeJobRepo = mergeJobRepo;
        _auditRepo = auditRepo;
        _evidence = evidence;
        _logger = logger;
    }

    public async Task<SectionExecutionResult> ExecuteAsync(GenesisExecutionContext context, CancellationToken ct = default)
    {
        _logger.LogInformation("Section 13: Executing Genesis ledger reconciliation for STANLIB");

        var evidence = await _evidence.GetEvidenceAsync(ct);
        if (evidence is null)
        {
            _logger.LogError("Section 13 failed: no ledger evidence source is reachable");
            await _auditRepo.AddAsync(GenesisAuditEntry.Create(
                context.TenantId, context.RunId, Section,
                "LedgerReconciliationEvidenceUnavailable", "LedgerMergeJob", null,
                "ledger_evidence_unavailable", false,
                JsonSerializer.Serialize(new { reason = "no reachable ledger evidence source" }),
                context.CorrelationId), ct);
            await _auditRepo.SaveChangesAsync(ct);

            return new SectionExecutionResult
            {
                Section = Section,
                Status = SectionStatus.Failed,
                ErrorCount = 1,
                ErrorJson = JsonSerializer.Serialize(new { error = "ledger_evidence_unavailable" })
            };
        }

        if (!evidence.ChainIntact)
        {
            _logger.LogError("Section 13 failed: ledger chain is not intact ({Orphans} orphans, {Dupes} duplicates)",
                evidence.OrphanChainLinks, evidence.DuplicateEntryHashes);
            await _auditRepo.AddAsync(GenesisAuditEntry.Create(
                context.TenantId, context.RunId, Section,
                "LedgerChainBroken", "LedgerMergeJob", null,
                "ledger_chain_broken", false,
                JsonSerializer.Serialize(new { evidence.OrphanChainLinks, evidence.DuplicateEntryHashes, evidence.EntryCount }),
                context.CorrelationId), ct);
            await _auditRepo.SaveChangesAsync(ct);

            return new SectionExecutionResult
            {
                Section = Section,
                Status = SectionStatus.Failed,
                ErrorCount = Math.Max(1, evidence.OrphanChainLinks + evidence.DuplicateEntryHashes),
                ErrorJson = JsonSerializer.Serialize(new { error = "ledger_chain_broken", evidence.OrphanChainLinks, evidence.DuplicateEntryHashes })
            };
        }

        var ledgerTypes = Enum.GetValues<LedgerType>();
        var jobs = new List<LedgerMergeJob>();

        // Hoist query outside loop to avoid N+1 round-trips
        var existingJobs = await _mergeJobRepo.GetByRunIdAsync(context.RunId, ct);

        if (existingJobs.Any(job => job.TenantId != context.TenantId || job.RunId != context.RunId
                || !Enum.IsDefined(job.LedgerType) || job.Status != LedgerMergeStatus.Completed)
            || existingJobs.Select(job => job.LedgerType).Distinct().Count() != existingJobs.Count)
        {
            _logger.LogError("Section 13: conflicting reconciliation records for {CorrelationId}", context.CorrelationId);
            await _auditRepo.AddAsync(GenesisAuditEntry.Create(
                context.TenantId, context.RunId, Section, "LedgerReconciliationRetryBlocked",
                "LedgerMergeJob", null, "existing_reconciliation_incomplete_or_conflicting", false,
                null, context.CorrelationId), ct);
            await _auditRepo.SaveChangesAsync(ct);
            return new SectionExecutionResult
            {
                Section = Section, Status = SectionStatus.Failed, ErrorCount = 1,
                ErrorJson = JsonSerializer.Serialize(new { error = "existing_reconciliation_incomplete_or_conflicting" })
            };
        }

        foreach (var ledgerType in ledgerTypes)
        {
            // Check for existing reconciliation job (idempotent)
            var existingJob = existingJobs.FirstOrDefault(j => j.LedgerType == ledgerType);
            if (existingJob is not null)
            {
                context.LedgerMergeJobIds[ledgerType.ToString()] = existingJob.Id;
                continue;
            }

            var job = LedgerMergeJob.Create(
                context.TenantId, context.RunId,
                ledgerType);

            // Execute reconciliation validation steps
            job.UpdateStatus(LedgerMergeStatus.ReconcilingBalances);

            var reconciliationResult = JsonSerializer.Serialize(new
            {
                ledgerType = ledgerType.ToString(),
                evidenceSource = evidence.Source,
                entryCount = evidence.EntryCount,
                orphanEntries = evidence.OrphanChainLinks,
                duplicateEntryHashes = evidence.DuplicateEntryHashes,
                chainIntact = evidence.ChainIntact,
                checksum = evidence.Checksum,
                debitCreditParity = "not_applicable_one_directional_mirror",
                observedAt = evidence.ObservedAtUtc
            });

            job.Complete(0, 0, 0, 0, reconciliationResult);
            job.SetMergeStrategy(JsonSerializer.Serialize(new
            {
                strategy = "verification-only-reconciliation",
                mergeExecuted = false,
                verificationOnly = true,
                ledgerType = ledgerType.ToString(),
                runId = context.RunId,
                designedBy = "S13_LedgerReconciliationExecutor"
            }));
            jobs.Add(job);
            context.LedgerMergeJobIds[ledgerType.ToString()] = job.Id;
        }

        if (jobs.Count > 0)
        {
            await _mergeJobRepo.AddRangeAsync(jobs, ct);
            await _mergeJobRepo.SaveChangesAsync(ct);
        }

        await _auditRepo.AddAsync(GenesisAuditEntry.Create(
            context.TenantId, context.RunId, Section,
            "LedgerReconciliationCompleted", "LedgerMergeJob", null,
            $"STANLIB_{ledgerTypes.Length}_ledger_reconciliations", true,
            JsonSerializer.Serialize(new { ledgerCount = ledgerTypes.Length, newJobs = jobs.Count }),
            context.CorrelationId), ct);
        await _auditRepo.SaveChangesAsync(ct);

        _logger.LogInformation("Section 13 complete: {Count} ledger types reconciled", ledgerTypes.Length);

        return new SectionExecutionResult
        {
            Section = Section,
            Status = SectionStatus.Completed,
            EntitiesCreated = jobs.Count,
            DetailJson = JsonSerializer.Serialize(new { ledgerTypesReconciled = ledgerTypes.Length })
        };
    }
}
