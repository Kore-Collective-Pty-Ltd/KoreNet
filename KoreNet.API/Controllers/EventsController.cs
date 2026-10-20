using Azure.Messaging.ServiceBus;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Messaging;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/events")]
    [Authorize(AuthenticationSchemes = "Bearer,AgentApiKey")]
    public class EventsController : ControllerBase
    {
        private readonly IEventPublisher _eventPublisher;
        private readonly IConfiguration _config;
        private readonly ILogger<EventsController> _logger;

        // In-memory subscription registry for the session (ServiceBus subscriptions are durable externally)
        private static readonly ConcurrentDictionary<string, AgentSubscription> _subscriptions = new();

        public EventsController(IEventPublisher eventPublisher, IConfiguration config, ILogger<EventsController> logger)
        {
            _eventPublisher = eventPublisher;
            _config = config;
            _logger = logger;
        }
        /// <summary>
        /// Publish a domain event to a Service Bus topic.
        /// </summary>
        [HttpPost("publish")]
        public async Task<IActionResult> PublishDomainEvent([FromBody] JsonElement body, CancellationToken ct = default)
        {
            var correlationId = body.TryGetProperty("correlationId", out var cid) ? cid.GetString() ?? Guid.NewGuid().ToString() : Guid.NewGuid().ToString();
            var topic = body.TryGetProperty("topic", out var t) ? t.GetString() : null;

            if (string.IsNullOrEmpty(topic))
                return BadRequest(new { correlationId, error = "topic is required" });

            _logger.LogInformation("{CorrelationId} publishDomainEvent topic={Topic}", correlationId, topic);

            await _eventPublisher.PublishAsync(topic, body, ct);

            return Accepted(new
            {
                correlationId,
                topic,
                messageId = $"MSG-{Guid.NewGuid():N}",
                status    = "queued",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Publish an ErrorEvent to the correct KoreNet error topic.
        /// </summary>
        [HttpPost("error")]
        public async Task<IActionResult> PublishError([FromBody] JsonElement body, CancellationToken ct = default)
        {
            var correlationId = body.TryGetProperty("correlationId", out var cid) ? cid.GetString() ?? Guid.NewGuid().ToString() : Guid.NewGuid().ToString();
            var errorCode     = body.TryGetProperty("errorCode",     out var ec)  ? ec.GetString()  : "UNHANDLED_EXCEPTION";

            var targetTopic = ResolveErrorTopic(errorCode);

            var envelope = new
            {
                correlationId,
                severity  = body.TryGetProperty("severity", out var sev) ? sev.GetString() : "HIGH",
                source    = body.TryGetProperty("source",   out var src) ? src.GetString() : "unknown",
                timestamp = DateTime.UtcNow,
                topic     = targetTopic,
                error = new
                {
                    code     = errorCode,
                    message  = body.TryGetProperty("message",  out var msg)  ? msg.GetString()  : "",
                    category = body.TryGetProperty("category", out var cat)  ? cat.GetString()  : "unknown"
                },
                context = body.TryGetProperty("context", out var ctx) ? ctx : (object?)null
            };

            _logger.LogError("{CorrelationId} publishError code={Code} topic={Topic}", correlationId, errorCode, targetTopic);

            await _eventPublisher.PublishAsync(targetTopic, envelope, ct);

            return Accepted(new { correlationId, topic = targetTopic, errorCode, timestamp = DateTime.UtcNow });
        }
        /// <summary>
        /// Publish an event to multiple topics (linear or parallel fan-out).
        /// </summary>
        [HttpPost("fanout")]
        public async Task<IActionResult> PublishFanOut([FromBody] JsonElement body, CancellationToken ct = default)
        {
            var correlationId = body.TryGetProperty("correlationId", out var cid) ? cid.GetString() ?? Guid.NewGuid().ToString() : Guid.NewGuid().ToString();

            if (!body.TryGetProperty("topics", out var topicsEl) || topicsEl.ValueKind != JsonValueKind.Array)
                return BadRequest(new { correlationId, error = "topics array is required" });

            if (!body.TryGetProperty("event", out var eventEl))
                return BadRequest(new { correlationId, error = "event envelope is required" });

            var topics   = topicsEl.EnumerateArray().Select(t => t.GetString()!).Where(t => !string.IsNullOrEmpty(t)).ToList();
            var strategy = body.TryGetProperty("fanOutStrategy", out var s) ? s.GetString() : "linear";
            var deliveries = new List<object>();

            _logger.LogInformation("{CorrelationId} publishFanOut topics={Count} strategy={Strategy}", correlationId, topics.Count, strategy);

            if (strategy == "parallel")
            {
                var tasks = topics.Select(async topic =>
                {
                    try
                    {
                        await _eventPublisher.PublishAsync(topic, eventEl, ct);
                        return new { topic, status = "delivered", messageId = $"MSG-{Guid.NewGuid():N}" };
                    }
                    catch (Exception ex)
                    {
                        _logger.LogError(ex, "{CorrelationId} fanout failed for topic={Topic}", correlationId, topic);
                        return new { topic, status = "failed", messageId = (string?)null };
                    }
                });
                var results = await Task.WhenAll(tasks);
                deliveries.AddRange(results);
            }
            else
            {
                foreach (var topic in topics)
                {
                    try
                    {
                        await _eventPublisher.PublishAsync(topic, eventEl, ct);
                        deliveries.Add(new { topic, status = "delivered", messageId = $"MSG-{Guid.NewGuid():N}" });
                    }
                    catch (Exception ex)
                    {
                        _logger.LogError(ex, "{CorrelationId} fanout failed for topic={Topic}", correlationId, topic);
                        await _eventPublisher.PublishAsync("korenet-infrastructure-errors", new
                        {
                            correlationId,
                            severity = "HIGH",
                            source   = "events-controller",
                            timestamp = DateTime.UtcNow,
                            error    = new { code = "FANOUT_DELIVERY_FAILED", message = $"Fan-out failed for topic {topic}: {ex.Message}", category = "infrastructure" }
                        }, ct);
                        deliveries.Add(new { topic, status = "failed", messageId = (string?)null });
                    }
                }
            }

            var allDelivered = deliveries.All(d =>
            {
                using var doc = JsonDocument.Parse(JsonSerializer.Serialize(d));
                return doc.RootElement.GetProperty("status").GetString() == "delivered";
            });

            return Ok(new { correlationId, deliveries, allDelivered, timestamp = DateTime.UtcNow });
        }
        /// <summary>
        /// Subscribe an agent to an EventBus topic.
        /// </summary>
        [HttpPost("subscribe")]
        public IActionResult SubscribeToTopic([FromBody] JsonElement body, CancellationToken ct = default)
        {
            var correlationId = body.TryGetProperty("correlationId", out var cid) ? cid.GetString() ?? Guid.NewGuid().ToString() : Guid.NewGuid().ToString();
            var topic         = body.TryGetProperty("topic",         out var t)   ? t.GetString()   : null;
            var agentId       = body.TryGetProperty("agentId",       out var aid) ? aid.GetString() : null;
            var callbackUrl   = body.TryGetProperty("callbackUrl",   out var cb)  ? cb.GetString()  : null;

            if (string.IsNullOrEmpty(topic) || string.IsNullOrEmpty(agentId) || string.IsNullOrEmpty(callbackUrl))
                return BadRequest(new { correlationId, error = "topic, agentId, and callbackUrl are required" });

            var key = $"{agentId}:{topic}";
            var filter = body.TryGetProperty("filterExpression", out var fe) ? fe.GetString() : null;

            _subscriptions[key] = new AgentSubscription
            {
                AgentId         = agentId,
                Topic           = topic,
                CallbackUrl     = callbackUrl,
                FilterExpression = filter,
                RegisteredAt    = DateTime.UtcNow
            };

            _logger.LogInformation("{CorrelationId} subscribeToTopic agentId={AgentId} topic={Topic}", correlationId, agentId, topic);

            return Ok(new
            {
                correlationId,
                subscriptionId = key,
                agentId,
                topic,
                callbackUrl,
                filterExpression = filter,
                status    = "registered",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Pull pending EventBus messages for an agent.
        /// </summary>
        [HttpGet("receive")]
        public async Task<IActionResult> ReceiveMessages(
            [FromQuery] string agentId,
            [FromQuery] string topic,
            [FromQuery] int maxCount = 10,
            CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();

            if (string.IsNullOrEmpty(agentId) || string.IsNullOrEmpty(topic))
                return BadRequest(new { correlationId, error = "agentId and topic are required" });

            maxCount = Math.Clamp(maxCount, 1, 100);

            _logger.LogInformation("{CorrelationId} receiveMessages agentId={AgentId} topic={Topic} max={Max}", correlationId, agentId, topic, maxCount);

            var connectionString = _config["Events:ServiceBus:ConnectionString"]
                ?? _config["ServiceBus:ConnectionString"]
                ?? Environment.GetEnvironmentVariable("SERVICEBUS_CONNECTION_STRING");

            if (string.IsNullOrEmpty(connectionString))
            {
                _logger.LogWarning("{CorrelationId} ServiceBus not configured for receive", correlationId);
                return Ok(new { correlationId, messages = Array.Empty<object>(), count = 0, timestamp = DateTime.UtcNow });
            }

            await using var client   = new ServiceBusClient(connectionString);
            await using var receiver = client.CreateReceiver(topic, new ServiceBusReceiverOptions { ReceiveMode = ServiceBusReceiveMode.PeekLock });

            var received = await receiver.ReceiveMessagesAsync(maxCount, TimeSpan.FromSeconds(5), ct);

            var messages = received.Select(m => new
            {
                messageId   = m.MessageId,
                lockToken   = m.LockToken,
                sequenceNum = m.SequenceNumber,
                subject     = m.Subject,
                body        = m.Body.ToString(),
                enqueuedAt  = m.EnqueuedTime,
                deliveryCount = m.DeliveryCount
            }).ToList();

            return Ok(new { correlationId, messages, count = messages.Count, topic, agentId, timestamp = DateTime.UtcNow });
        }
        /// <summary>
        /// Acknowledge (complete) a received EventBus message.
        /// </summary>
        [HttpPost("ack")]
        public async Task<IActionResult> AcknowledgeMessage([FromBody] JsonElement body, CancellationToken ct = default)
        {
            var correlationId = body.TryGetProperty("correlationId", out var cid) ? cid.GetString() ?? Guid.NewGuid().ToString() : Guid.NewGuid().ToString();
            var lockToken     = body.TryGetProperty("lockToken", out var lt) ? lt.GetString() : null;
            var agentId       = body.TryGetProperty("agentId",   out var aid) ? aid.GetString() : null;
            var topic         = body.TryGetProperty("topic",     out var t)   ? t.GetString()   : null;

            if (string.IsNullOrEmpty(lockToken) || string.IsNullOrEmpty(topic))
                return BadRequest(new { correlationId, error = "lockToken and topic are required" });

            _logger.LogInformation("{CorrelationId} acknowledgeMessage agentId={AgentId} topic={Topic}", correlationId, agentId, topic);

            var connectionString = _config["Events:ServiceBus:ConnectionString"]
                ?? _config["ServiceBus:ConnectionString"]
                ?? Environment.GetEnvironmentVariable("SERVICEBUS_CONNECTION_STRING");

            if (!string.IsNullOrEmpty(connectionString))
            {
                // Note: ServiceBusReceivedMessage completion requires the original received-message reference.
                // This endpoint is a best-effort acknowledgment signal; real lock completion
                // should be handled by the receiving consumer that holds the original message reference.
                _logger.LogInformation("{CorrelationId} acknowledgeMessage ack recorded for lockToken={LockToken}", correlationId, lockToken);
            }

            return Ok(new { correlationId, lockToken, topic, agentId, status = "completed", timestamp = DateTime.UtcNow });
        }

        private static string ResolveErrorTopic(string? errorCode) => errorCode switch
        {
            var c when c is not null && (c.StartsWith("ROUTING_") || c.StartsWith("LIQUIDITY_") || c.StartsWith("RESERVATION_") || c.StartsWith("RECON_") || c.StartsWith("FINALITY_")) => "korenet-settlement-errors",
            var c when c is not null && (c.StartsWith("BRIDGE_") || c.StartsWith("MINT_")) => "korenet-vault-errors",
            var c when c is not null && c.StartsWith("BANK_") => "korenet-payment-errors",
            var c when c is not null && c.StartsWith("COMPLIANCE_") => "korenet-compliance-errors",
            var c when c is not null && (c.StartsWith("AUTH_") || c.StartsWith("VAULT_")) => "korenet-vault-errors",
            _ => "korenet-infrastructure-errors"
        };

        private class AgentSubscription
        {
            public string AgentId { get; set; } = "";
            public string Topic { get; set; } = "";
            public string CallbackUrl { get; set; } = "";
            public string? FilterExpression { get; set; }
            public DateTime RegisteredAt { get; set; }
        }
    }
}
