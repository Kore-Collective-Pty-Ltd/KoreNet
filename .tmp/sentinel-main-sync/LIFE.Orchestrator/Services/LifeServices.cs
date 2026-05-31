using LIFE.Orchestrator.Models;
using System.Collections.Concurrent;

namespace LIFE.Orchestrator.Services;

// ── Interfaces ───────────────────────────────────────────────────────────────

public interface ILaneRouter
{
    /// <summary>Route a L.I.F.E request through the appropriate sovereign pipeline.</summary>
    Task<LaneRoutingResult> RouteAsync(LifeRequest request, CancellationToken ct);
}

public interface ILaneOrchestrator
{
    Task<LaneRoutingResult> GetResultAsync(string requestId, CancellationToken ct);
    Task<LaneStatus> GetLaneStatusAsync(string lane, CancellationToken ct);
    Task<LifeFleetSummary> GetFleetSummaryAsync(CancellationToken ct);
}

// ── Lane step definitions per lane ───────────────────────────────────────────

internal static class LaneSteps
{
    private static readonly string[] IdentityLane = ["KoreID.Authenticate", "KoreDiplomat.Validate", "BRYAN.RiskScore", "KorePassport.Stamp", "KoreChain.Anchor"];
    private static readonly string[] SettlementLane = ["KoreID.Authenticate", "BRYAN.RiskScore", "KoreDex.Price", "RailSync.Route", "SATOSHI.Settle", "KoreLedger.Post", "KoreChain.Anchor", "LAURA.Notify"];
    private static readonly string[] GovernanceLane = ["KoreID.Authenticate", "KoreNet.Governance.Submit", "KoreConsensus.Vote", "KoreChain.Anchor", "LAURA.Notify"];
    private static readonly string[] HealthcareLane = ["KoreID.Authenticate", "Healthcare.ClaimSubmit", "BRYAN.RiskScore", "Healthcare.Adjudicate", "UBI.Disburse", "KoreLedger.Post"];
    private static readonly string[] EducationLane = ["KoreID.Authenticate", "Education.Enrol", "Education.IssueCredential", "KoreChain.Anchor", "LAURA.Notify"];
    private static readonly string[] TreatyLane = ["KoreID.Authenticate", "Treaty.Register", "KoreDiplomat.Validate", "Treaty.Activate", "KoreChain.Anchor", "LAURA.Notify"];
    private static readonly string[] UbiLane = ["KoreID.Authenticate", "UBI.Enrol", "UBI.Verify", "UBI.Disburse", "KoreLedger.Post"];
    private static readonly string[] SovereignGlobalLane = ["KoreID.Authenticate", "SovereignGlobal.UN.Align", "SovereignGlobal.IMF.Sync", "SovereignGlobal.BIS.Assess", "SovereignGlobal.CentralBank.Interop", "LAURA.Notify"];

    public static string[] ForLane(string lane) => lane.ToUpperInvariant() switch
    {
        "IDENTITY" => IdentityLane,
        "SETTLEMENT" => SettlementLane,
        "GOVERNANCE" => GovernanceLane,
        "HEALTHCARE" => HealthcareLane,
        "EDUCATION" => EducationLane,
        "TREATY" => TreatyLane,
        "UBI" => UbiLane,
        "SOVEREIGN_GLOBAL" => SovereignGlobalLane,
        _ => throw new ArgumentException($"LIFE-ORCH-001: Unknown lane '{lane}'."),
    };
}

// ── LaneRouter ───────────────────────────────────────────────────────────────

public sealed class LaneRouter : ILaneRouter
{
    private readonly ILogger<LaneRouter> _logger;
    private readonly ILaneStepInvoker _stepInvoker;
    private readonly ConcurrentDictionary<string, LaneRoutingResult> _results;
    private readonly ConcurrentDictionary<string, long[]> _laneCounters; // [total, routed, blocked, failed]

    public LaneRouter(
        ILogger<LaneRouter> logger,
        ILaneStepInvoker stepInvoker,
        ConcurrentDictionary<string, LaneRoutingResult> resultStore,
        ConcurrentDictionary<string, long[]> laneCounters)
    {
        _logger = logger;
        _stepInvoker = stepInvoker;
        _results = resultStore;
        _laneCounters = laneCounters;
    }

