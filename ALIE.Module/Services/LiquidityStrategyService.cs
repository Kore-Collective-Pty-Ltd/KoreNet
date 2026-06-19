using System.Collections.Concurrent;
using ALIE.Module.Models;
using Common.Fabric.Audit;

namespace ALIE.Module.Services;

public sealed class LiquidityStrategyService : ILiquidityStrategyService
{
    private readonly ILogger<LiquidityStrategyService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IPredictiveLiquidityService _predictive;
    private readonly ConcurrentDictionary<string, LiquidityStrategy> _strategies = new();

    public LiquidityStrategyService(
        ILogger<LiquidityStrategyService> logger,
        IAuditTrail auditTrail,
        IPredictiveLiquidityService predictive)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _predictive = predictive;
    }

    public async Task<LiquidityStrategy> CreateStrategyAsync(
        LiquidityStrategy strategy, CancellationToken ct = default)
    {
        var created = strategy with
        {
            StrategyId = string.IsNullOrEmpty(strategy.StrategyId)
                ? $"STRAT-{Guid.NewGuid():N}"
                : strategy.StrategyId,
            Version = string.IsNullOrEmpty(strategy.Version) ? "1.0.0" : strategy.Version,
            IsActive = false,
            IsSandboxed = true
        };

        _strategies[created.StrategyId] = created;

        await _auditTrail.LogAsync("ALIE.StrategyCreated", new
        {
            strategyId = created.StrategyId,
            name = created.Name,
            type = created.Type.ToString(),
            version = created.Version,
            isSandboxed = created.IsSandboxed
        });

        _logger.LogInformation("Strategy created: {StrategyId} name={Name} type={Type}",
            created.StrategyId, created.Name, created.Type);

        return created;
    }

    public async Task<LiquidityStrategy> ActivateStrategyAsync(string strategyId, CancellationToken ct = default)
    {
        if (!_strategies.TryGetValue(strategyId, out var strategy))
            throw new InvalidOperationException($"Strategy {strategyId} not found");

        if (strategy.TestResults.Count == 0)
            throw new InvalidOperationException($"Strategy {strategyId} must be tested before activation");

        if (strategy.TestResults.Any(t => !t.Passed))
            throw new InvalidOperationException($"Strategy {strategyId} has failing tests");

        var activated = strategy with
        {
            IsActive = true,
            IsSandboxed = false,
            ActivatedAt = DateTime.UtcNow
        };

        _strategies[strategyId] = activated;

        await _auditTrail.LogAsync("ALIE.StrategyActivated", new
        {
            strategyId,
            name = activated.Name,
            activatedAt = activated.ActivatedAt
        });

        _logger.LogInformation("Strategy activated: {StrategyId}", strategyId);

        return activated;
    }

    public async Task<LiquidityStrategy> DeactivateStrategyAsync(string strategyId, CancellationToken ct = default)
    {
        if (!_strategies.TryGetValue(strategyId, out var strategy))
            throw new InvalidOperationException($"Strategy {strategyId} not found");

        var deactivated = strategy with { IsActive = false };
        _strategies[strategyId] = deactivated;

        await _auditTrail.LogAsync("ALIE.StrategyDeactivated", new
        {
            strategyId,
            name = deactivated.Name
        });

        _logger.LogInformation("Strategy deactivated: {StrategyId}", strategyId);

        return deactivated;
    }

    public Task<IReadOnlyList<LiquidityStrategy>> GetActiveStrategiesAsync(CancellationToken ct = default)
    {
        IReadOnlyList<LiquidityStrategy> result = _strategies.Values
            .Where(s => s.IsActive)
            .OrderBy(s => s.Name)
            .ToList();
        return Task.FromResult(result);
    }

    public async Task<IReadOnlyList<StrategyTestResult>> TestStrategyAsync(
        string strategyId, Dictionary<string, decimal> scenarioParams, CancellationToken ct = default)
    {
        if (!_strategies.TryGetValue(strategyId, out var strategy))
            throw new InvalidOperationException($"Strategy {strategyId} not found");

        var testResults = new List<StrategyTestResult>();

        foreach (var assetId in strategy.TargetAssets.DefaultIfEmpty("DEFAULT-ASSET"))
        {
            var scenarios = await _predictive.RunScenarioSimulationAsync(assetId, scenarioParams, ct);

            foreach (var scenario in scenarios)
            {
                var passed = scenario.Impact < 50m;
                var testResult = new StrategyTestResult
                {
                    TestId = $"TEST-{Guid.NewGuid():N}",
                    ScenarioName = scenario.ScenarioName,
                    Passed = passed,
                    PerformanceScore = Math.Clamp(Math.Round(passed ? 0.85m + (scenario.Probability / 100m * 0.15m) : 0.3m + (scenario.Impact / 100m * 0.3m), 4), 0m, 1m),
                    ExecutedAt = DateTime.UtcNow,
                    Metrics = new Dictionary<string, decimal>
                    {
                        ["scenarioProbability"] = scenario.Probability,
                        ["impact"] = scenario.Impact,
                        ["responsiveness"] = 0.92m,
                        ["capitalEfficiency"] = 0.88m
                    }
                };
                testResults.Add(testResult);
            }
        }

        var updatedStrategy = strategy with
        {
            TestResults = strategy.TestResults.Concat(testResults).ToList()
        };
        _strategies[strategyId] = updatedStrategy;

        await _auditTrail.LogAsync("ALIE.StrategyTested", new
        {
            strategyId,
            testCount = testResults.Count,
            passedCount = testResults.Count(t => t.Passed),
            failedCount = testResults.Count(t => !t.Passed)
        });

        _logger.LogInformation("Strategy tested: {StrategyId} passed={Passed}/{Total}",
            strategyId, testResults.Count(t => t.Passed), testResults.Count);

        return testResults;
    }

    public Task<LiquidityStrategy?> GetStrategyByIdAsync(string strategyId, CancellationToken ct = default)
    {
        _strategies.TryGetValue(strategyId, out var strategy);
        return Task.FromResult(strategy);
    }
}
