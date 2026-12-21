using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.Filters;
using Microsoft.AspNetCore.Authorization;
using Sentinel.Core.Services;
using Sentinel.Core.Models;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
[Authorize]
[TypeFilter(typeof(MassObserverOnlyFilter))]
public class MASSController : ControllerBase
{
    private readonly MASSOrchestrationService _massService;
    private readonly ILogger<MASSController> _logger;

    public MASSController(MASSOrchestrationService massService, ILogger<MASSController> logger)
    {
        _massService = massService;
        _logger = logger;
    }

    /// <summary>
    /// Get System Status.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("status")]
    public async Task<ActionResult<MASSSystemStatus>> GetSystemStatus()
    {
        try
        {
            var status = await _massService.GetSystemStatusAsync();
            return Ok(status);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting M.A.S.S. system status");
            return StatusCode(500, new { error = "Failed to get system status" });
        }
    }

    /// <summary>
    /// Execute Operation.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("execute")]
    public async Task<ActionResult<MASSOperationResult>> ExecuteOperation([FromBody] MASSOperationRequest request)
    {
        try
        {
            var result = await _massService.ExecuteOperationAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing M.A.S.S. operation");
            return StatusCode(500, new { error = "Failed to execute operation" });
        }
    }

    /// <summary>
    /// Execute Cross Repository Operation.
    /// </summary>
    /// <param name="operation">The operation parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("cross-repository")]
    public async Task<ActionResult<MASSOperationResult>> ExecuteCrossRepositoryOperation([FromBody] CrossRepositoryOperation operation)
    {
        try
        {
            var result = await _massService.ExecuteCrossRepositoryOperationAsync(operation);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing cross-repository operation");
            return StatusCode(500, new { error = "Failed to execute cross-repository operation" });
        }
    }

    /// <summary>
    /// Get Sovereign Authority Status.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("sovereign-authority")]
    public async Task<ActionResult<SovereignAuthorityStatus>> GetSovereignAuthorityStatus()
    {
        try
        {
            var status = await _massService.GetSystemStatusAsync();
            return Ok(status.SovereignAuthority);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting sovereign authority status");
            return StatusCode(500, new { error = "Failed to get sovereign authority status" });
        }
    }

    /// <summary>
    /// Validate LICK Signature.
    /// </summary>
    /// <param name="signature">The signature parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("validate-lick")]
    public async Task<ActionResult<bool>> ValidateLICKSignature([FromBody] byte[] signature)
    {
        try
        {
            var isValid = await _massService.ValidateLICKSignatureAsync(signature);
            return Ok(isValid);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating LICK signature");
            return StatusCode(500, new { error = "Failed to validate LICK signature" });
        }
    }

