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
    private readonly ServiceBusClient _serviceBusClient;
    private readonly IConfiguration _configuration;
    private readonly ILogger<ULLIntegrationService> _logger;

    public ULLIntegrationService(
        ServiceBusClient serviceBusClient,
        IConfiguration configuration,
        ILogger<ULLIntegrationService> logger)
    {
        _serviceBusClient = serviceBusClient;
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

            foreach (var system in targetSystems)
            {
                try
                {
                    var topicName = $"ull.{system.ToLower()}";
                    var sender = _serviceBusClient.CreateSender(topicName);
                    await using var senderDispose = sender;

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
                    var serviceBusMessage = new ServiceBusMessage(body);
                    global::Common.Fabric.Messaging.EventEnvelopeStamping.Apply(serviceBusMessage, message, "service:kore-orchestrator-module"); // PUB-05
                    await sender.SendMessageAsync(serviceBusMessage, ct);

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
            throw;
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
