using System.Text.Json;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using GSSC.Module.Models;
using Microsoft.EntityFrameworkCore;

namespace GSSC.Module.Services;

public sealed class ReportingService : IReportingService
{
    private static readonly JsonSerializerOptions _jsonOpts = new() { PropertyNamingPolicy = JsonNamingPolicy.CamelCase };
    private readonly FabricDbContext _db;
    private readonly ISRIComputationService _sri;
    private readonly IModeTransitionService _mode;
    private readonly ILogger<ReportingService> _logger;

    public ReportingService(FabricDbContext db, ISRIComputationService sri, IModeTransitionService mode, ILogger<ReportingService> logger)
    {
        _db = db;
        _sri = sri;
        _mode = mode;
        _logger = logger;
    }

    public Task<StabilityReport> GenerateDailyReportAsync() =>
        GenerateReportAsync("daily", DateTime.UtcNow.AddDays(-1), DateTime.UtcNow);

    public Task<StabilityReport> GenerateWeeklyReportAsync() =>
        GenerateReportAsync("weekly", DateTime.UtcNow.AddDays(-7), DateTime.UtcNow);

    public async Task<StabilityReport> GenerateReportAsync(string reportType, DateTime? periodStart, DateTime? periodEnd)
    {
        var start = periodStart ?? DateTime.UtcNow.AddDays(-1);
        var end = periodEnd ?? DateTime.UtcNow;

        var sriSnapshots = await _db.GsscSystemicIndices
            .Where(i => i.ComputedAt >= start && i.ComputedAt <= end && !i.IsSimulation)
            .ToListAsync();

        var decisions = await _db.GsscSystemicDecisions
            .Where(d => d.CreatedAt >= start && d.CreatedAt <= end && !d.IsSimulation)
            .ToListAsync();

        var directives = await _db.GsscSystemicDirectives
            .Where(d => d.IssuedAt >= start && d.IssuedAt <= end && !d.IsSimulation)
            .ToListAsync();

        var incidents = await _db.GsscSystemicIncidents
            .Where(i => i.OpenedAt >= start && i.OpenedAt <= end && !i.IsSimulation)
            .ToListAsync();

        var evidencePackets = await _db.GsscSystemicEvidencePackets
            .Where(p => p.GeneratedAt >= start && p.GeneratedAt <= end && !p.IsSimulation)
            .ToListAsync();

        var modes = await _db.GsscSystemicModes
            .Where(m => m.TransitionedAt >= start && m.TransitionedAt <= end && !m.IsSimulation)
            .ToListAsync();

        var avgSRI = sriSnapshots.Any() ? sriSnapshots.Average(s => s.OverallScore) : 0;
        var peakSRI = sriSnapshots.Any() ? sriSnapshots.Max(s => s.OverallScore) : 0;
        var dominantMode = modes.Any()
            ? modes.GroupBy(m => m.Mode).OrderByDescending(g => g.Count()).First().Key
            : "NORMAL";

        var summary = new StabilityReportSummary(
            Math.Round(avgSRI, 2),
            Math.Round(peakSRI, 2),
            dominantMode,
            await _db.GsscSystemicSignals.CountAsync(s => s.Timestamp >= start && s.Timestamp <= end && !s.IsSimulation),
            decisions.Count,
            directives.Count,
            incidents.Count,
            evidencePackets.Count);

        var riskContributors = sriSnapshots
            .Where(s => s.OverallScore > 55)
            .Select(s => $"SRI={s.OverallScore:F2} at {s.ComputedAt:u}")
            .Take(10)
            .ToList();

        var interventions = decisions
            .Where(d => d.Status is "EXECUTING" or "COMPLETED")
            .Select(d => $"{d.DecisionType}: {d.Condition} ({d.ControlLoop})")
            .ToList();

        var preventedIncidents = decisions
            .Where(d => d.Status == "COMPLETED" && d.RollbackFeasible)
            .Select(d => $"Prevented: {d.DecisionType} via {d.ControlLoop}")
            .ToList();

        var unresolvedRisks = incidents
            .Where(i => i.Status == "OPEN")
            .Select(i => $"{i.Severity}: {i.Title}")
            .ToList();

        var policyViolations = decisions
            .Where(d => !d.SovereignValidated)
            .Select(d => $"Sovereign violation: {d.Condition}")
            .ToList();

        var reportId = $"GSSC-RPT-{Guid.NewGuid():N}"[..30];
        var report = new StabilityReport(
            reportId, reportType, $"{start:u} to {end:u}",
            summary, riskContributors, interventions,
            preventedIncidents, unresolvedRisks, policyViolations,
            DateTime.UtcNow);

        var record = new GsscStabilityReportRecord
        {
            Id = Guid.NewGuid(),
            ReportId = reportId,
            ReportType = reportType,
            Period = report.Period,
            PayloadJson = JsonSerializer.Serialize(report, _jsonOpts),
            GeneratedAt = report.GeneratedAt
        };
        _db.GsscStabilityReports.Add(record);
        await _db.SaveChangesAsync();

        _logger.LogInformation("Generated {Type} stability report {ReportId}", reportType, reportId);
        return report;
    }

    public async Task<List<StabilityReport>> GetReportHistoryAsync(int limit)
    {
        var records = await _db.GsscStabilityReports
            .OrderByDescending(r => r.GeneratedAt)
            .Take(limit)
            .ToListAsync();
        return records
            .Select(r => JsonSerializer.Deserialize<StabilityReport>(r.PayloadJson, _jsonOpts)!)
            .Where(r => r is not null)
            .ToList();
    }

    public async Task<string> SubscribeAsync(ReportSubscriptionRequest request)
    {
        var subscriptionId = $"GSSC-SUB-{Guid.NewGuid():N}"[..30];
        _db.GsscReportSubscriptions.Add(new GsscReportSubscriptionRecord
        {
            Id = Guid.NewGuid(),
            SubscriptionId = subscriptionId,
            SubscriberId = request.SubscriberId,
            ReportType = request.ReportType,
            Frequency = request.Frequency,
            DeliveryChannel = request.DeliveryChannel,
            DeliveryTarget = request.DeliveryTarget,
            CreatedAt = DateTime.UtcNow,
            IsActive = true
        });
        await _db.SaveChangesAsync();
        _logger.LogInformation("New report subscription {SubscriptionId} for {Type} via {Channel}",
            subscriptionId, request.ReportType, request.DeliveryChannel);
        return subscriptionId;
    }

    public async Task UnsubscribeAsync(string subscriptionId)
    {
        var sub = await _db.GsscReportSubscriptions
            .FirstOrDefaultAsync(s => s.SubscriptionId == subscriptionId && s.IsActive);
        if (sub is not null)
        {
            sub.IsActive = false;
            await _db.SaveChangesAsync();
        }
    }
}
