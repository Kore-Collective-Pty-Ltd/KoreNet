using System.Text.Json;
using Fabric.Data.Data.Models;
using KoreNet.API.Workers;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Services;

public sealed class TransferRailRoutingService
{
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNameCaseInsensitive = true
    };

    private readonly IEnumerable<IMovementRailProvider> _rails;
    private readonly ILogger<TransferRailRoutingService> _logger;

    public TransferRailRoutingService(
        IEnumerable<IMovementRailProvider> rails,
        ILogger<TransferRailRoutingService> logger)
    {
        _rails = rails;
        _logger = logger;
    }

    public async Task<IActionResult> RouteAsync(
        string operation,
        object? request,
        string serviceName,
        CancellationToken ct = default)
    {
        var rail = operation.Split('/', StringSplitOptions.RemoveEmptyEntries).LastOrDefault() ?? "unknown";
        var transfer = MapTransfer(rail, request);
        var recipient = MapRecipient(request, transfer.ToRecipientCode);

        foreach (var provider in _rails)
        {
            if (!provider.CanHandle(transfer))
            {
                continue;
            }

            _logger.LogInformation(
                "Routing {Operation} via provider {Provider} for service {Service}",
                operation,
                provider.ProviderKey,
                serviceName);

            var result = await provider.DispatchAsync(transfer, recipient, ct);
            if (result.RequiresApproval)
            {
                return new ObjectResult(new
                {
                    success = false,
                    pendingApproval = true,
                    operation,
                    rail = result.Rail,
                    provider = result.Provider,
                    approvalReference = result.ApprovalReference,
                    message = result.Error,
                    service = serviceName,
                    timestamp = DateTime.UtcNow
                })
                {
                    StatusCode = StatusCodes.Status202Accepted
                };
            }

            if (!result.Success)
            {
                return new ObjectResult(new
                {
                    success = false,
                    operation,
                    rail = result.Rail,
                    provider = result.Provider,
                    error = result.Error ?? "RAIL_DISPATCH_FAILED",
                    service = serviceName,
                    timestamp = DateTime.UtcNow
                })
                {
                    StatusCode = StatusCodes.Status503ServiceUnavailable
                };
            }

            return new OkObjectResult(new
            {
                success = true,
                operation,
                rail = result.Rail,
                provider = result.Provider,
                uetr = result.Uetr,
                providerReference = result.ProviderRef,
                transferId = transfer.TransferId,
                amount = transfer.Amount,
                currency = transfer.Currency,
                service = serviceName,
                timestamp = DateTime.UtcNow
            });
        }

        return new ObjectResult(new
        {
            success = false,
            operation,
            rail,
            error = "NO_RAIL_PROVIDER",
            message = "No registered movement rail provider accepted this transfer.",
            service = serviceName,
            timestamp = DateTime.UtcNow
        })
        {
            StatusCode = StatusCodes.Status503ServiceUnavailable
        };
    }

    private static TreasuryTransfer MapTransfer(string rail, object? request)
    {
        var dto = Deserialize<V1TransferPayload>(request);
        var method = rail.ToUpperInvariant() switch
        {
            "ach" => "ACH",
            "swift" => "SWIFT",
            "fedwire" => "FEDWIRE",
            _ => rail.ToUpperInvariant()
        };

        return new TreasuryTransfer
        {
            TransferId = $"TXN-{Guid.NewGuid():N}"[..20].ToUpperInvariant(),
            FromVaultId = dto?.SourceAccount ?? "TREASURY-PRIMARY",
            ToRecipientCode = dto?.BeneficiaryAccount ?? dto?.BeneficiarySwift ?? "UNKNOWN",
            Amount = dto?.Amount ?? 0m,
            Currency = dto?.Currency ?? "USD",
            TransferType = dto?.SettlementMode ?? "T+0",
            Status = TransferStatus.Pending,
            Provider = dto?.PaymentRail,
            Method = method,
            DestinationDetails = JsonSerializer.Serialize(new
            {
                routingNumber = dto?.BeneficiaryRoutingNumber,
                beneficiaryName = dto?.BeneficiaryName,
                beneficiarySwift = dto?.BeneficiarySwift,
                reference = dto?.Reference
            }, JsonOptions),
            CreatedAt = DateTime.UtcNow
        };
    }

    private static TreasuryRecipient MapRecipient(object? request, string recipientCode)
    {
        var dto = Deserialize<V1TransferPayload>(request);
        return new TreasuryRecipient
        {
            RecipientId = $"RCP-{Guid.NewGuid():N}"[..16].ToUpperInvariant(),
            RecipientCode = recipientCode,
            RecipientType = "BENEFICIARY",
            Name = dto?.BeneficiaryName ?? "Beneficiary",
            ExternalReference = dto?.Reference ?? recipientCode,
            AccountIdentifier = dto?.BeneficiaryAccount,
            Provider = dto?.PaymentRail,
            Status = "active",
            KycStatus = "verified",
            CreatedAt = DateTime.UtcNow
        };
    }

    private static T? Deserialize<T>(object? request)
    {
        if (request == null)
        {
            return default;
        }

        if (request is T typed)
        {
            return typed;
        }

        var json = request is JsonElement element ? element.GetRawText() : JsonSerializer.Serialize(request, JsonOptions);
        return JsonSerializer.Deserialize<T>(json, JsonOptions);
    }

    private sealed class V1TransferPayload
    {
        public decimal Amount { get; set; }
        public string? Currency { get; set; }
        public string? SourceAccount { get; set; }
        public string? BeneficiaryName { get; set; }
        public string? BeneficiaryAccount { get; set; }
        public string? BeneficiaryRoutingNumber { get; set; }
        public string? BeneficiarySwift { get; set; }
        public string? Reference { get; set; }
        public string? PaymentRail { get; set; }
        public string? SettlementMode { get; set; }
    }
}
