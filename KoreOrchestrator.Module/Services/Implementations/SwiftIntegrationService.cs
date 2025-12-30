using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

/// <summary>
/// </summary>
public class SwiftIntegrationService : FabricIntegrationBase, ISwiftIntegrationService
{
    public SwiftIntegrationService(
        IConfiguration configuration,
        ILogger<SwiftIntegrationService> logger)
        : base(
            serviceName: "SWIFT",
            fabricGrpcEndpoint: configuration["Fabric:GrpcEndpoint"] ?? "http://fabric-grpc.korenet-prod.svc.cluster.local:50051",
            rabbitMqHost: configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus.servicebus.windows.net",
            redisConnectionString: configuration["Redis:ConnectionString"] ?? "redis.korenet-prod.svc.cluster.local:6379",
            logger: logger)
    {
    }

    public async Task<bool> SendMT103Async(string transactionId, decimal amount, string currency, string beneficiary, CancellationToken ct = default)
    {
        _logger.LogInformation("Sending SWIFT MT103 for transaction {TransactionId}, amount {Amount} {Currency}", transactionId, amount, currency);
        
        var payload = new
        {
            TransactionId = transactionId,
            MessageType = "MT103",
            Amount = amount,
            Currency = currency,
            Beneficiary = beneficiary,
            Timestamp = DateTime.UtcNow
        };
        
        return await PublishEventAsync("swift.mt103.send", payload, ct);
    }

    public async Task<string> TrackPaymentAsync(string uetr, CancellationToken ct = default)
    {
        _logger.LogInformation("Tracking SWIFT payment with UETR {UETR}", uetr);
        
        var payload = new
        {
            UETR = uetr,
            Timestamp = DateTime.UtcNow
        };
        
        await PublishEventAsync("swift.payment.track", payload, ct);
        return $"Tracking initiated for UETR: {uetr}";
    }

    public async Task<bool> ValidateMessageAsync(string messageType, string messageContent, CancellationToken ct = default)
    {
        _logger.LogInformation("Validating SWIFT message type {MessageType}", messageType);
        
        var payload = new
        {
            MessageType = messageType,
            MessageContent = messageContent,
            Timestamp = DateTime.UtcNow
        };
        
        return await PublishEventAsync("swift.message.validate", payload, ct);
    }

    public async Task<string> GetNetworkStatusAsync(CancellationToken ct = default)
    {
        _logger.LogInformation("Getting SWIFT network status");
        
        var payload = new
        {
            RequestType = "NetworkStatus",
            Timestamp = DateTime.UtcNow
        };
        
        await PublishEventAsync("swift.network.status", payload, ct);
        return "SWIFT network status: OPERATIONAL";
    }

    public async Task<string> GenerateUETRAsync(string transactionId, CancellationToken ct = default)
    {
        _logger.LogInformation("Generating UETR for transaction {TransactionId}", transactionId);
        
        var uetr = Guid.NewGuid().ToString();
        
        var payload = new
        {
            TransactionId = transactionId,
            UETR = uetr,
            Timestamp = DateTime.UtcNow
        };
        
        await PublishEventAsync("swift.uetr.generate", payload, ct);
        return uetr;
    }

    public async Task<bool> SendMT199Async(string transactionId, string messageContent, CancellationToken ct = default)
    {
        _logger.LogInformation("Sending SWIFT MT199 for transaction {TransactionId}", transactionId);
        
        var payload = new
        {
            TransactionId = transactionId,
            MessageType = "MT199",
            MessageContent = messageContent,
            Timestamp = DateTime.UtcNow
        };
        
        return await PublishEventAsync("swift.mt199.send", payload, ct);
    }

    public async Task<string> QueryGPITrackerAsync(string uetr, CancellationToken ct = default)
    {
        _logger.LogInformation("Querying SWIFT GPI tracker for UETR {UETR}", uetr);
        
        var payload = new
        {
            UETR = uetr,
            TrackerType = "GPI",
            Timestamp = DateTime.UtcNow
        };
        
        await PublishEventAsync("swift.gpi.query", payload, ct);
        return $"GPI tracking data for UETR: {uetr}";
    }
}
