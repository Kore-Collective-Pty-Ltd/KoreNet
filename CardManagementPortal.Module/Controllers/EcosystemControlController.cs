using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using CardManagementPortal.Module.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace CardManagementPortal.Module.Controllers;

[ApiController]
[Authorize]
[Route("api/ecosystem-control")]
public sealed class EcosystemControlController : ControllerBase
{
    private const string AutohealRunbook = "RB-PORTAL-AUTOHEAL-001";
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;
    private readonly IKcmProjectInventoryCatalog _projectInventory;
    private readonly IOmegaFinalHealthService _omegaFinalHealth;
    private readonly ILogger<EcosystemControlController> _logger;

    private static readonly PortalSurface[] Portals =
    [
        new("kcm1", "KCM1 / CRM", "crm-portal", "https://kcm1.korenet.cloud"),
        new("kcm2", "KCM2 / Card Management", "cardportal", "https://kcm2.korenet.cloud"),
        new("ncd", "NCD Portal", "ncd-portal", "https://ncd.korenet.cloud"),
        new("trading", "KoreTradeX", "koretradex-platform", "https://trading.korenet.cloud")
    ];

    private static readonly HashSet<string> TradingPanels = new(StringComparer.Ordinal)
    {
        "markets",
        "orders",
        "positions",
        "risk",
        "custody",
        "tokenization",
        "mint-proposals",
        "settlement",
        "audit"
    };

    public EcosystemControlController(
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration,
        IKcmProjectInventoryCatalog projectInventory,
        IOmegaFinalHealthService omegaFinalHealth,
        ILogger<EcosystemControlController> logger)
    {
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;
        _projectInventory = projectInventory;
        _omegaFinalHealth = omegaFinalHealth;
        _logger = logger;
    }

    [HttpGet("overview")]
    public async Task<IActionResult> GetOverview(
        [FromQuery] bool probe = false,
        CancellationToken cancellationToken = default)
    {
        var correlationId = CorrelationId();
        var causationId = CausationId();
        var portalRows = await BuildPortalRows(probe, correlationId, cancellationToken);

        return Ok(new
        {
            correlationId,
            causationId,
            timestampUtc = DateTimeOffset.UtcNow,
            eventType = "korenet.portal.control.overview.v1",
            contractVersion = "1.0.0",
            executionMode = "observe-and-propose-only",
            portal = Portals.Single(portal => portal.Key == "kcm2"),
            portals = portalRows,
            capabilityGroups = CapabilityGroups(),
            localCapabilities = LocalCapabilities(),
            governance = Governance()
        });
    }

    [HttpGet("gaps")]
    public async Task<IActionResult> GetGaps(
        [FromQuery] bool probe = false,
        CancellationToken cancellationToken = default)
    {
        var correlationId = CorrelationId();
        var portalRows = await BuildPortalRows(probe, correlationId, cancellationToken);
        var peerGaps = portalRows
            .Where(portal => portal.Status is "DEGRADED" or "UNKNOWN")
            .ToArray();
        var localHealth = await _omegaFinalHealth.GetAsync("omniversal", cancellationToken);
        var localGaps = localHealth.Dependencies
            .Where(dependency => !dependency.Available)
            .Select(dependency => new
            {
                component = dependency.Name,
                status = "DEGRADED",
                evidence = "bounded-live-probe",
                dependency.StatusCode,
                dependency.Error
            })
            .Cast<object>()
            .ToList();
        if (!AutohealRunbookRegistered())
        {
            localGaps.Add(new
            {
                component = AutohealRunbook,
                status = "MISSING",
                evidence = "configuration",
                StatusCode = (int?)null,
                Error = "runbook-not-registered"
            });
        }

        return Ok(new
        {
            correlationId,
            causationId = CausationId(),
            timestampUtc = DateTimeOffset.UtcNow,
            eventType = "korenet.portal.control.gaps.v1",
            portal = Portals.Single(portal => portal.Key == "kcm2"),
            gaps = localGaps,
            peerGaps,
            count = peerGaps.Length + localGaps.Count
        });
    }

