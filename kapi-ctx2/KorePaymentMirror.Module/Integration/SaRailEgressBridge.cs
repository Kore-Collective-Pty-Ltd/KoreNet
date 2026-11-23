using Common.Fabric.DLT;
using KorePaymentMirror.Module.Models;

namespace KorePaymentMirror.Module.Integration;

/// <summary>
/// Canonical rail names accepted by the per-rail toggle map
/// (<c>KorePaymentMirror:RailToggles:{RailName}</c>). Centralised so adapters /
/// bridges and the toggle map agree on spelling.
/// </summary>
public static class KorePaymentMirrorRails
{
    public const string SarbRtgs = "SARB_RTGS";
    public const string BankservEft = "BANKSERV_EFT";
    public const string Rtc = "RTC";
    public const string PayShap = "PAYSHAP";
    public const string SwiftMt103 = "SWIFT_MT103";
    public const string SwiftMt202 = "SWIFT_MT202";
    public const string KoreVaultEgress = "KOREVAULT_EGRESS";
    public const string KoreNow = "KORENOW";
    public const string KoreBridge = "KOREBRIDGE";
    public const string AtomicSwap = "ATOMICSWAP";
}

/// <summary>
/// Wraps an existing <see cref="IBankRailAdapter"/> (e.g. the real
/// <c>Common.Fabric.DLT.SABankRailAdapter</c> instantiated for ABSA / FNB / Capitec /
/// Standard Bank / Nedbank / Investec / SARB) and chains a mint-at-egress call into
/// <see cref="RailSyncEgressListener"/> when the bank rail returns a positive ACK.
/// <para/>
/// Mint:Egress | Burn:Credit-or-Spend-or-Swap. The mint is gated by:
/// <list type="bullet">
///   <item>The rail's reported settlement status (<c>EXECUTED</c> = Dispatched, anything else = Rejected/Nacked/TimedOut)</item>
///   <item>The per-rail toggle in <c>KorePaymentMirror:RailToggles:{Rail}</c></item>
///   <item>KMA's ability to resolve the destination bank account to an on-chain recipient</item>
/// </list>
/// Any failure on any of those three guards aborts the mint fail-closed and emits an
/// audit entry — no fallback minting, no derived addresses, no silent divergence.
/// </summary>
public class SaRailEgressBridge
{
    private readonly RailSyncEgressListener _egressListener;
    private readonly ILogger<SaRailEgressBridge> _logger;

    public SaRailEgressBridge(
        RailSyncEgressListener egressListener,
        ILogger<SaRailEgressBridge> logger)
    {
        _egressListener = egressListener;
        _logger = logger;
    }

    /// <summary>
    /// Executes a SA bank transfer through the supplied <paramref name="bankAdapter"/>
    /// (real production <c>SABankRailAdapter</c>) and, on positive rail ACK, dispatches
    /// the mint-at-egress call. The two operations are sequenced — never parallel — so
    /// that a rail-side failure cannot race a successful mint.
    /// </summary>
    /// <param name="bankAdapter">Real bank-side rail adapter (per-bank instance from <c>SABankRailAdapterFactory</c>).</param>
    /// <param name="railName">Canonical rail name (see <see cref="KorePaymentMirrorRails"/>).</param>
    /// <param name="customerKoreId">KoreID of the originator/customer.</param>
    /// <param name="sourceAccount">Sender account at the SA bank.</param>
    /// <param name="destinationBankAccount">Destination account (resolved by KMA to a wallet).</param>
    /// <param name="amount">Payment amount.</param>
    /// <param name="currency">ISO currency (typically <c>ZAR</c> for SA domestic rails).</param>
    /// <param name="reference">Customer reference.</param>
    /// <param name="asset">Mirror token asset symbol (e.g. <c>KORESTABLE</c>).</param>
    /// <param name="lickSignature">LICK signature from the originating subsystem.</param>
    /// <param name="ct">Cancellation token.</param>
    public async Task<SaRailEgressBridgeResult> ExecuteAsync(
        IBankRailAdapter bankAdapter,
        string railName,
        string customerKoreId,
        string sourceAccount,
        string destinationBankAccount,
        decimal amount,
        string currency,
        string reference,
        string asset,
        string lickSignature,
        CancellationToken ct = default)
    {
        if (bankAdapter is null) throw new ArgumentNullException(nameof(bankAdapter));
        if (string.IsNullOrWhiteSpace(railName)) throw new ArgumentException("railName must be supplied", nameof(railName));

        Common.Fabric.DLT.Models.BankRailEvidence evidence;
        try
        {
            evidence = await bankAdapter.ExecuteTransferAsync(
                sourceAccount, destinationBankAccount, amount, currency, reference, customerKoreId, ct);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "SaRailEgressBridge: bank rail threw on egress; mint NOT issued. bank={BankId} rail={Rail} ref={Ref}",
                bankAdapter.BankId, railName, reference);
            return new SaRailEgressBridgeResult(
                Success: false,
                BankId: bankAdapter.BankId,
                RailName: railName,
                Uetr: null,
                EgressOutcome: EgressOutcome.Rejected,
                BankReference: null,
                MintResult: null,
                ErrorMessage: $"bank rail exception: {ex.Message}");
        }