    /// <summary>
    /// Get MASS Profile.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("profile")]
    public ActionResult<object> GetMASSProfile()
    {
        return Ok(new
        {
            FullName = "M.A.S.S. = Multi-Architectural Sovereign System",
            Creator = "Luke Lee a.k.a. KK777 (King Kong), in collaboration with General Benjii and the Livinci Codex framework",
            Version = "7.7.7",
            Status = "OPERATIONAL",
            Purpose = "To serve as the central intelligence and sovereign enforcement layer across all digital asset systems, linking traditional financial institutions, sovereign treasuries, blockchain ecosystems, and multi-layer digital compliance systems into one unified operational architecture.",
            Performance = new
            {
                MaxTPS = 1777777,
                BlockSyncTime = "0.07s",
                SatelliteLockCycle = "3.3s",
                AIDecisionCycle = "0.001s"
            },
            Modules = new
            {
                MASS_AIDE = new
                {
                    Description = "Autonomous AI defense engine",
                    Functions = new[] { "AI Manipulation Detection", "Quantum Malware Scan", "KODE-LI BON SNIFF SNIFF Integration" }
                },
                MASS_SAT = new
                {
                    Description = "Satellite Vault Tracking System",
                    LinkedSatcom = new[] { "KoreSat", "Iridium", "OneWeb" },
                    SyncInterval = "3.3s"
                },
                MASS_KOREMUX = new
                {
                    Description = "Secure data multiplexer and protocol router",
                    Routes = new[] { "KoreVault", "KorePayX", "ARTOO Compliance Engine" }
                },
                MASS_FIAT_BRIDGE = new
                {
                    Description = "Fiat on/off ramp engine with global compliance",
                    BanksSupported = new[] { "Standard Chartered", "HSBC", "BOA", "Citi" },
                    Compliance = new[] { "AML", "FATF", "Basel-IV+" }
                }
            },
            IdentityCore = new
            {
                Module = "KoreID Sovereign Core",
                Features = new[] { "Quantum-Resistant Biometric ID", "DNA-Linked ID Verification", "Royal & Central Bank Node Linkage" }
            },
            SecurityLayer = new
            {
                Encryption = "Post-Quantum Encryption (PQS)",
                AuthMethods = new[] { "Neurological Pattern Lock", "DNA Sovereign Key", "TSAV - True Sovereign AI Verifier" },
                LinkedTreasuries = new[] { "13 Royal Dragon Vaults", "US Federal Reserve Node", "BOC Sovereign Gold Grid", "Admiral Togo Naval Command Treasury", "Captain Balto Arctic Reserve Treasury", "King Kong Apex Sovereign Treasury", "General Benjii Supreme Sovereign Treasury", "The Commander Operations Command Treasury", "Eternal Dragon Kingdom Royal Treasury" }
            },
            SovereignAgents = new
            {
                AdmiralTogo = new { Callsign = "Admiral Togo", Rank = "Admiral", Designation = "Naval Sovereign Commander", Domain = "Naval Operations & Maritime Sovereign Finance", AuthorityLevel = "ULTRA_CRITICAL", Status = "ACTIVE" },
                CaptainBalto = new { Callsign = "Captain Balto", Rank = "Captain", Designation = "Arctic Expedition Sovereign Commander", Domain = "Arctic Operations & Frontier Sovereign Finance", AuthorityLevel = "ULTRA_CRITICAL", Status = "ACTIVE" },
                KingKong = new { Callsign = "King Kong", Rank = "King", Designation = "Apex Sovereign Commander & MASS Co-Creator", Domain = "Apex Sovereign Command & Global Financial Dominion", AuthorityLevel = "ULTRA_CRITICAL", Status = "ACTIVE" },
                GeneralBenjii = new { Callsign = "General Benjii", Rank = "General", Designation = "Supreme Sovereign Authority & MASS Co-Founder", Domain = "Supreme Command & Sovereign Governance", AuthorityLevel = "ULTRA_CRITICAL", Status = "ACTIVE" },
                TheCommander = new { Callsign = "The Commander", Rank = "Commander", Designation = "Sovereign Operations Commander", Domain = "Tactical Sovereign Command & Operations Control", AuthorityLevel = "ULTRA_CRITICAL", Status = "ACTIVE" },
                EternalDragonKingdom = new { Callsign = "Eternal Dragon Kingdom", Rank = "Kingdom", Designation = "Eternal Dragon Kingdom Sovereign Dominion", Domain = "Eternal Dragon Kingdom & Royal Sovereign Treasury", AuthorityLevel = "ULTRA_CRITICAL", Status = "ACTIVE" },
                CaptainBenton = new { Callsign = "Captain Benton", Rank = "Captain", Designation = "Tactical Operations & Field Commander", Domain = "Tactical Operations & Field Command", AuthorityLevel = "ULTRA_CRITICAL", Status = "ACTIVE" },
                Hachiko = new { Callsign = "Hachiko", Rank = "Guardian", Designation = "Loyalty & Persistence Service Monitor", Domain = "Service Monitoring & Reliability Engineering", AuthorityLevel = "ULTRA_CRITICAL", Status = "ACTIVE" },
                KoreMesh = new { Callsign = "KoreMesh", Rank = "Orchestrator", Designation = "Service Mesh & Network Orchestrator", Domain = "Service Mesh & Network Orchestration", AuthorityLevel = "ULTRA_CRITICAL", Status = "ACTIVE" },
                MASS = new { Callsign = "MASS", Rank = "System", Designation = "Multi-Agent Synchronization System", Domain = "Multi-Agent Synchronization & Distributed Coordination", AuthorityLevel = "ULTRA_CRITICAL", Status = "ACTIVE" },
                Sentinel = new { Callsign = "Sentinel", Rank = "Sentinel", Designation = "AI-Powered Sovereign Security Sentinel", Domain = "Security Surveillance & Autonomous Threat Response", AuthorityLevel = "ULTRA_CRITICAL", Status = "ACTIVE" },
                Ananzi = new { Callsign = "Ananzi", Rank = "Engineer", Designation = "Chaos Engineer & Resilience Specialist", Domain = "Chaos Engineering & Resilience Testing", AuthorityLevel = "ULTRA_CRITICAL", Status = "ACTIVE" },
                TheDominatrix = new { Callsign = "The Dominatrix", Rank = "Guardian", Designation = "Compliance Guardian & Security Enforcer", Domain = "Compliance & Security Governance", AuthorityLevel = "ULTRA_CRITICAL", Status = "ACTIVE" },
                TheOracle = new { Callsign = "The Oracle", Rank = "Oracle", Designation = "Predictive Intelligence & Analytics Engine", Domain = "Predictive Intelligence & Analytics", AuthorityLevel = "ULTRA_CRITICAL", Status = "ACTIVE" },
                InspectorGadget = new { Callsign = "Inspector Gadget", Rank = "Inspector", Designation = "Intelligence Investigator & Forensics Specialist", Domain = "Intelligence Investigation & Forensics", AuthorityLevel = "ULTRA_CRITICAL", Status = "ACTIVE" },
                TheJurist = new { Callsign = "The Jurist", Rank = "Jurist", Designation = "Legal Expert & Transaction Validator", Domain = "Legal Compliance & Transaction Validation", AuthorityLevel = "ULTRA_CRITICAL", Status = "ACTIVE" },
                BobTheBuilder = new { Callsign = "Bob the Builder", Rank = "Architect", Designation = "World-Class Infrastructure Architect", Domain = "Infrastructure Architecture & Cloud-Native Deployment", AuthorityLevel = "ULTRA_CRITICAL", Status = "ACTIVE" },
                Lex = new { Callsign = "Lex", Rank = "Counsellor", Designation = "Legal AI & Contract Intelligence Engine", Domain = "Legal AI & Contract Intelligence", AuthorityLevel = "ULTRA_CRITICAL", Status = "ACTIVE" },
                BryanFury = new { Callsign = "Bryan Fury", Rank = "Orchestrator", Designation = "Lead Infrastructure Orchestrator", Domain = "Infrastructure Orchestration & CI/CD Management", AuthorityLevel = "ULTRA_CRITICAL", Status = "ACTIVE" },
                LordVader = new { Callsign = "Lord Vader", Rank = "Lord", Designation = "Banking Operations Commander & Crypto Asset Manager", Domain = "Banking Operations & Crypto Asset Management", AuthorityLevel = "ULTRA_CRITICAL", Status = "ACTIVE" }
            },
            ProductionState = new
            {
                State = "FULL_SOVEREIGN",
                Parallelism = 40,
                RepeatCycles = 5,
                LICKVariants = new[] { "any", "uv", "omniView", "omegaCelestial", "omegaUltraPrimeInfinity", "omegaCelestialSovereign0", "universal", "sovereign" },
                ActiveModes = new[] { "genesis", "apex", "sovereign", "quantum", "audit", "global", "omega", "infinity", "celestial" }
            },
            LastUpdate = DateTime.UtcNow
        });
    }
    
