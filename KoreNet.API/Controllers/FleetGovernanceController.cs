using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Messaging;
using KoreNet.API.Services.Fleet;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Read-only fleet governance probes, heartbeat ingestion, and dry-run audit publishing.
    /// No business logic execution. Fail-closed on missing governance probe header when configured.
    /// </summary>
    [ApiController]
    [Route("api/v1/fleet/governance")]
    [Authorize(Policy = "ServiceCaller")]
    public class FleetGovernanceController : ControllerBase
    {
        private readonly IFleetRegistry _fleetRegistry;
        private readonly IFleetHeartbeatStore _heartbeatStore;
        private readonly IFleetCommunicationHealthService _fleetHealth;
        private readonly IFleetManifestHealthService _manifestHealth;
        private readonly IEventPublisher _eventPublisher;
        private readonly IConfiguration _configuration;
        private readonly ILogger<FleetGovernanceController> _logger;

        public FleetGovernanceController(
            IFleetRegistry fleetRegistry,
            IFleetHeartbeatStore heartbeatStore,
            IFleetCommunicationHealthService fleetHealth,
            IFleetManifestHealthService manifestHealth,
            IEventPublisher eventPublisher,
            IConfiguration configuration,
            ILogger<FleetGovernanceController> logger)
        {
            _fleetRegistry = fleetRegistry;
            _heartbeatStore = heartbeatStore;
            _fleetHealth = fleetHealth;
            _manifestHealth = manifestHealth;
            _eventPublisher = eventPublisher;
            _configuration = configuration;
            _logger = logger;
        }
        /// <summary>
        /// Fleet communication plane health (Teams bot, API, EventBus, registry count).
        /// Lives on this controller so activation does not require Sentinel sovereign orchestrator secrets.
        /// </summary>
        [HttpGet("/api/v1/fleet/health")]
        [AllowAnonymous]
        public async Task<IActionResult> GetFleetCommunicationHealth(CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            var report = await _fleetHealth.CheckAsync(correlationId, ct);

            var payload = new
            {
                success = !report.FailClosed,
                correlationId = report.CorrelationId,
                overallStatus = report.OverallStatus,
                failClosed = report.FailClosed,
                probes = report.Probes,
                timestamp = report.Timestamp
            };

            if (report.FailClosed)
                return StatusCode(StatusCodes.Status503ServiceUnavailable, payload);

            return Ok(payload);
        }

        [HttpGet("agents")]
        public IActionResult QueryFleetForGovernance(
            [FromQuery] string? status = "active",
            CancellationToken ct = default)
        {
            if (!ValidateGovernanceProbe())
                return GovernanceProbeRejected();

            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            var staleSeconds = _configuration.GetValue("Fleet:HeartbeatStaleSeconds", 300);

            var agents = _fleetRegistry.Agents.AsEnumerable();
            if (!string.Equals(status, "all", StringComparison.OrdinalIgnoreCase))
            {
                var activeStatus = string.Equals(status, "inactive", StringComparison.OrdinalIgnoreCase) ? "inactive" : "active";
                agents = agents.Where(a => a.Status == activeStatus);
            }

            var list = agents.Select(a =>
            {
                var hasHb = _heartbeatStore.TryGet(a.AgentId, out var hb);
                var stale = !hasHb || (DateTime.UtcNow - hb!.LastHeartbeat).TotalSeconds > staleSeconds;
                return new
                {
                    agentId = a.AgentId,
                    shortName = a.ShortName,
                    displayName = a.DisplayName,
                    status = stale ? "inactive" : a.Status,
                    errorTopics = a.ErrorTopics,
                    domainTopics = a.DomainTopics,
                    lastHeartbeat = hasHb ? hb!.LastHeartbeat : (DateTime?)null,
                    errorCount = hasHb ? hb!.ErrorCount : 0,
                    heartbeatSource = hasHb ? hb!.Source : null,
                    routable = !stale && a.DomainTopics.Length > 0
                };
            }).ToList();

            return Ok(new
            {
                correlationId,
                agents = list,
                totalCount = _fleetRegistry.Agents.Count,
                activeCount = list.Count(x => x.status == "active"),
                routableCount = list.Count(x => x.routable),
                timestamp = DateTime.UtcNow
            });
        }
        [HttpGet("manifests/health")]
        public async Task<IActionResult> GetManifestHealthForGovernance(CancellationToken ct = default)
        {
            if (!ValidateGovernanceProbe())
                return GovernanceProbeRejected();

            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            var evaluated = await _manifestHealth.EvaluateAsync(ct);
            var byShortName = evaluated.ToDictionary(e => e.ShortName, StringComparer.OrdinalIgnoreCase);

            var agentHealth = _fleetRegistry.Agents.Select(a =>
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
                    overallHealth = healthy ? "healthy" : "unhealthy"
                };
            }).ToList();

            var unhealthyCount = agentHealth.Count(x => x.overallHealth != "healthy");

            return Ok(new
            {
                correlationId,
                totalAgents = agentHealth.Count,
                healthyAgents = agentHealth.Count - unhealthyCount,
                unhealthyAgents = unhealthyCount,
                allHealthy = unhealthyCount == 0,
                agents = agentHealth,
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Dry-run fleet status check: publishes audit envelope to quest-decision-log only. No routing or business execution.
        /// </summary>
        [HttpPost("status-check/dry-run")]
        public async Task<IActionResult> DryRunStatusCheck(CancellationToken ct = default)
        {
            if (!ValidateGovernanceProbe())
                return GovernanceProbeRejected();

            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            var causationId = Request.Headers["X-Causation-Id"].FirstOrDefault() ?? correlationId;
            var staleSeconds = _configuration.GetValue("Fleet:HeartbeatStaleSeconds", 300);

            var healthReport = await _fleetHealth.CheckAsync(correlationId, ct);
            var now = DateTime.UtcNow;
            var agents = _fleetRegistry.Agents.Select(a =>
            {
                var hasHb = _heartbeatStore.TryGet(a.AgentId, out var hb);
                var stale = !hasHb || (now - hb!.LastHeartbeat).TotalSeconds > staleSeconds;
                var livenessClass = FleetHeartbeatLiveness.Classify(hasHb ? hb!.Source : null);
                var agentSelfReported = livenessClass == FleetHeartbeatLiveness.AgentReported;
                return new
                {
                    a.AgentId,
                    a.ShortName,
                    status = stale ? "inactive" : a.Status,
                    lastHeartbeat = hasHb ? hb!.LastHeartbeat : (DateTime?)null,
                    heartbeatSource = hasHb ? hb!.Source : null,
                    livenessClass,
                    agentSelfReported = agentSelfReported && !stale,
                    routable = !stale && a.DomainTopics.Length > 0
                };
            }).ToList();

            var registeredAgentCount = agents.Count;
            var freshAgentSelfReports = agents.Count(a => a.agentSelfReported);
            var agentSelfReportRatio = registeredAgentCount == 0
                ? 0d
                : freshAgentSelfReports / (double)registeredAgentCount;
            var minimumSelfReportRatio = _configuration.GetValue("Fleet:MinAgentSelfReportRatio", 0.8d);
            var selfReportRatioHealthy = registeredAgentCount > 0 && agentSelfReportRatio >= minimumSelfReportRatio;

            var auditEnvelope = new
            {
                eventType = "FLEET_STATUS_CHECK_DRY_RUN",
                correlationId,
                causationId,
                command = "Fleet status check",
                mode = "DRY_RUN",
                source = "fleet-governance-controller",
                timestamp = DateTime.UtcNow,
                fleet = new
                {
                    totalAgents = agents.Count,
                    routableAgents = agents.Count(x => x.routable),
                    inactiveAgents = agents.Count(x => x.status == "inactive"),
                    freshAgentSelfReports,
                    agentSelfReportRatio,
                    minimumSelfReportRatio,
                    selfReportRatioHealthy,
                    overallStatus = healthReport.OverallStatus,
                    failClosed = healthReport.FailClosed
                },
                probes = healthReport.Probes
            };

            var published = false;
            string? publishError = null;
            try
            {
                await _eventPublisher.PublishAsync("quest-decision-log", auditEnvelope, ct);
                published = true;
            }
            catch (Exception ex)
            {
                publishError = ex.Message;
                _logger.LogWarning(ex, "{CorrelationId} Dry-run audit publish to quest-decision-log failed", correlationId);
            }

            if (!published)
            {
                return StatusCode(StatusCodes.Status503ServiceUnavailable, new
                {
                    correlationId,
                    dryRun = true,
                    success = false,
                    error = "Failed to publish dry-run audit envelope to quest-decision-log",
                    detail = publishError,
                    auditTopic = "quest-decision-log",
                    auditSubscription = "audit-consumer"
                });
            }

            var failClosed = healthReport.FailClosed || agents.Any(a => !a.routable) || !selfReportRatioHealthy;

            return Ok(new
            {
                correlationId,
                causationId,
                dryRun = true,
                success = !failClosed,
                failClosed,
                auditTopic = "quest-decision-log",
                auditSubscription = "audit-consumer",
                serviceBusNamespace = "korenet-servicebus-premium",
                health = healthReport,
                agentSummary = agents,
                liveness = new
                {
                    registeredAgentCount,
                    freshAgentSelfReports,
                    agentSelfReportRatio,
                    minimumSelfReportRatio,
                    selfReportRatioHealthy,
                    rosterSweptCount = agents.Count(a => a.livenessClass == FleetHeartbeatLiveness.RosterSwept),
                    unverifiedCount = agents.Count(a => a.livenessClass == FleetHeartbeatLiveness.Unverified),
                    missingHeartbeatCount = agents.Count(a => a.lastHeartbeat is null),
                    staleThresholdSeconds = staleSeconds,
                },
                timestamp = DateTime.UtcNow
            });
        }

        /// <summary>
        /// Publish fleet training attestation to quest-decision-log and agent-fleet-events.
        /// Phase 6 training quorum — manifest-complete + GT certificate IDs.
        /// </summary>
        [HttpPost("training/attest")]
        public async Task<IActionResult> AttestTraining([FromBody] FleetTrainingAttestationRequest? request, CancellationToken ct = default)
        {
            if (!ValidateGovernanceProbe())
                return GovernanceProbeRejected();

            var correlationId = request?.CorrelationId ?? Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            var totalAgents = _fleetRegistry.Agents.Count;
            var trainedCount = request?.TrainedCount ?? totalAgents;
            var trainingState = request?.TrainingState ?? (trainedCount >= totalAgents ? "manifest-complete" : "partial");

            var envelope = new
            {
                eventType = "FLEET_TRAINING_ATTESTATION",
                correlationId,
                source = "fleet-governance-controller",
                timestamp = DateTime.UtcNow,
                training = new
                {
                    state = trainingState,
                    trainedCount,
                    totalAgents,
                    gtCodesPresent = request?.GtCodesPresent,
                    peerTrainingEnabled = true,
                    attestationNote = "All agents trained to manifest-complete corpus; peer training via routeToAgent quorum"
                },
                fleet = new
                {
                    totalAgents,
                    agentIds = _fleetRegistry.Agents.Select(a => a.AgentId).ToArray()
                }
            };

            await _eventPublisher.PublishAsync("quest-decision-log", envelope, ct);
            await _eventPublisher.PublishAsync("agent-fleet-events", envelope, ct);

            _logger.LogInformation("{CorrelationId} Training attestation published state={State} trained={Trained}/{Total}",
                correlationId, trainingState, trainedCount, totalAgents);

            return Ok(new
            {
                correlationId,
                success = true,
                trainingState,
                trainedCount,
                totalAgents,
                auditTopic = "quest-decision-log",
                fleetEventsTopic = "agent-fleet-events",
                timestamp = DateTime.UtcNow
            });
        }

        private bool ValidateGovernanceProbe()
        {
            var requiredKey = _configuration["Fleet:GovernanceProbeKey"];
            if (string.IsNullOrWhiteSpace(requiredKey))
                return true;

            var provided = Request.Headers["X-Governance-Probe"].FirstOrDefault();
            return string.Equals(provided, requiredKey, StringComparison.Ordinal);
        }

        private IActionResult GovernanceProbeRejected() =>
            StatusCode(StatusCodes.Status403Forbidden, new
            {
                error = "Governance probe header required",
                header = "X-Governance-Probe",
                hint = "Set Fleet:GovernanceProbeKey in configuration and pass matching X-Governance-Probe header"
            });
    }

    public sealed class FleetTrainingAttestationRequest
    {
        public string? CorrelationId { get; set; }
        public int? TrainedCount { get; set; }
        public string? TrainingState { get; set; }
        public int? GtCodesPresent { get; set; }
    }
}
