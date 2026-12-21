using System.Text.Json;
using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.GenesisFinalization.Application.Services;

/// <summary>
/// Orchestrates the full Genesis Finalization execution across all 18 sections.
/// </summary>
public sealed class GenesisOrchestrator : IGenesisOrchestrator
{
    private readonly IEnumerable<ISectionExecutor> _executors;
    private readonly IGenesisRunRepository _runRepo;
    private readonly IGenesisSectionResultRepository _sectionResultRepo;
    private readonly IGenesisAuditRepository _auditRepo;
    private readonly ILogger<GenesisOrchestrator> _logger;

    public GenesisOrchestrator(
        IEnumerable<ISectionExecutor> executors,
        IGenesisRunRepository runRepo,
        IGenesisSectionResultRepository sectionResultRepo,
        IGenesisAuditRepository auditRepo,
        ILogger<GenesisOrchestrator> logger)
    {
        _executors = executors;
        _runRepo = runRepo;
        _sectionResultRepo = sectionResultRepo;
        _auditRepo = auditRepo;
        _logger = logger;
    }

    public async Task<GenesisRun> ExecuteFullGenesisAsync(Guid tenantId, string correlationId, CancellationToken ct = default)
    {
        _logger.LogInformation("Starting KORENET_GENESIS_GLOBAL_FINALIZATION for tenant {TenantId}", tenantId);

        var run = GenesisRun.Create(tenantId, $"Genesis-Full-{correlationId}");
        await _runRepo.AddAsync(run, ct);
        await _runRepo.SaveChangesAsync(ct);

        var context = new GenesisExecutionContext
        {
            TenantId = tenantId,
            RunId = run.Id,
            CorrelationId = correlationId
        };

        await _auditRepo.AddAsync(GenesisAuditEntry.Create(
            tenantId, run.Id, GenesisSection.InstitutionRegistration,
            "GenesisExecutionStarted", "GenesisRun", run.Id,
            "GENESIS_START", true,
            JsonSerializer.Serialize(new { runId = run.Id, tenantId, correlationId }),
            correlationId), ct);
        await _auditRepo.SaveChangesAsync(ct);

        var orderedExecutors = _executors.OrderBy(e => e.Order).ToList();
        var sectionResults = new List<GenesisSectionResult>();
        bool hasFailed = false;

        foreach (var executor in orderedExecutors)
        {
            if (hasFailed)
            {
                var skippedResult = GenesisSectionResult.Create(tenantId, run.Id, executor.Section);
                skippedResult.Skip(JsonSerializer.Serialize(new { reason = "skipped_due_to_prior_failure" }));
                sectionResults.Add(skippedResult);
                continue;
            }

            _logger.LogInformation("Executing section {Order}: {Section}", executor.Order, executor.Section);

            try
            {
                var result = await executor.ExecuteAsync(context, ct);
                var sectionResult = GenesisSectionResult.Create(tenantId, run.Id, executor.Section);

                if (result.Status == SectionStatus.Completed)
                {
                    sectionResult.Complete(result.EntitiesCreated, result.EntitiesUpdated, result.DetailJson);
                }
                else if (result.Status == SectionStatus.Failed)
                {
                    sectionResult.Fail(result.ErrorCount, result.ErrorJson);
                    hasFailed = true;
                    _logger.LogError("Section {Section} failed", executor.Section);
                }

                sectionResults.Add(sectionResult);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Section {Section} threw exception", executor.Section);

                var failedResult = GenesisSectionResult.Create(tenantId, run.Id, executor.Section);
                failedResult.Fail(1, JsonSerializer.Serialize(new { exception = ex.Message, stackTrace = ex.StackTrace }));
                sectionResults.Add(failedResult);
                hasFailed = true;

                await _auditRepo.AddAsync(GenesisAuditEntry.Create(
                    tenantId, run.Id, executor.Section,
                    "SectionFailed", "GenesisRun", run.Id,
                    $"Section_{executor.Section}_FAILED", false,
                    JsonSerializer.Serialize(new { section = executor.Section.ToString(), error = ex.Message }),
                    correlationId), ct);
                await _auditRepo.SaveChangesAsync(ct);
            }
        }

        await _sectionResultRepo.AddRangeAsync(sectionResults, ct);
        await _sectionResultRepo.SaveChangesAsync(ct);

        var completedSections = sectionResults.Count(r => r.Status == SectionStatus.Completed);
        var failedSections = sectionResults.Count(r => r.Status == SectionStatus.Failed);

        var status = hasFailed
            ? GenesisExecutionStatus.CompletedWithExceptions
            : GenesisExecutionStatus.CompletedSuccess;

        run.Complete(status, completedSections, failedSections,
            JsonSerializer.Serialize(new { completedSections, failedSections, totalSections = sectionResults.Count }));
        await _runRepo.UpdateAsync(run, ct);
        await _runRepo.SaveChangesAsync(ct);

        await _auditRepo.AddAsync(GenesisAuditEntry.Create(
            tenantId, run.Id, GenesisSection.FinalReport,
            "GenesisExecutionCompleted", "GenesisRun", run.Id,
            $"GENESIS_{status}", !hasFailed,
            JsonSerializer.Serialize(new { runId = run.Id, status = status.ToString(), completedSections, failedSections }),
            correlationId), ct);
        await _auditRepo.SaveChangesAsync(ct);

        _logger.LogInformation("KORENET_GENESIS_GLOBAL_FINALIZATION completed: {Status}, {Completed}/{Total} sections",
            status, completedSections, sectionResults.Count);

        return run;
    }

