using System.Text.Json;
using KoreNet.PostGenesisVerification.Core.Entities;
using KoreNet.PostGenesisVerification.Core.Enums;
using KoreNet.PostGenesisVerification.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PostGenesisVerification.Application.Services;

/// <summary>
/// Orchestrates the full Post-Genesis Verification across all 18 sections.
/// </summary>
public sealed class VerificationOrchestrator : IVerificationOrchestrator
{
    private readonly IEnumerable<ISectionVerifier> _verifiers;
    private readonly IVerificationRunRepository _runRepo;
    private readonly IVerificationSectionResultRepository _sectionResultRepo;
    private readonly IVerificationAuditRepository _auditRepo;
    private readonly ILogger<VerificationOrchestrator> _logger;

    public VerificationOrchestrator(
        IEnumerable<ISectionVerifier> verifiers,
        IVerificationRunRepository runRepo,
        IVerificationSectionResultRepository sectionResultRepo,
        IVerificationAuditRepository auditRepo,
        ILogger<VerificationOrchestrator> logger)
    {
        _verifiers = verifiers;
        _runRepo = runRepo;
        _sectionResultRepo = sectionResultRepo;
        _auditRepo = auditRepo;
        _logger = logger;
    }

    public async Task<VerificationRun> ExecuteFullVerificationAsync(
        Guid tenantId, string correlationId, Guid? genesisRunId = null, CancellationToken ct = default)
    {
        _logger.LogInformation("Starting KORENET_POST_GENESIS_VERIFICATION for tenant {TenantId}", tenantId);

        var run = VerificationRun.Create(tenantId, $"Verification-Full-{correlationId}");
        await _runRepo.AddAsync(run, ct);
        await _runRepo.SaveChangesAsync(ct);

        var context = new VerificationContext
        {
            TenantId = tenantId,
            RunId = run.Id,
            CorrelationId = correlationId,
            GenesisRunId = genesisRunId
        };

        await _auditRepo.AddAsync(VerificationAuditEntry.Create(
            tenantId, run.Id, VerificationSection.GenesisExecutionValidation,
            "VerificationStarted", "VerificationRun", run.Id,
            "VERIFICATION_START", true,
            JsonSerializer.Serialize(new { runId = run.Id, tenantId, correlationId, genesisRunId }),
            correlationId), ct);
        await _auditRepo.SaveChangesAsync(ct);

        var orderedVerifiers = _verifiers.OrderBy(v => v.Order).ToList();
        var sectionResults = new List<VerificationSectionResult>();

        foreach (var verifier in orderedVerifiers)
        {
            _logger.LogInformation("Executing verification section {Order}: {Section}", verifier.Order, verifier.Section);

            try
            {
                var result = await verifier.VerifyAsync(context, ct);
                var sectionResult = VerificationSectionResult.Create(tenantId, run.Id, verifier.Section);

                if (result.Status == VerificationSectionStatus.Passed)
                {
                    sectionResult.Pass(result.ChecksPassed, result.TotalChecks, result.DetailJson);
                }
                else if (result.Status == VerificationSectionStatus.PassedWithWarnings)
                {
                    sectionResult.PassWithWarnings(result.ChecksPassed, result.ChecksWarning, result.TotalChecks, result.DetailJson, result.FindingsJson);
                }
                else if (result.Status == VerificationSectionStatus.Failed)
                {
                    sectionResult.Fail(result.ChecksPassed, result.ChecksFailed, result.TotalChecks, result.DetailJson, result.FindingsJson);
                    _logger.LogWarning("Verification section {Section} failed: {Passed}/{Total} checks passed",
                        verifier.Section, result.ChecksPassed, result.TotalChecks);
                }

                sectionResults.Add(sectionResult);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Verification section {Section} threw exception", verifier.Section);

                var failedResult = VerificationSectionResult.Create(tenantId, run.Id, verifier.Section);
                failedResult.Fail(0, 1, 1,
                    JsonSerializer.Serialize(new { exception = ex.Message, stackTrace = ex.StackTrace }),
                    JsonSerializer.Serialize(new { finding = "Unhandled exception during verification" }));
                sectionResults.Add(failedResult);

                await _auditRepo.AddAsync(VerificationAuditEntry.Create(
                    tenantId, run.Id, verifier.Section,
                    "SectionVerificationFailed", "VerificationRun", run.Id,
                    $"Section_{verifier.Section}_FAILED", false,
                    JsonSerializer.Serialize(new { section = verifier.Section.ToString(), error = ex.Message }),
                    correlationId), ct);
                await _auditRepo.SaveChangesAsync(ct);
            }
        }

        await _sectionResultRepo.AddRangeAsync(sectionResults, ct);
        await _sectionResultRepo.SaveChangesAsync(ct);

        var passedSections = sectionResults.Count(r => r.Status == VerificationSectionStatus.Passed);
        var warningSections = sectionResults.Count(r => r.Status == VerificationSectionStatus.PassedWithWarnings);
        var failedSections = sectionResults.Count(r => r.Status == VerificationSectionStatus.Failed);

        var (runStatus, finalState) = DetermineOutcome(passedSections, warningSections, failedSections, sectionResults.Count);

        run.Complete(runStatus, passedSections, failedSections, warningSections, finalState,
            JsonSerializer.Serialize(new { passedSections, warningSections, failedSections, totalSections = sectionResults.Count, finalState = finalState.ToString() }));
        await _runRepo.UpdateAsync(run, ct);
        await _runRepo.SaveChangesAsync(ct);

        await _auditRepo.AddAsync(VerificationAuditEntry.Create(
            tenantId, run.Id, VerificationSection.FinalOutputReport,
            "VerificationCompleted", "VerificationRun", run.Id,
            $"VERIFICATION_{finalState}", failedSections == 0,
            JsonSerializer.Serialize(new { runId = run.Id, status = runStatus.ToString(), finalState = finalState.ToString(), passedSections, warningSections, failedSections }),
            correlationId), ct);
        await _auditRepo.SaveChangesAsync(ct);

        _logger.LogInformation("KORENET_POST_GENESIS_VERIFICATION completed: {FinalState}, {Passed}/{Total} sections passed",
            finalState, passedSections + warningSections, sectionResults.Count);

        return run;
    }

    public async Task<VerificationRun?> GetRunStatusAsync(Guid runId, CancellationToken ct = default)
        => await _runRepo.GetByIdAsync(runId, ct);

    public async Task<IReadOnlyList<VerificationSectionResult>> GetSectionResultsAsync(Guid runId, CancellationToken ct = default)
        => await _sectionResultRepo.GetByRunIdAsync(runId, ct);

    private static (VerificationRunStatus, FinalVerificationState) DetermineOutcome(
        int passed, int warnings, int failed, int total)
    {
        if (failed == 0 && warnings == 0)
            return (VerificationRunStatus.CompletedSuccess, FinalVerificationState.GenesisSuccessful);
        if (failed == 0 && warnings > 0)
            return (VerificationRunStatus.CompletedWithWarnings, FinalVerificationState.GenesisSuccessfulWithWarnings);
        if (failed > 0 && (passed + warnings) > failed)
            return (VerificationRunStatus.CompletedWithFailures, FinalVerificationState.GenesisPartialSuccess);
        return (VerificationRunStatus.Failed, FinalVerificationState.GenesisFailed);
    }
}
