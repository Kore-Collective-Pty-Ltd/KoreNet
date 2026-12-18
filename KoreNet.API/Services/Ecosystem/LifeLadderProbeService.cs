using global::Common.Fabric.Services;
using KoreNet.API.Services;
using KoreNet.API.Services.Fleet;
using KoreNet.API.Services.Vault;

namespace KoreNet.API.Services.Ecosystem;

public sealed class LifeLadderProbeService
{
    private readonly IAuthServiceHealthProbe _authProbe;
    private readonly IFleetManifestHealthService _manifestHealth;
    private readonly IFleetCommunicationHealthService _fleetCommunicationHealth;
    private readonly IFleetRegistry _fleetRegistry;
    private readonly IFleetHeartbeatStore _heartbeatStore;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;
    private readonly ILogger<LifeLadderProbeService> _logger;

    public LifeLadderProbeService(
        IAuthServiceHealthProbe authProbe,
        IFleetManifestHealthService manifestHealth,
        IFleetCommunicationHealthService fleetCommunicationHealth,
        IFleetRegistry fleetRegistry,
        IFleetHeartbeatStore heartbeatStore,
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration,
        ILogger<LifeLadderProbeService> logger)
    {
        _authProbe = authProbe;
        _manifestHealth = manifestHealth;
        _fleetCommunicationHealth = fleetCommunicationHealth;
        _fleetRegistry = fleetRegistry;
        _heartbeatStore = heartbeatStore;
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<LifeLadderSnapshot> ProbeAsync(string? correlationId, CancellationToken ct = default)
    {
        var cid = string.IsNullOrWhiteSpace(correlationId)
            ? $"LIFE-{DateTime.UtcNow:yyyyMMddHHmmssffff}"
            : correlationId;

        var rungs = new List<LifeRungResult>
        {
            await ProbeLiquidityAsync(cid, ct),
            await ProbeIdentityAsync(cid, ct),
            await ProbeFinalityAsync(cid, ct),
            await ProbeEvidenceAsync(cid, ct),
        };

        var allGreen = rungs.All(r => r.Status == "GREEN");
        var anyRed = rungs.Any(r => r.Status == "RED");

        return new LifeLadderSnapshot
        {
            CorrelationId = cid,
            Rungs = rungs,
            OverallStatus = allGreen ? "GREEN" : anyRed ? "RED" : "AMBER",
            AllGreen = allGreen,
            Timestamp = DateTime.UtcNow,
        };
    }

    private async Task<LifeRungResult> ProbeLiquidityAsync(string correlationId, CancellationToken ct)
    {
        var findings = new List<string>();
        var metrics = new Dictionary<string, object>();
        var ledger = _configuration["STD_BANK_LEDGER_BALANCE_ZAR"]
            ?? _configuration["PAYROLL_VAULT_BALANCE_ZAR"];

        if (string.IsNullOrWhiteSpace(ledger))
            findings.Add("STD_BANK_LEDGER_BALANCE_ZAR or PAYROLL_VAULT_BALANCE_ZAR not configured");
        else if (!decimal.TryParse(ledger, out var balance) || balance <= 0)
            findings.Add($"Invalid ledger balance: {ledger}");
        else
            metrics["ledgerBalanceZar"] = balance;

        var treasuryUrl = _configuration["LifeLadder:TreasuryHealthUrl"]
            ?? $"{PublicApiBase()}/api/treasury-ops/health";
        var treasuryOk = await ProbeUrlAsync(treasuryUrl, ct);
        metrics["treasuryHealthReachable"] = treasuryOk;
        if (!treasuryOk)
            findings.Add($"Treasury health unreachable at {treasuryUrl}");

        var status = findings.Count == 0 ? "GREEN" : "RED";
        return new LifeRungResult("L", "Liquidity", status, findings, metrics);
    }

    private async Task<LifeRungResult> ProbeIdentityAsync(string correlationId, CancellationToken ct)
    {
        var findings = new List<string>();
        var metrics = new Dictionary<string, object>();
        var auth = await _authProbe.ProbeAsync("LifeLadder", ct: ct);
        metrics["lickAvailable"] = auth.LickAvailable;
        metrics["visibilityAvailable"] = auth.VisibilityAvailable;
        metrics["tenantConfigured"] = auth.TenantConfigured;

        if (!auth.LickAvailable)
            findings.Add(auth.LickError ?? "LICK unavailable");
        if (!auth.VisibilityAvailable)
            findings.Add(auth.VisibilityError ?? "Visibility unavailable");
        if (!auth.TenantConfigured)
            findings.Add("Tenant not configured");

        var koreIdUrl = _configuration["LifeLadder:KoreIdHealthUrl"]
            ?? $"{PublicApiBase()}/api/koreid/health";
        var koreIdOk = await ProbeUrlAsync(koreIdUrl, ct);
        metrics["koreIdHealthReachable"] = koreIdOk;
        if (!koreIdOk)
            findings.Add($"KoreID health unreachable at {koreIdUrl}");

        var status = findings.Count == 0 ? "GREEN" : "RED";
        return new LifeRungResult("I", "Identity", status, findings, metrics);
    }

    private async Task<LifeRungResult> ProbeFinalityAsync(string correlationId, CancellationToken ct)
    {
        var findings = new List<string>();
        var metrics = new Dictionary<string, object>();
        var settlementUrl = _configuration["LifeLadder:SettlementHealthUrl"]
            ?? $"{PublicApiBase()}/api/v1/settlements/health";
        var settlementOk = await ProbeUrlAsync(settlementUrl, ct);
        metrics["settlementHealthReachable"] = settlementOk;
        if (!settlementOk)
            findings.Add($"Settlement health unreachable at {settlementUrl}");

        var visibilityPath = _configuration["LifeLadder:VisibilitySettlementsPath"]
            ?? Path.Combine(Directory.GetCurrentDirectory(), "config", "portal", "visibility_settlements.json");
        if (File.Exists(visibilityPath))
        {
            try
            {
                using var doc = System.Text.Json.JsonDocument.Parse(await File.ReadAllTextAsync(visibilityPath, ct));
                var settled = doc.RootElement.GetProperty("settlements").EnumerateArray()
                    .Count(e => e.TryGetProperty("status", out var st)
                        && (st.GetString()?.Equals("SPENDABLE", StringComparison.OrdinalIgnoreCase) == true
                            || st.GetString()?.Equals("SETTLED", StringComparison.OrdinalIgnoreCase) == true));
                metrics["visibilitySettledCount"] = settled;
                if (settled < 1)
                    findings.Add("visibility_settlements has no SPENDABLE/SETTLED rows");
            }
            catch (Exception ex)
            {
                findings.Add($"visibility_settlements read failed: {ex.Message}");
            }
        }

        var ullUrl = _configuration["LifeLadder:UllHealthUrl"]
            ?? $"{PublicApiBase()}/api/v1/universal-ledger/health";
        var ullOk = await ProbeUrlAsync(ullUrl, ct);
        metrics["ullHealthReachable"] = ullOk;
        if (!ullOk)
            findings.Add($"ULL health unreachable at {ullUrl}");

        // Dual-plane LIFE finality: settlement reachability alone is not life.
        // The probe must also see the fleet communication plane and a sufficient
        // ratio of fresh, authenticated agent self-reports. Roster-swept or
        // anonymous heartbeat activity is activity evidence only and is never
        // counted as agent liveness.
        try
        {
            var communication = await _fleetCommunicationHealth.CheckAsync(correlationId, ct);
            metrics["communicationPlaneStatus"] = communication.OverallStatus;
            metrics["communicationPlaneFailClosed"] = communication.FailClosed;
            metrics["communicationPlaneProbes"] = communication.Probes
                .Select(p => new Dictionary<string, object>
                {
                    ["name"] = p.Name,
                    ["healthy"] = p.Healthy,
                    ["detail"] = p.Detail,
                })
                .ToList();
            if (communication.FailClosed)
                findings.Add($"Fleet communication plane not healthy: {communication.OverallStatus}");
        }
        catch (Exception ex)
        {
            metrics["communicationPlaneStatus"] = "PROBE_ERROR";
            findings.Add($"Fleet communication plane probe failed: {ex.Message}");
        }

        var staleSeconds = _configuration.GetValue("Fleet:HeartbeatStaleSeconds", 300);
        var minimumRatio = _configuration.GetValue("LifeLadder:MinAgentSelfReportRatio", 0.8d);
        var now = DateTime.UtcNow;
        var totalAgents = _fleetRegistry.Agents.Count;
        var freshSelfReported = 0;
        var selfReported = 0;
        var rosterSwept = 0;
        var unverified = 0;
        var missing = 0;
        var staleSelfReported = 0;

        foreach (var agent in _fleetRegistry.Agents)
        {
            if (!_heartbeatStore.TryGet(agent.AgentId, out var heartbeat))
            {
                missing++;
                continue;
            }

            var livenessClass = FleetHeartbeatLiveness.Classify(heartbeat.Source);
            switch (livenessClass)
            {
                case FleetHeartbeatLiveness.AgentReported:
                    selfReported++;
                    if ((now - heartbeat.LastHeartbeat).TotalSeconds <= staleSeconds)
                        freshSelfReported++;
                    else
                        staleSelfReported++;
                    break;
                case FleetHeartbeatLiveness.RosterSwept:
                    rosterSwept++;
                    break;
                case FleetHeartbeatLiveness.Unverified:
                    unverified++;
                    break;
                default:
                    missing++;
                    break;
            }
        }

        var selfReportRatio = totalAgents == 0 ? 0d : freshSelfReported / (double)totalAgents;
        metrics["fleetRegisteredAgents"] = totalAgents;
        metrics["fleetFreshAgentSelfReports"] = freshSelfReported;
        metrics["fleetAgentSelfReports"] = selfReported;
        metrics["fleetStaleAgentSelfReports"] = staleSelfReported;
        metrics["fleetRosterSweptHeartbeats"] = rosterSwept;
        metrics["fleetUnverifiedHeartbeats"] = unverified;
        metrics["fleetMissingHeartbeats"] = missing;
        metrics["agentSelfReportRatio"] = selfReportRatio;
        metrics["agentSelfReportRatioRequired"] = minimumRatio;
        metrics["heartbeatStaleSeconds"] = staleSeconds;

        if (totalAgents == 0)
            findings.Add("Fleet registry contains no agents; self-report ratio cannot be established");
        else if (selfReportRatio < minimumRatio)
            findings.Add($"Fresh agent self-report ratio {selfReportRatio:P0} below required {minimumRatio:P0}");

        var status = findings.Count == 0 ? "GREEN" : "RED";
        return new LifeRungResult("F", "Finality", status, findings, metrics);
    }

    private async Task<LifeRungResult> ProbeEvidenceAsync(string correlationId, CancellationToken ct)
    {
        var findings = new List<string>();
        var metrics = new Dictionary<string, object>();
        var evidenceDir = _configuration["KORENET_SOVEREIGN_EVIDENCE_DIR"]
            ?? Path.Combine(Directory.GetCurrentDirectory(), "deployments", "sovereign_evidence");

        metrics["evidenceDir"] = evidenceDir;
        var exists = Directory.Exists(evidenceDir);
        metrics["evidenceDirExists"] = exists;
        if (!exists)
            findings.Add($"Evidence directory missing: {evidenceDir}");

        var manifests = await _manifestHealth.EvaluateAsync(ct);
        var healthyManifests = manifests.Count(m => m.OverallHealth == "healthy");
        metrics["copilotManifestDirs"] = manifests.Count;
        metrics["healthyManifests"] = healthyManifests;
        var minManifests = int.TryParse(_configuration["LifeLadder:MinCopilotManifests"], out var min) ? min : 20;
        if (manifests.Count < minManifests)
            findings.Add($"Copilot manifests {manifests.Count} < {minManifests}");

        var lickConfigured = !string.IsNullOrWhiteSpace(_configuration["KORE_LICK_HMAC_KEY"])
            || !string.IsNullOrWhiteSpace(_configuration["LICK_HMAC_KEY"]);
        metrics["lick_hmac_key"] = lickConfigured ? "present" : "missing";
        if (!lickConfigured)
            findings.Add("LICK HMAC key not configured on API host");

        var scribeUrl = _configuration["LifeLadder:ScribeHealthUrl"]
            ?? $"{PublicApiBase()}/api/v1/sovereign/stack/health";
        var scribeOk = await ProbeUrlAsync(scribeUrl, ct);
        metrics["scribeHealthReachable"] = scribeOk;
        if (!scribeOk)
            findings.Add($"Sovereign stack health unreachable at {scribeUrl}");

        var status = findings.Count == 0 ? "GREEN" : "RED";
        return new LifeRungResult("E", "Evidence", status, findings, metrics);
    }

    private async Task<bool> ProbeUrlAsync(string url, CancellationToken ct)
    {
        try
        {
            var client = _httpClientFactory.CreateClient("EcosystemHealthProbe");
            client.Timeout = TimeSpan.FromSeconds(8);
            using var response = await client.GetAsync(url, ct);
            return response.IsSuccessStatusCode
                || response.StatusCode == System.Net.HttpStatusCode.Unauthorized
                || response.StatusCode == System.Net.HttpStatusCode.Forbidden;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Life ladder probe failed for {Url}", url);
            return false;
        }
    }

    private string PublicApiBase() =>
        _configuration["KoreNet:PublicApiBase"] ?? "https://api.korenet.cloud";
}

public sealed class LifeLadderSnapshot
{
    public string CorrelationId { get; init; } = "";
    public List<LifeRungResult> Rungs { get; init; } = new();
    public string OverallStatus { get; init; } = "UNKNOWN";
    public bool AllGreen { get; init; }
    public DateTime Timestamp { get; init; }
}

public sealed class LifeRungResult
{
    public LifeRungResult(
        string rung,
        string name,
        string status,
        List<string> findings,
        Dictionary<string, object> metrics)
    {
        Rung = rung;
        Name = name;
        Status = status;
        Healthy = status == "GREEN";
        Findings = findings;
        Metrics = metrics;
    }

    public string Rung { get; }
    public string Name { get; }
    public string Status { get; }
    public bool Healthy { get; }
    public List<string> Findings { get; }
    public Dictionary<string, object> Metrics { get; }
}
