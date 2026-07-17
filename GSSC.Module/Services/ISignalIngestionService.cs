using GSSC.Module.Entities;
using GSSC.Module.Models;

namespace GSSC.Module.Services;

public interface ISignalIngestionService
{
    Task<string> IngestSignalAsync(IngestSignalRequest request);
    Task<int> IngestBatchAsync(List<IngestSignalRequest> requests);
    Task<List<SystemicSignal>> GetSignalsAsync(string? category, string? source, DateTime? since, int limit);
    Task<List<SystemicSignal>> GetSignalsByAssetAsync(string assetId, DateTime? since, int limit);
}