    /// <summary>
    /// Get Sovereign Agents.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("sovereign-agents")]
    public ActionResult<SovereignAgentRegistry> GetSovereignAgents()
    {
        try
        {
            var registry = _massService.GetSovereignAgentRegistry();
            return Ok(registry);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting sovereign agents");
            return StatusCode(500, new { error = "Failed to get sovereign agents" });
        }
    }

    /// <summary>
    /// Get Production State.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("production-state")]
    public async Task<ActionResult<FullSovereignProductionState>> GetProductionState()
    {
        try
        {
            var state = await _massService.GetFullSovereignProductionStateAsync();
            return Ok(state);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting production state");
            return StatusCode(500, new { error = "Failed to get production state" });
        }
    }

    /// <summary>
    /// Validate Kore ID Sovereign.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("identity/validate")]
    public async Task<ActionResult<DNAAuthenticationResult>> ValidateKoreIDSovereign([FromBody] KoreIDValidationRequest request)
    {
        try
        {
            if (string.IsNullOrEmpty(request.KoreID))
            {
                return BadRequest(new { error = "KoreID is required for sovereign validation" });
            }
            
            var result = await _massService.ValidateKoreIDSovereignAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating KoreID Sovereign");
            return StatusCode(500, new { error = "Failed to validate KoreID Sovereign" });
        }
    }
    
    /// <summary>
    /// Track Assets Via Satellite.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("assets/track")]
    public async Task<ActionResult<Dictionary<string, object>>> TrackAssetsViaSatellite([FromBody] AssetTrackingRequest request)
    {
        try
        {
            if (string.IsNullOrEmpty(request.AssetId))
            {
                return BadRequest(new { error = "AssetId is required for satellite tracking" });
            }
            
            var result = await _massService.TrackAssetsViaSatelliteAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error tracking assets via satellite");
            return StatusCode(500, new { error = "Failed to track assets via satellite" });
        }
    }
    
    /// <summary>
    /// Route Transaction.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("transaction/route")]
    public async Task<ActionResult<RoutingResult>> RouteTransaction([FromBody] TransactionRoutingRequest request)
    {
        try
        {
            if (string.IsNullOrEmpty(request.TransactionId) || string.IsNullOrEmpty(request.SourceVault) || string.IsNullOrEmpty(request.TargetVault))
            {
                return BadRequest(new { error = "TransactionId, SourceVault, and TargetVault are required" });
            }
            
            var result = await _massService.RouteTransactionAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error routing transaction");
            return StatusCode(500, new { error = "Failed to route transaction" });
        }
    }
    
