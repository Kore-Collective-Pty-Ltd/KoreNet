// MilitarySovereignController.cs
// Version 7.7.7 - Genesis Celestial Quantum State Orchestrated Infinite Grandmaster World Expert Military
// Phase 5: REST API Controller for Military-Sovereign Orchestration
// Parallel 20 Concurrency for all operations

using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models;

namespace KoreNet.API.Controllers;

/// <summary>
/// REST API Controller for Military-Sovereign Orchestration operations
/// Provides endpoints for blockchain bridge orchestration, compliance orchestration, and military commands
/// All operations use parallel 20 concurrency
/// </summary>
[ApiController]
[Route("api/military")]
[Produces("application/json")]
public partial class MilitarySovereignController : ControllerBase
{
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
    private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
    private readonly ILogger<MilitarySovereignController> _logger;
    private readonly IMilitarySovereignOrchestrator _orchestrator;

    private const string VERSION = "7.7.7";

    public MilitarySovereignController(
        ILogger<MilitarySovereignController> logger,
        IMilitarySovereignOrchestrator orchestrator,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
    {
            _lickService = lickService;
            _visibilityService = visibilityService;
        _logger = logger;
        _orchestrator = orchestrator;
    }
    /// <summary>
    /// Get all blockchain bridge definitions
    /// </summary>
    [HttpGet("bridges")]
    [AllowAnonymous]
    public ActionResult<BlockchainBridgeListResponse> GetBlockchainBridges()
    {
        _logger.LogInformation("Getting all blockchain bridge definitions");

        var bridges = MilitarySovereignOrchestrator.BlockchainBridges.Select(b => new BlockchainBridgeInfo
        {
            BridgeId = b.BridgeId,
            BridgeName = b.BridgeName,
            Endpoint = b.Endpoint,
            ChainType = b.ChainType.ToString(),
            NativeToken = b.NativeToken,
            ChainId = b.ChainId
        }).ToList();

        return Ok(new BlockchainBridgeListResponse
        {
            Version = VERSION,
            Timestamp = DateTime.UtcNow,
            TotalBridges = bridges.Count,
            Bridges = bridges
        });
    }
    /// <summary>
    /// Get all compliance framework definitions
    /// </summary>
    [HttpGet("compliance/frameworks")]
    [AllowAnonymous]
    public ActionResult<ComplianceFrameworkListResponse> GetComplianceFrameworks()
    {
        _logger.LogInformation("Getting all compliance framework definitions");

        var frameworks = MilitarySovereignOrchestrator.ComplianceFrameworks.Select(f => new ComplianceFrameworkInfo
        {
            FrameworkId = f.FrameworkId,
            FrameworkName = f.FrameworkName,
            Endpoint = f.Endpoint,
            ComplianceType = f.ComplianceType.ToString(),
            Description = f.Description
        }).ToList();

        return Ok(new ComplianceFrameworkListResponse
        {
            Version = VERSION,
            Timestamp = DateTime.UtcNow,
            TotalFrameworks = frameworks.Count,
            Frameworks = frameworks
        });
    }
    /// <summary>
    /// Get all military command types
    /// </summary>
    [HttpGet("commands")]
    [AllowAnonymous]
    public ActionResult<MilitaryCommandListResponse> GetMilitaryCommands()
    {
        _logger.LogInformation("Getting all military command types");

        var commands = MilitarySovereignOrchestrator.MilitaryCommands.Select(c => new MilitaryCommandInfo
        {
            CommandId = c.CommandId,
            CommandName = c.CommandName,
            Priority = c.Priority.ToString(),
            Description = c.Description
        }).ToList();

        return Ok(new MilitaryCommandListResponse
        {
            Version = VERSION,
            Timestamp = DateTime.UtcNow,
            TotalCommands = commands.Count,
            Commands = commands
        });
    }
    /// <summary>
    /// Aggregate health across all military-sovereign infrastructure with parallel 20 concurrency
    /// </summary>
    [HttpPost("health/aggregate")]
    [AllowAnonymous]
    public async Task<ActionResult<MilitarySovereignHealthResult>> AggregateHealth(CancellationToken ct)
    {
        _logger.LogInformation("Aggregating military-sovereign health with parallel 20 concurrency");

        var result = await _orchestrator.AggregateHealthAsync(ct);
        return Ok(result);
    }
    /// <summary>
    /// Orchestrate all blockchain bridges with parallel 20 concurrency
    /// </summary>
    [HttpPost("bridges/orchestrate")]
    [AllowAnonymous]
    public async Task<ActionResult<BlockchainBridgeResult>> OrchestrateBlockchainBridges(CancellationToken ct)
    {
        _logger.LogInformation("Orchestrating blockchain bridges with parallel 20 concurrency");

        var result = await _orchestrator.OrchestrateBlockchainBridgesAsync(ct);
        return Ok(result);
    }
    /// <summary>
    /// Orchestrate all compliance frameworks with parallel 20 concurrency
    /// </summary>
    [HttpPost("compliance/orchestrate")]
    [AllowAnonymous]
    public async Task<ActionResult<ComplianceOrchestrationResult>> OrchestrateCompliance(CancellationToken ct)
    {
        _logger.LogInformation("Orchestrating compliance frameworks with parallel 20 concurrency");

        var result = await _orchestrator.OrchestrateComplianceAsync(ct);
        return Ok(result);
    }
    /// <summary>
    /// Execute a military command with appropriate priority handling
    /// </summary>
    [HttpPost("commands/execute")]
    [AllowAnonymous]
    public async Task<ActionResult<MilitaryCommandResult>> ExecuteMilitaryCommand([FromBody] MilitaryCommandRequest request, CancellationToken ct)
    {
        _logger.LogInformation("Executing military command: {CommandType} with priority {Priority}", request.CommandType, request.Priority);

        var command = new MilitaryCommand
        {
            CommandType = request.CommandType,
            Priority = Enum.TryParse<CommandPriority>(request.Priority, true, out var priority) ? priority : CommandPriority.Medium,
            Parameters = request.Parameters
        };

        var result = await _orchestrator.ExecuteMilitaryCommandAsync(command, ct);
        return Ok(result);
    }
    /// <summary>
    /// Execute full Genesis Phase 5 orchestration with parallel 20 concurrency
    /// </summary>
    [HttpPost("genesis/phase5/execute")]
    [AllowAnonymous]
    public async Task<ActionResult<GenesisPhase5Result>> ExecuteGenesisPhase5(CancellationToken ct)
    {
        _logger.LogInformation("Executing Genesis Phase 5 with parallel 20 concurrency");

        var result = await _orchestrator.ExecuteGenesisPhase5Async(ct);
        return Ok(result);
    }
    /// <summary>
    /// Get bridges by chain type
    /// </summary>
    [HttpGet("bridges/type/{chainType}")]
    [AllowAnonymous]
    public ActionResult<BlockchainBridgeListResponse> GetBridgesByChainType(string chainType)
    {
        _logger.LogInformation("Getting bridges by chain type: {ChainType}", chainType);

        if (!Enum.TryParse<ChainType>(chainType, true, out var type))
        {
            return BadRequest(new { Error = $"Invalid chain type: {chainType}. Valid types: EVM, UTXO, TVM, Bridge" });
        }

        var bridges = MilitarySovereignOrchestrator.BlockchainBridges
            .Where(b => b.ChainType == type)
            .Select(b => new BlockchainBridgeInfo
            {
                BridgeId = b.BridgeId,
                BridgeName = b.BridgeName,
                Endpoint = b.Endpoint,
                ChainType = b.ChainType.ToString(),
                NativeToken = b.NativeToken,
                ChainId = b.ChainId
            }).ToList();

        return Ok(new BlockchainBridgeListResponse
        {
            Version = VERSION,
            Timestamp = DateTime.UtcNow,
            TotalBridges = bridges.Count,
            Bridges = bridges
        });
    }
    /// <summary>
    /// Get compliance frameworks by type
    /// </summary>
    [HttpGet("compliance/type/{complianceType}")]
    [AllowAnonymous]
    public ActionResult<ComplianceFrameworkListResponse> GetComplianceByType(string complianceType)
    {
        _logger.LogInformation("Getting compliance frameworks by type: {ComplianceType}", complianceType);

        if (!Enum.TryParse<ComplianceType>(complianceType, true, out var type))
        {
            return BadRequest(new { Error = $"Invalid compliance type: {complianceType}. Valid types: Capital, AML, Sanctions, Regional, Securities, Privacy, Security" });
        }

        var frameworks = MilitarySovereignOrchestrator.ComplianceFrameworks
            .Where(f => f.ComplianceType == type)
            .Select(f => new ComplianceFrameworkInfo
            {
                FrameworkId = f.FrameworkId,
                FrameworkName = f.FrameworkName,
                Endpoint = f.Endpoint,
                ComplianceType = f.ComplianceType.ToString(),
                Description = f.Description
            }).ToList();

        return Ok(new ComplianceFrameworkListResponse
        {
            Version = VERSION,
            Timestamp = DateTime.UtcNow,
            TotalFrameworks = frameworks.Count,
            Frameworks = frameworks
        });
    }
    /// <summary>
    /// Get specific bridge details
    /// </summary>
    [HttpGet("bridges/{bridgeId}")]
    [AllowAnonymous]
    public ActionResult<BlockchainBridgeInfo> GetBridgeById(string bridgeId)
    {
        _logger.LogInformation("Getting bridge details for: {BridgeId}", bridgeId);

        var bridge = MilitarySovereignOrchestrator.BlockchainBridges.FirstOrDefault(b => b.BridgeId == bridgeId);
        if (bridge == null)
        {
            return NotFound(new { Error = $"Bridge not found: {bridgeId}" });
        }

        return Ok(new BlockchainBridgeInfo
        {
            BridgeId = bridge.BridgeId,
            BridgeName = bridge.BridgeName,
            Endpoint = bridge.Endpoint,
            ChainType = bridge.ChainType.ToString(),
            NativeToken = bridge.NativeToken,
            ChainId = bridge.ChainId
        });
    }
    /// <summary>
    /// Get specific compliance framework details
    /// </summary>
    [HttpGet("compliance/frameworks/{frameworkId}")]
    [AllowAnonymous]
    public ActionResult<ComplianceFrameworkInfo> GetComplianceFrameworkById(string frameworkId)
    {
        _logger.LogInformation("Getting compliance framework details for: {FrameworkId}", frameworkId);

        var framework = MilitarySovereignOrchestrator.ComplianceFrameworks.FirstOrDefault(f => f.FrameworkId == frameworkId);
        if (framework == null)
        {
            return NotFound(new { Error = $"Compliance framework not found: {frameworkId}" });
        }

        return Ok(new ComplianceFrameworkInfo
        {
            FrameworkId = framework.FrameworkId,
            FrameworkName = framework.FrameworkName,
            Endpoint = framework.Endpoint,
            ComplianceType = framework.ComplianceType.ToString(),
            Description = framework.Description
        });
    }
        /// <summary>
        /// Lick Authenticate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/authenticate")]
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "MilitarySovereign-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("MilitarySovereign", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "MilitarySovereign",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Uv Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uv/visibility")]
        public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)
        {
            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);
            return Ok(new
            {
                visible = true,
                modes = global::Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "MilitarySovereign",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Gfo Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("gfo/execute")]
<<<<<<< HEAD
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
=======
        [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct);
        /// <summary>
        /// Cross Integration Sync.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cross-integration/sync")]
<<<<<<< HEAD
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
=======
        [HttpPost("cross-integration/sync")]
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "cross-integration/sync", request, ct);
        /// <summary>
        /// Orchestrator Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestrator/execute")]