    public async Task<GenesisRun> ExecuteSectionsAsync(
        Guid tenantId, string correlationId,
        GenesisSection[] sections, CancellationToken ct = default)
    {
        _logger.LogInformation("Starting partial Genesis execution: {Sections}", string.Join(", ", sections));

        var run = GenesisRun.Create(tenantId, $"Genesis-Partial-{correlationId}", sections.Length);
        await _runRepo.AddAsync(run, ct);
        await _runRepo.SaveChangesAsync(ct);

        var context = new GenesisExecutionContext
        {
            TenantId = tenantId,
            RunId = run.Id,
            CorrelationId = correlationId
        };

        var orderedExecutors = _executors
            .Where(e => sections.Contains(e.Section))
            .OrderBy(e => e.Order)
            .ToList();

        var sectionResults = new List<GenesisSectionResult>();

        foreach (var executor in orderedExecutors)
        {
            try
            {
                var result = await executor.ExecuteAsync(context, ct);
                var sectionResult = GenesisSectionResult.Create(tenantId, run.Id, executor.Section);

                if (result.Status == SectionStatus.Completed)
                {
                    sectionResult.Complete(result.EntitiesCreated, result.EntitiesUpdated, result.DetailJson);
                }
                else if (result.Status == SectionStatus.Failed)
                {
                    sectionResult.Fail(result.ErrorCount, result.ErrorJson);
                }

                sectionResults.Add(sectionResult);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Section {Section} threw exception", executor.Section);
                var failedResult = GenesisSectionResult.Create(tenantId, run.Id, executor.Section);
                failedResult.Fail(1, JsonSerializer.Serialize(new { exception = ex.Message }));
                sectionResults.Add(failedResult);
            }
        }

        await _sectionResultRepo.AddRangeAsync(sectionResults, ct);
        await _sectionResultRepo.SaveChangesAsync(ct);

        var completedSections = sectionResults.Count(r => r.Status == SectionStatus.Completed);
        var failedSections = sectionResults.Count(r => r.Status == SectionStatus.Failed);
        var hasFailed = failedSections > 0;
        var status = hasFailed
            ? GenesisExecutionStatus.CompletedWithExceptions
            : GenesisExecutionStatus.CompletedSuccess;

        run.Complete(status, completedSections, failedSections,
            JsonSerializer.Serialize(new { completedSections, failedSections, totalSections = sectionResults.Count }));
        await _runRepo.UpdateAsync(run, ct);
        await _runRepo.SaveChangesAsync(ct);

        return run;
    }

    public async Task<GenesisRun?> GetRunStatusAsync(Guid runId, CancellationToken ct = default)
    {
        return await _runRepo.GetByIdAsync(runId, ct);
    }

    public async Task<IReadOnlyList<GenesisSectionResult>> GetSectionResultsAsync(
        Guid runId, CancellationToken ct = default)
    {
        return await _sectionResultRepo.GetByRunIdAsync(runId, ct);
    }
}
