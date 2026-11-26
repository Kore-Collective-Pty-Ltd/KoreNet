namespace AtomicSettlement.Module.Services;

public interface IAtomicSettlementService
{
    Task<SettlementResult> InitiateAtomicSwapAsync(AtomicSwapRequest request, CancellationToken ct = default);
    Task<SettlementResult> CompleteAtomicSwapAsync(string swapId, string secret, string lickSignature, CancellationToken ct = default);
    Task<SettlementResult> RefundAtomicSwapAsync(string swapId, string lickSignature, CancellationToken ct = default);
    Task<SettlementResult> InitiateAtomicSettlementAsync(AtomicSettlementRequest request, CancellationToken ct = default);
    Task<SettlementResult> FinalizeSettlementAsync(string settlementId, string lickSignature, CancellationToken ct = default);
    Task<SwapInfo?> GetSwapAsync(string swapId, CancellationToken ct = default);
    Task<List<SwapInfo>> GetActiveSwapsAsync(CancellationToken ct = default);
    Task<bool> GetHealthAsync();

    Task<LockFundsResultDto> LockFundsAsync(LockFundsRequestDto request, CancellationToken ct = default);
    Task<VerifyLockResultDto> VerifyLockAsync(VerifyLockRequestDto request, CancellationToken ct = default);
    Task<SettleAtomicResultDto> SettleAsync(SettleAtomicRequestDto request, CancellationToken ct = default);
    Task<FinalizeSettlementResultDto> FinalizeAsync(FinalizeSettlementRequestDto request, CancellationToken ct = default);
    Task<RollbackAtomicResultDto> RollbackAsync(string settlementId, string reason, string correlationId, CancellationToken ct = default);
    Task<MultiLegSettlementResultDto> SettleMultiLegAsync(MultiLegSettlementRequestDto request, CancellationToken ct = default);
    Task<SettlementProofResultDto> GenerateSettlementProofAsync(string settlementId, string correlationId, CancellationToken ct = default);
    Task<VerifyProofResultDto> VerifySettlementProofAsync(VerifyProofRequestDto request, CancellationToken ct = default);
    Task<CrossChainSettlementResultDto> InitiateCrossChainSettlementAsync(CrossChainSettlementRequestDto request, CancellationToken ct = default);
    Task<AtomicSettlementStatusDto> GetSettlementStatusAsync(string settlementId, string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<AtomicSettlementStatusDto>> GetPendingSettlementsAsync(string corridorId, string correlationId, CancellationToken ct = default);
    Task<SettlementNettingResultDto> NetSettlementsAsync(NettingRequestDto request, CancellationToken ct = default);
    Task<SettlementMetricsDto> GetSettlementMetricsAsync(string corridorId, DateTime from, DateTime to, string correlationId, CancellationToken ct = default);
    Task<BatchSettlementResultDto> SubmitSettlementBatchAsync(BatchSettlementRequestDto request, CancellationToken ct = default);
}

public record LockFundsRequestDto(string SourceAccountId, string DestinationAccountId, decimal Amount, string Currency, string CorrelationId, TimeSpan LockDuration, string? CorridorId = null);
public record LockFundsResultDto(bool Success, string LockId, DateTime ExpiresAt, string Status, string? ErrorMessage);
public record VerifyLockRequestDto(string LockId, string CorrelationId);
public record VerifyLockResultDto(bool IsValid, string LockId, decimal LockedAmount, string Currency, DateTime ExpiresAt, string Status);
public record SettleAtomicRequestDto(string LockId, string PreimageHash, string CorrelationId, IDictionary<string, string>? Metadata = null);
public record SettleAtomicResultDto(bool Success, string SettlementId, decimal SettledAmount, string Currency, DateTime SettledAt, string? ErrorMessage);
public record FinalizeSettlementRequestDto(string SettlementId, string CorrelationId);
public record FinalizeSettlementResultDto(bool Success, string SettlementId, string FinalStatus, DateTime FinalizedAt, string? ErrorMessage);
public record RollbackAtomicResultDto(bool Success, string SettlementId, decimal ReleasedAmount, string Currency, DateTime RolledBackAt, string? ErrorMessage);
public record MultiLegSettlementRequestDto(IReadOnlyList<SettlementLegDto> Legs, bool AllOrNothing, string CorrelationId);
public record SettlementLegDto(string SourceAccountId, string DestinationAccountId, decimal Amount, string Currency, int Sequence);
public record MultiLegSettlementResultDto(bool Success, string BatchId, IReadOnlyList<LegResultDto> LegResults, int TotalLegs, int CompletedLegs, string? ErrorMessage);
public record LegResultDto(int Sequence, bool Success, string? SettlementId, string? ErrorMessage);
public record SettlementProofResultDto(bool Success, string SettlementId, string ProofHash, string ProofPayload, DateTime GeneratedAt);
public record VerifyProofRequestDto(string SettlementId, string ProofHash, string ProofPayload, string CorrelationId);
public record VerifyProofResultDto(bool IsValid, string SettlementId, DateTime OriginalSettledAt, string? FailureReason);
public record CrossChainSettlementRequestDto(string SourceChain, string DestinationChain, string SourceAccountId, string DestinationAccountId, decimal Amount, string Currency, string CorrelationId);
public record CrossChainSettlementResultDto(bool Success, string SettlementId, string SourceTxHash, string DestinationTxHash, decimal BridgeFee, string Status, string? ErrorMessage);
public record AtomicSettlementStatusDto(string SettlementId, string Status, decimal Amount, string Currency, string SourceAccountId, string DestinationAccountId, DateTime CreatedAt, DateTime? CompletedAt, string? ErrorMessage);
public record NettingRequestDto(IReadOnlyList<string> SettlementIds, string CorrelationId);
public record SettlementNettingResultDto(bool Success, string NettingId, decimal GrossAmount, decimal NetAmount, decimal NettedOut, int PositionCount, DateTime ProcessedAt);
public record SettlementMetricsDto(string CorridorId, int TotalSettlements, int SuccessCount, int FailureCount, decimal TotalVolume, decimal AvgSettlementTimeMs, decimal SlaCompliancePct, DateTime From, DateTime To);
public record BatchSettlementRequestDto(IReadOnlyList<SettleAtomicRequestDto> Settlements, string CorrelationId);
public record BatchSettlementResultDto(bool AllSucceeded, string BatchId, int Total, int Succeeded, int Failed, IReadOnlyList<SettleAtomicResultDto> Results);
