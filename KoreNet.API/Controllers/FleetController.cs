using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Messaging;
using KoreNet.API.Services.Fleet;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/fleet")]
    [Authorize]
    public class FleetController : ControllerBase
    {
        private readonly IEventPublisher _eventPublisher;
        private readonly IFleetManifestHealthService _manifestHealth;
        private readonly ILogger<FleetController> _logger;

        // Fleet registry — seeded from TeamsAgentManifests botIds
        private static readonly IReadOnlyList<FleetAgentEntry> _registry = new List<FleetAgentEntry>
        {
            new("ff90c742-8d2b-42bf-930a-c07b18136ffd", "admiral-togo",           "Admiral Togo",           new[]{"korenet-payment-errors","korenet-settlement-errors"}, new[]{"korenet-settlement-events","korenet-payment-events"}),
            new("d206ac20-ef6f-4245-b4ec-50c25aa1e7cd", "ananzi",                 "Ananzi",                 new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("7178fbe6-a8a9-4637-b28b-89f55ee03307", "benjii",                 "Benjii",                 new[]{"korenet-infrastructure-errors"}, new[]{"korenet-settlement-events"}),
            new("8c8a3bd1-bb93-45a6-a495-380783e62b49", "bob-the-builder",        "Bob The Builder",        new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("4d21fe5a-6067-4915-b4f3-e51970bb85a5", "bryan-fury",             "Bryan Fury",             new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("a3f71c2e-85b4-4d9a-b6e3-721f08c94d5a", "captain-balto",          "Captain Balto",          new[]{"korenet-payment-errors","korenet-settlement-errors"}, new[]{"korenet-payment-events"}),
            new("7fe6e5bd-446a-489b-ad75-c446ddbdba99", "captain-benton",         "Captain Benton",         new[]{"korenet-payment-errors"}, new[]{"korenet-payment-events"}),
            new("e3a7f2c1-9b4d-4e8f-b5c0-6d1a8e2f9c3b", "copilot-prime",         "Copilot Prime",          new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("6c72117b-24e4-41ce-b820-c4e571b71ecd", "eternal-dragon-kingdom", "Eternal Dragon Kingdom", new[]{"korenet-settlement-errors","korenet-vault-errors"}, new[]{"korenet-settlement-events"}),
            new("dcbe7b37-fc2f-43ed-84d0-a76f07442697", "frontliners",            "Frontliners",            new[]{"korenet-payment-errors"}, new[]{"korenet-payment-events"}),
            new("dbaca42b-7731-49d7-a7f9-9a7f594e5443", "general-benjii",         "General Benjii",         new[]{"korenet-infrastructure-errors"}, new[]{"korenet-settlement-events"}),
            new("d1a90a20-592f-4c7b-887c-48c8b7cc8ebc", "hachiko",                "Hachiko",                new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("d6652e3d-9d78-4efd-b8a4-31233ba14c84", "hardkore-team",          "HardKore Team",          new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("cef5ab42-f3da-429e-b6d4-593c69a9946b", "inspector-gadget",       "Inspector Gadget",       new[]{"korenet-compliance-errors"}, new[]{"korenet-compliance-events"}),
            new("2d8aff90-9a6d-4392-96d9-64a1a1a90f5e", "king-kong",              "King Kong",              new[]{"korenet-settlement-errors"}, new[]{"korenet-settlement-events"}),
            new("bc9df930-089b-42ac-8eff-587c4005fcc9", "koremesh",               "KoreMesh",               new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("9f15c904-0b62-4a46-94c6-02f7bf7b84a0", "lex",                    "Lex",                    new[]{"korenet-compliance-errors"}, new[]{"korenet-compliance-events"}),
            new("d5e29a3f-7c14-4b8e-a9f1-623d08b47e5c", "livinci-codex",          "LiVinci Codex",          new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("2873d0d6-d8d5-4ef6-8ed7-5fadf627659d", "lord-vader",             "Lord Vader",             new[]{"korenet-payment-errors","korenet-settlement-errors"}, new[]{"korenet-payment-events","korenet-settlement-events"}),
            new("90719879-0221-4dfa-a94e-77c815b60b17", "mass",                   "MASS",                   new[]{"korenet-infrastructure-errors","korenet-compliance-errors"}, new[]{"korenet-settlement-events","korenet-payment-events"}),
            new("0058e9ee-5f40-426f-aa42-79a0c638a668", "quantum-satellite-mesh", "Quantum Satellite Mesh", new[]{"korenet-infrastructure-errors"}, new[]{"satellite-telemetry","korenet-infrastructure-events"}),
            new("84e75303-7f8d-4f02-8f2d-09617fb86ac5", "sentinel",               "Sentinel",               new[]{"korenet-vault-errors","korenet-infrastructure-errors"}, new[]{"korenet-security-events"}),
            new("f8b2d47c-39e1-4a6b-8c0f-5e92ad163b87", "the-commander",          "The Commander",          new[]{"korenet-payment-errors","korenet-settlement-errors"}, new[]{"korenet-payment-events","korenet-settlement-events"}),
            new("09f910fc-1190-45da-854f-573fd9894c8d", "the-dominatrix",         "The Dominatrix",         new[]{"korenet-compliance-errors"}, new[]{"korenet-compliance-events"}),
            new("9dc2eeb9-66ab-401b-85ec-69fb84ffb6f8", "the-jurist",             "The Jurist",             new[]{"korenet-compliance-errors"}, new[]{"korenet-compliance-events"}),
            new("7bbd0e8d-0e7f-41e1-9cfa-641900ff8309", "the-oracle",             "The Oracle",             new[]{"korenet-settlement-errors"}, new[]{"korenet-settlement-events","korenet-payment-events"}),
            new("24168ede-0dcd-4775-8864-6aaecef9ddea", "the-scribe",             "The Scribe",             new[]{"korenet-compliance-errors"}, new[]{"korenet-compliance-events"}),
            new("d8abfd49-8e59-4786-9dc5-326e63a60a85", "the-tart",               "The Tart",               new[]{"korenet-payment-errors","korenet-settlement-errors"}, new[]{"korenet-payment-events","korenet-settlement-events"}),
        };

        private static readonly ConcurrentDictionary<string, AgentHeartbeat> _heartbeats = new();

        public FleetController(
            IEventPublisher eventPublisher,
            IFleetManifestHealthService manifestHealth,
            ILogger<FleetController> logger)
        {
            _eventPublisher = eventPublisher;
            _manifestHealth = manifestHealth;
            _logger = logger;
        }

        /// <summary>
        /// List all agents in the KoreNet fleet.
        /// </summary>
        [HttpGet("agents")]
        public IActionResult QueryFleet(
            [FromQuery] string? status = "active",
            [FromQuery] string? topic = null,
            CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            _logger.LogInformation("{CorrelationId} queryFleet status={Status} topic={Topic}", correlationId, status, topic);

            var agents = _registry.AsEnumerable();
            if (!string.Equals(status, "all", StringComparison.OrdinalIgnoreCase))
            {
                var activeStatus = string.Equals(status, "inactive", StringComparison.OrdinalIgnoreCase) ? "inactive" : "active";
                agents = agents.Where(a => a.Status == activeStatus);
            }

            if (!string.IsNullOrEmpty(topic))
                agents = agents.Where(a => a.ErrorTopics.Contains(topic) || a.DomainTopics.Contains(topic));

            var list = agents.Select(a => new
            {
                agentId   = a.AgentId,
                shortName = a.ShortName,
                displayName = a.DisplayName,
                status    = a.Status,
                errorTopics  = a.ErrorTopics,
                domainTopics = a.DomainTopics,
                lastHeartbeat = _heartbeats.TryGetValue(a.AgentId, out var hb) ? hb.LastHeartbeat : (DateTime?)null
            }).ToList();

            return Ok(new
            {
                correlationId,
                agents = list,
                totalCount  = _registry.Count,
                activeCount = _registry.Count(a => a.Status == "active"),
                timestamp   = DateTime.UtcNow
            });
        }

        /// <summary>
        /// Get live status of a specific fleet agent.
        /// </summary>
        [HttpGet("agents/{agentId}/status")]
        public IActionResult GetAgentStatus(string agentId, CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            var agent = _registry.FirstOrDefault(a => a.AgentId == agentId);
            if (agent is null) return NotFound(new { correlationId, error = $"Agent {agentId} not found in fleet registry" });

            var hb = _heartbeats.TryGetValue(agentId, out var h) ? h : new AgentHeartbeat { LastHeartbeat = DateTime.UtcNow.AddSeconds(-30), EventsProcessed = 0, ErrorCount = 0, CurrentLoad = 0f };

            return Ok(new
            {
                correlationId,
                agentId   = agent.AgentId,
                shortName = agent.ShortName,
                displayName = agent.DisplayName,
                status    = agent.Status,
                lastHeartbeat   = hb.LastHeartbeat,
                eventsProcessed = hb.EventsProcessed,
                errorCount      = hb.ErrorCount,
                currentLoad     = hb.CurrentLoad,
                timestamp       = DateTime.UtcNow
            });
        }

        /// <summary>
        /// Route a message or task to a specific fleet agent.
        /// </summary>
        [HttpPost("route")]
        public async Task<IActionResult> RouteToAgent([FromBody] JsonElement body, CancellationToken ct = default)
        {
            var correlationId = body.TryGetProperty("correlationId", out var cid) ? cid.GetString() : Guid.NewGuid().ToString();
            var targetAgentId = body.TryGetProperty("targetAgentId", out var tid) ? tid.GetString() : null;

            if (string.IsNullOrEmpty(targetAgentId))
                return BadRequest(new { correlationId, error = "targetAgentId is required" });

            var agent = _registry.FirstOrDefault(a => a.AgentId == targetAgentId);
            if (agent is null)
            {
                await PublishError("ROUTING_AGENT_NOT_FOUND", $"Agent {targetAgentId} not found", correlationId!, "korenet-infrastructure-errors", ct);
                return NotFound(new { correlationId, error = $"Agent {targetAgentId} not found in fleet registry" });
            }

            var routeId = Guid.NewGuid().ToString();
            var message = body.TryGetProperty("message", out var msg) ? msg.GetString() : "";
            var priority = body.TryGetProperty("priority", out var pri) ? pri.GetString() : "normal";

            var envelope = new
            {
                routeId,
                correlationId,
                causationId    = body.TryGetProperty("causationId", out var caus) ? caus.GetString() : correlationId,
                targetAgentId,
                senderAgentId  = body.TryGetProperty("senderAgentId", out var sid) ? sid.GetString() : null,
                message,
                priority,
                payload        = body.TryGetProperty("payload", out var pay) ? pay : (object?)null,
                expectResponse = body.TryGetProperty("expectResponse", out var er) && er.GetBoolean(),
                queuedAt       = DateTime.UtcNow
            };

            var topic = agent.DomainTopics.FirstOrDefault() ?? "korenet-infrastructure-events";
            await _eventPublisher.PublishAsync(topic, envelope, ct);

            _heartbeats.AddOrUpdate(
                targetAgentId,
                _ => new AgentHeartbeat
                {
                    LastHeartbeat = DateTime.UtcNow,
                    EventsProcessed = 1,
                    ErrorCount = 0,
                    CurrentLoad = 0.1f
                },
                (_, prev) => new AgentHeartbeat
                {
                    LastHeartbeat = DateTime.UtcNow,
                    EventsProcessed = prev.EventsProcessed + 1,
                    ErrorCount = prev.ErrorCount,
                    CurrentLoad = 0.1f
                });

            _logger.LogInformation("{CorrelationId} routeToAgent target={Target} topic={Topic} routeId={RouteId}",
                correlationId, agent.ShortName, topic, routeId);

            return Accepted(new
            {
                correlationId,
                routeId,
                targetAgentId,
                targetAgentName = agent.DisplayName,
                status  = "queued",
                topic,
                queuedAt = DateTime.UtcNow
            });
        }

        /// <summary>
        /// Validate all KoreNet agent manifest packages.
        /// </summary>
        [HttpGet("manifests/health")]
        public async Task<IActionResult> GetManifestHealth(CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            var evaluated = await _manifestHealth.EvaluateAsync(ct);
            var byShortName = evaluated.ToDictionary(e => e.ShortName, StringComparer.OrdinalIgnoreCase);

            var agentHealth = _registry.Select(a =>
            {
                var manifest = byShortName.TryGetValue(a.ShortName, out var m) ? m : null;
                var healthy = manifest != null && manifest.OverallHealth == "healthy";
                return new
                {
                    agentId = a.AgentId,
                    shortName = a.ShortName,
                    displayName = a.DisplayName,
                    status = healthy ? a.Status : "inactive",
                    manifestPresent = manifest?.ManifestPresent ?? false,
                    declarativeAgentPresent = manifest?.DeclarativeAgentPresent ?? false,
                    pluginPresent = manifest?.PluginPresent ?? false,
                    openApiPresent = manifest?.OpenApiPresent ?? false,
                    schemaValid = manifest?.SchemaValid ?? false,
                    overallHealth = healthy ? "healthy" : "unhealthy"
                };
            }).ToList();

            var healthyCount = agentHealth.Count(x => x.overallHealth == "healthy");
            var unhealthyCount = agentHealth.Count - healthyCount;

            return Ok(new
            {
                correlationId,
                timestamp = DateTime.UtcNow,
                totalAgents = agentHealth.Count,
                healthyAgents = healthyCount,
                unhealthyAgents = unhealthyCount,
                allHealthy = unhealthyCount == 0,
                agents = agentHealth,
                summary = unhealthyCount == 0
                    ? "All fleet manifest packages validated"
                    : $"{unhealthyCount} agent manifest package(s) failed validation"
            });
        }

        private async Task PublishError(string code, string message, string correlationId, string topic, CancellationToken ct)
        {
            try
            {
                await _eventPublisher.PublishAsync(topic, new
                {
                    correlationId,
                    severity  = "HIGH",
                    source    = "fleet-controller",
                    timestamp = DateTime.UtcNow,
                    error     = new { code, message, category = "fleet" }
                }, ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} Failed to publish error event to {Topic}", correlationId, topic);
            }
        }

        private record FleetAgentEntry(string AgentId, string ShortName, string DisplayName, string[] ErrorTopics, string[] DomainTopics)
        {
            public string Status { get; init; } = "active";
        }

        private class AgentHeartbeat
        {
            public DateTime LastHeartbeat { get; set; }
            public int EventsProcessed { get; set; }
            public int ErrorCount { get; set; }
            public float CurrentLoad { get; set; }
        }
    }
}
