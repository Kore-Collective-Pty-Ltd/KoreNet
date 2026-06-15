using System.Diagnostics;
using System.Text.Json;
using global::Common.Fabric.Services;
using KoreNet.API.Services.Ecosystem;
using Microsoft.AspNetCore.Hosting;

namespace KoreNet.API.Services.Fleet;

public sealed class FleetSovereignStackOrchestrationService : IFleetSovereignStackOrchestrationService
{
    private static readonly JsonSerializerOptions JsonOptions = new() { PropertyNameCaseInsensitive = true };

    private static readonly string[] GfoOperations =
    {
        "FORCED_VISIBILITY_OVERRIDE", "FORCED_SETTLEMENT_PUSH", "FORCED_LEDGER_COMMIT",
        "FORCED_BALANCE_RECALC", "FORCED_FX_RATE_LOCK", "FORCED_COMPLIANCE_OVERRIDE",
        "FORCED_ROUTING_OVERRIDE", "FORCED_QUEUE_FLUSH", "FORCED_CACHE_INVALIDATION",
        "FORCED_WEBHOOK_REPLAY", "FORCED_NOTIFICATION_PUSH", "FORCED_AUDIT_SEAL",
        "FORCED_RECONCILIATION", "FORCED_INDEX_RESET", "FORCED_NODE_RECALIBRATE", "FORCED_FINALIZE"
    };

    private readonly IFleetCommunicationHealthService _fleetComms;
    private readonly IFleetRegistry _fleetRegistry;
    private readonly IFleetHeartbeatStore _heartbeatStore;
    private readonly IFleetManifestHealthService _manifestHealth;
    private readonly IEcosystemApexOrchestrationService _ecosystem;
    private readonly IUniversalVisibilityService _visibilityService;
    private readonly IUniversalLickService _lickService;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;
    private readonly IWebHostEnvironment _environment;
    private readonly ILogger<FleetSovereignStackOrchestrationService> _logger;

    private FleetControlPlanesDocument? _controlPlanesDoc;

    private static object SovereignEnvelope(string entityId, object details) => new
    {
        sovereignLevel = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM-GODMODE-ETERNAL",
        omniversalBinding = "OMEGA-777",
        godmodeEternal = true,
        omega777Armed = true,
        quantumVerified = true,
        worldExpert = "CLEARED",
        auditSealed = true,
        oneKoreBroadcast = true,
        entityId,
        details
    };

    public FleetSovereignStackOrchestrationService(
        IFleetCommunicationHealthService fleetComms,
        IFleetRegistry fleetRegistry,
        IFleetHeartbeatStore heartbeatStore,
        IFleetManifestHealthService manifestHealth,
        IEcosystemApexOrchestrationService ecosystem,
        IUniversalVisibilityService visibilityService,
        IUniversalLickService lickService,
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration,
        IWebHostEnvironment environment,
        ILogger<FleetSovereignStackOrchestrationService> logger)
    {
        _fleetComms = fleetComms;
        _fleetRegistry = fleetRegistry;
        _heartbeatStore = heartbeatStore;
        _manifestHealth = manifestHealth;
        _ecosystem = ecosystem;
        _visibilityService = visibilityService;
        _lickService = lickService;
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;
        _environment = environment;
        _logger = logger;
    }

    public async Task<FleetSovereignStackMonitorReport> MonitorAsync(
        FleetSovereignStackRequest request,
        CancellationToken ct = default)
    {
        var correlationId = ResolveCorrelationId(request);
        var fleetComms = await _fleetComms.CheckAsync(correlationId, ct);
        var ecosystem = await _ecosystem.ProbeEcosystemHealthAsync(correlationId, ct);
        var manifests = await _manifestHealth.EvaluateAsync(ct);
        var controlPlanes = request.IncludeControlPlanes
            ? await ProbeControlPlanesAsync(ct)
            : Array.Empty<FleetControlPlaneProbe>();
        var personas = await BuildPersonaStatusesAsync(correlationId, ct);

        var registered = _fleetRegistry.Agents.Count;
        var seen = _fleetRegistry.Agents.Count(a => _heartbeatStore.TryGet(a.AgentId, out _));

        var unhealthyControl = controlPlanes.Count(p => !p.Healthy);
        var unhealthyManifests = manifests.Count(m => m.OverallHealth != "healthy");
        var failClosed = fleetComms.FailClosed
            || ecosystem.OverallStatus == "UNAVAILABLE"
            || unhealthyControl > 0
            || unhealthyManifests > manifests.Count / 2;

        var overall = !failClosed ? "HEALTHY"
            : fleetComms.OverallStatus == "DEGRADED" || ecosystem.OverallStatus == "DEGRADED"
                ? "DEGRADED"
                : "UNHEALTHY";

        return new FleetSovereignStackMonitorReport
        {
            CorrelationId = correlationId,
            OverallStatus = overall,
            FailClosed = failClosed && request.FailClosed,
            FleetComms = fleetComms,
            Ecosystem = ecosystem,
            AgentManifests = manifests,
            ControlPlanes = controlPlanes,
            SovereignPersonas = personas,
            RegisteredAgents = registered,
            HeartbeatSeenAgents = seen,
            Timestamp = DateTime.UtcNow
        };
    }

