using KoreNet.API.Services.Fleet;
using KoreNet.API.Services.Vault;
using Microsoft.AspNetCore.Hosting;
using YamlDotNet.Serialization;
using YamlDotNet.Serialization.NamingConventions;

namespace KoreNet.API.Services.Ecosystem;

public sealed class SovereignEcosystemOrchestrationService : ISovereignEcosystemOrchestrationService
{
    private readonly IEcosystemApexOrchestrationService _ecosystem;
    private readonly IFleetSovereignStackOrchestrationService _fleetSovereign;
    private readonly IVaultEcosystemOrchestrationService _vaultEcosystem;
    private readonly IEcosystemBpmWorkflowAdapter _bpm;
    private readonly IEcosystemWorkflowPhaseHandler _phaseHandler;
    private readonly LifeLadderProbeService _lifeLadder;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;
    private readonly IWebHostEnvironment _environment;
    private readonly ILogger<SovereignEcosystemOrchestrationService> _logger;

    private SovereignRegistryDocument? _registry;

    public SovereignEcosystemOrchestrationService(
        IEcosystemApexOrchestrationService ecosystem,
        IFleetSovereignStackOrchestrationService fleetSovereign,
        IVaultEcosystemOrchestrationService vaultEcosystem,
        IEcosystemBpmWorkflowAdapter bpm,
        IEcosystemWorkflowPhaseHandler phaseHandler,
        LifeLadderProbeService lifeLadder,
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration,
        IWebHostEnvironment environment,
        ILogger<SovereignEcosystemOrchestrationService> logger)
    {
        _ecosystem = ecosystem;
        _fleetSovereign = fleetSovereign;
        _vaultEcosystem = vaultEcosystem;
        _bpm = bpm;
        _phaseHandler = phaseHandler;
        _lifeLadder = lifeLadder;
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;
        _environment = environment;
        _logger = logger;
    }

    public async Task<object> GetHealthAsync(string? correlationId, CancellationToken ct = default)
    {
        var cid = ResolveCorrelationId(correlationId);
        var vaultHealth = await _vaultEcosystem.GetHealthAsync(cid, ct);
        var ecosystem = await _ecosystem.ProbeEcosystemHealthAsync(cid, ct);
        var domainProbes = await ProbeDomainsAsync(ct);

        var liveDomains = domainProbes.Count(p => p.Live > 0);
        return OmegaEnvelope(new
        {
            success = true,
            service = "SovereignEcosystemOrchestrator",
            status = liveDomains > 0 || ecosystem.HealthyCount > 0 ? "OPERATIONAL" : "DEGRADED",
            correlationId = cid,
            vaultEcosystem = vaultHealth,
            ecosystem = ecosystem,
            domainProbes,
            timestamp = DateTime.UtcNow.ToString("O"),
        }, "HEALTH");
    }

    public async Task<object> EnhanceAsync(string? correlationId, CancellationToken ct = default)
    {
        var cid = ResolveCorrelationId(correlationId);
        var reg = LoadRegistry();
        var inv = await _vaultEcosystem.GetInventoryAsync(ct);
        var life = await GetLifeLadderDashboardAsync(cid, ct);
        var regulatory = await GetRegulatoryDashboardAsync(cid, ct);
        var controlPlanes = await GetControlPlanesAsync(ct);

        return OmegaEnvelope(new
        {
            success = true,
            operation = "ENHANCE",
            correlationId = cid,
            registryVersion = reg.Version,
            vaultInventory = inv,
            regulatory,
            life,
            lifeCutoverGate = await GetLifeCutoverGateAsync(cid, ct),
            controlPlanes,
            domains = reg.Domains.Keys.ToList(),
            enhancedAt = DateTime.UtcNow.ToString("O"),
        }, "ENHANCE");
    }

