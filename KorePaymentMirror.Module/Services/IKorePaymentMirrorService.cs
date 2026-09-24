using KorePaymentMirror.Module.Models;

namespace KorePaymentMirror.Module.Services;

/// <summary>
/// Orchestrator for the KorePaymentMirror flow. Single entry point for RailSync /
/// APOStateService / BlockchainMonitor / customer APIs to drive the mint / settle /
/// redeem / burn-sell lifecycle.
/// </summary>
public interface IKorePaymentMirrorService
{
    Task<MirrorOperationResult> MintForPaymentAsync(MirrorMintRequest request, CancellationToken ct = default);
    Task<MirrorOperationResult> RecordSettlementAsync(MirrorSettleRequest request, CancellationToken ct = default);
    Task<MirrorOperationResult> RedeemForFiatAsync(MirrorRedeemRequest request, CancellationToken ct = default);
    Task<ProceedsCaptureResult> BurnSellForProceedsAsync(MirrorBurnSellRequest request, CancellationToken ct = default);
    Task<MirrorOperationResult> CloseTrancheAsync(string uetr, string lickSignature, CancellationToken ct = default);
    Task<MirrorOperationResult> PauseTrancheAsync(string uetr, string reason, string lickSignature, CancellationToken ct = default);
    Task<Tranche?> GetTrancheAsync(string uetr, CancellationToken ct = default);
    Task<IReadOnlyList<Tranche>> ListTranchesAsync(TrancheStatus? status, int limit = 100, CancellationToken ct = default);
    Task<bool> GetHealthAsync(CancellationToken ct = default);
}

public interface IKmaResolverClient
{
    Task<KmaResolutionResult> ResolveMirrorRecipientAsync(string customerKoreId, string destinationBankAccount, CancellationToken ct = default);
}

public interface IKorePaymentMirrorChainClient
{
    Task<string> MintForPaymentAsync(string uetr, string customer, string asset, decimal amount,
        string railRef, string lickSignature, string destinationVault, CancellationToken ct = default);
    Task<string> RecordSettlementAsync(string uetr, DateTimeOffset settledAt, string lickSignature, CancellationToken ct = default);
    Task<string> RedeemForFiatAsync(string uetr, decimal amount, string lickSignature, CancellationToken ct = default);
    Task<string> RecordProceedsCapturedAsync(string uetr, decimal tokenAmount, string venuePool,
        string proceedsAsset, decimal usdcAmount, string lickSignature, CancellationToken ct = default);
    Task<string> CloseTrancheAsync(string uetr, CancellationToken ct = default);
    Task<string> PauseTrancheAsync(string uetr, string reason, CancellationToken ct = default);
    Task<Tranche?> GetTrancheAsync(string uetr, CancellationToken ct = default);
}

public interface ICryptoHostVenueRouter
{
    /// <summary>
    /// Routes a burn-via-sell through the configured venue priority
    /// (CryptoHost private pool → KoreExchange → private Uniswap; OKX brokered via BENJIIP).
    /// Returns the venue pool address and the USDT/USDC proceeds captured.
    /// </summary>
    Task<VenueSellResult> SellMirrorTokensAsync(string uetr, decimal tokenAmount, string preferredVenue, CancellationToken ct = default);
}

public record VenueSellResult(
    string Venue,
    string VenuePoolAddress,
    string ProceedsAsset,
    decimal UsdcAmount,
    string? VenueTxRef
);

public interface IBenjiipProceedsSweeper
{
    /// <summary>
    /// Allocates captured USDT/USDC into BENJI (Franklin Templeton tokenized US money
    /// market fund) via the BENJIIP off-chain workflow, returning the Franklin Templeton
    /// allocation reference and a Standard Chartered custody-mirror reference.
    /// </summary>
    Task<BenjiAllocationResult> AllocateAsync(string uetr, decimal usdcAmount, string proceedsAsset, CancellationToken ct = default);
}

public record BenjiAllocationResult(
    string BenjiAllocationRef,
    string StandardCharteredMirrorRef,
    decimal BenjiUnitsAcquired,
    decimal UsdcAllocated,
    decimal TradingDeskAllocated
);

public interface IFlashLoanClient
{
    Task<FlashBridgeResult> OpenBridgeAsync(string uetr, decimal amount, string asset, int ttlSeconds, string lickSignature, CancellationToken ct = default);
    Task<bool> CloseBridgeAsync(string bridgeId, CancellationToken ct = default);
}

public record FlashBridgeResult(string BridgeId, string Status, decimal Amount, int TtlSeconds, DateTimeOffset ExpiresAt);

public interface IFlashMintClient
{
    Task<string> FlashMintAsync(string uetr, decimal amount, string callbackContract, string callbackData, string lickSignature, CancellationToken ct = default);
}

public interface ICitibankInfinityCreditClient
{
    Task<InfinityCreditDrawResult> DrawAsync(string uetr, decimal amountUsd, string reason, string lickSignature, CancellationToken ct = default);
    Task<decimal> GetAvailableHeadroomAsync(CancellationToken ct = default);
}

public record InfinityCreditDrawResult(string DrawId, decimal AmountUsd, decimal RemainingHeadroom, string Status);

public interface IMasterWalletReceiptClient
{
    Task<string> MintReceiptAsync(string uetr, string recipient, string metadataJson, string lickSignature, CancellationToken ct = default);
}

public interface ITrancheRepository
{
    Task UpsertAsync(Tranche tranche, CancellationToken ct = default);
    Task<Tranche?> GetAsync(string uetr, CancellationToken ct = default);
    Task<IReadOnlyList<Tranche>> ListAsync(TrancheStatus? status, int limit, CancellationToken ct = default);
}