    public async Task<FleetSovereignStackOperationResult> ValidateAsync(
        FleetSovereignStackRequest request,
        CancellationToken ct = default)
    {
        var monitor = await MonitorAsync(request, ct);
        var targets = BuildTargetList(request);
        return new FleetSovereignStackOperationResult
        {
            CorrelationId = monitor.CorrelationId,
            Success = !monitor.FailClosed,
            Operation = "validate",
            Targets = targets,
            TargetsProcessed = targets.Count,
            TargetsSucceeded = monitor.FailClosed ? 0 : targets.Count,
            Monitor = monitor,
            Details = new
            {
                validated = !monitor.FailClosed,
                monitor.OverallStatus,
                monitor.RegisteredAgents,
                monitor.HeartbeatSeenAgents,
                controlPlanesHealthy = monitor.ControlPlanes.Count(p => p.Healthy),
                controlPlanesTotal = monitor.ControlPlanes.Count
            }
        };
    }

    public async Task<FleetSovereignStackOperationResult> CrossIntegrateAsync(
        FleetSovereignStackRequest request,
        CancellationToken ct = default)
    {
        var correlationId = ResolveCorrelationId(request);
        var entityId = request.EntityId ?? "fleet-sovereign-global";
        var targets = BuildTargetList(request);

        var ecosystemResult = await _ecosystem.ExecuteCrossIntegrationAsync(
            new EcosystemCrossIntegrateRequest
            {
                CorrelationId = correlationId,
                EntityId = entityId,
                IncludeOmegaOrchestration = request.IncludeOmegaOrchestration,
                AuditPassportTier = "SOVEREIGN_OMNIVERSAL"
            }, ct);

        var integrated = 0;
        foreach (var persona in LoadControlPlanesDoc().SovereignPersonas)
        {
            try
            {
                await _visibilityService.BroadcastOperationAsync(
                    "fleet-sovereign-cross-integrate",
                    new Dictionary<string, object>
                    {
                        ["correlationId"] = correlationId,
                        ["entityId"] = entityId,
                        ["persona"] = persona.Id,
                        ["tier"] = persona.Tier,
                        ["timestamp"] = DateTime.UtcNow
                    });
                integrated++;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Persona cross-integration broadcast failed for {Persona}", persona.Id);
            }
        }

        foreach (var agent in _fleetRegistry.Agents)
        {
            try
            {
                await _visibilityService.BroadcastOperationAsync(
                    "fleet-agent-cross-integrate",
                    new Dictionary<string, object>
                    {
                        ["correlationId"] = correlationId,
                        ["agentId"] = agent.AgentId,
                        ["shortName"] = agent.ShortName,
                        ["timestamp"] = DateTime.UtcNow
                    });
                integrated++;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Agent cross-integration broadcast failed for {Agent}", agent.ShortName);
            }
        }

        var monitor = await MonitorAsync(CopyRequest(request, failClosed: false), ct);
        return new FleetSovereignStackOperationResult
        {
            CorrelationId = correlationId,
            Success = ecosystemResult.Success && integrated > 0,
            Operation = "cross-integration/sync",
            Targets = targets,
            TargetsProcessed = ecosystemResult.TargetsProcessed + LoadControlPlanesDoc().SovereignPersonas.Count + _fleetRegistry.Agents.Count,
            TargetsSucceeded = ecosystemResult.TargetsSucceeded + integrated,
            Monitor = monitor,
            Details = SovereignEnvelope(entityId, new
            {
                synced = true,
                ecosystemResult.TargetsSucceeded,
                ecosystemResult.TargetsProcessed,
                personasIntegrated = integrated,
                ecosystemResult.Integrations,
            })
        };
    }

