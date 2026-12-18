namespace AtomicSwap.Module.Services;

/// <summary>
/// Interface for Atomic Swap Module Service providing comprehensive
/// cross-chain atomic swap operations using HTLC (Hash Time-Locked Contracts).
/// </summary>
public interface IAtomicSwapModuleService
{
    // Swap operations
    Task<SwapInitiationResult> InitiateSwapAsync(SwapInitiationRequest request, CancellationToken ct = default);
    Task<SwapParticipationResult> ParticipateSwapAsync(string swapId, string participantAddress, string secretHash, decimal amount, string currency, string chain, CancellationToken ct = default);
    Task<SwapRedemptionResult> RedeemSwapAsync(string swapId, string secret, string redeemerAddress, CancellationToken ct = default);
    Task<SwapRefundResult> RefundSwapAsync(string swapId, string refundAddress, CancellationToken ct = default);
    
    // Swap queries
    Task<SwapStatusResult> GetSwapStatusAsync(string swapId, CancellationToken ct = default);
    Task<SwapHistoryResult> GetSwapHistoryAsync(string address, int limit, int offset, CancellationToken ct = default);
    Task<ActiveSwapsResult> GetActiveSwapsAsync(string address, CancellationToken ct = default);
    
    // Cross-chain operations
    Task<CrossChainSwapResult> CreateCrossChainSwapAsync(CrossChainSwapRequest request, CancellationToken ct = default);
    Task<CrossChainCompletionResult> CompleteCrossChainSwapAsync(string swapId, string secret, CancellationToken ct = default);
    
    // HTLC operations
    Task<HTLCCreationResult> CreateHTLCAsync(HTLCCreationRequest request, CancellationToken ct = default);
    Task<HTLCClaimResult> ClaimHTLCAsync(string htlcId, string secret, string claimerAddress, CancellationToken ct = default);
    Task<HTLCRefundResult> RefundHTLCAsync(string htlcId, string refundAddress, CancellationToken ct = default);
    Task<HTLCStatusResult> GetHTLCStatusAsync(string htlcId, CancellationToken ct = default);
    
    // System statistics
    Task<SystemStatisticsResult> GetSystemStatisticsAsync(CancellationToken ct = default);
}

// Request/Result models
public class SwapInitiationRequest
{
    public string InitiatorAddress { get; set; } = string.Empty;
    public string ParticipantAddress { get; set; } = string.Empty;
    public string SourceChain { get; set; } = "ethereum";
    public string TargetChain { get; set; } = "polygon";
    public decimal SourceAmount { get; set; }
    public string SourceCurrency { get; set; } = "ETH";
    public decimal TargetAmount { get; set; }
    public string TargetCurrency { get; set; } = "MATIC";
    public long TimelockSeconds { get; set; } = 86400; // 24 hours default
}

public class SwapInitiationResult
{
    public bool Success { get; set; }
    public string SwapId { get; set; } = string.Empty;
    public string SecretHash { get; set; } = string.Empty;
    public string HTLCAddress { get; set; } = string.Empty;
    public string TransactionHash { get; set; } = string.Empty;
    public DateTime TimelockExpiry { get; set; }
    public DateTime InitiatedAt { get; set; }
    public string ErrorMessage { get; set; } = string.Empty;
}

public class SwapParticipationResult
{
    public bool Success { get; set; }
    public string SwapId { get; set; } = string.Empty;
    public string HTLCAddress { get; set; } = string.Empty;
    public string TransactionHash { get; set; } = string.Empty;
    public DateTime ParticipatedAt { get; set; }
    public string ErrorMessage { get; set; } = string.Empty;
}

public class SwapRedemptionResult
{
    public bool Success { get; set; }
    public string SwapId { get; set; } = string.Empty;
    public string SourceTransactionHash { get; set; } = string.Empty;
    public string TargetTransactionHash { get; set; } = string.Empty;
    public decimal AmountRedeemed { get; set; }
    public DateTime RedeemedAt { get; set; }
    public string ErrorMessage { get; set; } = string.Empty;
}

public class SwapRefundResult
{
    public bool Success { get; set; }
    public string SwapId { get; set; } = string.Empty;
    public string TransactionHash { get; set; } = string.Empty;
    public decimal AmountRefunded { get; set; }
    public DateTime RefundedAt { get; set; }
    public string ErrorMessage { get; set; } = string.Empty;
}

public class SwapStatusResult
{
    public bool Success { get; set; }
    public string SwapId { get; set; } = string.Empty;
    public string State { get; set; } = string.Empty;
    public string Initiator { get; set; } = string.Empty;
    public string Participant { get; set; } = string.Empty;
    public string SourceChain { get; set; } = string.Empty;
    public string TargetChain { get; set; } = string.Empty;
    public decimal SourceAmount { get; set; }
    public string SourceCurrency { get; set; } = string.Empty;
    public decimal TargetAmount { get; set; }
    public string TargetCurrency { get; set; } = string.Empty;
    public string SecretHash { get; set; } = string.Empty;
    public DateTime TimelockExpiry { get; set; }
    public bool IsExpired { get; set; }
    public DateTime CreatedAt { get; set; }
    public string ErrorMessage { get; set; } = string.Empty;
}

