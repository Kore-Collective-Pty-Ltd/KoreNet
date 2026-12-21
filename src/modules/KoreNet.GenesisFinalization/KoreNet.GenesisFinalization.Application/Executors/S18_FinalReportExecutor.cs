using System.Text.Json;
using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.GenesisFinalization.Application.Executors;

/// <summary>
/// Section 18 — Final Report.
/// Generates final Genesis output report with full topology summary.
/// </summary>
public sealed class S18_FinalReportExecutor : ISectionExecutor
{
    public GenesisSection Section => GenesisSection.FinalReport;
    public int Order => 18;

    private readonly IGenesisReportGenerator _reportGenerator;
    private readonly IGenesisAuditRepository _auditRepo;
    private readonly ILogger<S18_FinalReportExecutor> _logger;

    public S18_FinalReportExecutor(
        IGenesisReportGenerator reportGenerator,
        IGenesisAuditRepository auditRepo,
        ILogger<S18_FinalReportExecutor> logger)
    {
        _reportGenerator = reportGenerator;
        _auditRepo = auditRepo;
        _logger = logger;
    }

    public async Task<SectionExecutionResult> ExecuteAsync(GenesisExecutionContext context, CancellationToken ct = default)
    {
        _logger.LogInformation("Section 18: Generating final Genesis report for STANLIB");

        await _reportGenerator.GenerateAllReportsAsync(context.TenantId, context.RunId, ct);

        await _auditRepo.AddAsync(GenesisAuditEntry.Create(
            context.TenantId, context.RunId, Section,
            "FinalReportGenerated", "GenesisReport", null,
            $"GenesisReport_{context.RunId}", true,
            JsonSerializer.Serialize(new { runId = context.RunId }),
            context.CorrelationId), ct);
        await _auditRepo.SaveChangesAsync(ct);

        _logger.LogInformation("Section 18 complete: Final Genesis report generated for run {RunId}", context.RunId);

        return new SectionExecutionResult
        {
            Section = Section,
            Status = SectionStatus.Completed,
            EntitiesCreated = 1,
            DetailJson = JsonSerializer.Serialize(new { runId = context.RunId })
        };
    }
}