    [HttpGet("integration-topology")]
    public async Task<IActionResult> GetIntegrationTopology(
        [FromQuery] bool probe = false,
        CancellationToken cancellationToken = default)
    {
        var correlationId = CorrelationId();
        var integrations = IntegrationTopology();
        var rows = await Task.WhenAll(integrations.Select(integration =>
            BuildIntegrationRow(integration, probe, correlationId, cancellationToken)));

        return Ok(new
        {
            correlationId,
            causationId = CausationId(),
            timestampUtc = DateTimeOffset.UtcNow,
            eventType = "korenet.portal.integration.topology.v1",
            contractVersion = "1.0.0",
            portal = Portals.Single(portal => portal.Key == "kcm2"),
            executionMode = "human-rbac-and-bpm",
            trunks = new[] { "servicebus", "eventhub", "eventgrid", "graph", "signalr", "mcp", "fabric", "koremesh" },
            integrations = rows
        });
    }

    [HttpGet("trading/panels")]
    public Task<IActionResult> GetTradingPanels(CancellationToken cancellationToken = default) =>
        RelayTradingRead("api/panels", cancellationToken);

    [HttpGet("project-inventory")]
    public IActionResult GetProjectInventory()
    {
        var snapshot = _projectInventory.GetSnapshot();
        return Ok(new
        {
            correlationId = CorrelationId(),
            causationId = CausationId(),
            timestampUtc = DateTimeOffset.UtcNow,
            eventType = "korenet.kcm.project.inventory.v1",
            contractVersion = "1.0.0",
            evidencePolicy = "configuration-is-not-availability",
            snapshot.Counts,
            snapshot.Panels,
            snapshot.DataSources,
            snapshot.Software,
            snapshot.Equipment,
            snapshot.EquipmentState,
            snapshot.EquipmentEvidence
        });
    }

    [HttpGet("trading/panels/{panelKey}")]
    public Task<IActionResult> GetTradingPanel(
        string panelKey,
        CancellationToken cancellationToken = default)
    {
        if (!TradingPanels.Contains(panelKey))
        {
            return Task.FromResult<IActionResult>(NotFound(new
            {
                error = "UNKNOWN_TRADING_PANEL",
                correlationId = CorrelationId()
            }));
        }

        return RelayTradingRead($"api/panels/{panelKey}", cancellationToken);
    }

    [HttpPost("autoheal/proposals")]
    public IActionResult ProposeAutoheal([FromBody] AutohealProposalRequest request)
    {
        if (request.Signals is null || request.Signals.Count == 0)
        {
            return BadRequest(new { error = "signals must be a non-empty array" });
        }

        var normalized = request.Signals.Select(signal => new
        {
            component = (signal.Component ?? "unknown")[..Math.Min((signal.Component ?? "unknown").Length, 120)],
            status = (signal.Status ?? "unknown").ToUpperInvariant()[..Math.Min((signal.Status ?? "unknown").Length, 40)],
            detail = (signal.Detail ?? string.Empty)[..Math.Min((signal.Detail ?? string.Empty).Length, 500)]
        }).ToArray();
        var canonical = JsonSerializer.Serialize(normalized);
        var digest = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();
        var runbookRegistered = AutohealRunbookRegistered();

        return Ok(new
        {
            correlationId = CorrelationId(),
            causationId = CausationId(),
            timestampUtc = DateTimeOffset.UtcNow,
            eventType = "korenet.portal.autoheal.proposed.v1",
            proposalId = $"AH-{digest[..20]}",
            portal = Portals.Single(portal => portal.Key == "kcm2"),
            signals = normalized,
            signalDigest = digest,
            status = runbookRegistered ? "AWAITING_RUNBOOK_APPROVAL" : "BLOCKED_RUNBOOK_NOT_REGISTERED",
            executionMode = "propose-only",
            runbookId = AutohealRunbook,
            runbookRegistered,
            confirmationPhrase = $"CONFIRM RUNBOOK EXECUTION: {AutohealRunbook}",
            pnrPreflightRequired = true,
            executed = false
        });
    }

