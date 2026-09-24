using Fabric.Data.Data.Models;
using Microsoft.Extensions.Logging;
using System;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Workers.Rails;

public sealed class BitcoinOnchainRailProvider : IMovementRailProvider
{
    private readonly ILogger<BitcoinOnchainRailProvider> _logger;

    public BitcoinOnchainRailProvider(ILogger<BitcoinOnchainRailProvider> logger)
    {
        _logger = logger;
    }

    public string ProviderKey => "BITCOIN_ONCHAIN";

    public bool CanHandle(TreasuryTransfer transfer)
    {
        return string.Equals(transfer.Currency, "BTC", StringComparison.OrdinalIgnoreCase)
            && string.Equals(transfer.Provider, "Bitcoin", StringComparison.OrdinalIgnoreCase)
            && string.Equals(transfer.Method, "ONCHAIN", StringComparison.OrdinalIgnoreCase);
    }

    public Task<RailDispatchResult> DispatchAsync(
        TreasuryTransfer transfer,
        TreasuryRecipient recipient,
        CancellationToken ct)
    {
        var approvalReference = $"BTC-APPROVAL-{transfer.TransferId}";
        _logger.LogWarning(
            "Bitcoin ONCHAIN transfer {TransferId} matched and held for gated approval {ApprovalReference}.",
            transfer.TransferId,
            approvalReference);

        return Task.FromResult(new RailDispatchResult
        {
            Success = false,
            RequiresApproval = true,
            ApprovalReference = approvalReference,
            Rail = "BTC_ONCHAIN",
            Provider = ProviderKey,
            Error = "Bitcoin ONCHAIN dispatch requires an authorized runbook and human confirmation."
        });
    }
}