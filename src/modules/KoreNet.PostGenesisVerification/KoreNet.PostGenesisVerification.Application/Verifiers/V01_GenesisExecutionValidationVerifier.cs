using System.Text.Json;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using KoreNet.PostGenesisVerification.Core.Entities;
using KoreNet.PostGenesisVerification.Core.Enums;
using KoreNet.PostGenesisVerification.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PostGenesisVerification.Application.Verifiers;

/// <summary>
/// Section 1 — Genesis Execution Validation.
/// Confirms Genesis orchestration completed successfully.
/// </summary>
public sealed class V01_GenesisExecutionValidationVerifier : ISectionVerifier
{
    public VerificationSection Section => VerificationSection.GenesisExecutionValidation;
    public int Order => 1;

    private readonly IGenesisRunRepository _genesisRunRepo;
    private readonly IGenesisSectionResultRepository _genesisSectionRepo;
    private readonly IVerificationCheckEntryRepository _checkRepo;
    private readonly IVerificationAuditRepository _auditRepo;
    private readonly ILogger<V01_GenesisExecutionValidationVerifier> _logger;

    public V01_GenesisExecutionValidationVerifier(
        IGenesisRunRepository genesisRunRepo,
        IGenesisSectionResultRepository genesisSectionRepo,
        IVerificationCheckEntryRepository checkRepo,
        IVerificationAuditRepository auditRepo,
        ILogger<V01_GenesisExecutionValidationVerifier> logger)
    {
        _genesisRunRepo = genesisRunRepo;
        _genesisSectionRepo = genesisSectionRepo;
        _checkRepo = checkRepo;
        _auditRepo = auditRepo;
        _logger = logger;
    }