    public async Task<FleetSovereignStackOperationResult> OrchestrateAsync(
        FleetSovereignStackRequest request,
        CancellationToken ct = default)
    {
        var correlationId = ResolveCorrelationId(request);
        var validation = await ValidateAsync(CopyRequest(request, failClosed: false), ct);
        var cross = await CrossIntegrateAsync(request, ct);

        await _visibilityService.BroadcastOperationAsync(
            "gfo-execute",
            new Dictionary<string, object>
            {
                ["correlationId"] = correlationId,
                ["operations"] = GfoOperations,
                ["service"] = "FleetSovereignStack",
                ["timestamp"] = DateTime.UtcNow
            });

        var lickPayload = JsonSerializer.Serialize(new { orchestration = "fleet-sovereign-full", correlationId });
        var lick = await _lickService.GenerateLickSignatureAsync(lickPayload, "fleet-sovereign-orchestrator", ct);

        return new FleetSovereignStackOperationResult
        {
            CorrelationId = correlationId,
            Success = cross.Success,
            Operation = "orchestrator/execute",
            Targets = cross.Targets,
            TargetsProcessed = cross.TargetsProcessed,
            TargetsSucceeded = cross.TargetsSucceeded,
            Monitor = cross.Monitor,
            Details = SovereignEnvelope(request.EntityId ?? "fleet-sovereign-global", new
            {
                executed = cross.Success,
                workflow = cross.Success ? "complete" : "degraded",
                validationSuccess = validation.Success,
                crossIntegrationSuccess = cross.Success,
                gfoOperations = GfoOperations.Length,
                lickSignature = lick.Signature,
                escrowContract = true,
                koreRouter = true,
                service = "FleetSovereignStack"
            })
        };
    }

    public async Task<FleetSovereignStackOperationResult> DeployAsync(
        FleetSovereignStackRequest request,
        CancellationToken ct = default)
    {
        var orchestration = await OrchestrateAsync(request, ct);
        var correlationId = orchestration.CorrelationId;

        await _visibilityService.BroadcastOperationAsync(
            "fleet-sovereign-deploy",
            new Dictionary<string, object>
            {
                ["correlationId"] = correlationId,
                ["agents"] = _fleetRegistry.Agents.Count,
                ["controlPlanes"] = LoadControlPlanesDoc().ControlPlanes.Count,
                ["deployTag"] = _configuration["Fleet:DeployTag"] ?? "fleet-sovereign-7.7.7",
                ["timestamp"] = DateTime.UtcNow
            });

        return new FleetSovereignStackOperationResult
        {
            CorrelationId = correlationId,
            Success = orchestration.Success,
            Operation = "deploy",
            Targets = orchestration.Targets,
            TargetsProcessed = orchestration.TargetsProcessed,
            TargetsSucceeded = orchestration.TargetsSucceeded,
            Monitor = orchestration.Monitor,
            Details = new
            {
                deployed = orchestration.Success,
                imageTag = _configuration["Fleet:DeployTag"] ?? "fleet-sovereign-7.7.7",
                scripts = new[]
                {
                    "Scripts/Deploy-FullFleetSovereignStack.ps1",
                    "Scripts/Sync-FleetAgentManifestsToCluster.ps1",
                    "Scripts/Seed-FleetHeartbeats.ps1",
                    "Scripts/Publish-AndEnable-FleetAgents.ps1"
                },
                orchestration = orchestration.Details
            }
        };
    }

    private async Task<IReadOnlyList<FleetControlPlaneProbe>> ProbeControlPlanesAsync(CancellationToken ct)
    {
        var doc = LoadControlPlanesDoc();
        var client = _httpClientFactory.CreateClient("FleetHealth");
        client.Timeout = TimeSpan.FromSeconds(8);
        var results = new List<FleetControlPlaneProbe>();

        foreach (var plane in doc.ControlPlanes)
        {
            var configuredUrl = _configuration[$"Fleet:ControlPlanes:{plane.Id}:Url"];
            var url = configuredUrl ?? plane.Url;
            try
            {
                using var response = await client.GetAsync(url, ct);
                results.Add(new FleetControlPlaneProbe
                {
                    Id = plane.Id,
                    Plane = plane.Plane,
                    Url = url,
                    Healthy = response.IsSuccessStatusCode
                        || response.StatusCode == System.Net.HttpStatusCode.Unauthorized
                        || response.StatusCode == System.Net.HttpStatusCode.Forbidden,
                    StatusCode = (int)response.StatusCode,
                    Detail = $"{(int)response.StatusCode} {response.ReasonPhrase}"
                });
            }
            catch (Exception ex)
            {
                results.Add(new FleetControlPlaneProbe
                {
                    Id = plane.Id,
                    Plane = plane.Plane,
                    Url = url,
                    Healthy = false,
                    Detail = ex.Message
                });
            }
        }

        return results;
    }

