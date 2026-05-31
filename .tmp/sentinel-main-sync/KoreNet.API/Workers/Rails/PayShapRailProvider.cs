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
        if (string.Equals(transfer.Provider, "PayShap", StringComparison.OrdinalIgnoreCase))
            return true;

        if (transfer.Method != null &&
            (transfer.Method.Contains("PAYSHAP", StringComparison.OrdinalIgnoreCase) ||
             transfer.Method.Contains("RTP", StringComparison.OrdinalIgnoreCase)))
            return true;

        // ZAR instant rail
        if (string.Equals(transfer.Currency, "ZAR", StringComparison.OrdinalIgnoreCase) &&
            string.IsNullOrEmpty(transfer.Provider))
            return true;

        return false;
    }

    public async Task<RailDispatchResult> DispatchAsync(
        TreasuryTransfer transfer,
        TreasuryRecipient recipient,
        CancellationToken ct)
    {
        // PayShap limit is R3 000 per transaction
        if (transfer.Amount > 3000m)
        {
            return new RailDispatchResult
            {
                Success  = false,
                Rail     = "RTP",
                Provider = ProviderKey,
                Error    = $"PayShap limit is R3 000 per transaction. Amount={transfer.Amount:N2} ZAR exceeds limit."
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