    public async Task<object> ValidateAsync(string? correlationId, bool failClosed, CancellationToken ct = default)
    {
        var cid = ResolveCorrelationId(correlationId);
        var vaultVal = await _vaultEcosystem.ValidateAsync(cid, null, failClosed, ct);
        var regVal = await ValidateRegulatoryAsync(cid, failClosed, ct);
        var lifeVal = await ValidateLifeLadderAsync(cid, failClosed, false, ct);
        var fleetVal = await _fleetSovereign.ValidateAsync(new FleetSovereignStackRequest
        {
            CorrelationId = cid,
            FailClosed = failClosed,
        }, ct);

        var vaultOk = vaultVal is System.Collections.IDictionary vd && vd.Contains("valid") && Convert.ToBoolean(vd["valid"]);
        var regOk = regVal is System.Collections.IDictionary rd && rd.Contains("valid") && Convert.ToBoolean(rd["valid"]);
        var lifeOk = lifeVal is System.Collections.IDictionary ld && ld.Contains("valid") && Convert.ToBoolean(ld["valid"]);
        var allValid = vaultOk && regOk && lifeOk && fleetVal.Success;

        return OmegaEnvelope(new
        {
            success = allValid,
            valid = allValid,
            correlationId = cid,
            failClosed,
            vault = vaultVal,
            regulatory = regVal,
            life = lifeVal,
            fleet = fleetVal,
            timestamp = DateTime.UtcNow.ToString("O"),
        }, "VALIDATE");
    }

    public async Task<object> CrossIntegrateAsync(
        string? correlationId,
        IReadOnlyList<string>? targets,
        CancellationToken ct = default)
    {
        var cid = ResolveCorrelationId(correlationId);
        var resolvedTargets = targets ?? LoadRegistry().CrossIntegrationTargets;
        var bpm = await _bpm.StartCrossIntegrationWorkflowAsync("sovereign-ecosystem", cid, resolvedTargets, ct);

        var ecosystemResult = await _ecosystem.ExecuteCrossIntegrationAsync(new EcosystemCrossIntegrateRequest
        {
            CorrelationId = cid,
            EntityId = "sovereign-ecosystem",
            IncludeOmegaOrchestration = true,
        }, ct);

        var fleetResult = await _fleetSovereign.CrossIntegrateAsync(new FleetSovereignStackRequest
        {
            CorrelationId = cid,
            EntityId = "sovereign-ecosystem",
        }, ct);

        return OmegaEnvelope(new
        {
            success = ecosystemResult.Success && fleetResult.Success,
            correlationId = cid,
            targets = resolvedTargets,
            ecosystem = ecosystemResult,
            fleet = fleetResult,
            bpm = new
            {
                bpm.Started,
                bpm.WorkflowId,
                bpm.WorkflowType,
                bpm.Phases,
                bpm.GodModeScan,
                bpm.Error,
            },
            timestamp = DateTime.UtcNow.ToString("O"),
        }, "CROSS_INTEGRATE");
    }

