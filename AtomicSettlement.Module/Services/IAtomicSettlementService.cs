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
}

public record AtomicSwapRequest(string SourceChain, string DestinationChain, string InitiatorAddress, string ParticipantAddress, decimal SourceAmount, string SourceCurrency, decimal DestinationAmount, string DestinationCurrency, int TimelockHours, string LickSignature);
public record AtomicSettlementRequest(string SourceChain, string DestinationChain, List<SettlementLeg> Legs, string LickSignature);
public record SettlementLeg(string FromAddress, string ToAddress, decimal Amount, string Currency, string Chain);
public record SettlementResult(bool Success, string OperationId, string Status, string? SecretHash, string? TransactionHash, DateTime Timestamp, string? ErrorMessage);
public record SwapInfo(string SwapId, string SourceChain, string DestinationChain, string InitiatorAddress, string ParticipantAddress, decimal SourceAmount, string SourceCurrency, decimal DestinationAmount, string DestinationCurrency, string Status, string SecretHash, DateTime CreatedAt, DateTime ExpiresAt);
