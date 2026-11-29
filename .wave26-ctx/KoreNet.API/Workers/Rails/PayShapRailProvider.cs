using Fabric.Data.Data.Models;
using KoreNet.API.Services;
using Microsoft.Extensions.Logging;
using System;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Workers.Rails;

/// <summary>
/// Movement rail provider for PayShap (South Africa's instant payment rail, PASA-managed).
/// Handles ZAR transfers with Provider == "PayShap" or Method == "PAYSHAP"/"RTP".
/// PASA regulatory limit: R3 000 per transaction.
/// </summary>
public sealed class PayShapRailProvider : IMovementRailProvider
{
    /// <summary>
    /// PASA per-transaction ceiling for PayShap, in ZAR. This is a constraint of the
    /// rail, not a KoreNet policy, so it is respected rather than configured away.
    /// </summary>
    public const decimal PerTransactionLimitZar = 3000m;

    private readonly IPayShapService _payShap;
    private readonly ILogger<PayShapRailProvider> _logger;

    public string ProviderKey => "PAYSHAP";

    public PayShapRailProvider(IPayShapService payShap, ILogger<PayShapRailProvider> logger)
    {
        _payShap = payShap;
        _logger = logger;
    }

    public bool CanHandle(TreasuryTransfer transfer)
    {
        // An explicit instruction to use PayShap is claimed at any amount, so that an
        // over-limit instruction is rejected visibly by DispatchAsync rather than being
        // rerouted onto a rail the caller did not ask for.
        if (string.Equals(transfer.Provider, "PayShap", StringComparison.OrdinalIgnoreCase))
            return true;

        if (transfer.Method != null &&
            (transfer.Method.Contains("PAYSHAP", StringComparison.OrdinalIgnoreCase) ||
             transfer.Method.Contains("RTP", StringComparison.OrdinalIgnoreCase)))
            return true;

        // ZAR instant rail, claimed only by inference from the currency. Rail selection is
        // first-match-wins and this provider is registered ahead of the catch-all, so
        // claiming a transfer above the PASA ceiling would strand it here: dispatch would
        // reject it every time, exhaust the retry budget and dead-letter it, without it
        // ever reaching a rail able to carry that value.
        if (string.Equals(transfer.Currency, "ZAR", StringComparison.OrdinalIgnoreCase) &&
            string.IsNullOrEmpty(transfer.Provider))
            return transfer.Amount <= PerTransactionLimitZar;

        return false;
    }

    public async Task<RailDispatchResult> DispatchAsync(
        TreasuryTransfer transfer,
        TreasuryRecipient recipient,
        CancellationToken ct)
    {
        // Reached only when PayShap was asked for explicitly; CanHandle no longer infers
        // this rail for ZAR above the ceiling.
        if (transfer.Amount > PerTransactionLimitZar)
        {
            return new RailDispatchResult
            {
                Success  = false,
                Rail     = "RTP",
                Provider = ProviderKey,
                Error    = $"PayShap limit is R{PerTransactionLimitZar:N0} per transaction. Amount={transfer.Amount:N2} ZAR exceeds limit."
            };
        }

        // Parse sender BIC and receiver BIC from DestinationDetails
        var (senderBic, senderAccount, receiverBic, receiverAccount, receiverProxy) =
            ParsePayShapDetails(transfer.DestinationDetails, recipient);

        var request = new PayShapPaymentRequest
        {
            SenderBic      = senderBic,
            SenderAccount  = senderAccount,
            ReceiverBic    = receiverBic,
            ReceiverAccount = receiverAccount,
            ReceiverProxy  = receiverProxy,
            Amount         = transfer.Amount,
            Reference      = $"KORENET:{transfer.TransferId}"
        };

        var result = await _payShap.SendInstantPaymentAsync(request, ct);

        if (result.Status is "REJECTED" or "FAILED" or "ERROR")
        {
            return new RailDispatchResult
            {
                Success  = false,
                Rail     = "RTP",
                Provider = ProviderKey,
                Error    = $"PayShap returned status={result.Status} for txn {result.TxnId}"
            };
        }

        return new RailDispatchResult
        {
            Success     = true,
            Uetr        = result.Uetr,
            ProviderRef = result.TxnId,
            Rail        = "RTP",
            Provider    = ProviderKey
        };
    }

    private static (string senderBic, string senderAccount, string receiverBic, string receiverAccount, string? receiverProxy)
        ParsePayShapDetails(string? destinationDetails, TreasuryRecipient recipient)
    {
        var senderBic     = "KORENET";
        var senderAccount = "KORENET-MAIN";
        var receiverBic   = recipient.Provider ?? "UNKNOWN";
        var receiverAccount = recipient.AccountIdentifier ?? recipient.RecipientCode;
        string? receiverProxy = null;

        if (string.IsNullOrWhiteSpace(destinationDetails)) 
            return (senderBic, senderAccount, receiverBic, receiverAccount, receiverProxy);

        try
        {
            using var doc = JsonDocument.Parse(destinationDetails);
            var root = doc.RootElement;

            if (root.TryGetProperty("senderBic", out var sb)) senderBic = sb.GetString() ?? senderBic;
            if (root.TryGetProperty("senderAccount", out var sa)) senderAccount = sa.GetString() ?? senderAccount;
            if (root.TryGetProperty("receiverBic", out var rb)) receiverBic = rb.GetString() ?? receiverBic;
            if (root.TryGetProperty("receiverAccount", out var ra)) receiverAccount = ra.GetString() ?? receiverAccount;
            if (root.TryGetProperty("receiverProxy", out var rp)) receiverProxy = rp.GetString();
        }
        catch (JsonException)
        {
            // Use defaults
        }

        return (senderBic, senderAccount, receiverBic, receiverAccount, receiverProxy);
    }
}