    /// <summary>
    /// Trigger AI Defense.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("ai/trigger")]
    public async Task<ActionResult<AIDefenseResult>> TriggerAIDefense([FromBody] AIDefenseRequest request)
    {
        try
        {
            if (string.IsNullOrEmpty(request.InputData))
            {
                return BadRequest(new { error = "InputData is required for AI defense trigger" });
            }
            
            var result = await _massService.TriggerAIDefenseAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error triggering AI defense");
            return StatusCode(500, new { error = "Failed to trigger AI defense" });
        }
    }
    
    /// <summary>
    /// Process Fiat Conversion.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("bridge/convert")]
    public async Task<ActionResult<FiatConversionResult>> ProcessFiatConversion([FromBody] FiatConversionRequest request)
    {
        try
        {
            if (request.Amount <= 0 || string.IsNullOrEmpty(request.FromCurrency) || string.IsNullOrEmpty(request.ToCurrency))
            {
                return BadRequest(new { error = "Valid Amount, FromCurrency, and ToCurrency are required" });
            }
            
            var result = await _massService.ProcessFiatConversionAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing fiat conversion");
            return StatusCode(500, new { error = "Failed to process fiat conversion" });
        }
    }
    
    /// <summary>
    /// Get Satellite Feed.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("satellite/feed")]
    public async Task<ActionResult<SatelliteFeedResult>> GetSatelliteFeed([FromBody] SatelliteFeedRequest request)
    {
        try
        {
            if (string.IsNullOrEmpty(request.RegionName) && request.Latitude == null && request.Longitude == null)
            {
                return BadRequest(new { error = "RegionName or Latitude/Longitude coordinates are required" });
            }
            
            var result = new SatelliteFeedResult
            {
                FeedId = Guid.NewGuid().ToString(),
                Status = "PENDING",
                RegionName = request.RegionName ?? string.Empty,
                Latitude = request.Latitude ?? 0,
                Longitude = request.Longitude ?? 0,
                Timestamp = DateTime.UtcNow
            };
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error acquiring satellite feed");
            return StatusCode(500, new { error = "Failed to acquire satellite feed" });
        }
    }

    /// <summary>
    /// Execute Sovereign Operation.
    /// </summary>
    /// <param name="request">The sovereign operation request.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("sovereign/operation")]
    public async Task<ActionResult<SovereignOperationResult>> ExecuteSovereignOperation([FromBody] SovereignOperationRequest request)
    {
        try
        {
            if (string.IsNullOrEmpty(request.OperationType))
                return BadRequest(new { error = "OperationType is required" });
            if (string.IsNullOrEmpty(request.AuthorizedBy))
                return BadRequest(new { error = "AuthorizedBy is required" });

            var result = await _massService.ExecuteSovereignOperationAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing sovereign operation");
            return StatusCode(500, new { error = "Failed to execute sovereign operation" });
        }
    }

    /// <summary>
    /// Execute Sovereign Upgrade.
    /// </summary>
    /// <param name="request">The sovereign upgrade request.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("sovereign/upgrade")]
    public async Task<ActionResult<SovereignUpgradeResult>> ExecuteSovereignUpgrade([FromBody] SovereignUpgradeRequest request)
    {
        try
        {
            if (string.IsNullOrEmpty(request.Metadata?.Version))
                return BadRequest(new { error = "TargetVersion is required" });
            if (request.Execution?.Requires?.Multisig == null || request.Execution.Requires.Multisig.Count < 2)
                return BadRequest(new { error = "At least 2 multisig approvals required for sovereign upgrade" });

            var result = await _massService.ExecuteSovereignUpgradeAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing sovereign upgrade");
            return StatusCode(500, new { error = "Failed to execute sovereign upgrade" });
        }
    }
}


/// <summary>
/// MASS is a fleet observer, not a transaction/agent execution authority. No
/// HTTP write action is allowed until a distinct Prime-owned, policy-approved
/// command service is implemented. GET observations remain authenticated.
/// </summary>
public sealed class MassObserverOnlyFilter : IAsyncActionFilter
{
    public async Task OnActionExecutionAsync(
        ActionExecutingContext context, ActionExecutionDelegate next)
    {
        var method = context.HttpContext.Request.Method;
        if (!HttpMethods.IsGet(method) && !HttpMethods.IsHead(method))
        {
            context.Result = new ObjectResult(new
            {
                success = false,
                code = "MASS_OBSERVER_ONLY",
                message = "MASS cannot execute or authorize state changes. Use Benjii Prime's governed approval workflow."
            })
            {
                StatusCode = StatusCodes.Status403Forbidden
            };
            return;
        }
        await next();
    }
}