    private async Task<IReadOnlyList<PortalStatus>> BuildPortalRows(
        bool probe,
        string correlationId,
        CancellationToken cancellationToken)
    {
        var tasks = Portals.Select(async portal =>
        {
            if (portal.Key == "kcm2")
            {
                return new PortalStatus(portal.Key, portal.Label, portal.Service, portal.Url, "AVAILABLE", "local-route-catalogue", null, null);
            }

            if (!probe)
            {
                return new PortalStatus(portal.Key, portal.Label, portal.Service, portal.Url, "UNKNOWN", "peer-not-probed", null, null);
            }

            var healthUrl = $"{portal.Url}/health";
            try
            {
                using var timeout = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
                timeout.CancelAfter(TimeSpan.FromSeconds(1.5));
                using var request = new HttpRequestMessage(HttpMethod.Get, healthUrl);
                request.Headers.Accept.ParseAdd("application/json");
                using var response = await _httpClientFactory.CreateClient().SendAsync(request, timeout.Token);
                var available = (int)response.StatusCode is >= 200 and < 400;
                return new PortalStatus(
                    portal.Key,
                    portal.Label,
                    portal.Service,
                    portal.Url,
                    available ? "AVAILABLE" : "DEGRADED",
                    "bounded-health-probe",
                    (int)response.StatusCode,
                    available ? null : response.ReasonPhrase);
            }
            catch (Exception exception) when (exception is HttpRequestException or TaskCanceledException)
            {
                _logger.LogError(
                    exception,
                    "Portal peer probe failed. CorrelationId={CorrelationId} Source=kcm2 Target={Target} EventType={EventType}",
                    correlationId,
                    portal.Key,
                    "korenet.portal.peer.probe.failed.v1");
                return new PortalStatus(portal.Key, portal.Label, portal.Service, portal.Url, "DEGRADED", "bounded-health-probe", null, exception.Message[..Math.Min(exception.Message.Length, 200)]);
            }
        });

        return await Task.WhenAll(tasks);
    }

    private async Task<IntegrationStatus> BuildIntegrationRow(
        IntegrationSurface integration,
        bool probe,
        string correlationId,
        CancellationToken cancellationToken)
    {
        if (string.IsNullOrWhiteSpace(integration.HealthUrl))
        {
            return new IntegrationStatus(
                integration.Key,
                integration.Label,
                integration.Domain,
                integration.Trunk,
                "CONFIGURATION_REQUIRED",
                "health-url-not-configured",
                null,
                integration.Panels);
        }

        if (!probe)
        {
            return new IntegrationStatus(
                integration.Key,
                integration.Label,
                integration.Domain,
                integration.Trunk,
                "UNKNOWN",
                "configured-not-probed",
                null,
                integration.Panels);
        }

        try
        {
            using var timeout = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
            timeout.CancelAfter(TimeSpan.FromSeconds(1.5));
            using var response = await _httpClientFactory.CreateClient().GetAsync(integration.HealthUrl, timeout.Token);
            var available = (int)response.StatusCode is >= 200 and < 400;
            return new IntegrationStatus(
                integration.Key,
                integration.Label,
                integration.Domain,
                integration.Trunk,
                available ? "AVAILABLE" : "DEGRADED",
                "bounded-health-probe",
                (int)response.StatusCode,
                integration.Panels);
        }
        catch (Exception exception) when (exception is HttpRequestException or TaskCanceledException)
        {
            _logger.LogError(
                exception,
                "Integration probe failed. CorrelationId={CorrelationId} Source=kcm2 Target={Target} EventType={EventType}",
                correlationId,
                integration.Key,
                "korenet.portal.integration.probe.failed.v1");
            return new IntegrationStatus(
                integration.Key,
                integration.Label,
                integration.Domain,
                integration.Trunk,
                "DEGRADED",
                "bounded-health-probe",
                null,
                integration.Panels);
        }
    }

    private async Task<IActionResult> RelayTradingRead(
        string path,
        CancellationToken cancellationToken)
    {
        var correlationId = CorrelationId();
        try
        {
            using var request = new HttpRequestMessage(HttpMethod.Get, path);
            request.Headers.TryAddWithoutValidation("X-Correlation-Id", correlationId);
            request.Headers.TryAddWithoutValidation("X-Causation-Id", CausationId());
            using var response = await _httpClientFactory
                .CreateClient("TierOneTradingAPI")
                .SendAsync(request, cancellationToken);
            var body = await response.Content.ReadAsStringAsync(cancellationToken);
            return new ContentResult
            {
                Content = body,
                ContentType = response.Content.Headers.ContentType?.ToString() ?? "application/json",
                StatusCode = (int)response.StatusCode
            };
        }
        catch (Exception exception) when (exception is HttpRequestException or TaskCanceledException)
        {
            _logger.LogError(
                exception,
                "Tier One read failed. CorrelationId={CorrelationId} Source=kcm2 Path={Path} EventType={EventType}",
                correlationId,
                path,
                "korenet.portal.trading.read.failed.v1");
            return StatusCode(StatusCodes.Status503ServiceUnavailable, new
            {
                error = "TIER_ONE_TRADING_UNAVAILABLE",
                correlationId
            });
        }
    }

