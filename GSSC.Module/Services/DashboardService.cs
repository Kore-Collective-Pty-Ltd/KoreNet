using GSSC.Module.Data;
using GSSC.Module.Models;
using Microsoft.EntityFrameworkCore;

namespace GSSC.Module.Services;

public sealed class DashboardService : IDashboardService
{
    private readonly GSSCDbContext _db;
    private readonly ISRIComputationService _sri;
    private readonly IModeTransitionService _mode;

    public DashboardService(GSSCDbContext db, ISRIComputationService sri, IModeTransitionService mode)
    {
        _db = db;
        _sri = sri;
        _mode = mode;
    }

    public async Task<StabilityDashboard> GetDashboardAsync()
    {
        var currentSRI = await _sri.GetLatestSRIAsync() ?? await _sri.ComputeCurrentSRIAsync();
        var currentMode = await _mode.GetCurrentModeAsync();
        var sriTimeline = await _sri.GetSRITimelineAsync(DateTime.UtcNow.AddHours(-24), 100);

        var activeIncidents = await _db.SystemicIncidents.CountAsync(i => i.Status == "OPEN" && !i.IsSimulation);
        var pendingDecisions = await _db.SystemicDecisions.CountAsync(d => (d.Status == "PENDING" || d.Status == "POLICY_CHECK") && !d.IsSimulation);
        var activeDirectives = await _db.SystemicDirectives.CountAsync(d => (d.Status == "DISPATCHED" || d.Status == "ACKNOWLEDGED") && !d.IsSimulation);

        return new StabilityDashboard(
            currentSRI,
            currentMode,
            sriTimeline,
            await GetLiquidityHeatmapAsync(),
            await GetRailCongestionAsync(),
            await GetAssetDriftAsync(),
            await GetIdentityAnomaliesAsync(),
            await GetOnboardingGatesAsync(),
            await GetSovereignViolationsAsync(),
            activeIncidents,
            pendingDecisions,
            activeDirectives);
    }

    public async Task<List<LiquidityHeatmapEntry>> GetLiquidityHeatmapAsync()
    {
        var windowStart = DateTime.UtcNow.AddHours(-1);
        var signals = await _db.SystemicSignals
            .Where(s => s.Category == nameof(SignalCategory.LiquidityHealth) && s.Timestamp >= windowStart && !s.IsSimulation)
            .ToListAsync();

        return signals
            .GroupBy(s => s.AssetId)
            .Where(g => !string.IsNullOrEmpty(g.Key))
            .Select(g =>
            {
                var avgValue = g.Average(s => s.Value);
                var heatLevel = avgValue switch
                {
                    <= 30 => "COOL",
                    <= 60 => "WARM",
                    <= 80 => "HOT",
                    _ => "CRITICAL"
                };
                return new LiquidityHeatmapEntry(
                    g.Key, g.Key, avgValue,
                    g.Count(s => s.SignalType.Contains("fragment")) * 10.0,
                    g.Count(s => s.SignalType.Contains("concentration")) * 10.0,
                    heatLevel);
            }).ToList();
    }

    public async Task<List<RailCongestionEntry>> GetRailCongestionAsync()
    {
        var windowStart = DateTime.UtcNow.AddHours(-1);
        var signals = await _db.SystemicSignals
            .Where(s => (s.Category == nameof(SignalCategory.RailReliability) ||
                         s.Category == nameof(SignalCategory.SettlementCongestion)) &&
                        s.Timestamp >= windowStart && !s.IsSimulation)
            .ToListAsync();

        return signals
            .GroupBy(s => s.RailId)
            .Where(g => !string.IsNullOrEmpty(g.Key))
            .Select(g =>
            {
                var avgValue = g.Average(s => s.Value);
                var failureCount = g.Count(s => s.SignalType.Contains("failure"));
                var congestionLevel = avgValue switch
                {
                    <= 25 => "LOW",
                    <= 50 => "MODERATE",
                    <= 75 => "HIGH",
                    _ => "CRITICAL"
                };
                return new RailCongestionEntry(
                    g.Key, g.Key, g.Count(),
                    avgValue, failureCount * 5.0,
                    failureCount == 0, congestionLevel);
            }).ToList();
    }

    public async Task<List<AssetDriftEntry>> GetAssetDriftAsync()
    {
        var windowStart = DateTime.UtcNow.AddHours(-1);
        var signals = await _db.SystemicSignals
            .Where(s => (s.Category == nameof(SignalCategory.AssetRisk) ||
                         s.Category == nameof(SignalCategory.ReconciliationDrift)) &&
                        s.Timestamp >= windowStart && !s.IsSimulation)
            .ToListAsync();

        return signals
            .GroupBy(s => s.AssetId)
            .Where(g => !string.IsNullOrEmpty(g.Key))
            .Select(g =>
            {
                var driftSignals = g.Where(s => s.SignalType.Contains("drift")).ToList();
                var reconciliationSignals = g.Where(s => s.SignalType.Contains("reconciliation")).ToList();
                var status = g.Max(s => s.Value) > 70 ? "CRITICAL" :
                    g.Max(s => s.Value) > 40 ? "WARNING" : "HEALTHY";
                return new AssetDriftEntry(
                    g.Key,
                    driftSignals.Any() ? driftSignals.Average(s => s.Value) : 0,
                    reconciliationSignals.Any() ? reconciliationSignals.Average(s => s.Value) : 0,
                    g.Count(s => s.SignalType.Contains("signature")) * 2.0,
                    g.Count(s => s.SignalType.Contains("redemption")) * 3.0,
                    status);
            }).ToList();
    }

    public async Task<List<IdentityAnomalyEntry>> GetIdentityAnomaliesAsync()
    {
        var windowStart = DateTime.UtcNow.AddHours(-24);
        var signals = await _db.SystemicSignals
            .Where(s => s.Category == nameof(SignalCategory.IdentityAnomaly) && s.Timestamp >= windowStart && !s.IsSimulation)
            .OrderByDescending(s => s.Timestamp)
            .Take(50)
            .ToListAsync();

        return signals.Select(s => new IdentityAnomalyEntry(
            s.EntityId, s.SignalType, s.Value, s.Timestamp)).ToList();
    }

    public async Task<List<OnboardingGateEntry>> GetOnboardingGatesAsync()
    {
        var windowStart = DateTime.UtcNow.AddHours(-24);
        var directives = await _db.SystemicDirectives
            .Where(d => d.TargetSubsystem == nameof(DirectiveTarget.OnboardingOrchestrator) &&
                        d.IssuedAt >= windowStart && !d.IsSimulation)
            .OrderByDescending(d => d.IssuedAt)
            .Take(20)
            .ToListAsync();

        return directives.Select(d => new OnboardingGateEntry(
            d.DirectiveId, d.TargetSubsystem, d.Status, d.DirectiveType)).ToList();
    }

    public async Task<List<SovereignViolationEntry>> GetSovereignViolationsAsync()
    {
        var windowStart = DateTime.UtcNow.AddDays(-7);
        var decisions = await _db.SystemicDecisions
            .Where(d => d.ControlLoop == nameof(ControlLoop.SovereignConstraint) &&
                        d.CreatedAt >= windowStart && !d.IsSimulation)
            .OrderByDescending(d => d.CreatedAt)
            .Take(50)
            .ToListAsync();

        return decisions.Select(d => new SovereignViolationEntry(
            d.DecisionId, "N/A", d.Condition, d.Status, d.CreatedAt)).ToList();
    }
}
