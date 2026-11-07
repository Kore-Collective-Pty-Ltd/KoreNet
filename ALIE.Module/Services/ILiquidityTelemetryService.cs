using ALIE.Module.Models;
using Fabric.Data.Data.Models;

namespace ALIE.Module.Services;

public interface ILiquidityTelemetryService
{
    Task IngestSignalAsync(LiquiditySignal signal, CancellationToken ct = default);
    Task IngestBatchAsync(IEnumerable<LiquiditySignal> signals, CancellationToken ct = default);
    Task<IReadOnlyList<LiquiditySignal>> GetSignalsAsync(string assetId, SignalType? type, DateTime? since, int limit = 100, CancellationToken ct = default);
    Task<IReadOnlyList<LiquiditySignal>> GetLatestSignalsAsync(string assetId, CancellationToken ct = default);
    Task<LiquiditySignal?> GetSignalByIdAsync(string signalId, CancellationToken ct = default);
}