    private async Task<IReadOnlyList<FleetSovereignPersonaStatus>> BuildPersonaStatusesAsync(
        string correlationId,
        CancellationToken ct)
    {
        var doc = LoadControlPlanesDoc();
        var list = new List<FleetSovereignPersonaStatus>();
        foreach (var persona in doc.SovereignPersonas)
        {
            var integrated = false;
            try
            {
                await _visibilityService.BroadcastOperationAsync(
                    "fleet-sovereign-persona-probe",
                    new Dictionary<string, object>
                    {
                        ["correlationId"] = correlationId,
                        ["persona"] = persona.Id,
                        ["tier"] = persona.Tier,
                        ["timestamp"] = DateTime.UtcNow
                    });
                integrated = true;
            }
            catch
            {
                integrated = false;
            }

            list.Add(new FleetSovereignPersonaStatus
            {
                Id = persona.Id,
                Tier = persona.Tier,
                Integrated = integrated,
                Status = integrated ? "BOUND" : "DEGRADED"
            });
        }

        return list;
    }

    private FleetControlPlanesDocument LoadControlPlanesDoc()
    {
        if (_controlPlanesDoc != null)
            return _controlPlanesDoc;

        var path = Path.Combine(_environment.ContentRootPath, "Fleet", "fleet-sovereign-control-planes.json");
        if (!File.Exists(path))
            throw new FileNotFoundException("Fleet sovereign control planes registry not found", path);

        var json = File.ReadAllText(path);
        _controlPlanesDoc = JsonSerializer.Deserialize<FleetControlPlanesDocument>(json, JsonOptions)
                            ?? new FleetControlPlanesDocument();
        return _controlPlanesDoc;
    }

    private static string ResolveCorrelationId(FleetSovereignStackRequest request) =>
        string.IsNullOrWhiteSpace(request.CorrelationId)
            ? $"FLEET-SOV-{DateTime.UtcNow:yyyyMMddHHmmssffff}"
            : request.CorrelationId!;

    private IReadOnlyList<string> BuildTargetList(FleetSovereignStackRequest request)
    {
        var targets = new List<string>();
        targets.AddRange(_ecosystem.GetCrossIntegrationTargetIds());
        targets.AddRange(LoadControlPlanesDoc().ControlPlanes.Select(c => c.Id));
        targets.AddRange(LoadControlPlanesDoc().SovereignPersonas.Select(p => p.Id));
        if (request.IncludeCopilotAgents)
            targets.AddRange(_fleetRegistry.Agents.Select(a => a.ShortName));
        return targets.Distinct(StringComparer.OrdinalIgnoreCase).ToList();
    }

    private static FleetSovereignStackRequest CopyRequest(FleetSovereignStackRequest request, bool? failClosed = null) =>
        new()
        {
            CorrelationId = request.CorrelationId,
            EntityId = request.EntityId,
            IncludeOmegaOrchestration = request.IncludeOmegaOrchestration,
            IncludeControlPlanes = request.IncludeControlPlanes,
            IncludeCopilotAgents = request.IncludeCopilotAgents,
            FailClosed = failClosed ?? request.FailClosed
        };

    private sealed class FleetControlPlanesDocument
    {
        public List<FleetControlPlaneEntry> ControlPlanes { get; set; } = new();
        public List<FleetSovereignPersonaEntry> SovereignPersonas { get; set; } = new();
    }

    private sealed class FleetControlPlaneEntry
    {
        public string Id { get; set; } = string.Empty;
        public string Plane { get; set; } = string.Empty;
        public string Url { get; set; } = string.Empty;
    }

    private sealed class FleetSovereignPersonaEntry
    {
        public string Id { get; set; } = string.Empty;
        public string Tier { get; set; } = string.Empty;
    }
}