    public async Task<object> OrchestrateAsync(
        string? correlationId,
        IReadOnlyList<string>? phases,
        CancellationToken ct = default)
    {
        var cid = ResolveCorrelationId(correlationId);
        var reg = LoadRegistry();
        var phaseList = (phases ?? reg.OrchestrationPhases).Where(p => !string.IsNullOrWhiteSpace(p)).ToList();
        if (phaseList.Count == 0)
            phaseList = EcosystemBpmWorkflowAdapter.NormalizePhases(Array.Empty<string>()).ToList();

        var bpm = await _bpm.StartOrchestrationWorkflowAsync("sovereign-ecosystem", cid, phaseList, ct);
        var phaseResults = new Dictionary<string, object>();

        foreach (var phase in phaseList)
        {
            var normalized = phase.Trim().ToUpperInvariant();
            object stepResult = normalized switch
            {
                "ENHANCE" => await EnhanceAsync(cid, ct),
                "VALIDATE" => await ValidateAsync(cid, failClosed: true, ct),
                "REGULATORY_VALIDATE" => await ValidateRegulatoryAsync(cid, failClosed: true, ct),
                "LIFE_GATE" => await ValidateLifeLadderAsync(cid, failClosed: true, allowAmber: false, ct),
                "LIFE_LADDER" => await GetLifeLadderAsync(cid, sealEvidence: false, ct),
                "APPLY_PARALLEL" => await ApplyParallelAsync(cid, parallel: 40, repeat: 5, ct),
                _ => await _phaseHandler.ExecutePhaseAsync(normalized, "sovereign-ecosystem", cid, ct),
            };
            phaseResults[normalized] = stepResult;
        }

        var allOk = phaseResults.Values.All(v => ExtractStepSuccess(v));
        var fleetResult = await _fleetSovereign.OrchestrateAsync(new FleetSovereignStackRequest
        {
            CorrelationId = cid,
            EntityId = "sovereign-ecosystem",
            IncludeOmegaOrchestration = true,
        }, ct);

        return OmegaEnvelope(new
        {
            success = allOk && fleetResult.Success,
            correlationId = cid,
            phases = phaseList,
            phasesExecuted = phaseResults,
            fleet = fleetResult,
            bpm = new
            {
                bpm.Started,
                bpm.WorkflowId,
                bpm.WorkflowType,
                bpm.Phases,
                bpm.GodModeScan,
                bpm.Error,
            },
            orchestrationId = $"SEO-{Guid.NewGuid():N}"[..16].ToUpperInvariant(),
            timestamp = DateTime.UtcNow.ToString("O"),
        }, "ORCHESTRATE");
    }

    public async Task<object> MonitorAsync(string? correlationId, CancellationToken ct = default)
    {
        var cid = ResolveCorrelationId(correlationId);
        var monitor = await _fleetSovereign.MonitorAsync(new FleetSovereignStackRequest
        {
            CorrelationId = cid,
            IncludeControlPlanes = true,
            FailClosed = true,
        }, ct);

        var bpm = await _bpm.AttachMonitoringAsync(cid, workflowId: null, ct);

        return OmegaEnvelope(new
        {
            success = !monitor.FailClosed,
            correlationId = monitor.CorrelationId,
            overallStatus = monitor.OverallStatus,
            failClosed = monitor.FailClosed,
            monitor,
            bpm,
            timestamp = DateTime.UtcNow.ToString("O"),
        }, "MONITOR");
    }

    public async Task<object> DeployManifestAsync(string? correlationId, CancellationToken ct = default)
    {
        var deploy = await _fleetSovereign.DeployAsync(new FleetSovereignStackRequest
        {
            CorrelationId = correlationId,
            EntityId = "sovereign-ecosystem",
        }, ct);

        var reg = LoadRegistry();
        return OmegaEnvelope(new
        {
            success = deploy.Success,
            correlationId = deploy.CorrelationId,
            registryVersion = reg.Version,
            tag = reg.Tag,
            deploy = deploy.Details,
            workflows = reg.Deploy?.Workflows ?? Array.Empty<string>(),
            scripts = reg.Deploy?.Scripts ?? Array.Empty<string>(),
            monitor = deploy.Monitor,
            timestamp = DateTime.UtcNow.ToString("O"),
        }, "DEPLOY");
    }

    public Task<object> GetRegulatoryDashboardAsync(string? correlationId, CancellationToken ct = default)
    {
        var reg = LoadRegistry();
        var cid = ResolveCorrelationId(correlationId);
        return Task.FromResult<object>(OmegaEnvelope(new
        {
            success = true,
            correlationId = cid,
            regulators = reg.Domains.GetValueOrDefault("regulatory")?.Regulators ?? Array.Empty<string>(),
            certifications = reg.Domains.GetValueOrDefault("certifications")?.Types ?? Array.Empty<string>(),
            validations = reg.Domains.GetValueOrDefault("validations")?.Sources ?? Array.Empty<string>(),
            topologyPaths = reg.Domains.GetValueOrDefault("topology")?.InternalPaths ?? Array.Empty<string>(),
            timestamp = DateTime.UtcNow.ToString("O"),
        }, "REGULATORY_DASHBOARD"));
    }

