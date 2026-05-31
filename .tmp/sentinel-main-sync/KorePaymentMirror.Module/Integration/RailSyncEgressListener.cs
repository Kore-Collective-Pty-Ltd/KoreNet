using KorePaymentMirror.Module.Models;
using KorePaymentMirror.Module.Services;

namespace KorePaymentMirror.Module.Integration;

/// <summary>
/// Webhook entry point that <c>RailSync.Module</c> (and per-rail bridges such as
/// <c>SaRailEgressBridge</c>) calls when an outgoing KoreNet payment has been
/// dispatched to a destination bank rail (SWIFT / RTGS / internal / SAMOS / Bankserv
/// / RTC / PayShap). The event MUST carry the rail's positive ACK as
/// <see cref="EgressOutcome.Dispatched"/>; any other outcome causes the mint to abort
/// fail-closed inside <see cref="IKorePaymentMirrorService.MintForPaymentAsync"/>.
/// </summary>
public record RailSyncEgressEvent(
    string Uetr,
    string CustomerKoreId,
    string DestinationBankAccount,
    string Asset,
    decimal Amount,
    string Currency,
    string RailRef,
    string LickSignature,
    string RailName = "unspecified",
    EgressOutcome Outcome = EgressOutcome.Dispatched
);

/// <summary>
/// Mint:Egress | Burn:Credit-or-Spend-or-Swap
/// <para/>
/// Mirror tokens are minted ONLY when an outgoing payment is positively dispatched on
/// the rail (egress event), never when the destination bank credits the account (banks
/// withhold credit). This listener is the only path that calls
/// <see cref="IKorePaymentMirrorService.MintForPaymentAsync"/>; the burn / settlement /
/// proceeds-capture listeners must NEVER mint.
/// </summary>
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
        _logger.LogInformation("RailSync egress received uetr={Uetr} rail={Rail} ref={Ref} outcome={Outcome}",
            evt.Uetr, evt.RailName, evt.RailRef, evt.Outcome);
        var req = new MirrorMintRequest(
            evt.Uetr, evt.CustomerKoreId, evt.DestinationBankAccount,
            evt.Asset, evt.Amount, evt.Currency, evt.RailRef, evt.LickSignature,
            evt.RailName, evt.Outcome);
        return _mirror.MintForPaymentAsync(req, ct);
    }
}

/// <summary>
/// Invoked by <c>Common.Fabric.Services.APOStateService</c> when a tranche transitions
/// to the SPENDABLE visibility state (i.e. fiat is confirmed landed at the destination
/// bank's tombstone account). Triggers on-chain <c>recordSettlement</c>.
/// <para/>
/// Mint:Egress | Burn:Credit-or-Spend-or-Swap — this listener MUST NOT mint. If the
/// implementation ever calls <see cref="IKorePaymentMirrorService.MintForPaymentAsync"/>
/// the mint-at-egress invariant is violated.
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
/// Inbound credit-confirmation hook fired by <c>KorePulse.Module</c> when the destination
/// bank confirms credit landed in the tombstone account (MT910 / camt.054 / pacs.002 ACK).
/// <para/>
/// Mint:Egress | Burn:Credit-or-Spend-or-Swap — this listener triggers a redemption /
/// settlement record, NOT a mint. The mint must already exist (was issued at egress).
/// Renamed in v1.1 from "KorePulseIngestionListener" to make the burn-side semantics
/// unmistakable and to prevent any future caller from wiring this into a mint path.
/// </summary>
public record KorePulseCreditConfirmationEvent(
    string Uetr,
    DateTimeOffset CreditedAt,
    decimal CreditedAmount,
    string Currency,
    string BankReference,
    string LickSignature
);

public class KorePulseCreditBurnListener
{
    private readonly IKorePaymentMirrorService _mirror;
    private readonly ILogger<KorePulseCreditBurnListener> _logger;

    public KorePulseCreditBurnListener(IKorePaymentMirrorService mirror, ILogger<KorePulseCreditBurnListener> logger)
    {
        _mirror = mirror;
        _logger = logger;
    }

    /// <summary>
    /// Records the on-chain settlement for the tranche — i.e. flips it to Settled state
    /// once the destination bank has confirmed the credit. No mint is ever performed by
    /// this hook; the mint already happened at egress.
    /// </summary>
    public Task<MirrorOperationResult> OnCreditConfirmedAsync(
        KorePulseCreditConfirmationEvent evt, CancellationToken ct = default)
    {
        _logger.LogInformation(
            "KorePulse credit confirmation uetr={Uetr} bankRef={BankRef} amount={Amount} {Currency} at={CreditedAt}",
            evt.Uetr, evt.BankReference, evt.CreditedAmount, evt.Currency, evt.CreditedAt);
        return _mirror.RecordSettlementAsync(
            new MirrorSettleRequest(evt.Uetr, evt.CreditedAt, evt.LickSignature), ct);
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
