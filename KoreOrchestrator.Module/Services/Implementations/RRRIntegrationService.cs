using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;
using System.Security.Cryptography;
using System.Text;

namespace KoreOrchestrator.Module.Services.Implementations;

public class RRRIntegrationService : FabricIntegrationBase, IRRRIntegrationService
{
    public RRRIntegrationService(
        IConfiguration configuration,
        ILogger<RRRIntegrationService> logger)
        : base(
            "RRR",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.cloud:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus-premium.servicebus.windows.net",
            configuration["AzureRedis:ConnectionString"] ?? configuration["Redis:ConnectionString"],
            logger)
    {
    }

    public async Task<RRRResponse> ProcessRRRTransactionAsync(RRRRequest request, CancellationToken ct = default)
    {
        var transactionId = BuildTransactionId(request, "RRR-TXN");
        _logger.LogInformation("RRR: Processing transaction for KoreId={KoreId}, Amount={Amount} {Currency}", 
            request.KoreId, request.Amount, request.Currency);

        await PublishEventAsync("RRR_TRANSACTION_REQUESTED", new
        {
            transactionId,
            request.CorrelationId,
            request.KoreId,
            request.Amount,
            request.Currency,
            request.TransactionType,
            requestedAt = DateTime.UtcNow
        }, ct);

        // Wait for the actual orchestration response from the bus path.
        var response = await SubscribeToEventAsync<RRRResponse>(
            "RRR_TRANSACTION_PROCESSED",
            TimeSpan.FromSeconds(10),
            ct);

        if (response == null)
        {
            response = new RRRResponse
            {
                TransactionId = transactionId,
                Status = "ACKNOWLEDGED",
                ComplianceValid = false
            };
        }

        return response;
    }

    public async Task<RRRResponse> ValidateRRRComplianceAsync(RRRRequest request, CancellationToken ct = default)
    {
        var transactionId = BuildTransactionId(request, "RRR-COMPLIANCE");
        _logger.LogInformation("RRR: Validating compliance for KoreId={KoreId}", request.KoreId);

        await PublishEventAsync("RRR_COMPLIANCE_CHECK_REQUESTED", new
        {
            transactionId,
            request.CorrelationId,
            request.KoreId,
            request.Amount,
            request.Currency,
            request.TransactionType,
            requestedAt = DateTime.UtcNow
        }, ct);

        var response = await SubscribeToEventAsync<RRRResponse>(
            "RRR_COMPLIANCE_VALIDATED",
            TimeSpan.FromSeconds(10),
            ct);

        if (response == null)
        {
            response = new RRRResponse
            {
                TransactionId = transactionId,
                Status = "PENDING_VALIDATION",
                ComplianceValid = false
            };
        }

        return response;
    }

    private static string BuildTransactionId(RRRRequest request, string prefix)
    {
        if (!string.IsNullOrWhiteSpace(request.CorrelationId))
        {
            return $"{prefix}-{request.CorrelationId.Trim()}";
        }

        var payload = $"{request.KoreId}|{request.Amount:F2}|{request.Currency}|{request.TransactionType}";
        var hash = SHA256.HashData(Encoding.UTF8.GetBytes(payload));
        return $"{prefix}-{Convert.ToHexString(hash[..8])}";
    }
}
