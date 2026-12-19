using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Azure.Messaging.ServiceBus;
using Common.Fabric.Messaging;
using StackExchange.Redis;
using Grpc.Net.Client;

namespace Common.Fabric.Services
{
    /// <summary>
    /// KoreOmni Orchestration Client - Migrated from RabbitMQ to Azure Service Bus
    /// </summary>
    public class KoreOmniOrchestrationClient : IKoreOmniOrchestrationClient
    {
        private readonly ILogger<KoreOmniOrchestrationClient> _logger;
        private readonly IConnectionMultiplexer? _redis;
        private readonly ServiceBusClient? _serviceBusClient;
        private readonly string _grpcEndpoint;

        public KoreOmniOrchestrationClient(
            ILogger<KoreOmniOrchestrationClient> logger,
            IConnectionMultiplexer? redis = null,
            ServiceBusClient? serviceBusClient = null,
            string? grpcEndpoint = null)
        {
            _logger = logger;
            _redis = redis;
            _serviceBusClient = serviceBusClient;
            _grpcEndpoint = grpcEndpoint ?? "https://fabric.korenet.cloud:443";
        }

        public async Task PublishEventAsync(KoreOmniEvent omniEvent, CancellationToken ct = default)
        {
            _logger.LogInformation(
                "Publishing KoreOmni event: {EventId} for {ServiceName}/{OperationType} with status {Status}",
                omniEvent.EventId, omniEvent.ServiceName, omniEvent.OperationType, omniEvent.Status);

            var tasks = new List<Task>();

            // Primary: Azure Service Bus
            if (_serviceBusClient != null)
            {
                tasks.Add(PublishToServiceBusAsync(omniEvent, ct));
            }

            // Secondary: Redis
            if (_redis != null && _redis.IsConnected)
            {
                tasks.Add(PublishToRedisAsync(omniEvent, ct));
            }

            // Tertiary: gRPC
            tasks.Add(PublishViaGrpcAsync(omniEvent, ct));

            try
            {
                await Task.WhenAll(tasks);
                _logger.LogDebug("Successfully published KoreOmni event {EventId} to all channels", omniEvent.EventId);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to publish KoreOmni event {EventId} to some channels", omniEvent.EventId);
            }
        }

        public async Task<List<KoreOmniEvent>> QueryEventsAsync(KoreOmniEventQuery query, CancellationToken ct = default)
        {
            _logger.LogInformation("Querying KoreOmni events with filters: KoreId={KoreId}, Service={Service}, Operation={Operation}",
                query.KoreId, query.ServiceName, query.OperationType);

            if (_redis != null && _redis.IsConnected)
            {
                return await QueryFromRedisAsync(query, ct);
            }

            return new List<KoreOmniEvent>(); // Production: empty list return
        }

        public async Task<KoreOmniHealthStatus> GetSystemHealthAsync(CancellationToken ct = default)
        {
            _logger.LogDebug("Retrieving system health status");

            var healthStatus = new KoreOmniHealthStatus
            {
                CheckedAt = DateTime.UtcNow
            };

            if (_redis != null && _redis.IsConnected)
            {
                var db = _redis.GetDatabase();
                var keys = await GetHealthKeysAsync(db, ct);

                foreach (var key in keys)
                {
                    var healthJson = await db.StringGetAsync(key);
                    if (!healthJson.IsNullOrEmpty)
                    {
                        try
                        {
                            var serviceHealth = JsonSerializer.Deserialize<ServiceHealth>(healthJson.ToString());
                            if (serviceHealth != null)
                            {
                                healthStatus.Services[serviceHealth.ServiceName] = serviceHealth;
                            }
                        }
                        catch (Exception ex)
                        {
                            _logger.LogWarning(ex, "Failed to deserialize health data for key {Key}", key);
                        }
                    }
                }
            }

            healthStatus.TotalServices = healthStatus.Services.Count;
            healthStatus.HealthyServices = healthStatus.Services.Count(s => s.Value.Status == "HEALTHY");
            healthStatus.DegradedServices = healthStatus.Services.Count(s => s.Value.Status == "DEGRADED");
            healthStatus.UnhealthyServices = healthStatus.Services.Count(s => s.Value.Status == "UNHEALTHY");

            healthStatus.OverallStatus = healthStatus.UnhealthyServices > 0 ? "UNHEALTHY" :
                                        healthStatus.DegradedServices > 0 ? "DEGRADED" : "HEALTHY";

            return healthStatus;
        }

        private async Task PublishToServiceBusAsync(KoreOmniEvent omniEvent, CancellationToken ct)
        {
            try
            {
                if (_serviceBusClient == null) return;

                var topicName = $"korenet-omniversal-{omniEvent.ServiceName}".ToLowerInvariant();
                await using var sender = _serviceBusClient.CreateSender(topicName);

                var messageBody = JsonSerializer.Serialize(omniEvent);
                var message = new ServiceBusMessage(messageBody)
                {
                    ContentType = "application/json",
                    MessageId = omniEvent.EventId,
                    CorrelationId = omniEvent.CorrelationId,
                    Subject = $"omniversal.{omniEvent.ServiceName}.{omniEvent.OperationType}"
                };

                message.ApplicationProperties["ServiceName"] = omniEvent.ServiceName;
                message.ApplicationProperties["OperationType"] = omniEvent.OperationType;
                message.ApplicationProperties["Status"] = omniEvent.Status;

                EventEnvelopeStamping.Apply(message, omniEvent, "service:koreomni-orchestration");
                await sender.SendMessageAsync(message, ct);
                _logger.LogDebug("Published event {EventId} to Azure Service Bus topic {TopicName}", omniEvent.EventId, topicName);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to publish to Azure Service Bus");
                throw;
            }
        }

