using Fabric.Data.Protos.Omniversal;
using Azure.Messaging.ServiceBus;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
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

            var targetSystems = request.TargetSystems.Count > 0 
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

            response.UllAnchorHash = GenerateAnchorHash(request);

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

    private string GenerateAnchorHash(ULLBroadcastRequest request)
    {
        _logger.LogError("PRODUCTION: GenerateAnchorHash requires real blockchain anchoring");
        throw new InvalidOperationException($"ULL anchor hash generation requires real blockchain anchoring integration. No local SHA256 hash generation allowed in production. KoreId: {request.KoreId}");
    }
}
