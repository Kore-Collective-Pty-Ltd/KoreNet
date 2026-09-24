using System.Collections.Concurrent;
using Google.Protobuf.WellKnownTypes;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Common.Fabric.ALIE.Interfaces;
using Common.Fabric.ALIE.Proto.V1;
using AlieOperationKind = Common.Fabric.ALIE.Models.AlieOperationKind;
using DomainMarketCondition = Common.Fabric.ALIE.Models.MarketCondition;

namespace Common.Fabric.ALIE.Services;

/// <summary>
/// Counters and latency percentiles for the ALIE telemetry rpcs. Latencies are held in a bounded
/// ring per operation kind, so percentiles reflect a recent window rather than all time.
/// </summary>
public sealed class AlieTelemetryService : IAlieTelemetryService
{
    private const int WindowSize = 4096;

    private readonly ILogger<AlieTelemetryService> _logger;
    private readonly IServiceScopeFactory _scopeFactory;
    private readonly IAlieObjectiveService _objectiveService;
    private readonly IAliePolicyService _policyService;
    private readonly DateTime _startedAtUtc = DateTime.UtcNow;
    private readonly ConcurrentDictionary<AlieOperationKind, LatencyWindow> _windows = new();
    private long _totalOperations;
    private long _failedOperations;

    // Resolved per call, not injected: IAlieEngineService is scoped, and taking IAlieObjectiveService
    // here would close the cycle Telemetry -> Objective -> Execution -> PEP -> Telemetry.
    public AlieTelemetryService(
        ILogger<AlieTelemetryService> logger,
        IServiceScopeFactory scopeFactory)
    {
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
        _scopeFactory = scopeFactory ?? throw new ArgumentNullException(nameof(scopeFactory));
    }

    public void RecordOperation(AlieOperationKind kind, double latencyMs, bool succeeded)
    {
        Interlocked.Increment(ref _totalOperations);
        if (!succeeded) Interlocked.Increment(ref _failedOperations);
        _windows.GetOrAdd(kind, _ => new LatencyWindow(WindowSize)).Add(latencyMs);
    }

    public async Task<HealthResponse> GetHealthAsync(CancellationToken ct = default)
    {
        using var scope = _scopeFactory.CreateScope();
        var state = await scope.ServiceProvider.GetRequiredService<IAlieEngineService>().GetEngineStateAsync(ct);

        var objectiveService = scope.ServiceProvider.GetRequiredService<IAlieObjectiveService>();
        var objectives = await objectiveService.ListObjectivesAsync(new ListObjectivesRequest { PageSize = 1000 }, ct);
        var activeObjectives = objectives.Items.Count(o => o.Status == ObjectiveStatus.Active);

        var policyService = scope.ServiceProvider.GetRequiredService<IAliePolicyService>();
        var policies = await policyService.ListPoliciesAsync(new ListPoliciesRequest { PageSize = 1000 }, ct);
        var activePolicyVersion = policies.Items
            .Where(p => p.Status == PolicyStatus.Active)
            .Select(p => p.Version)
            .DefaultIfEmpty(0)
            .Max();

        return new HealthResponse
        {
            Status = DeriveHealth(state.ShutdownTriggered, state.IsRunning, state.DataSourceFailureCount),
            EngineState = MapEngineState(state.IsRunning, state.ShutdownTriggered),
            ActiveObjectives = activeObjectives,
            ActivePolicyVersion = activePolicyVersion,
            MarketCondition = MapMarketCondition(state.CurrentMarketCondition),
            Timestamp = Timestamp.FromDateTime(DateTime.UtcNow)
        };
    }

    public Task<MetricsResponse> GetMetricsAsync(CancellationToken ct = default)
    {
        var decisions = _windows.TryGetValue(AlieOperationKind.Decision, out var d) ? d : LatencyWindow.Empty;
        var executions = _windows.TryGetValue(AlieOperationKind.Execution, out var e) ? e : LatencyWindow.Empty;
        var pep = _windows.TryGetValue(AlieOperationKind.PepEvaluation, out var p) ? p : LatencyWindow.Empty;

        var total = Interlocked.Read(ref _totalOperations);
        var failed = Interlocked.Read(ref _failedOperations);

        return Task.FromResult(new MetricsResponse
        {
            DecisionsTotal = decisions.Count,
            ExecutionsTotal = executions.Count,
            PepEvaluationsTotal = pep.Count,
            DecisionLatencyP95Ms = decisions.Percentile(0.95),
            DecisionLatencyP99Ms = decisions.Percentile(0.99),
            ExecutionLatencyP95Ms = executions.Percentile(0.95),
            PepLatencyP95Ms = pep.Percentile(0.95),
            ErrorRatePct = total == 0 ? 0d : Math.Round((double)failed / total * 100d, 4),
            UptimeSeconds = (long)(DateTime.UtcNow - _startedAtUtc).TotalSeconds
        });
    }

    private static HealthStatus DeriveHealth(bool shutdownTriggered, bool isRunning, int dataSourceFailures)
    {
        if (shutdownTriggered) return HealthStatus.Unhealthy;
        if (!isRunning) return HealthStatus.Degraded;
        return dataSourceFailures > 0 ? HealthStatus.Degraded : HealthStatus.Healthy;
    }

    // AlieEngineMode is Production/Simulation/DryRun -- an operating mode, not a lifecycle state --
    // so it says nothing about this. BOOTING is not represented in AlieEngineState and is therefore
    // never reported rather than guessed at.
    private static EngineState MapEngineState(bool isRunning, bool shutdownTriggered)
    {
        if (shutdownTriggered) return isRunning ? EngineState.ShuttingDown : EngineState.Halted;
        return isRunning ? EngineState.Running : EngineState.Halted;
    }

    private static MarketCondition MapMarketCondition(DomainMarketCondition condition) => condition switch
    {
        DomainMarketCondition.Normal => MarketCondition.Normal,
        DomainMarketCondition.Volatile => MarketCondition.Volatile,
        DomainMarketCondition.Stressed => MarketCondition.Stressed,
        _ => MarketCondition.Unspecified
    };

    private sealed class LatencyWindow
    {
        public static readonly LatencyWindow Empty = new(1);

        private readonly double[] _values;
        private readonly object _gate = new();
        private int _next;
        private int _filled;
        private long _count;

        public LatencyWindow(int capacity) => _values = new double[capacity];

        public long Count => Interlocked.Read(ref _count);

        public void Add(double value)
        {
            lock (_gate)
            {
                _values[_next] = value;
                _next = (_next + 1) % _values.Length;
                if (_filled < _values.Length) _filled++;
            }
            Interlocked.Increment(ref _count);
        }

        public double Percentile(double percentile)
        {
            double[] snapshot;
            lock (_gate)
            {
                if (_filled == 0) return 0d;
                snapshot = new double[_filled];
                Array.Copy(_values, snapshot, _filled);
            }
            Array.Sort(snapshot);
            var rank = (int)Math.Ceiling(percentile * snapshot.Length) - 1;
            return Math.Round(snapshot[Math.Clamp(rank, 0, snapshot.Length - 1)], 3);
        }
    }
}