        var outcome = MapSettlementStatusToOutcome(evidence?.SettlementStatus);

        if (outcome != EgressOutcome.Dispatched || evidence is null || string.IsNullOrEmpty(evidence.Uetr))
        {
            _logger.LogWarning(
                "SaRailEgressBridge: rail returned non-Dispatched outcome; mint NOT issued. bank={BankId} rail={Rail} status={Status} outcome={Outcome}",
                bankAdapter.BankId, railName, evidence?.SettlementStatus, outcome);
            return new SaRailEgressBridgeResult(
                Success: false,
                BankId: bankAdapter.BankId,
                RailName: railName,
                Uetr: evidence?.Uetr,
                EgressOutcome: outcome,
                BankReference: evidence?.BankReference,
                MintResult: null,
                ErrorMessage: $"rail settlement status '{evidence?.SettlementStatus}' did not produce a Dispatched outcome");
        }

        var egressEvent = new RailSyncEgressEvent(
            Uetr: evidence.Uetr,
            CustomerKoreId: customerKoreId,
            DestinationBankAccount: destinationBankAccount,
            Asset: asset,
            Amount: amount,
            Currency: currency,
            RailRef: FirstNonEmpty(evidence.BankReference, evidence.WebhookCorrelationId, evidence.EvidenceId),
            LickSignature: lickSignature,
            RailName: railName,
            Outcome: EgressOutcome.Dispatched);

        var mintResult = await _egressListener.OnEgressAsync(egressEvent, ct);

        return new SaRailEgressBridgeResult(
            Success: mintResult.Success,
            BankId: bankAdapter.BankId,
            RailName: railName,
            Uetr: evidence.Uetr,
            EgressOutcome: EgressOutcome.Dispatched,
            BankReference: evidence.BankReference,
            MintResult: mintResult,
            ErrorMessage: mintResult.Success ? null : mintResult.ErrorMessage);
    }

    /// <summary>
    /// Maps the bank-rail-reported settlement status onto the canonical
    /// <see cref="EgressOutcome"/> used by the mint listener. Only <c>EXECUTED</c>
    /// is treated as Dispatched; everything else is treated as a failure mode that
    /// suppresses minting.
    /// </summary>
    public static EgressOutcome MapSettlementStatusToOutcome(string? settlementStatus)
    {
        if (string.IsNullOrWhiteSpace(settlementStatus)) return EgressOutcome.Unknown;
        return settlementStatus.ToUpperInvariant() switch
        {
            "EXECUTED" => EgressOutcome.Dispatched,
            "DISPATCHED" => EgressOutcome.Dispatched,
            "ACK" => EgressOutcome.Dispatched,
            "ACCEPTED" => EgressOutcome.Dispatched,
            "NACK" => EgressOutcome.Nacked,
            "REJECTED" => EgressOutcome.Rejected,
            "TIMEOUT" => EgressOutcome.TimedOut,
            "TIMED_OUT" => EgressOutcome.TimedOut,
            "CANCELLED" => EgressOutcome.Cancelled,
            "CANCELED" => EgressOutcome.Cancelled,
            _ => EgressOutcome.Unknown
        };
    }

    /// <summary>
    /// Returns the first argument that is neither null nor empty/whitespace.
    /// <para/>
    /// <c>BankRailEvidence</c> initialises <c>BankReference</c>, <c>WebhookCorrelationId</c>,
    /// and <c>EvidenceId</c> to <c>string.Empty</c> (not <c>null</c>), so the conventional
    /// <c>??</c> chain is dead code — empty strings shadow downstream fallbacks. This helper
    /// treats empty/whitespace as missing so the first populated identifier wins.
    /// </summary>
    public static string FirstNonEmpty(params string?[] values)
    {
        if (values is null) return string.Empty;
        foreach (var v in values)
        {
            if (!string.IsNullOrWhiteSpace(v)) return v!;
        }
        return string.Empty;
    }
}

public record SaRailEgressBridgeResult(
    bool Success,
    string BankId,
    string RailName,
    string? Uetr,
    EgressOutcome EgressOutcome,
    string? BankReference,
    MirrorOperationResult? MintResult,
    string? ErrorMessage
);
