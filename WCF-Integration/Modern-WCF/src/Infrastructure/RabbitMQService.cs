using Azure.Messaging.ServiceBus;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System.Text.Json;

namespace KoreNet.WCF.Infrastructure;

/// <summary>
/// Message-bus publish/health contract (Azure Service Bus topic transport).
/// The interface was referenced across Infrastructure/Services/Program but
/// never declared — declared here so the project compiles.
/// </summary>
public interface IRabbitMQService
{
    Task PublishAsync<T>(string routingKey, T message);
    bool IsConnected();
    Task<bool> HealthCheckAsync();
}

public class RabbitMQService : IRabbitMQService, IAsyncDisposable
{
    private readonly ILogger<RabbitMQService> _logger;
    private readonly IConfiguration _configuration;
    private ServiceBusClient? _client;
    private ServiceBusSender? _sender;
    private readonly string _topicName = "korenet.events";
    
    public RabbitMQService(
        ILogger<RabbitMQService> logger,
        IConfiguration configuration)
    {
        _logger = logger;
        _configuration = configuration;
        InitializeConnection();
    }
    
    private void InitializeConnection()
    {
        var connectionString = _configuration["ServiceBus:ConnectionString"]
            ?? _configuration.GetConnectionString("ServiceBus")
            ?? Environment.GetEnvironmentVariable("SERVICEBUS_CONNECTION_STRING")
            ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: ServiceBus connection string must be configured. Set ServiceBus:ConnectionString, ConnectionStrings:ServiceBus, or SERVICEBUS_CONNECTION_STRING.");
        
        try
        {
            _client = new ServiceBusClient(connectionString, new ServiceBusClientOptions
            {
                TransportType = ServiceBusTransportType.AmqpTcp,
                RetryOptions = new ServiceBusRetryOptions
                {
                    Mode = ServiceBusRetryMode.Exponential,
                    MaxRetries = 5,
                    Delay = TimeSpan.FromSeconds(1),
                    MaxDelay = TimeSpan.FromSeconds(30)
                }
            });
            
            _sender = _client.CreateSender(_topicName);
            
            _logger.LogInformation("Azure Service Bus connection established (migrated from RabbitMQ)");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to initialize Azure Service Bus connection");
        }
    }
    
    public async Task PublishAsync<T>(string routingKey, T message)
    {
        try
        {
            if (_sender == null)
            {
                _logger.LogWarning("Azure Service Bus sender not initialized, attempting reconnection...");
                InitializeConnection();
            }
            
            if (_sender != null)
            {
                var json = JsonSerializer.Serialize(message);
                
                var serviceBusMessage = new ServiceBusMessage(json)
                {
                    Subject = routingKey,
                    ContentType = "application/json",
                    MessageId = Guid.NewGuid().ToString(),
                    ApplicationProperties =
                    {
                        ["RoutingKey"] = routingKey,
                        ["Source"] = "KoreNet.WCF",
                        ["Timestamp"] = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString()
                    }
                };
                
                await _sender.SendMessageAsync(serviceBusMessage);
                
                _logger.LogDebug("Published message to Azure Service Bus with subject {RoutingKey}", routingKey);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error publishing to Azure Service Bus: {RoutingKey}", routingKey);
        }
    }
    
    public bool IsConnected()
    {
        return _client != null && !_client.IsClosed;
    }
    
    public async Task<bool> HealthCheckAsync()
    {
        await Task.CompletedTask;
        return IsConnected();
    }
    
    public async ValueTask DisposeAsync()
    {
        try
        {
            if (_sender != null) await _sender.DisposeAsync();
            if (_client != null) await _client.DisposeAsync();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error disposing Azure Service Bus connection");
        }
    }
}
