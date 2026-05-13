using GRU.Module.Models;
using System.Collections.Concurrent;

namespace GRU.Module.Services;

public sealed class GruStateService : IGruStateService
{
    private GruState _state = new()
    {
        GruId = "GRU-SOVEREIGN-UNIT-001",
        TotalReserveUsd = 0,
        GruUnitValue = 1.00m,
        GruStatus = "INITIALIZING",
        LastComputedAt = DateTimeOffset.UtcNow,
        CorrelationId = Guid.NewGuid().ToString("N")
    };

    public Task<GruState> GetCurrentStateAsync(CancellationToken ct) => Task.FromResult(_state);

    public Task UpdateStateAsync(GruState state, CancellationToken ct)
    {
        _state = state;
        return Task.CompletedTask;
    }
}

public sealed class OracleInputService : IOracleInputService
{
    private readonly ILogger<OracleInputService> _logger;
    private readonly ConcurrentQueue<OracleInput> _inputs = new();

    public OracleInputService(ILogger<OracleInputService> logger) => _logger = logger;

    public Task<OracleInput> AcceptInputAsync(OracleInput input, CancellationToken ct)
    {
        var stamped = input with { ReceivedAt = DateTimeOffset.UtcNow };
        _inputs.Enqueue(stamped);

        _logger.LogInformation("{\"event\":\"gru.oracle.input.accepted\",\"oracleId\":\"{OracleId}\",\"assetCode\":\"{AssetCode}\",\"valueUsd\":{ValueUsd},\"source\":\"{Source}\",\"severity\":\"INFO\",\"timestamp\":\"{Timestamp}\"}",
            input.OracleId, input.AssetCode, input.ValueUsd, input.OracleSource, DateTimeOffset.UtcNow);

        return Task.FromResult(stamped);
    }

    public Task<IReadOnlyList<OracleInput>> GetRecentInputsAsync(int count, CancellationToken ct) =>
        Task.FromResult<IReadOnlyList<OracleInput>>(_inputs.TakeLast(count).ToList());
}

public sealed class ReserveBasketService : IReserveBasketService
{
    private readonly IOracleInputService _oracle;
    private readonly ILogger<ReserveBasketService> _logger;

    public ReserveBasketService(IOracleInputService oracle, ILogger<ReserveBasketService> logger)
    {
        _oracle = oracle;
        _logger = logger;
    }

    public async Task<ReserveBasket> GetBasketAsync(CancellationToken ct) => await RecomputeBasketAsync(ct);

    public async Task<ReserveBasket> RecomputeBasketAsync(CancellationToken ct)
    {
        var inputs = await _oracle.GetRecentInputsAsync(100, ct);

        var grouped = inputs
            .GroupBy(i => i.AssetCode)
            .Select(g =>
            {
                var latest = g.OrderByDescending(x => x.ReceivedAt).First();
                return new BasketComponent
                {
                    AssetCode = g.Key,
                    AssetClass = latest.AssetClass,
                    ValueUsd = latest.ValueUsd,
                    OracleSource = latest.OracleSource,
                    WeightPercent = 0 // computed below
                };
            })
            .ToList();

        var totalValue = grouped.Sum(c => c.ValueUsd);

        var components = grouped.Select(c => c with
        {
            WeightPercent = totalValue > 0 ? Math.Round((c.ValueUsd / totalValue) * 100, 4) : 0
        }).ToList();

        return new ReserveBasket
        {
            BasketId = $"GRU-BASKET-{DateTimeOffset.UtcNow:yyyyMMddHHmmss}",
            Components = components,
            TotalValueUsd = totalValue,
            GruUnitValue = totalValue > 0 ? totalValue / 1_000_000m : 1.00m,
            ComputedAt = DateTimeOffset.UtcNow
        };
    }
}

public sealed class GruValuationEngine : IGruValuationEngine
{
    private readonly IReserveBasketService _basket;
    private readonly IGruStateService _state;
    private readonly ILogger<GruValuationEngine> _logger;

    public GruValuationEngine(IReserveBasketService basket, IGruStateService state, ILogger<GruValuationEngine> logger)
    {
        _basket = basket;
        _state = state;
        _logger = logger;
    }

    public async Task<GruValuationResult> ComputeValuationAsync(CancellationToken ct)
    {
        var correlationId = Guid.NewGuid().ToString("N");
        var basket = await _basket.RecomputeBasketAsync(ct);

        var result = new GruValuationResult
        {
            ComputedGruUnitValue = basket.GruUnitValue,
            TotalReserveBackingUsd = basket.TotalValueUsd,
            InputsUsed = basket.Components.Count,
            CorrelationId = correlationId,
            ComputedAt = DateTimeOffset.UtcNow
        };

        await _state.UpdateStateAsync(new GruState
        {
            GruId = "GRU-SOVEREIGN-UNIT-001",
            TotalReserveUsd = basket.TotalValueUsd,
            GruUnitValue = basket.GruUnitValue,
            GruStatus = basket.TotalValueUsd > 0 ? "ACTIVE" : "UNDERFUNDED",
            OracleInputCount = basket.Components.Count,
            LastComputedAt = DateTimeOffset.UtcNow,
            CorrelationId = correlationId
        }, ct);

        _logger.LogInformation("{\"event\":\"gru.valuation.computed\",\"correlationId\":\"{CorrelationId}\",\"gruUnitValue\":{GruUnitValue},\"totalReserve\":{TotalReserve},\"severity\":\"INFO\",\"timestamp\":\"{Timestamp}\"}",
            correlationId, result.ComputedGruUnitValue, result.TotalReserveBackingUsd, DateTimeOffset.UtcNow);

        return result;
    }
}
