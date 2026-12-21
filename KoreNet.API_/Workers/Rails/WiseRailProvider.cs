using Common.Fabric.Payments;
using Fabric.Data.Data.Models;
using Microsoft.Extensions.Logging;
using System;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Workers.Rails;

/// <summary>
/// Movement rail provider for Wise (cross-border multi-currency transfers).
/// Handles transfers with Provider == "Wise" or Method == "WISE"/"SEPA"/"BACS"/"FPS".
/// Primarily handles GBP/EUR cross-border payments.
/// </summary>
public sealed class WiseRailProvider : IMovementRailProvider
{
    private readonly IWiseTransferService _wise;
    private readonly ILogger<WiseRailProvider> _logger;

    public string ProviderKey => "WISE";

    public WiseRailProvider(IWiseTransferService wise, ILogger<WiseRailProvider> logger)
    {
        _wise = wise;
        _logger = logger;
    }

    public bool CanHandle(TreasuryTransfer transfer)
    {
        if (string.Equals(transfer.Provider, "Wise", StringComparison.OrdinalIgnoreCase))
            return true;

        if (transfer.Method != null &&
            (transfer.Method.Contains("WISE", StringComparison.OrdinalIgnoreCase) ||
             transfer.Method.Contains("SEPA", StringComparison.OrdinalIgnoreCase) ||
             transfer.Method.Contains("BACS", StringComparison.OrdinalIgnoreCase) ||
             transfer.Method.Contains("FPS", StringComparison.OrdinalIgnoreCase)))
            return true;

        // GBP/EUR transfers with no explicit provider default to Wise
        if ((string.Equals(transfer.Currency, "GBP", StringComparison.OrdinalIgnoreCase) ||
             string.Equals(transfer.Currency, "EUR", StringComparison.OrdinalIgnoreCase)) &&
            string.IsNullOrEmpty(transfer.Provider))
            return true;

        return false;
    }

    public async Task<RailDispatchResult> DispatchAsync(
        TreasuryTransfer transfer,
        TreasuryRecipient recipient,
        CancellationToken ct)
    {
        var details = ParseWiseDetails(transfer.DestinationDetails, recipient);

        var request = new WiseBeneficiaryRequest
        {
            AccountHolder = recipient.Name,
            Iban          = details.Iban,
            SwiftBic      = details.SwiftBic,
            AccountNumber = details.AccountNumber,
            SortCode      = details.SortCode,
            BankName      = details.BankName,
            Currency      = transfer.Currency,
            Amount        = transfer.Amount,
            Reference     = $"KORENET:{transfer.TransferId}",
            ApprovedExecution = true
        };

        var result = await _wise.ExecuteGbpAsync(request, ct);

        var isSuccess = result.Status is not ("FAILED" or "ERROR" or "REJECTED");

        if (!isSuccess)
        {
            return new RailDispatchResult
            {
                Success  = false,
                Rail     = "WISE",
                Provider = ProviderKey,
                Error    = $"Wise returned status={result.Status} for transfer {result.TransferId}"
            };
        }

        return new RailDispatchResult
        {
            Success     = true,
            Uetr        = result.KoreId,
            ProviderRef = result.TransferId,
            Rail        = "WISE",
            Provider    = ProviderKey
        };
    }

    private static WiseDestinationDetails ParseWiseDetails(string? destinationDetails, TreasuryRecipient recipient)
    {
        var d = new WiseDestinationDetails
        {
            AccountNumber = recipient.AccountIdentifier ?? recipient.RecipientCode,
            BankName      = recipient.Provider ?? string.Empty
        };

        if (string.IsNullOrWhiteSpace(destinationDetails)) return d;

        try
        {
            using var doc = JsonDocument.Parse(destinationDetails);
            var root = doc.RootElement;

            if (root.TryGetProperty("iban", out var iban))         d.Iban = iban.GetString() ?? d.Iban;
            if (root.TryGetProperty("swiftBic", out var bic))      d.SwiftBic = bic.GetString() ?? d.SwiftBic;
            if (root.TryGetProperty("swift_bic", out var bic2))    d.SwiftBic = bic2.GetString() ?? d.SwiftBic;
            if (root.TryGetProperty("accountNumber", out var an))  d.AccountNumber = an.GetString() ?? d.AccountNumber;
            if (root.TryGetProperty("sortCode", out var sc))       d.SortCode = sc.GetString() ?? d.SortCode;
            if (root.TryGetProperty("sort_code", out var sc2))     d.SortCode = sc2.GetString() ?? d.SortCode;
            if (root.TryGetProperty("bankName", out var bn))       d.BankName = bn.GetString() ?? d.BankName;
        }
        catch (JsonException)
        {
            // Use defaults
        }

        return d;
    }

    private sealed class WiseDestinationDetails
    {
        public string Iban { get; set; } = string.Empty;
        public string SwiftBic { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string SortCode { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
    }
}
