using GRU.Module.Models;

namespace GRU.Module.Services;

public interface IGruStateService
{
    Task<GruState> GetCurrentStateAsync(CancellationToken ct);
    Task UpdateStateAsync(GruState state, CancellationToken ct);
}

public interface IOracleInputService
{
    Task<OracleInput> AcceptInputAsync(OracleInput input, CancellationToken ct);
    Task<IReadOnlyList<OracleInput>> GetRecentInputsAsync(int count, CancellationToken ct);
}

public interface IReserveBasketService
{
    Task<ReserveBasket> GetBasketAsync(CancellationToken ct);
    Task<ReserveBasket> RecomputeBasketAsync(CancellationToken ct);
}

public interface IGruValuationEngine
{
    Task<GruValuationResult> ComputeValuationAsync(CancellationToken ct);
}