    private IReadOnlyList<IntegrationSurface> IntegrationTopology() =>
    [
        Integration("fleet", "Fleet mesh", "fleet", "koremesh", "fleet-heartbeats", "agents", "topology"),
        Integration("control-planes", "Control planes", "control-plane", "mcp", "health", "readiness", "audit"),
        Integration("payments", "Payments and settlement", "payments", "servicebus", "payments", "settlement", "exceptions"),
        Integration("crypto", "Crypto and blockchain", "crypto", "eventhub", "wallets", "chains", "bridges"),
        Integration("bonds", "Bonds and NCDs", "capital-markets", "fabric", "bonds", "ncds", "reporting"),
        Integration("crm", "CRM and tenant operations", "crm", "graph", "accounts", "tenants", "cases"),
        Integration("messaging", "Messaging and signals", "communications", "signalr", "signals", "lights", "notifications"),
        Integration("data", "Data and Fabric", "data", "fabric", "lakehouse", "warehouse", "lineage")
    ];

    private IntegrationSurface Integration(
        string key,
        string label,
        string domain,
        string trunk,
        params string[] panels) => new(
        key,
        label,
        domain,
        trunk,
        _configuration[$"PortalControl:Integrations:{key}:HealthUrl"],
        panels);

    private static object CapabilityGroups() => new
    {
        controlPlanes = new[] { "apex-elite", "banking", "cards", "compliance", "ecosystem", "payments", "settlement", "trading", "treasury", "vault" },
        channels = new[] { "eventbus", "event-grid", "event-hub", "fabric", "signalr", "teams-graph" },
        operations = new[] { "audit", "autoheal-proposal", "fleet-heartbeats", "health", "readiness", "runbook-gate", "telemetry", "tool-catalogue" }
    };

    private static object[] LocalCapabilities() =>
    [
        Capability("health", "/health"),
        Capability("readiness", "/health/ready"),
        Capability("controlCenter", "/control-center"),
        Capability("overview", "/api/ecosystem-control/overview"),
        Capability("gaps", "/api/ecosystem-control/gaps"),
        Capability("integrationTopology", "/api/ecosystem-control/integration-topology"),
        Capability("tradingPanels", "/api/ecosystem-control/trading/panels"),
        Capability("projectInventory", "/api/ecosystem-control/project-inventory"),
        Capability("autohealProposal", "/api/ecosystem-control/autoheal/proposals")
    ];

    private static object Capability(string name, string route) => new
    {
        name,
        status = "ROUTE_REGISTERED",
        evidencePolicy = "route-registration-is-not-runtime-availability",
        evidence = new[] { route }
    };

    private object Governance() => new
    {
        stateChanges = "RUNBOOK_REQUIRED",
        financialExecution = "PROHIBITED",
        autoheal = "PROPOSE_ONLY",
        runbookRegistration = AutohealRunbookRegistered() ? "REGISTERED" : "MISSING",
        confirmationPhrase = $"CONFIRM RUNBOOK EXECUTION: {AutohealRunbook}",
        pnrPreflightRequired = true
    };

    private bool AutohealRunbookRegistered() =>
        _configuration.GetValue<bool>("PortalControl:AutohealRunbookRegistered");

    private string CorrelationId() =>
        Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();

    private string CausationId() =>
        Request.Headers["X-Causation-Id"].FirstOrDefault() ?? "operator-request";
}

public sealed record PortalSurface(string Key, string Label, string Service, string Url);
public sealed record PortalStatus(
    string Key,
    string Label,
    string Service,
    string Url,
    string Status,
    string Evidence,
    int? StatusCode,
    string? Error);
public sealed record IntegrationSurface(
    string Key,
    string Label,
    string Domain,
    string Trunk,
    string? HealthUrl,
    IReadOnlyList<string> Panels);
public sealed record IntegrationStatus(
    string Key,
    string Label,
    string Domain,
    string Trunk,
    string Status,
    string Evidence,
    int? StatusCode,
    IReadOnlyList<string> Panels);
public sealed record AutohealProposalRequest(IReadOnlyList<AutohealSignal>? Signals);
public sealed record AutohealSignal(string? Component, string? Status, string? Detail);