    public async Task<object> ValidateRegulatoryAsync(string? correlationId, bool failClosed, CancellationToken ct = default)
    {
        var cid = ResolveCorrelationId(correlationId);
        var paths = LoadRegistry().Domains.GetValueOrDefault("topology")?.InternalPaths ?? Array.Empty<string>();
        var probes = await ProbeInternalPathsAsync(paths, ct);
        var valid = probes.All(p => p.Reachable) || !failClosed;

        return OmegaEnvelope(new
        {
            success = valid,
            valid,
            correlationId = cid,
            failClosed,
            probes,
            timestamp = DateTime.UtcNow.ToString("O"),
        }, "REGULATORY_VALIDATE");
    }

    public async Task<object> GetLifeLadderAsync(string? correlationId, bool sealEvidence, CancellationToken ct = default)
    {
        var snapshot = await _lifeLadder.ProbeAsync(correlationId, ct);
        return OmegaEnvelope(new
        {
            success = snapshot.AllGreen,
            correlationId = snapshot.CorrelationId,
            overallStatus = snapshot.OverallStatus,
            allGreen = snapshot.AllGreen,
            rungs = snapshot.Rungs,
            sealEvidence,
            timestamp = snapshot.Timestamp.ToString("O"),
        }, "LIFE_LADDER");
    }

    public async Task<object> GetLifeLadderDashboardAsync(string? correlationId, CancellationToken ct = default)
    {
        var snapshot = await _lifeLadder.ProbeAsync(correlationId, ct);
        return OmegaEnvelope(new
        {
            success = true,
            correlationId = snapshot.CorrelationId,
            dashboard = snapshot.Rungs.Select(r => new
            {
                r.Rung,
                r.Name,
                r.Status,
                r.Healthy,
                findingCount = r.Findings.Count,
            }),
            overallStatus = snapshot.OverallStatus,
            timestamp = snapshot.Timestamp.ToString("O"),
        }, "LIFE_LADDER_DASHBOARD");
    }

    public async Task<object> GetLifeRungAsync(string rung, string? correlationId, CancellationToken ct = default)
    {
        var snapshot = await _lifeLadder.ProbeAsync(correlationId, ct);
        var match = snapshot.Rungs.FirstOrDefault(r =>
            string.Equals(r.Rung, rung, StringComparison.OrdinalIgnoreCase)
            || string.Equals(r.Name, rung, StringComparison.OrdinalIgnoreCase));

        if (match == null)
            return OmegaEnvelope(new { success = false, error = $"Unknown rung {rung}" }, $"LIFE_RUNG_{rung.ToUpperInvariant()}");

        return OmegaEnvelope(new
        {
            success = match.Healthy,
            correlationId = snapshot.CorrelationId,
            rung = match,
            timestamp = snapshot.Timestamp.ToString("O"),
        }, $"LIFE_RUNG_{rung.ToUpperInvariant()}");
    }

    public async Task<object> ValidateLifeLadderAsync(
        string? correlationId,
        bool failClosed,
        bool allowAmber,
        CancellationToken ct = default)
    {
        var snapshot = await _lifeLadder.ProbeAsync(correlationId, ct);
        var valid = snapshot.AllGreen || (allowAmber && snapshot.OverallStatus == "AMBER");
        if (failClosed && !valid)
            valid = false;

        return OmegaEnvelope(new
        {
            success = valid,
            valid,
            correlationId = snapshot.CorrelationId,
            overallStatus = snapshot.OverallStatus,
            allowAmber,
            failClosed,
            rungs = snapshot.Rungs,
            timestamp = snapshot.Timestamp.ToString("O"),
        }, "LIFE_VALIDATE");
    }

