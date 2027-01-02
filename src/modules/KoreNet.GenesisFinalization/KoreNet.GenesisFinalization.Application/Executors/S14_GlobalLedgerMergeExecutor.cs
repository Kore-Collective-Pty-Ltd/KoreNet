using System.Text.Json;
using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.GenesisFinalization.Application.Executors;

/// <summary>
/// Section 14 — Global Ledger Merge.
/// Verifies a complete reconciliation set against measured shadow-ledger evidence.
/// This evidence adapter does not execute a financial merge.
/// </summary>
public sealed class S14_GlobalLedgerMergeExecutor : ISectionExecutor
{
    public GenesisSection Section => GenesisSection.GlobalLedgerMerge;
    public int Order => 14;

    private readonly ILedgerMergeJobRepository _mergeJobRepo;
    private readonly IGenesisAuditRepository _auditRepo;
    private readonly IGenesisLedgerEvidence _evidence;
    private readonly ILogger<S14_GlobalLedgerMergeExecutor> _logger;

    public S14_GlobalLedgerMergeExecutor(
        ILedgerMergeJobRepository mergeJobRepo,
        IGenesisAuditRepository auditRepo,
        IGenesisLedgerEvidence evidence,
        ILogger<S14_GlobalLedgerMergeExecutor> logger)
    {
        _mergeJobRepo = mergeJobRepo;
        _auditRepo = auditRepo;
        _evidence = evidence;
        _logger = logger;
    }

    public async Task<SectionExecutionResult> ExecuteAsync(GenesisExecutionContext context, CancellationToken ct = default)
    {
        _logger.LogInformation("Section 14: Executing global ledger merge across KoreNet");

        var evidence = await _evidence.GetEvidenceAsync(ct);
        if (evidence is null || !evidence.ChainIntact)
        {
            _logger.LogError("Section 14 failed: ledger evidence unavailable or chain not intact");
            await _auditRepo.AddAsync(GenesisAuditEntry.Create(
                context.TenantId, context.RunId, Section,
                "GlobalLedgerMergeBlocked", "LedgerMergeJob", null,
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

        var allJobs = await _mergeJobRepo.GetByRunIdAsync(context.RunId, ct);
        var ledgerTypes = Enum.GetValues<LedgerType>();
        if (allJobs.Count != ledgerTypes.Length || context.LedgerMergeJobIds.Count != ledgerTypes.Length
            || allJobs.Select(job => job.Id).Distinct().Count() != allJobs.Count
            || ledgerTypes.Any(ledgerType => allJobs.Count(job => job.LedgerType == ledgerType
                && job.TenantId == context.TenantId && job.RunId == context.RunId
                && job.Status == LedgerMergeStatus.Completed
                && context.LedgerMergeJobIds.TryGetValue(ledgerType.ToString(), out var expectedId)
                && expectedId == job.Id) != 1))
        {
            _logger.LogError("Section 14: incomplete reconciliation set for {CorrelationId}", context.CorrelationId);
            await _auditRepo.AddAsync(GenesisAuditEntry.Create(
                context.TenantId, context.RunId, Section, "GlobalLedgerMergeBlocked",
                "LedgerMergeJob", null, "reconciliation_set_incomplete_or_conflicting", false,
                null, context.CorrelationId), ct);
            await _auditRepo.SaveChangesAsync(ct);
            return new SectionExecutionResult
            {
                Section = Section, Status = SectionStatus.Failed, ErrorCount = 1,
                ErrorJson = JsonSerializer.Serialize(new { error = "reconciliation_set_incomplete_or_conflicting" })
            };
        }
        // Stamp the truthful merge strategy on any reconciliation job that
        // predates strategy recording (S13 now sets it at creation). The S14
        // executor verifies reconciliation records only; no merge is executed.
        var unstamped = allJobs.Where(j => string.IsNullOrWhiteSpace(j.MergeStrategyJson)).ToList();
        foreach (var job in unstamped)
        {
            job.SetMergeStrategy(JsonSerializer.Serialize(new
            {
                strategy = "verification-only-reconciliation",
                mergeExecuted = false,
                verificationOnly = true,
                ledgerType = job.LedgerType.ToString(),
                runId = job.RunId,
                designedBy = "S14_GlobalLedgerMergeExecutor",
                note = "retroactive stamp: reconciliation record verified, no merge executed"
            }));
            await _mergeJobRepo.UpdateAsync(job, ct);
        }
        if (unstamped.Count > 0)
        {
            await _mergeJobRepo.SaveChangesAsync(ct);
        }

        var detail = JsonSerializer.Serialize(new
        {
            recordsVerified = allJobs.Count, evidenceSource = evidence.Source,
            checksum = evidence.Checksum, observedAt = evidence.ObservedAtUtc,
            verificationOnly = true, mergeExecuted = false
        });
        await _auditRepo.AddAsync(GenesisAuditEntry.Create(
            context.TenantId, context.RunId, Section,
            "LedgerReconciliationSetVerified", "LedgerMergeJob", null,
            "reconciliation_records_verified_no_merge_executed", true,
            detail,
            context.CorrelationId), ct);
        await _auditRepo.SaveChangesAsync(ct);

        _logger.LogInformation("Section 14 verified {Count} reconciliation records for {CorrelationId}; no merge executed",
            allJobs.Count, context.CorrelationId);

        return new SectionExecutionResult
        {
            Section = Section,
            Status = SectionStatus.Completed,
            DetailJson = detail
        };
    }
}
