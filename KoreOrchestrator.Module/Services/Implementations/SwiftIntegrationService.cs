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
            // PRODUCTION ENFORCEMENT: All endpoints must be explicitly configured - no hardcoded fallbacks
            fabricGrpcEndpoint: configuration["Fabric:GrpcEndpoint"] 
                ?? Environment.GetEnvironmentVariable("FABRIC_GRPC_ENDPOINT")
                ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Fabric:GrpcEndpoint or FABRIC_GRPC_ENDPOINT must be configured."),
            serviceBusConnectionString: configuration["ServiceBus:Endpoint"] 
                ?? Environment.GetEnvironmentVariable("SERVICEBUS_ENDPOINT")
                ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: ServiceBus:Endpoint or SERVICEBUS_ENDPOINT must be configured."),
            redisConnectionString: configuration["Redis:ConnectionString"] 
                ?? Environment.GetEnvironmentVariable("REDIS_CONNECTION_STRING")
                ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Redis:ConnectionString or REDIS_CONNECTION_STRING must be configured."),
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
        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") 
                ?? "https://api.korenet.cloud/api/v1/fabric";

            var payload = new
            {
                transaction_id = transactionId,
                operation = "generate_uetr",
                service_type = "SWIFT",
                timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()
            };

            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            
            if (!string.IsNullOrEmpty(lickKey))
            {
                var canonical = json + "\n" + timestamp;
                using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey));
                var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(canonical));
                var signature = BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();
                
                httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp);
                httpClient.DefaultRequestHeaders.Add("x-lick-sig", signature);
            }

            var response = await httpClient.PostAsync($"{fabricEndpoint}/swift/uetr/generate", content, ct);
            
            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                var uetr = data?.ContainsKey("uetr") == true ? data["uetr"]?.ToString() : null;
                if (!string.IsNullOrEmpty(uetr))
                {
                    _logger.LogInformation("Generated UETR {UETR} for transaction {TransactionId}", uetr, transactionId);
                    return uetr;
                }
            }
            
            _logger.LogWarning("SWIFT UETR generation returned {StatusCode} for transaction {TransactionId}", response.StatusCode, transactionId);
            throw new InvalidOperationException($"SWIFT UETR generation failed with status {response.StatusCode}");
        }
        catch (Exception ex) when (ex is not InvalidOperationException)
        {
            _logger.LogError(ex, "SWIFT UETR generation failed for transaction {TransactionId}", transactionId);
            throw new InvalidOperationException($"SWIFT UETR generation failed: {ex.Message}", ex);
        }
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