    public async Task<object> GetLifeCutoverGateAsync(string? correlationId, CancellationToken ct = default)
    {
        var lifeVal = await ValidateLifeLadderAsync(correlationId, failClosed: true, allowAmber: false, ct);
        var open = lifeVal is System.Collections.IDictionary map
            && map.Contains("valid")
            && Convert.ToBoolean(map["valid"]);

        return OmegaEnvelope(new
        {
            success = true,
            correlationId = ResolveCorrelationId(correlationId),
            cutoverGateOpen = open,
            requiredConfirmation = "CONFIRM RUNBOOK EXECUTION: sovereign-cutover-v1",
            lifeValidation = lifeVal,
            timestamp = DateTime.UtcNow.ToString("O"),
        }, "LIFE_CUTOVER_GATE");
    }

    public async Task<object> GetControlPlanesAsync(CancellationToken ct = default)
    {
        var monitor = await _fleetSovereign.MonitorAsync(new FleetSovereignStackRequest
        {
            IncludeControlPlanes = true,
            FailClosed = false,
        }, ct);

        var planes = monitor.ControlPlanes.Select(p => new
        {
            id = p.Id,
            plane = p.Plane,
            url = p.Url,
            healthy = p.Healthy,
            statusCode = p.StatusCode,
            detail = p.Detail,
        }).ToList();

        return new
        {
            total = planes.Count,
            live = planes.Count(p => p.healthy),
            controlPlanes = planes,
        };
    }

    public async Task<object> ApplyParallelAsync(
        string? correlationId,
        int parallel,
        int repeat,
        CancellationToken ct = default)
    {
        var cid = ResolveCorrelationId(correlationId);
        parallel = Math.Clamp(parallel, 1, 128);
        repeat = Math.Clamp(repeat, 1, 20);

        var results = new List<object>();
        for (var i = 0; i < repeat; i++)
        {
            var monitor = await MonitorAsync($"{cid}-P{i}", ct);
            results.Add(monitor);
        }

        return OmegaEnvelope(new
        {
            success = true,
            correlationId = cid,
            parallel,
            repeat,
            sweeps = results.Count,
            results,
            timestamp = DateTime.UtcNow.ToString("O"),
        }, "APPLY_PARALLEL");
    }

    private async Task<List<DomainProbeSummary>> ProbeDomainsAsync(CancellationToken ct)
    {
        var reg = LoadRegistry();
        var summaries = new List<DomainProbeSummary>();
        foreach (var (domain, cfg) in reg.Domains)
        {
            var paths = cfg.InternalPaths ?? Array.Empty<string>();
            var probes = await ProbeInternalPathsAsync(paths, ct);
            summaries.Add(new DomainProbeSummary
            {
                Domain = domain,
                Total = probes.Count,
                Live = probes.Count(p => p.Reachable),
                Probes = probes,
            });
        }

        return summaries;
    }

    private async Task<List<InternalPathProbe>> ProbeInternalPathsAsync(string[] paths, CancellationToken ct)
    {
        if (paths.Length == 0)
            return new List<InternalPathProbe>();

        var apiBase = _configuration["KoreNet:PublicApiBase"] ?? "https://api.korenet.cloud";
        var client = _httpClientFactory.CreateClient("EcosystemHealthProbe");
        client.Timeout = TimeSpan.FromSeconds(8);
        var results = new List<InternalPathProbe>();

        foreach (var path in paths)
        {
            var url = path.StartsWith("http", StringComparison.OrdinalIgnoreCase)
                ? path
                : $"{apiBase.TrimEnd('/')}{path}";
            try
            {
                using var response = await client.GetAsync(url, ct);
                results.Add(new InternalPathProbe
                {
                    Path = path,
                    Url = url,
                    Reachable = response.IsSuccessStatusCode
                        || response.StatusCode == System.Net.HttpStatusCode.Unauthorized
                        || response.StatusCode == System.Net.HttpStatusCode.Forbidden,
                    StatusCode = (int)response.StatusCode,
                });
            }
            catch (Exception ex)
            {
                results.Add(new InternalPathProbe
                {
                    Path = path,
                    Url = url,
                    Reachable = false,
                    Detail = ex.Message,
                });
            }
        }

        return results;
    }

