using KorePaymentMirror.Module.Models;
using KorePaymentMirror.Module.Services;

namespace KorePaymentMirror.Module.Integration;

/// <summary>
/// Webhook entry point that <c>RailSync.Module</c> calls when an outgoing KoreNet payment
/// has been dispatched to a destination bank rail (SWIFT / RTGS / internal). This is a
/// thin scaffold in v1; the full RailSync event subscription + Azure Service Bus topic
/// wiring lands in a follow-up PR.
/// </summary>
public record RailSyncEgressEvent(
    string Uetr,
    string CustomerKoreId,
    string DestinationBankAccount,
    string Asset,
    decimal Amount,
    string Currency,
    string RailRef,
    string LickSignature
);

public class RailSyncEgressListener
{
    private readonly IKorePaymentMirrorService _mirror;
    private readonly ILogger<RailSyncEgressListener> _logger;

    public RailSyncEgressListener(IKorePaymentMirrorService mirror, ILogger<RailSyncEgressListener> logger)
    {
        _mirror = mirror;
        _logger = logger;
    }

    public Task<MirrorOperationResult> OnEgressAsync(RailSyncEgressEvent evt, CancellationToken ct = default)
    {
        _logger.LogInformation("RailSync egress received uetr={Uetr} rail={Rail}", evt.Uetr, evt.RailRef);
        var req = new MirrorMintRequest(
            evt.Uetr, evt.CustomerKoreId, evt.DestinationBankAccount,
            evt.Asset, evt.Amount, evt.Currency, evt.RailRef, evt.LickSignature);
        return _mirror.MintForPaymentAsync(req, ct);
    }
}

/// <summary>
/// Invoked by <c>Common.Fabric.Services.APOStateService</c> when a tranche transitions
/// to the SPENDABLE visibility state (i.e. fiat is confirmed landed at the destination
/// bank's tombstone account). Triggers on-chain <c>recordSettlement</c>.
/// </summary>
public record ApoSpendableTransitionEvent(
    string Uetr,
    DateTimeOffset SettledAt,
    string LickSignature
);

public class ApoSpendableTransitionListener
{
    private readonly IKorePaymentMirrorService _mirror;
    private readonly ILogger<ApoSpendableTransitionListener> _logger;

    public ApoSpendableTransitionListener(IKorePaymentMirrorService mirror, ILogger<ApoSpendableTransitionListener> logger)
    {
        _mirror = mirror;
        _logger = logger;
    }

    public Task<MirrorOperationResult> OnSpendableAsync(ApoSpendableTransitionEvent evt, CancellationToken ct = default)
    {
        _logger.LogInformation("APO Spendable transition uetr={Uetr} settledAt={SettledAt}", evt.Uetr, evt.SettledAt);
        return _mirror.RecordSettlementAsync(new MirrorSettleRequest(evt.Uetr, evt.SettledAt, evt.LickSignature), ct);
    }
}

/// <summary>
/// Invoked by <c>BlockchainMonitor.Module</c> when it detects a burn-via-sell on a
/// KorePaymentMirror venue pool (tokens moved to 0x0 or to the KoreNet treasury pool
/// with a matching USDT/USDC inflow on the other side).
/// </summary>
public record BlockchainBurnDetectedEvent(
    string Uetr,
    decimal TokenAmount,
    string Venue,
    string LickSignature
);

public class BlockchainBurnListener
{
    private readonly IKorePaymentMirrorService _mirror;
    private readonly ILogger<BlockchainBurnListener> _logger;

    public BlockchainBurnListener(IKorePaymentMirrorService mirror, ILogger<BlockchainBurnListener> logger)
    {
        _mirror = mirror;
        _logger = logger;
    }

    public Task<ProceedsCaptureResult> OnBurnDetectedAsync(BlockchainBurnDetectedEvent evt, CancellationToken ct = default)
    {
        _logger.LogInformation("BlockchainMonitor burn detected uetr={Uetr} amount={Amount} venue={Venue}",
            evt.Uetr, evt.TokenAmount, evt.Venue);
        return _mirror.BurnSellForProceedsAsync(
            new MirrorBurnSellRequest(evt.Uetr, evt.TokenAmount, evt.Venue, evt.LickSignature), ct);
    }
}
