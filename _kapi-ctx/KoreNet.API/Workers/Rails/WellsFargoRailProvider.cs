using Fabric.Data.Data.Models;
using KoreNet.API.Models;
using KoreNet.API.Services;
using Microsoft.Extensions.Logging;
using System;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Workers.Rails;

/// <summary>
/// Movement rail provider for Wells Fargo ACH / SWIFT.
/// Handles transfers with Provider == "WellsFargo" (case-insensitive),
/// or any transfer that does not match a more specific provider.
/// </summary>
public sealed class WellsFargoRailProvider : IMovementRailProvider
{
    private readonly IWellsFargoAchService _wfService;
    private readonly ILogger<WellsFargoRailProvider> _logger;

    public string ProviderKey => "WELLSFARGO";

    public WellsFargoRailProvider(IWellsFargoAchService wfService, ILogger<WellsFargoRailProvider> logger)
    {
        _wfService = wfService;
        _logger = logger;
    }

    public bool CanHandle(TreasuryTransfer transfer)
    {
        // Explicit provider match
        if (string.Equals(transfer.Provider, "WellsFargo", StringComparison.OrdinalIgnoreCase))
            return true;

        if (!string.IsNullOrWhiteSpace(transfer.Provider))
            return false;

        // Default provider when Method says ACH or SWIFT
        if (transfer.Method != null &&
            (transfer.Method.Contains("ACH", StringComparison.OrdinalIgnoreCase) ||
             transfer.Method.Contains("SWIFT", StringComparison.OrdinalIgnoreCase) ||
             transfer.Method.Contains("wire", StringComparison.OrdinalIgnoreCase)))
            return true;

        // Explicit currency + no other provider
        if (string.Equals(transfer.Currency, "USD", StringComparison.OrdinalIgnoreCase) &&
            string.IsNullOrEmpty(transfer.Provider))
            return true;

        return false;
    }

    public async Task<RailDispatchResult> DispatchAsync(
        TreasuryTransfer transfer,
        TreasuryRecipient recipient,
        CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        string? routingNumber = ParseRoutingNumber(transfer.DestinationDetails);

        if (transfer.Amount <= 0 || string.IsNullOrWhiteSpace(transfer.FromVaultId)
            || string.IsNullOrWhiteSpace(recipient.AccountIdentifier) || string.IsNullOrWhiteSpace(recipient.Name)
            || string.IsNullOrWhiteSpace(routingNumber) || string.IsNullOrWhiteSpace(transfer.Currency))
        {
            return new RailDispatchResult { Success = false, SafeToRetry = true, Provider = ProviderKey, Rail = "SWIFT",
                Error = "Explicit vault, beneficiary account/name, routing, positive amount and currency are required." };
        }

        var request = new WellsFargoVaultToAccountRequest
        {
            VaultId                  = transfer.FromVaultId,
            BeneficiaryName          = recipient.Name,
            BeneficiaryAccountNumber = recipient.AccountIdentifier,
            BeneficiaryRoutingNumber = routingNumber ?? string.Empty,
            Amount                   = transfer.Amount,
            Currency                 = transfer.Currency,
            RemittanceInfo           = $"KORENET:{transfer.TransferId}",
            SettlementSpeed          = transfer.TransferType.Contains("express", StringComparison.OrdinalIgnoreCase)
                                           ? "SAME_DAY"
                                           : "STANDARD"
        };

        var result = await _wfService.TransferVaultToAccountAsync(request);

        if (!result.Success)
        {
            return new RailDispatchResult
            {
                Success   = false,
                OutcomeUnknown = true,
                Rail      = "SWIFT",
                Provider  = ProviderKey,
                Error     = $"WellsFargo returned failure: {result.Error ?? "no detail"}"
            };
        }

        if (string.IsNullOrWhiteSpace(result.Uetr))
            return new RailDispatchResult { Success = false, OutcomeUnknown = true, Provider = ProviderKey,
                Rail = "SWIFT", ProviderRef = result.PaymentId, Error = "Bank response did not include a UETR; reconciliation required." };

        return new RailDispatchResult
        {
            Success     = true,
            Uetr        = result.Uetr,
            ProviderRef = result.PaymentId,
            Rail        = "SWIFT",
            Provider    = ProviderKey
        };
    }

    private static string? ParseRoutingNumber(string? destinationDetails)
    {
        if (string.IsNullOrWhiteSpace(destinationDetails)) return null;

        try
        {
            using var doc = JsonDocument.Parse(destinationDetails);
            var root = doc.RootElement;

            // Try nested Details object first
            if (root.TryGetProperty("Details", out var details))
            {
                if (details.TryGetProperty("routingNumber", out var r)) return r.GetString();
                if (details.TryGetProperty("routing_number", out var r2)) return r2.GetString();
            }

            // Try flat root
            if (root.TryGetProperty("routingNumber", out var rFlat)) return rFlat.GetString();
            if (root.TryGetProperty("routing_number", out var r2Flat)) return r2Flat.GetString();
        }
        catch (JsonException error)
        {
            throw new ArgumentException("Bank routing details must be valid JSON.", nameof(destinationDetails), error);
        }

        return null;
    }
}