    private SovereignRegistryDocument LoadRegistry()
    {
        if (_registry != null)
            return _registry;

        var path = Path.Combine(_environment.ContentRootPath, "config", "fleet", "sovereign-ecosystem-registry.yaml");
        if (!File.Exists(path))
            path = Path.Combine(_environment.ContentRootPath, "..", "config", "fleet", "sovereign-ecosystem-registry.yaml");

        if (!File.Exists(path))
            return _registry = new SovereignRegistryDocument();

        var deserializer = new DeserializerBuilder()
            .WithNamingConvention(UnderscoredNamingConvention.Instance)
            .IgnoreUnmatchedProperties()
            .Build();

        _registry = deserializer.Deserialize<SovereignRegistryDocument>(File.ReadAllText(path))
                    ?? new SovereignRegistryDocument();
        return _registry;
    }

    private static string ResolveCorrelationId(string? correlationId) =>
        string.IsNullOrWhiteSpace(correlationId)
            ? $"SOV-ECO-{DateTime.UtcNow:yyyyMMddHHmmssffff}"
            : correlationId;

    private static bool ExtractStepSuccess(object value)
    {
        if (value is EcosystemPhaseResult phase)
            return phase.Success;
        if (value is System.Collections.IDictionary dict)
        {
            if (dict.Contains("success"))
                return Convert.ToBoolean(dict["success"]);
            if (dict.Contains("valid"))
                return Convert.ToBoolean(dict["valid"]);
        }

        var payloadProp = value.GetType().GetProperty("payload");
        if (payloadProp?.GetValue(value) is System.Collections.IDictionary nested)
        {
            if (nested.Contains("success"))
                return Convert.ToBoolean(nested["success"]);
            if (nested.Contains("valid"))
                return Convert.ToBoolean(nested["valid"]);
        }

        return true;
    }

    private static object OmegaEnvelope(object payload, string operation) => new
    {
        omega777 = new
        {
            version = "7.7.7",
            gfoCode = "777",
            sovereignMode = "ETERNAL_GODMODE",
            operation,
        },
        payload,
    };

    private sealed class DomainProbeSummary
    {
        public string Domain { get; set; } = "";
        public int Total { get; set; }
        public int Live { get; set; }
        public List<InternalPathProbe> Probes { get; set; } = new();
    }

    private sealed class InternalPathProbe
    {
        public string Path { get; set; } = "";
        public string Url { get; set; } = "";
        public bool Reachable { get; set; }
        public int? StatusCode { get; set; }
        public string? Detail { get; set; }
    }

    private sealed class SovereignRegistryDocument
    {
        public string Version { get; set; } = "1.0.0";
        public string Tag { get; set; } = "";
        public Dictionary<string, SovereignDomainYaml> Domains { get; set; } = new();
        public string[] CrossIntegrationTargets { get; set; } = Array.Empty<string>();
        public string[] OrchestrationPhases { get; set; } = Array.Empty<string>();
        public SovereignDeployYaml? Deploy { get; set; }
    }

    private sealed class SovereignDomainYaml
    {
        public string[]? Regulators { get; set; }
        public string[]? Types { get; set; }
        public string[]? Sources { get; set; }
        public string[]? InternalPaths { get; set; }
    }

    private sealed class SovereignDeployYaml
    {
        public string[]? Workflows { get; set; }
        public string[]? Scripts { get; set; }
    }
}
