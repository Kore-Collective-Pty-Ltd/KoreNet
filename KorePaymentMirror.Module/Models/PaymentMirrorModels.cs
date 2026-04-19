namespace KorePaymentMirror.Module.Models;

public enum TrancheStatus
{
    None = 0,
    Active = 1,
    Settled = 2,
    Redeemed = 3,
    Closed = 4,
    Paused = 5
}

/// <summary>
/// Outcome reported by the rail (or rail adapter) at the egress event. Mirror tokens
/// MUST only be minted when the outcome is <see cref="Dispatched"/> — any other value
/// indicates the bank has not accepted the payment and minting would create unbacked
/// supply. Banks are known to withhold credit even after positive ACK, but a positive
/// ACK is the earliest moment at which we can be confident the payment will not be
/// silently rejected.
/// </summary>
public enum EgressOutcome
{
    Unknown = 0,
    Dispatched = 1,
    Nacked = 2,
    TimedOut = 3,
    Rejected = 4,
    Cancelled = 5
}

public record MirrorMintRequest(
    string Uetr,
    string CustomerKoreId,
    string DestinationBankAccount,
    string Asset,
    decimal Amount,
    string Currency,
    string RailRef,
    string LickSignature,
    string RailName = "unspecified",
    EgressOutcome EgressOutcome = EgressOutcome.Dispatched
);

public record MirrorSettleRequest(
    string Uetr,
    DateTimeOffset SettledAt,
    string LickSignature
);

public record MirrorRedeemRequest(
    string Uetr,
    decimal Amount,
    string DestinationBankAccount,
    string LickSignature
);

public record MirrorBurnSellRequest(
    string Uetr,
    decimal TokenAmount,
    string PreferredVenue,
    string LickSignature
);

public record Tranche(
    string Uetr,
    string CustomerKoreId,
    string Asset,
    string Recipient,
    string DestinationVault,
    decimal MintedAmount,
    decimal Outstanding,
    decimal FiatRedeemed,
    decimal ProceedsCaptured,
    DateTimeOffset MintedAt,
    DateTimeOffset? SettledAt,
    TrancheStatus Status,
    string RailRef,
    string? TxHashMint,
    string? TxHashSettle,
    string? TxHashRedeem,
    string? TxHashProceeds,
    string? ReceiptNftTokenId
);

public record MirrorOperationResult(
    bool Success,
    string Uetr,
    string Operation,
    string? TransactionHash,
    string? ErrorMessage,
    DateTimeOffset Timestamp
);

public record ProceedsCaptureResult(
    bool Success,
    string Uetr,
    decimal TokenAmount,
    decimal UsdcProceeds,
    string Venue,
    string? BenjiAllocationRef,
    string? StandardCharteredMirrorRef,
    string? ErrorMessage
);

public record FiatRedemptionPlan(
    string Uetr,
    decimal Amount,
    bool TombstoneFunded,
    bool RequiresFlashLoanBridge,
    decimal InfinityCreditDraw,
    int TtlSeconds
);

public record KmaResolutionResult(
    string KoreId,
    string OnChainRecipient,
    string? VaultPairedWallet,
    string KmaDefaultWallet,
    bool VaultPaired
);

/// <summary>
/// Thrown when the KMA.Module cannot resolve a destination bank account to an on-chain
/// recipient. Fail-closed: callers MUST abort the mint, never derive a fallback address.
/// Minting to a deterministic-but-unowned address (e.g. SHA256-derived) would permanently
/// lock funds, since no party holds the private key for an EVM address derived from a hash.
/// </summary>
public class KmaResolutionException : Exception
{
    public string CustomerKoreId { get; }
    public string DestinationBankAccount { get; }

    public KmaResolutionException(string customerKoreId, string destinationBankAccount, string message, Exception? inner = null)
        : base(message, inner)
    {
        CustomerKoreId = customerKoreId;
        DestinationBankAccount = destinationBankAccount;
    }
}