    public async Task<SectionVerificationResult> VerifyAsync(VerificationContext context, CancellationToken ct = default)
    {
        _logger.LogInformation("V01: Verifying Genesis execution completion");

        var checks = new List<VerificationCheckEntry>();
        int passed = 0, failed = 0, warnings = 0;

        // Find the Genesis run to verify
        var genesisRun = context.GenesisRunId.HasValue
            ? await _genesisRunRepo.GetByIdAsync(context.GenesisRunId.Value, ct)
            : await _genesisRunRepo.GetLatestAsync(ct);

        // Check 1: Genesis execution record exists
        var recordExists = genesisRun is not null;
        checks.Add(VerificationCheckEntry.Create(context.TenantId, context.RunId, Section,
            "genesis_execution_record_exists", "Genesis execution record exists in database",
            recordExists ? CheckResult.Pass : CheckResult.Fail,
            "true", recordExists.ToString(),
            recordExists ? null : "No Genesis execution record found",
            recordExists ? null : FindingSeverity.Critical));
        if (recordExists) passed++; else failed++;

        if (genesisRun is null)
        {
            await PersistChecks(checks, ct);
            return BuildResult(passed, failed, warnings, checks.Count, "No Genesis run found");
        }

        // Check 2: Genesis completion event emitted (status is not InProgress/NotStarted)
        var isCompleted = genesisRun.Status != GenesisExecutionStatus.InProgress
                       && genesisRun.Status != GenesisExecutionStatus.NotStarted;
        checks.Add(VerificationCheckEntry.Create(context.TenantId, context.RunId, Section,
            "genesis_completion_event_emitted", "Genesis completion event emitted",
            isCompleted ? CheckResult.Pass : CheckResult.Fail,
            "Completed", genesisRun.Status.ToString(),
            isCompleted ? null : "Genesis run is still in progress",
            isCompleted ? null : FindingSeverity.Critical));
        if (isCompleted) passed++; else failed++;

        // Check 3: No fatal Genesis errors recorded
        var noFatalErrors = genesisRun.Status == GenesisExecutionStatus.CompletedSuccess;
        checks.Add(VerificationCheckEntry.Create(context.TenantId, context.RunId, Section,
            "no_fatal_genesis_errors", "No fatal Genesis errors recorded",
            noFatalErrors ? CheckResult.Pass : (genesisRun.Status == GenesisExecutionStatus.CompletedWithExceptions ? CheckResult.Warning : CheckResult.Fail),
            "CompletedSuccess", genesisRun.Status.ToString(),
            noFatalErrors ? null : $"Genesis status: {genesisRun.Status}",
            noFatalErrors ? null : (genesisRun.Status == GenesisExecutionStatus.CompletedWithExceptions ? FindingSeverity.Medium : FindingSeverity.Critical)));
        if (noFatalErrors) passed++;
        else if (genesisRun.Status == GenesisExecutionStatus.CompletedWithExceptions) warnings++;
        else failed++;

        // Check 4: Genesis workflow marked COMPLETE
        var markedComplete = genesisRun.CompletedAt.HasValue;
        checks.Add(VerificationCheckEntry.Create(context.TenantId, context.RunId, Section,
            "genesis_workflow_marked_complete", "Genesis workflow marked COMPLETE",
            markedComplete ? CheckResult.Pass : CheckResult.Fail,
            "true", markedComplete.ToString(),
            markedComplete ? null : "Genesis run has no completion timestamp"));
        if (markedComplete) passed++; else failed++;

        // Check 5: No incomplete Genesis tasks remain
        var sectionResults = await _genesisSectionRepo.GetByRunIdAsync(genesisRun.Id, ct);
        var incompleteSections = sectionResults.Where(s => s.Status == SectionStatus.InProgress || s.Status == SectionStatus.Pending).ToList();
        var noIncomplete = incompleteSections.Count == 0;
        checks.Add(VerificationCheckEntry.Create(context.TenantId, context.RunId, Section,
            "no_incomplete_genesis_tasks", "No incomplete Genesis tasks remain",
            noIncomplete ? CheckResult.Pass : CheckResult.Fail,
            "0", incompleteSections.Count.ToString(),
            noIncomplete ? null : $"{incompleteSections.Count} sections still incomplete",
            noIncomplete ? null : FindingSeverity.High));
        if (noIncomplete) passed++; else failed++;

        // Check 6: Genesis execution timestamp recorded
        var hasTimestamp = genesisRun.StartedAt != default;
        checks.Add(VerificationCheckEntry.Create(context.TenantId, context.RunId, Section,
            "genesis_execution_timestamp", "Genesis execution timestamp recorded",
            hasTimestamp ? CheckResult.Pass : CheckResult.Fail,
            "valid timestamp", hasTimestamp ? genesisRun.StartedAt.ToString("O") : "missing"));
        if (hasTimestamp) passed++; else failed++;

        // Check 7: Genesis execution node recorded (RunLabel present)
        var hasRunLabel = !string.IsNullOrWhiteSpace(genesisRun.RunLabel);
        checks.Add(VerificationCheckEntry.Create(context.TenantId, context.RunId, Section,
            "genesis_execution_node_recorded", "Genesis execution node recorded",
            hasRunLabel ? CheckResult.Pass : CheckResult.Warning,
            "non-empty", hasRunLabel ? genesisRun.RunLabel : "empty",
            hasRunLabel ? null : "Genesis run label is empty",
            hasRunLabel ? null : FindingSeverity.Low));
        if (hasRunLabel) passed++; else warnings++;

        await PersistChecks(checks, ct);

        await _auditRepo.AddAsync(VerificationAuditEntry.Create(
            context.TenantId, context.RunId, Section,
            "GenesisExecutionValidated", "GenesisRun", genesisRun.Id,
            genesisRun.RunLabel, failed == 0,
            JsonSerializer.Serialize(new { genesisRunId = genesisRun.Id, passed, failed, warnings }),
            context.CorrelationId), ct);
        await _auditRepo.SaveChangesAsync(ct);

        return BuildResult(passed, failed, warnings, checks.Count,
            JsonSerializer.Serialize(new { genesisRunId = genesisRun.Id, status = genesisRun.Status.ToString(), completedSections = genesisRun.CompletedSections, failedSections = genesisRun.FailedSections }));
    }

    private async Task PersistChecks(List<VerificationCheckEntry> checks, CancellationToken ct)
    {
        await _checkRepo.AddRangeAsync(checks, ct);
        await _checkRepo.SaveChangesAsync(ct);
    }

    private SectionVerificationResult BuildResult(int passed, int failed, int warnings, int total, string? detail)
    {
        var status = failed > 0 ? VerificationSectionStatus.Failed
            : warnings > 0 ? VerificationSectionStatus.PassedWithWarnings
            : VerificationSectionStatus.Passed;

        return new SectionVerificationResult
        {
            Section = Section,
            Status = status,
            ChecksPassed = passed,
            ChecksFailed = failed,
            ChecksWarning = warnings,
            TotalChecks = total,
            DetailJson = detail
        };
    }
}
