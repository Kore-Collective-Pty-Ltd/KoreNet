using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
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
    [Route("api/v1/callbacks")]
    [Authorize]
    public class CallbacksController : ControllerBase
    {
        private readonly IEventPublisher _eventPublisher;
        private readonly ILogger<CallbacksController> _logger;

        public CallbacksController(IEventPublisher eventPublisher, ILogger<CallbacksController> logger)
        {
            _eventPublisher = eventPublisher;
            _logger = logger;
        }
        /// <summary>
        /// Inbound EventHub consumer callback endpoint.
        /// </summary>
        [HttpPost("events")]
        public async Task<IActionResult> HandleEventCallback(
            [FromHeader(Name = "X-KoreNet-AgentId")] string agentId,
            [FromHeader(Name = "X-KoreNet-Topic")]   string topic,
            [FromBody] JsonElement body,
            CancellationToken ct = default)
        {
            var correlationId = body.TryGetProperty("correlationId", out var cid)
                ? cid.GetString() ?? Guid.NewGuid().ToString()
                : Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();

            if (string.IsNullOrEmpty(agentId))
                return BadRequest(new { correlationId, error = "X-KoreNet-AgentId header is required" });

            if (string.IsNullOrEmpty(topic))
                return BadRequest(new { correlationId, error = "X-KoreNet-Topic header is required" });

            _logger.LogInformation("{CorrelationId} handleEventCallback agentId={AgentId} topic={Topic}", correlationId, agentId, topic);

            try
            {
                // Acknowledge receipt and re-publish with agent routing metadata
                var processedEnvelope = new
                {
                    correlationId,
                    causationId  = body.TryGetProperty("causationId", out var caus) ? caus.GetString() : correlationId,
                    agentId,
                    topic,
                    receivedAt   = DateTime.UtcNow,
                    eventType    = body.TryGetProperty("eventType", out var et) ? et.GetString() : "unknown",
                    payload      = body,
                    status       = "callback-received"
                };

                // Publish ack to the agent's domain topic so other agents can observe delivery
                var ackTopic = $"{topic}-ack";
                await _eventPublisher.PublishAsync(ackTopic, processedEnvelope, ct);

                return Ok(new
                {
                    correlationId,
                    agentId,
                    topic,
                    status    = "processed",
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} handleEventCallback failed agentId={AgentId} topic={Topic}", correlationId, agentId, topic);

                await _eventPublisher.PublishAsync("korenet-infrastructure-errors", new
                {
                    correlationId,
                    severity  = "HIGH",
                    source    = "callbacks-controller",
                    timestamp = DateTime.UtcNow,
                    error     = new { code = "UNHANDLED_EXCEPTION", message = ex.Message, category = "infrastructure" }
                }, ct);

                return StatusCode(500, new { correlationId, error = "Callback processing failed. ErrorEvent published." });
            }
        }
    }
}
