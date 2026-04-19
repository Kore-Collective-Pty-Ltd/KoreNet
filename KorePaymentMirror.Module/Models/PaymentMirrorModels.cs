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

public record MirrorMintRequest(
    string Uetr,
    string CustomerKoreId,
    string DestinationBankAccount,
    string Asset,
    decimal Amount,
    string Currency,
    string RailRef,
    string LickSignature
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