        private async Task PublishToRedisAsync(KoreOmniEvent omniEvent, CancellationToken ct)
        {
            try
            {
                if (_redis == null) return;

                var db = _redis.GetDatabase();
                var eventJson = JsonSerializer.Serialize(omniEvent);

                var tasks = new List<Task>
                {
                    db.StringSetAsync($"omniversal:event:{omniEvent.EventId}", eventJson, TimeSpan.FromHours(24)),
                    db.ListLeftPushAsync($"omniversal:events:{omniEvent.ServiceName}", eventJson),
                    db.ListTrimAsync($"omniversal:events:{omniEvent.ServiceName}", 0, 999)
                };

                if (!string.IsNullOrEmpty(omniEvent.KoreId))
                {
                    tasks.Add(db.ListLeftPushAsync($"omniversal:events:koreid:{omniEvent.KoreId}", eventJson));
                    tasks.Add(db.ListTrimAsync($"omniversal:events:koreid:{omniEvent.KoreId}", 0, 99));
                }

                await Task.WhenAll(tasks);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to publish to Redis");
                throw;
            }
        }

        private async Task PublishViaGrpcAsync(KoreOmniEvent omniEvent, CancellationToken ct)
        {
            try
            {
                _logger.LogDebug("Publishing event {EventId} via gRPC to {Endpoint}", omniEvent.EventId, _grpcEndpoint);
                
                using var channel = GrpcChannel.ForAddress(_grpcEndpoint, new GrpcChannelOptions
                {
                    HttpHandler = new System.Net.Http.SocketsHttpHandler
                    {
                        EnableMultipleHttp2Connections = true,
                        KeepAlivePingDelay = TimeSpan.FromSeconds(60),
                        KeepAlivePingTimeout = TimeSpan.FromSeconds(30)
                    }
                });

                using var httpClient = new System.Net.Http.HttpClient();
                var payload = new
                {
                    event_id = omniEvent.EventId,
                    service_name = omniEvent.ServiceName,
                    operation_type = omniEvent.OperationType,
                    status = omniEvent.Status,
                    kore_id = omniEvent.KoreId,
                    correlation_id = omniEvent.CorrelationId,
                    timestamp = omniEvent.Timestamp.ToString("O"),
                    context = omniEvent.Context,
                    metadata = omniEvent.Metadata
                };

                var json = JsonSerializer.Serialize(payload);
                var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
                
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
                var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
                
                if (!string.IsNullOrEmpty(lickKey))
                {
                    var canonical = json + "\n" + timestamp;
                    using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey));
                    var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(canonical));
                    var signature = BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();
                    
                    content.Headers.Add("x-lick-ts", timestamp);
                    content.Headers.Add("x-lick-sig", signature);
                }

                var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") 
                    ?? "https://api.korenet.cloud/api/v1/fabric";
                
                var response = await httpClient.PostAsync($"{fabricEndpoint}/omniversal/publish", content, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    _logger.LogDebug("Successfully published event {EventId} via Fabric.Data API", omniEvent.EventId);
                }
                else
                {
                    var errorContent = await response.Content.ReadAsStringAsync(ct);
                    _logger.LogWarning("Fabric.Data API returned {StatusCode} for event {EventId}: {Error}", 
                        response.StatusCode, omniEvent.EventId, errorContent);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to publish via gRPC/Fabric.Data API");
            }
        }

        private async Task<List<KoreOmniEvent>> QueryFromRedisAsync(KoreOmniEventQuery query, CancellationToken ct)
        {
            try
            {
                if (_redis == null) return new List<KoreOmniEvent>(); // Production: empty list return

                var db = _redis.GetDatabase();
                var events = new List<KoreOmniEvent>();

                string listKey;
                if (!string.IsNullOrEmpty(query.KoreId))
                {
                    listKey = $"omniversal:events:koreid:{query.KoreId}";
                }
                else if (!string.IsNullOrEmpty(query.ServiceName))
                {
                    listKey = $"omniversal:events:{query.ServiceName}";
                }
                else
                {
                    return events;
                }

                var eventJsonList = await db.ListRangeAsync(listKey, 0, query.Limit - 1);

                foreach (var eventJson in eventJsonList)
                {
                    if (!eventJson.IsNullOrEmpty)
                    {
                        try
                        {
                            var omniEvent = JsonSerializer.Deserialize<KoreOmniEvent>(eventJson.ToString());
                            if (omniEvent != null)
                            {
                                if (string.IsNullOrEmpty(query.Status) || omniEvent.Status == query.Status)
                                {
                                    if (string.IsNullOrEmpty(query.OperationType) || omniEvent.OperationType == query.OperationType)
                                    {
                                        events.Add(omniEvent);
                                    }
                                }
                            }
                        }
                        catch (Exception ex)
                        {
                            _logger.LogWarning(ex, "Failed to deserialize event from Redis");
                        }
                    }
                }

                return events;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to query from Redis");
                return new List<KoreOmniEvent>(); // Production: empty list return
            }
        }

        private async Task<List<RedisKey>> GetHealthKeysAsync(IDatabase db, CancellationToken ct)
        {
            var keys = new List<RedisKey>();
            
            try
            {
                var server = _redis?.GetServer(_redis.GetEndPoints().First());
                if (server != null)
                {
                    await foreach (var key in server.KeysAsync(pattern: "omniversal:health:*"))
                    {
                        keys.Add(key);
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to retrieve health keys from Redis");
            }

            return keys;
        }
    }
}