    public async Task<LaneRoutingResult> RouteAsync(LifeRequest request, CancellationToken ct)
    {
        var correlationId = string.IsNullOrWhiteSpace(request.CorrelationId)
            ? Guid.NewGuid().ToString("N")
            : request.CorrelationId;

        var enriched = request with { CorrelationId = correlationId, ReceivedAt = DateTimeOffset.UtcNow };

        _logger.LogInformation("life.lane.routing.start correlationId={CorrelationId} lane={Lane} origin={Origin} target={Target} timestamp={Timestamp}",
            correlationId, enriched.Lane, enriched.OriginCode, enriched.TargetCode, DateTimeOffset.UtcNow);

        var counters = _laneCounters.GetOrAdd(enriched.Lane.ToUpperInvariant(), _ => new long[4]);
        System.Threading.Interlocked.Increment(ref counters[0]); // total

        string[] steps;
        try { steps = LaneSteps.ForLane(enriched.Lane); }
        catch (ArgumentException ex)
        {
            var failResult = BuildResult(enriched.RequestId, enriched.Lane, correlationId, "FAILED", Array.Empty<LaneStepResult>(), ex.Message);
            _results[enriched.RequestId] = failResult;
            System.Threading.Interlocked.Increment(ref counters[3]);
            return failResult;
        }

        // Risk gate: if BRYAN supplied BLOCKED, do not proceed.
        if (enriched.RiskBand == "BLOCKED")
        {
            var blocked = BuildSteps(steps, "BLOCKED", "BRYAN_BLOCK");
            var blockResult = BuildResult(enriched.RequestId, enriched.Lane, correlationId, "BLOCKED", blocked, "BLOCKED by BRYAN risk assessment.");
            _results[enriched.RequestId] = blockResult;
            System.Threading.Interlocked.Increment(ref counters[2]);
            return blockResult;
        }

        // Execute steps — invoke downstream services via HTTP.
        var stepResults = new List<LaneStepResult>();
        foreach (var step in steps)
        {
            ct.ThrowIfCancellationRequested();

            var stepResult = await _stepInvoker.InvokeAsync(step, enriched, ct);
            stepResults.Add(stepResult);

            if (stepResult.Status is "ERROR" or "BLOCKED")
            {
                var failResult = BuildResult(
                    enriched.RequestId,
                    enriched.Lane,
                    correlationId,
                    stepResult.Status == "BLOCKED" ? "BLOCKED" : "FAILED",
                    stepResults,
                    stepResult.Detail);
                _results[enriched.RequestId] = failResult;
                System.Threading.Interlocked.Increment(ref counters[3]);
                return failResult;
            }

            _logger.LogInformation("life.lane.step.ok correlationId={CorrelationId} step={Step} timestamp={Timestamp}",
                correlationId, step, DateTimeOffset.UtcNow);
        }

        var result = BuildResult(enriched.RequestId, enriched.Lane, correlationId, "ROUTED", stepResults, null);
        _results[enriched.RequestId] = result;
        System.Threading.Interlocked.Increment(ref counters[1]); // routed

        _logger.LogInformation("life.lane.routing.complete correlationId={CorrelationId} lane={Lane} steps={Steps} timestamp={Timestamp}",
            correlationId, enriched.Lane, stepResults.Count, DateTimeOffset.UtcNow);

        return result;
    }

    private static (string module, string op) ParseStep(string step)
    {
        var idx = step.LastIndexOf('.');
        return idx < 0 ? (step, step) : (step[..idx], step[(idx + 1)..]);
    }

    private static LaneStepResult[] BuildSteps(string[] steps, string status, string detail) =>
        steps.Select(s => new LaneStepResult { StepName = s, Module = s, Status = status, Detail = detail, ExecutedAt = DateTimeOffset.UtcNow }).ToArray();

    private static LaneRoutingResult BuildResult(string requestId, string lane, string correlationId, string status, IReadOnlyList<LaneStepResult> steps, string? failReason) =>
        new() { RequestId = requestId, Lane = lane, CorrelationId = correlationId, FinalStatus = status, Steps = steps, RoutedAt = DateTimeOffset.UtcNow, FailReason = failReason };
}

// ── LaneOrchestrator ─────────────────────────────────────────────────────────

public sealed class LaneOrchestrator : ILaneOrchestrator
{
    private readonly ConcurrentDictionary<string, LaneRoutingResult> _results;
    private readonly ConcurrentDictionary<string, long[]> _laneCounters;

    public LaneOrchestrator(
        ConcurrentDictionary<string, LaneRoutingResult> resultStore,
        ConcurrentDictionary<string, long[]> laneCounters)
    {
        _results = resultStore;
        _laneCounters = laneCounters;
    }

    public Task<LaneRoutingResult> GetResultAsync(string requestId, CancellationToken ct) =>
        Task.FromResult(_results.TryGetValue(requestId, out var r) ? r : throw new KeyNotFoundException($"LIFE-ORCH-002: Request {requestId} not found."));

    public Task<LaneStatus> GetLaneStatusAsync(string lane, CancellationToken ct)
    {
        var c = _laneCounters.GetOrAdd(lane.ToUpperInvariant(), _ => new long[4]);
        return Task.FromResult(new LaneStatus
        {
            Lane = lane.ToUpperInvariant(),
            TotalRequests = Volatile.Read(ref c[0]),
            RoutedRequests = Volatile.Read(ref c[1]),
            BlockedRequests = Volatile.Read(ref c[2]),
            FailedRequests = Volatile.Read(ref c[3]),
            AsAt = DateTimeOffset.UtcNow,
        });
    }

    public async Task<LifeFleetSummary> GetFleetSummaryAsync(CancellationToken ct)
    {
        var lanes = new[] { "IDENTITY", "SETTLEMENT", "GOVERNANCE", "HEALTHCARE", "EDUCATION", "TREATY", "UBI", "SOVEREIGN_GLOBAL" };
        var statuses = await Task.WhenAll(lanes.Select(l => GetLaneStatusAsync(l, ct)));
        return new LifeFleetSummary
        {
            Lanes = statuses,
            TotalRequests = statuses.Sum(s => s.TotalRequests),
            TotalRouted = statuses.Sum(s => s.RoutedRequests),
            TotalBlocked = statuses.Sum(s => s.BlockedRequests),
            AsAt = DateTimeOffset.UtcNow,
        };
    }
}
