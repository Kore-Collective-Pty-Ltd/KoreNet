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
    [Route("api/v1")]
    [Authorize]
    public class OrchestrateController : ControllerBase
    {
        private readonly IEventPublisher _eventPublisher;
        private readonly ILogger<OrchestrateController> _logger;

        public OrchestrateController(IEventPublisher eventPublisher, ILogger<OrchestrateController> logger)
        {
            _eventPublisher = eventPublisher;
            _logger         = logger;
        }
        /// <summary>
        /// Orchestrate a cross-agent operation — dispatches to the correct domain topic.
        /// </summary>
        [HttpPost("orchestrate")]
        public async Task<IActionResult> Orchestrate([FromBody] JsonElement body, CancellationToken ct = default)
        {
            var correlationId  = body.TryGetProperty("correlationId",  out var cid)  ? cid.GetString()  ?? Guid.NewGuid().ToString() : Guid.NewGuid().ToString();
            var operation      = body.TryGetProperty("operation",      out var op)   ? op.GetString()   : null;
            var targetDomain   = body.TryGetProperty("targetDomain",   out var dom)  ? dom.GetString()  : null;
            var agentId        = body.TryGetProperty("agentId",        out var aid)  ? aid.GetString()  : null;
            var tenantId       = body.TryGetProperty("tenantId",       out var ten)  ? ten.GetString()  : null;

            if (string.IsNullOrEmpty(operation))
                return BadRequest(new { correlationId, error = "operation is required" });

            _logger.LogInformation("{CorrelationId} orchestrate operation={Operation} domain={Domain} agentId={AgentId}",
                correlationId, operation, targetDomain, agentId);

            try
            {
                var topic     = ResolveDomainTopic(operation, targetDomain);
                var jobId     = $"JOB-{Guid.NewGuid():N}";
                var startedAt = DateTime.UtcNow;

                var orchestrationEnvelope = new
                {
                    jobId,
                    correlationId,
                    operation,
                    targetDomain,
                    agentId,
                    tenantId,
                    payload     = body.TryGetProperty("payload", out var pay) ? pay : (object?)null,
                    dispatchedTo = topic,
                    startedAt
                };

                await _eventPublisher.PublishAsync(topic, orchestrationEnvelope, ct);

                _logger.LogInformation("{CorrelationId} orchestrate dispatched jobId={JobId} topic={Topic}", correlationId, jobId, topic);

                return Accepted(new
                {
                    correlationId,
                    jobId,
                    operation,
                    dispatchedTo = topic,
                    status   = "dispatched",
                    startedAt
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} orchestrate failed operation={Operation}", correlationId, operation);

                var errorTopic = ResolveErrorTopic(operation, targetDomain);
                await _eventPublisher.PublishAsync(errorTopic, new
                {
                    correlationId,
                    severity  = "HIGH",
                    source    = "orchestrate-controller",
                    timestamp = DateTime.UtcNow,
                    error     = new { code = "UNHANDLED_EXCEPTION", message = ex.Message, category = ResolveDomainCategory(operation, targetDomain) }
                }, ct);

                return StatusCode(500, new { correlationId, error = "Orchestration dispatch failed. Error event published." });
            }
        }

        private static string ResolveDomainTopic(string? operation, string? targetDomain) =>
            (targetDomain ?? operation ?? "")?.ToLowerInvariant() switch
            {
                var d when d.Contains("settlement") || d.Contains("reconcil") || d.Contains("finality") => "korenet-settlement-events",
                var d when d.Contains("payment") || d.Contains("transfer") || d.Contains("bank")       => "korenet-payment-events",
                var d when d.Contains("compliance") || d.Contains("audit") || d.Contains("pci")        => "korenet-compliance-events",
                var d when d.Contains("vault") || d.Contains("bridge") || d.Contains("mint")           => "korenet-vault-events",
                _ => "korenet-infrastructure-events"
            };

        private static string ResolveErrorTopic(string? operation, string? targetDomain) =>
            (targetDomain ?? operation ?? "")?.ToLowerInvariant() switch
            {
                var d when d.Contains("settlement") || d.Contains("reconcil") || d.Contains("finality") => "korenet-settlement-errors",
                var d when d.Contains("payment") || d.Contains("transfer") || d.Contains("bank")       => "korenet-payment-errors",
                var d when d.Contains("compliance") || d.Contains("audit") || d.Contains("pci")        => "korenet-compliance-errors",
                var d when d.Contains("vault") || d.Contains("bridge") || d.Contains("mint")           => "korenet-vault-errors",
                _ => "korenet-infrastructure-errors"
            };

        private static string ResolveDomainCategory(string? operation, string? targetDomain) =>
            (targetDomain ?? operation ?? "")?.ToLowerInvariant() switch
            {
                var d when d.Contains("settlement") => "settlement",
                var d when d.Contains("payment")    => "payment",
                var d when d.Contains("compliance") => "compliance",
                var d when d.Contains("vault")      => "vault",
                _ => "infrastructure"
            };
    }
}
