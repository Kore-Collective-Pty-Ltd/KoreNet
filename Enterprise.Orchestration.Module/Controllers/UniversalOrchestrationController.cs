using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using Common.Fabric.Services;
using Common.Fabric.Models;

namespace Enterprise.Orchestration.Module.Controllers;

[ApiController]
[Route("api/orchestration")]
// [Authorize] - Removed to allow LICK HMAC authentication instead of JWT
public class UniversalOrchestrationController : ControllerBase
{
    private readonly UniversalAIOrchestrationService _orchestrationService;
    private readonly ILogger<UniversalOrchestrationController> _logger;

    public UniversalOrchestrationController(
        UniversalAIOrchestrationService orchestrationService,
        ILogger<UniversalOrchestrationController> logger)
    {
        _orchestrationService = orchestrationService;
        _logger = logger;
    }

    /// <summary>
    /// Orchestrate AI.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("ai/orchestrate")]
    [ProducesResponseType(typeof(AIOrchestrationResult), 200)]
    public async Task<IActionResult> OrchestrateAI([FromBody] AIOrchestrationRequest request)
    {
        _logger.LogInformation($"[UNIVERSAL-ORCHESTRATION-API] Received AI orchestration request for {request.TargetModules.Count} modules");

        try
        {
            var result = await _orchestrationService.OrchestrateAsync(request);
            
            if (result.Status == "completed")
            {
                return Ok(result);
            }
            else if (result.Status == "partial_failure")
            {
                return StatusCode(207, result);
            }
            else
            {
                return StatusCode(500, result);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[UNIVERSAL-ORCHESTRATION-API] Failed to orchestrate AI");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Integrate Cross Module.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("cross-module/integrate")]
    [ProducesResponseType(typeof(CrossModuleIntegrationResult), 200)]
    public async Task<IActionResult> IntegrateCrossModule([FromBody] CrossModuleIntegrationRequest request)
    {
        _logger.LogInformation($"[UNIVERSAL-ORCHESTRATION-API] Integrating {request.SourceModule} -> {request.TargetModule}");

        try
        {
            var result = await _orchestrationService.IntegrateCrossModuleAsync(request);
            
            if (result.Success)
            {
                return Ok(result);
            }
            else
            {
                return StatusCode(500, result);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[UNIVERSAL-ORCHESTRATION-API] Failed to integrate cross-module");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Validate Military Grade.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("military/validate")]
    [ProducesResponseType(typeof(MilitaryGradeValidationResult), 200)]
    public async Task<IActionResult> ValidateMilitaryGrade([FromBody] MilitaryGradeValidationRequest request)
    {
        _logger.LogInformation($"[UNIVERSAL-ORCHESTRATION-API] Military-grade validation for {request.TargetModule}");

        try
        {
            var result = await _orchestrationService.ValidateMilitaryGradeAsync(request);
            
            if (result.Success)
            {
                return Ok(result);
            }
            else
            {
                return StatusCode(500, result);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[UNIVERSAL-ORCHESTRATION-API] Failed military-grade validation");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Orchestrate All.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("orchestrate/all")]
    [ProducesResponseType(typeof(AIOrchestrationResult), 200)]
    public async Task<IActionResult> OrchestrateAll()
    {
        _logger.LogInformation("[UNIVERSAL-ORCHESTRATION-API] Orchestrating ALL modules");

        var allModules = new List<string>
        {
            "KorePulse",
            "KoreID",
            "KoreRouter",
            "KoreBridge",
            "Escrow",
            "SmartContracts",
            "NvidiaAIFoundry",
            "KorePassport",
            "KoreNow",
            "SymbolicAI",
            "KoreVault",
            "KoreSettlement",
            "KoreSwiftNet",
            "KorePay",
            "FX",
            "Validation",
            "KoreLedger",
            "KoreOrchestrator",
            "BlockchainMonitor",
            "Stablecoin",
            "LiquidityCard",
            "CardProcessor",
            "Treasury",
            "Tokenization",
            "QuantumHandshake",
            "KoreValues",
            "KoreDoctor",
            "KoreGuard",
            "KoreOracle",
            "KoreMesh",
            "GlobalMesh",
            "KoreNation",
            "Morrison",
            "Sentinel",
            "ULL",
            "UCC",
            "UFG",
            "KCSA",
            "LICK",
            "Hummingbird",
            "SniffSniff",
            "Watchdog",
            "Monitoring",
            "PaymentReconciliation",
            "OnOffRamp",
            "BitcoinService",
            "CryptoHostService",
            "KoreTunnel",
            "ApiKoreMesh",
            "AzureAIFoundry",
            "AzureEventGrid",
            "DevinAI",
            "KoreAI",
            "MicrosoftFabric",
            "MSTeamsNotification",
            "SignalR",
            "Extensions",
            "Integrations",
            "KoreVaultDAO",
            "One.KoreNet"
        };

        var request = new AIOrchestrationRequest
        {
            TargetModules = allModules,
            OrchestrationMode = "parallel",
            EnableAI = true,
            EnableML = true,
            SecurityLevel = "MILITARY"
        };

        try
        {
            var result = await _orchestrationService.OrchestrateAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[UNIVERSAL-ORCHESTRATION-API] Failed to orchestrate all modules");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Integrate All Personas.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("integrate/all-personas")]
    [ProducesResponseType(typeof(List<CrossModuleIntegrationResult>), 200)]
    public async Task<IActionResult> IntegrateAllPersonas()
    {
        _logger.LogInformation("[UNIVERSAL-ORCHESTRATION-API] Integrating ALL personas");

        var personaIntegrations = new List<(string source, string target)>
        {
            ("KoreID", "KorePassport"),
            ("KoreID", "KorePulse"),
            ("KoreID", "Sentinel"),
            ("KorePulse", "KoreDoctor"),
            ("KorePulse", "Monitoring"),
            ("KorePulse", "Watchdog"),
            ("KoreRouter", "KoreSwiftNet"),
            ("KoreRouter", "KorePay"),
            ("KoreRouter", "FX"),
            ("KoreBridge", "BitcoinService"),
            ("KoreBridge", "KoreSettlement"),
            ("KoreBridge", "Escrow"),
            ("Escrow", "SmartContracts"),
            ("Escrow", "KoreVault"),
            ("SmartContracts", "BlockchainMonitor"),
            ("SmartContracts", "KoreChain"),
            ("NvidiaAIFoundry", "KoreAI"),
            ("NvidiaAIFoundry", "AzureAIFoundry"),
            ("NvidiaAIFoundry", "DevinAI"),
            ("SymbolicAI", "KoreOracle"),
            ("SymbolicAI", "Validation"),
            ("KoreNow", "KoreSettlement"),
            ("KoreNow", "KorePay"),
            ("KorePassport", "KoreID"),
            ("KorePassport", "Validation"),
            ("KoreVault", "KoreLedger"),
            ("KoreVault", "Treasury"),
            ("KoreSettlement", "ULL"),
            ("KoreSettlement", "KoreSwiftNet"),
            ("KoreOrchestrator", "Morrison"),
            ("KoreOrchestrator", "Enterprise.Orchestration"),
            ("Fabric", "ALL_MODULES"),
            ("AdmiralTogo", "NavalVault"),
            ("AdmiralTogo", "KoreSettlement"),
            ("CaptainBalto", "ArcticVault"),
            ("CaptainBalto", "KoreSettlement"),
            ("KingKong", "ApexVault"),
            ("KingKong", "Treasury"),
            ("KingKong", "KoreOrchestrator"),
            ("GeneralBenjii", "SupremeVault"),
            ("GeneralBenjii", "Treasury"),
            ("GeneralBenjii", "KoreOrchestrator"),
            ("TheCommander", "CommandVault"),
            ("TheCommander", "KoreSettlement"),
            ("TheCommander", "KoreOrchestrator"),
            ("EternalDragonKingdom", "DragonVault"),
            ("EternalDragonKingdom", "13RoyalDragonVaults"),
            ("EternalDragonKingdom", "Treasury")
        };

        var results = new List<CrossModuleIntegrationResult>();

        var tasks = personaIntegrations.Select(async integration =>
        {
            var request = new CrossModuleIntegrationRequest
            {
                SourceModule = integration.source,
                TargetModule = integration.target,
                IntegrationType = "bidirectional",
                EnableMonitoring = true,
                EnableAI = true
            };

            return await _orchestrationService.IntegrateCrossModuleAsync(request);
        });

        try
        {
            var integrationResults = await Task.WhenAll(tasks);
            results.AddRange(integrationResults);

            var successCount = results.Count(r => r.Success);
            _logger.LogInformation($"[UNIVERSAL-ORCHESTRATION-API] Integrated {successCount}/{results.Count} persona connections");

            return Ok(new
            {
                total_integrations = results.Count,
                successful = successCount,
                failed = results.Count - successCount,
                results = results
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[UNIVERSAL-ORCHESTRATION-API] Failed to integrate all personas");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Health.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("health")]
    public IActionResult Health()
    {
        return Ok(new
        {
            status = "healthy",
            service = "Universal AI/ML Orchestration",
            version = "77.7.7",
            capabilities = new[]
            {
                "AI/ML Orchestration",
                "Cross-Module Integration",
                "Military-Grade Validation",
                "NVIDIA AI Foundry Integration",
                "Symbolic AI Reasoning",
                "Real-Time Monitoring",
                "Persona Management",
                "Universal Identity (KoreID)",
                "Smart Contract Orchestration",
                "Bridge Coordination",
                "Quantum-Resistant Security",
                "Sovereign Agent Registry (Admiral Togo, Captain Balto, King Kong, General Benjii, The Commander, Eternal Dragon Kingdom)",
                "Genesis Apex Sovereign Quantum Audit Global Omega Infinity Celestial",
                "Full Sovereign Production State (Parallel 40, Repeat 5)",
                "All LICK Variants (any, uv, omniView, omegaCelestial, omegaUltraPrimeInfinity, omegaCelestialSovereign0, universal, sovereign)"
            },
            timestamp = DateTime.UtcNow
        });
    }

    /// <summary>
    /// Get Modules.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("modules")]
    public IActionResult GetModules()
    {
        var modules = new
        {
            core_modules = new[]
            {
                "KorePulse - Real-time monitoring and analytics",
                "KoreID - Universal identity management",
                "KoreRouter - Intelligent payment routing",
                "KoreBridge - Bitcoin-Fiat bridge",
                "KorePassport - Biometric verification",
                "KoreNow - Real-time processing",
                "KoreVault - Secure vault management",
                "KoreSettlement - Settlement orchestration",
                "KoreSwiftNet - SWIFT integration",
                "KorePay - Payment processing",
                "KoreLedger - Distributed ledger",
                "KoreOrchestrator - Master orchestration"
            },
            ai_ml_modules = new[]
            {
                "NvidiaAIFoundry - GPU-accelerated ML",
                "SymbolicAI - Symbolic reasoning",
                "KoreAI - AI integration",
                "AzureAIFoundry - Azure AI services",
                "DevinAI - Development AI assistant"
            },
            blockchain_modules = new[]
            {
                "Escrow - Smart contract escrow",
                "SmartContracts - Contract execution",
                "BlockchainMonitor - Chain monitoring",
                "Stablecoin - Stablecoin management",
                "BitcoinService - Bitcoin integration",
                "CryptoHostService - Crypto hosting",
                "Tokenization - Asset tokenization"
            },
            security_modules = new[]
            {
                "KoreGuard - Security enforcement",
                "QuantumHandshake - Quantum-resistant crypto",
                "Validation - Multi-layer validation",
                "LICK - Authentication service",
                "Sentinel - Security monitoring"
            },
            integration_modules = new[]
            {
                "Fabric - Universal integration layer",
                "KoreMesh - Mesh networking",
                "GlobalMesh - Global connectivity",
                "KoreTunnel - Secure tunneling",
                "SignalR - Real-time communication",
                "RabbitMQ - Message queuing",
                "Redis - Caching layer"
            },
            financial_modules = new[]
            {
                "FX - Foreign exchange",
                "Treasury - Treasury management",
                "LiquidityCard - Card liquidity",
                "CardProcessor - Card processing",
                "OnOffRamp - Fiat on/off ramp",
                "PaymentReconciliation - Payment reconciliation"
            },
            monitoring_modules = new[]
            {
                "KoreDoctor - Health diagnostics",
                "Watchdog - Service monitoring",
                "Monitoring - Infrastructure monitoring",
                "SniffSniff - Network analysis",
                "Hummingbird - Performance monitoring"
            },
            universal_modules = new[]
            {
                "ULL - Universal Liquidity Layer",
                "UCC - Universal Compliance Center",
                "UFG - Universal Financial Gateway",
                "Morrison - Universal orchestrator",
                "One.KoreNet - Unified platform"
            },
            sovereign_agent_modules = new[]
            {
                "AdmiralTogo - Naval Sovereign Commander (Maritime Operations)",
                "CaptainBalto - Arctic Expedition Sovereign Commander (Frontier Operations)",
                "KingKong - Apex Sovereign Commander & MASS Co-Creator (Global Dominion)",
                "GeneralBenjii - Supreme Sovereign Authority & MASS Co-Founder (Supreme Governance)",
                "TheCommander - Sovereign Operations Commander (Tactical Command)",
                "EternalDragonKingdom - Eternal Dragon Kingdom Sovereign Dominion (Royal Treasury)"
            },
            production_state = new
            {
                state = "FULL_SOVEREIGN",
                parallelism = 40,
                repeat_cycles = 5,
                lick_variants = new[] { "any", "uv", "omniView", "omegaCelestial", "omegaUltraPrimeInfinity", "omegaCelestialSovereign0", "universal", "sovereign" },
                active_modes = new[] { "genesis", "apex", "sovereign", "quantum", "audit", "global", "omega", "infinity", "celestial" },
                orchestration_level = "GENESIS_APEX_SOVEREIGN_QUANTUM_AUDIT_GLOBAL_OMEGA_INFINITY_CELESTIAL"
            }
        };

        return Ok(modules);
    }
}