<<<<<<< HEAD
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
=======
        [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
        /// <summary>
        /// Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
        /// <summary>
        /// Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics() => Ok(new { service = "MilitarySovereign", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });
        /// <summary>
        /// Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        }

}

// Request/Response DTOs

public class BlockchainBridgeListResponse
{
    public string Version { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public int TotalBridges { get; set; }
    public List<BlockchainBridgeInfo> Bridges { get; set; } = new();
}

public class BlockchainBridgeInfo
{
    public string BridgeId { get; set; } = string.Empty;
    public string BridgeName { get; set; } = string.Empty;
    public string Endpoint { get; set; } = string.Empty;
    public string ChainType { get; set; } = string.Empty;
    public string NativeToken { get; set; } = string.Empty;
    public int ChainId { get; set; }
}

public class ComplianceFrameworkListResponse
{
    public string Version { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public int TotalFrameworks { get; set; }
    public List<ComplianceFrameworkInfo> Frameworks { get; set; } = new();
}

public class ComplianceFrameworkInfo
{
    public string FrameworkId { get; set; } = string.Empty;
    public string FrameworkName { get; set; } = string.Empty;
    public string Endpoint { get; set; } = string.Empty;
    public string ComplianceType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
}

public class MilitaryCommandListResponse
{
    public string Version { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public int TotalCommands { get; set; }
    public List<MilitaryCommandInfo> Commands { get; set; } = new();
}

public class MilitaryCommandInfo
{
    public string CommandId { get; set; } = string.Empty;
    public string CommandName { get; set; } = string.Empty;
    public string Priority { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
}

public class MilitaryCommandRequest
{
    public string CommandType { get; set; } = string.Empty;
    public string Priority { get; set; } = "Medium";
    public Dictionary<string, object>? Parameters { get; set; }
}
