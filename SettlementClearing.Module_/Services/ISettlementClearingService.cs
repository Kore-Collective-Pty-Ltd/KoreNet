namespace SettlementClearing.Module.Services;

public interface ISettlementClearingService
{
    Task<SettlementResult> CreateSettlementBatchAsync(CreateSettlementBatchRequest request, CancellationToken ct = default);
    Task<SettlementResult> AddToSettlementAsync(string batchId, SettlementEntry entry, CancellationToken ct = default);
    Task<SettlementResult> ExecuteSettlementAsync(string batchId, string lickSignature, CancellationToken ct = default);
    Task<ClearingResult> SubmitForClearingAsync(ClearingRequest request, CancellationToken ct = default);
    Task<ClearingResult> GetClearingStatusAsync(string clearingId, CancellationToken ct = default);
    Task<NettingResult> CalculateNettingAsync(NettingRequest request, CancellationToken ct = default);
    Task<SettlementEntity?> GetSettlementAsync(string settlementId, CancellationToken ct = default);
    Task<List<SettlementEntity>> QuerySettlementsAsync(SettlementQuery query, CancellationToken ct = default);
    Task<ReconciliationResult> ReconcileSettlementAsync(string batchId, string lickSignature, CancellationToken ct = default);
    Task<FlashSettlementResult> ExecuteFlashSettlementAsync(FlashSettlementRequest request, CancellationToken ct = default);
    Task<SettlementCycleResult> GetSettlementCycleAsync(string cycleId, CancellationToken ct = default);
    Task<bool> GetHealthAsync();
}

public record CreateSettlementBatchRequest(string Name, string Type, string Currency, string ClearingHouse, List<string>? ParticipantIds, Dictionary<string, object>? Metadata, string LickSignature);
public record SettlementEntry(string TransactionId, decimal Amount, string Currency, string SourceAccount, string DestinationAccount, string Type);
public record SettlementQuery(string? Type, string? Status, string? Currency, int Limit = 100);
public record SettlementResult(bool Success, string BatchId, string Status, string? TxHash, string? LickSignature, DateTime Timestamp, string? Error);
public record SettlementEntity(string BatchId, string Name, string Type, string Currency, string Status, int EntryCount, decimal TotalAmount, DateTime CreatedAt, Dictionary<string, object>? Metadata);
public record ClearingRequest(string BatchId, string ClearingHouse, string Currency, List<SettlementEntry> Entries, string LickSignature);
public record ClearingResult(bool Success, string ClearingId, string Status, string? TxHash, DateTime Timestamp, string? Error);
public record NettingRequest(List<string> ParticipantIds, string Currency, string CycleId);
public record NettingResult(bool Success, string CycleId, int ParticipantCount, decimal GrossAmount, decimal NetAmount, string? Error);
public record FlashSettlementRequest(string SourceAccount, string DestinationAccount, decimal Amount, string Currency, string LickSignature);
public record FlashSettlementResult(bool Success, string SettlementId, string Status, string TxHash, DateTime FinalityTimestamp, string? Error);
public record ReconciliationResult(bool Success, string BatchId, string Status, int Matched, int Unmatched, int Exceptions, DateTime Timestamp, string? Error);
public record SettlementCycleResult(bool Success, string CycleId, string Status, DateTime StartTime, DateTime? EndTime, int BatchCount, string? Error);
