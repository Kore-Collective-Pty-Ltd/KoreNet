using ACB.Module.Models;

namespace ACB.Module.Services;

public interface IClearingService
{
    Task<ClearingResult> ProcessClearingAsync(ClearingInstruction instruction, CancellationToken ct);
    Task<ClearingResult?> GetClearingResultAsync(string instructionId, CancellationToken ct);
    Task<IReadOnlyList<ClearingResult>> GetCorridorClearingHistoryAsync(string corridor, DateTimeOffset from, DateTimeOffset to, CancellationToken ct);
}

public interface IInterbankSettlementService
{
    Task<ClearingResult> SettleAsync(InterbankSettlementRequest request, CancellationToken ct);
    Task<IReadOnlyList<ClearingResult>> GetPendingSettlementsAsync(CancellationToken ct);
}

public interface ICorridorLiquidityService
{
    Task<CorridorLiquidityPosition> GetLiquidityAsync(string corridorId, CancellationToken ct);
    Task<IReadOnlyList<CorridorLiquidityPosition>> GetAllCorridorsAsync(CancellationToken ct);
    Task AdjustLiquidityAsync(string corridorId, decimal delta, string currency, CancellationToken ct);
}

public interface ISovereignSettlementCoordinatorService
{
    Task<ClearingResult> CoordinateSovereignSettlementAsync(SovereignCoordinationRequest request, CancellationToken ct);
}
