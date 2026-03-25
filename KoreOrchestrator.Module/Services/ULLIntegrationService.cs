using Fabric.Data.Protos.Omniversal;
using Azure.Messaging.ServiceBus;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System.Net.Http.Json;
using System.Text;
using System.Text.Json;

namespace KoreOrchestrator.Module.Services;

public class ULLIntegrationService : IULLIntegrationService
{
    private readonly IConnectionFactory _rabbitMqFactory;
    private readonly IConfiguration _configuration;
    private readonly ILogger<ULLIntegrationService> _logger;

    public ULLIntegrationService(
        IConnectionFactory rabbitMqFactory,
        IConfiguration configuration,
        ILogger<ULLIntegrationService> logger)
    {
        _rabbitMqFactory = rabbitMqFactory;
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<ULLBroadcastResponse> BroadcastEventAsync(ULLBroadcastRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Broadcasting ULL event: {EventType} for KoreId: {KoreId}", 
                request.EventType, request.KoreId);

            var response = new ULLBroadcastResponse
            {
                CorrelationId = request.CorrelationId,
                Success = true
            };

            var targetSystems = request.TargetSystems.Count() > 0 
                ? request.TargetSystems.ToList() 
                : new List<string> { "KORENETWORK", "KOREPULSE", "KOREGUARD", "KOREROUTER", "KORESETTLEMENT" };

            using var connection = _rabbitMqFactory.CreateConnection();
            using var channel = connection.CreateModel();

            foreach (var system in targetSystems)
            {
                try
                {
                    var exchangeName = $"ull.{system.ToLower()}";
                    channel.ExchangeDeclare(exchange: exchangeName, type: ExchangeType.Fanout, durable: true);

                    var message = new
                    {
                        correlation_id = request.CorrelationId,
                        kore_id = request.KoreId,
                        event_type = request.EventType,
                        event_data = request.EventData,
                        timestamp = request.Timestamp,
                        source = "KORE_ORCHESTRATOR"
                    };

                    var body = Encoding.UTF8.GetBytes(JsonSerializer.Serialize(message));
                    channel.BasicPublish(exchange: exchangeName, routingKey: "", basicProperties: null, body: body);

                    response.SystemAcks[system] = "ACKNOWLEDGED";
                    _logger.LogDebug("Broadcast to {System} successful", system);
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Failed to broadcast to {System}", system);
                    response.FailedSystems.Add(system);
                    response.SystemAcks[system] = $"FAILED: {ex.Message}";
                }
            }

            response.UllAnchorHash = await GenerateAnchorHashAsync(request, ct);

            response.Success = response.FailedSystems.Count == 0;

            _logger.LogInformation("ULL broadcast completed: {Success}/{Total} systems", 
                targetSystems.Count - response.FailedSystems.Count, targetSystems.Count);

            return await Task.FromResult(response);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "ULL broadcast failed for KoreId: {KoreId}", request.KoreId);
            return new ULLBroadcastResponse
            {
                CorrelationId = request.CorrelationId,
                Success = false
            };
        }
    }

    private async Task<string> GenerateAnchorHashAsync(ULLBroadcastRequest request, CancellationToken ct)
    {
        _logger.LogInformation("Generating ULL anchor hash for KoreId: {KoreId} via blockchain service", request.KoreId);
        
        var blockchainEndpoint = _configuration["Blockchain:AnchorEndpoint"] 
            ?? Environment.GetEnvironmentVariable("BLOCKCHAIN_ANCHOR_ENDPOINT") 
            ?? "https://api.korenet.cloud/api/v1/blockchain";
        var blockchainApiKey = _configuration["Blockchain:ApiKey"] 
            ?? Environment.GetEnvironmentVariable("BLOCKCHAIN_API_KEY") 
            ?? "";
        
        using var client = new HttpClient() /* V4-AUDIT: migrate to IHttpClientFactory */;
        if (!string.IsNullOrEmpty(blockchainApiKey))
        {
            client.DefaultRequestHeaders.Add("Authorization", $"Bearer {blockchainApiKey}");
        }
        
        // Add LICK authentication headers
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var lickSecret = _configuration["Lick:HmacSecret"] 
            ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") 
            ?? "";
        
        if (!string.IsNullOrEmpty(lickSecret))
        {
            var payload = JsonSerializer.Serialize(new { request.KoreId, request.EventType, timestamp });
            using var hmac = new System.Security.Cryptography.HMACSHA256(Encoding.UTF8.GetBytes(lickSecret));
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload + timestamp));
            var signature = Convert.ToHexString(hash).ToLowerInvariant();
            
            client.DefaultRequestHeaders.Add("x-lick-ts", timestamp.ToString());
            client.DefaultRequestHeaders.Add("x-lick-sig", signature);
        }
        
        var anchorPayload = new
        {
            kore_id = request.KoreId,
            event_type = request.EventType,
            event_data = request.EventData,
            timestamp = request.Timestamp,
            correlation_id = request.CorrelationId,
            anchor_type = "ULL_BROADCAST"
        };
        
        var response = await client.PostAsJsonAsync($"{blockchainEndpoint}/anchor", anchorPayload, ct);
        response.EnsureSuccessStatusCode();
        
        var result = await response.Content.ReadFromJsonAsync<AnchorResponse>(cancellationToken: ct);
        
        _logger.LogInformation("ULL anchor hash generated: {AnchorHash} for KoreId: {KoreId}", 
            result?.AnchorHash, request.KoreId);
        
        return result?.AnchorHash ?? throw new InvalidOperationException("Failed to get anchor hash from blockchain service"); // Production: operation guard
    }
    
    private class AnchorResponse
    {
        public string AnchorHash { get; set; } = string.Empty;
        public long BlockNumber { get; set; }
        public DateTime Timestamp { get; set; }
    }
}

public interface IConnectionFactory
{
    IConnection CreateConnection();
}

public interface IConnection : IDisposable
{
    IModel CreateModel();
}

public interface IModel : IDisposable
{
    void ExchangeDeclare(string exchange, string type, bool durable);
    void BasicPublish(string exchange, string routingKey, object? basicProperties, byte[] body);
}

public static class ExchangeType
{
    public const string Fanout = "fanout";
}