public class SwapHistoryResult
{
    public bool Success { get; set; }
    public List<SwapRecordDto> Swaps { get; set; } = new();
    public int TotalCount { get; set; }
    public string ErrorMessage { get; set; } = string.Empty;
}

public class SwapRecordDto
{
    public string SwapId { get; set; } = string.Empty;
    public string State { get; set; } = string.Empty;
    public string SourceChain { get; set; } = string.Empty;
    public string TargetChain { get; set; } = string.Empty;
    public decimal SourceAmount { get; set; }
    public string SourceCurrency { get; set; } = string.Empty;
    public decimal TargetAmount { get; set; }
    public string TargetCurrency { get; set; } = string.Empty;
    public DateTime CreatedAt { get; set; }
    public DateTime? CompletedAt { get; set; }
}

public class ActiveSwapsResult
{
    public bool Success { get; set; }
    public List<SwapRecordDto> ActiveSwaps { get; set; } = new();
    public string ErrorMessage { get; set; } = string.Empty;
}

public class CrossChainSwapRequest
{
    public string SourceChain { get; set; } = "ethereum";
    public string TargetChain { get; set; } = "polygon";
    public string SourceAddress { get; set; } = string.Empty;
    public string TargetAddress { get; set; } = string.Empty;
    public decimal SourceAmount { get; set; }
    public string SourceCurrency { get; set; } = "ETH";
    public decimal TargetAmount { get; set; }
    public string TargetCurrency { get; set; } = "MATIC";
    public long TimelockSeconds { get; set; } = 86400;
}

public class CrossChainSwapResult
{
    public bool Success { get; set; }
    public string SwapId { get; set; } = string.Empty;
    public string SourceHTLCAddress { get; set; } = string.Empty;
    public string TargetHTLCAddress { get; set; } = string.Empty;
    public string SecretHash { get; set; } = string.Empty;
    public string SourceTransactionHash { get; set; } = string.Empty;
    public DateTime TimelockExpiry { get; set; }
    public DateTime CreatedAt { get; set; }
    public string ErrorMessage { get; set; } = string.Empty;
}

public class CrossChainCompletionResult
{
    public bool Success { get; set; }
    public string SwapId { get; set; } = string.Empty;
    public string SourceRedeemHash { get; set; } = string.Empty;
    public string TargetRedeemHash { get; set; } = string.Empty;
    public DateTime CompletedAt { get; set; }
    public string ErrorMessage { get; set; } = string.Empty;
}

public class HTLCCreationRequest
{
    public string Chain { get; set; } = "ethereum";
    public string SenderAddress { get; set; } = string.Empty;
    public string RecipientAddress { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "ETH";
    public string SecretHash { get; set; } = string.Empty;
    public long TimelockSeconds { get; set; } = 86400;
}

public class HTLCCreationResult
{
    public bool Success { get; set; }
    public string HTLCId { get; set; } = string.Empty;
    public string ContractAddress { get; set; } = string.Empty;
    public string TransactionHash { get; set; } = string.Empty;
    public DateTime TimelockExpiry { get; set; }
    public DateTime CreatedAt { get; set; }
    public string ErrorMessage { get; set; } = string.Empty;
}

public class HTLCClaimResult
{
    public bool Success { get; set; }
    public string HTLCId { get; set; } = string.Empty;
    public string TransactionHash { get; set; } = string.Empty;
    public decimal AmountClaimed { get; set; }
    public DateTime ClaimedAt { get; set; }
    public string ErrorMessage { get; set; } = string.Empty;
}

public class HTLCRefundResult
{
    public bool Success { get; set; }
    public string HTLCId { get; set; } = string.Empty;
    public string TransactionHash { get; set; } = string.Empty;
    public decimal AmountRefunded { get; set; }
    public DateTime RefundedAt { get; set; }
    public string ErrorMessage { get; set; } = string.Empty;
}

public class HTLCStatusResult
{
    public bool Success { get; set; }
    public string HTLCId { get; set; } = string.Empty;
    public string State { get; set; } = string.Empty;
    public string Sender { get; set; } = string.Empty;
    public string Recipient { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string SecretHash { get; set; } = string.Empty;
    public DateTime TimelockExpiry { get; set; }
    public bool IsExpired { get; set; }
    public bool IsClaimed { get; set; }
    public bool IsRefunded { get; set; }
    public string ErrorMessage { get; set; } = string.Empty;
}

public class SystemStatisticsResult
{
    public bool Success { get; set; }
    public int TotalSwaps { get; set; }
    public int ActiveSwaps { get; set; }
    public int CompletedSwaps { get; set; }
    public int RefundedSwaps { get; set; }
    public decimal TotalVolumeUsd { get; set; }
    public int TotalHTLCs { get; set; }
    public List<ChainStatisticsDto> ChainStats { get; set; } = new();
    public DateTime LastUpdated { get; set; }
    public string ErrorMessage { get; set; } = string.Empty;
}

public class ChainStatisticsDto
{
    public string Chain { get; set; } = string.Empty;
    public int SwapCount { get; set; }
    public decimal VolumeUsd { get; set; }
}
