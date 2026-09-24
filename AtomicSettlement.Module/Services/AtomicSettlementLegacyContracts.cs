namespace AtomicSettlement.Module.Services;

public record AtomicSwapRequest(
    string SourceChain,
    string DestinationChain,
    string InitiatorAddress,
    string ParticipantAddress,
    decimal SourceAmount,
    string SourceCurrency,
    decimal DestinationAmount,
    string DestinationCurrency,
    int TimelockHours,
    string LickSignature);

public record SettlementLeg(
    string FromAddress,
    string ToAddress,
    decimal Amount,
    string Currency,
    string Chain);

public record AtomicSettlementRequest(
    string SourceChain,
    string DestinationChain,
    IReadOnlyList<SettlementLeg> Legs,
    string LickSignature);

public record SettlementResult(
    bool Success,
    string Id,
    string Status,
    string? SecretHash,
    string? TransactionHash,
    DateTime Timestamp,
    string? ErrorMessage)
{
    public string OperationId => Id;
}

public record SwapInfo(
    string SwapId,
    string SourceChain,
    string DestinationChain,
    string InitiatorAddress,
    string ParticipantAddress,
    decimal SourceAmount,
    string SourceCurrency,
    decimal DestinationAmount,
    string DestinationCurrency,
    string Status,
    string SecretHash,
    DateTime CreatedAt,
    DateTime ExpiresAt);
