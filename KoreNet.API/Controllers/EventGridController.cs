using Azure;
using Azure.Messaging.EventGrid;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Messaging;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/eventgrid")]
    public class EventGridController : ControllerBase
    {
        private readonly IEventPublisher _eventPublisher;
        private readonly IConfiguration _config;
        private readonly ILogger<EventGridController> _logger;

        public EventGridController(
            IEventPublisher eventPublisher,
            IConfiguration config,
            ILogger<EventGridController> logger)
        {
            _eventPublisher = eventPublisher;
            _config = config;
            _logger = logger;
        }

        /// <summary>
        /// Publish a domain event to Azure Event Grid.
        /// </summary>
        [HttpPost("publish")]
        [Authorize]
        public async Task<IActionResult> PublishEventGridEvent([FromBody] JsonElement body, CancellationToken ct = default)
        {
            var correlationId = body.TryGetProperty("correlationId", out var cid)
                ? cid.GetString() ?? Guid.NewGuid().ToString()
                : Guid.NewGuid().ToString();

            var eventType = body.TryGetProperty("eventType", out var et) ? et.GetString() : "KoreNet.DomainEvent";
            var subject = body.TryGetProperty("subject", out var sub) ? sub.GetString() : "korenet/fleet/event";
            var agentId = body.TryGetProperty("agentId", out var aid) ? aid.GetString() : null;
            var topic = body.TryGetProperty("topic", out var top) ? top.GetString() : "korenet-infrastructure-events";

            _logger.LogInformation(
                "{CorrelationId} publishEventGridEvent eventType={EventType} agentId={AgentId}",
                correlationId,
                eventType,
                agentId);

            var eventId = $"EG-{Guid.NewGuid():N}";
            var dataVersion = body.TryGetProperty("dataVersion", out var dv) ? dv.GetString() : "1.0";

            var topicEndpoint = _config["EventGrid:TopicEndpoint"]
                ?? _config["AzureEventGrid:TopicEndpoint"]
                ?? Environment.GetEnvironmentVariable("EVENTGRID_TOPIC_ENDPOINT");

            var accessKey = _config["EventGrid:AccessKey"]
                ?? _config["AzureEventGrid:AccessKey"]
                ?? Environment.GetEnvironmentVariable("EVENTGRID_ACCESS_KEY");

            if (!string.IsNullOrWhiteSpace(topicEndpoint) && !string.IsNullOrWhiteSpace(accessKey))
            {
                var client = new EventGridPublisherClient(new Uri(topicEndpoint), new AzureKeyCredential(accessKey));
                var gridEvent = new EventGridEvent(
                    subject ?? "korenet/fleet/event",
                    eventType ?? "KoreNet.DomainEvent",
                    dataVersion ?? "1.0",
                    BinaryData.FromString(body.GetRawText()));

                gridEvent.Id = eventId;
                gridEvent.EventTime = DateTimeOffset.UtcNow;

                await client.SendEventAsync(gridEvent, ct);
            }
            else
            {
                _logger.LogWarning(
                    "{CorrelationId} Event Grid topic not configured; mirroring envelope to Service Bus topic {Topic}",
                    correlationId,
                    topic);

                await _eventPublisher.PublishAsync(topic!, new
                {
                    correlationId,
                    eventId,
                    channel = "eventgrid-mirror",
                    eventType,
                    subject,
                    agentId,
                    payload = body,
                    timestamp = DateTime.UtcNow
                }, ct);
            }

            return Accepted(new
            {
                correlationId,
                eventId,
                eventType,
                subject,
                agentId,
                status = "accepted",
                timestamp = DateTime.UtcNow
            });
        }

        /// <summary>
        /// Receive Azure Event Grid webhook callbacks (including subscription validation).
        /// </summary>
        [HttpPost("callbacks")]
        [AllowAnonymous]
        public async Task<IActionResult> HandleEventGridCallback(
            [FromHeader(Name = "X-KoreNet-AgentId")] string? agentId,
            [FromHeader(Name = "aeg-event-type")] string? aegEventType,
            [FromBody] JsonElement body,
            CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();

            if (string.Equals(aegEventType, "SubscriptionValidation", StringComparison.OrdinalIgnoreCase)
                && body.ValueKind == JsonValueKind.Array
                && body.GetArrayLength() > 0)
            {
                var first = body[0];
                if (first.TryGetProperty("data", out var data) &&
                    data.TryGetProperty("validationCode", out var validationCode))
                {
                    return Ok(new { validationResponse = validationCode.GetString() });
                }
            }

            // Event deliveries: Event Grid cannot send custom headers, so the
            // shared-secret contract is a ?code=/ ?access_key= query parameter
            // on the webhook URL (the documented workaround; same shape Azure
            // Functions uses), with an X-EventGrid-Key / aeg-sas-key header
            // accepted for non-EG callers. Constant-time compare; enforced
            // whenever EVENTGRID_CALLBACK_SECRET / EventGrid:CallbackSecret /
            // Key Vault EVENTGRID-CALLBACK-SECRET is provisioned.
            var callbackSecret = await KoreNet.API.Auth.WebhookSecretResolver.ResolveAsync(
                "EVENTGRID_CALLBACK_SECRET", "EventGrid:CallbackSecret",
                "EVENTGRID-CALLBACK-SECRET", _config, _logger, ct);
            if (!string.IsNullOrWhiteSpace(callbackSecret))
            {
                var presented = Request.Query["code"].FirstOrDefault()
                    ?? Request.Query["access_key"].FirstOrDefault()
                    ?? Request.Headers["X-EventGrid-Key"].FirstOrDefault()
                    ?? Request.Headers["aeg-sas-key"].FirstOrDefault();
                if (!KoreNet.API.Auth.WebhookSecretResolver.FixedTimeEquals(presented, callbackSecret))
                {
                    _logger.LogWarning(
                        "{CorrelationId} Event Grid callback rejected: invalid/missing delivery secret",
                        correlationId);
                    return Unauthorized(new { correlationId, error = "invalid_delivery_secret" });
                }
            }
            else
            {
                // TODO(owner): provision EVENTGRID_CALLBACK_SECRET (query-param
                // shared secret on the subscription's webhook URL) to fail
                // closed on unsigned event deliveries.
                _logger.LogWarning(
                    "{CorrelationId} Event Grid callback accepted WITHOUT delivery-secret check: no EventGrid:CallbackSecret configured",
                    correlationId);
            }

            if (string.IsNullOrWhiteSpace(agentId))
                agentId = Request.Headers["X-KoreNet-AgentId"].FirstOrDefault();

            if (string.IsNullOrWhiteSpace(agentId))
                return BadRequest(new { correlationId, error = "X-KoreNet-AgentId header is required" });

            _logger.LogInformation(
                "{CorrelationId} handleEventGridCallback agentId={AgentId} aegEventType={EventType}",
                correlationId,
                agentId,
                aegEventType);

            try
            {
                var envelope = new
                {
                    correlationId,
                    agentId,
                    aegEventType,
                    receivedAt = DateTime.UtcNow,
                    payload = body,
                    status = "eventgrid-callback-received"
                };

                await _eventPublisher.PublishAsync("korenet-infrastructure-events", envelope, ct);

                return Ok(new
                {
                    correlationId,
                    agentId,
                    status = "processed",
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} handleEventGridCallback failed", correlationId);

                await _eventPublisher.PublishAsync("korenet-infrastructure-errors", new
                {
                    correlationId,
                    severity = "HIGH",
                    source = "eventgrid-controller",
                    timestamp = DateTime.UtcNow,
                    error = new { code = "EVENTGRID_CALLBACK_FAILED", message = ex.Message, category = "infrastructure" }
                }, ct);

                return StatusCode(500, new { correlationId, error = "Event Grid callback processing failed." });
            }
        }
    }
}
