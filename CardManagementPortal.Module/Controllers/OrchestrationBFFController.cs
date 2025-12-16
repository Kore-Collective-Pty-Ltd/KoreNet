using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using System.Net.Http;
using System.Text;
using System.Text.Json;

namespace CardManagementPortal.Module.Controllers;

/// <summary>
/// </summary>
[ApiController]
[Route("api/bff/orchestration")]
[Authorize]
public class OrchestrationBFFController : ControllerBase
{
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly ILogger<OrchestrationBFFController> _logger;
    private readonly IConfiguration _configuration;

    public OrchestrationBFFController(
        IHttpClientFactory httpClientFactory,
        ILogger<OrchestrationBFFController> logger,
        IConfiguration configuration)
    {
        _httpClientFactory = httpClientFactory;
        _logger = logger;
        _configuration = configuration;
    }

    /// <summary>
    /// Sanitizes user input for safe logging by removing newlines and control characters
    /// to prevent log injection attacks
    /// </summary>
    private static string? SanitizeLogInput(string? input)
    {
        if (string.IsNullOrEmpty(input))
            return input;
        
        return input
            .Replace("\r", "")
            .Replace("\n", "")
            .Replace("\t", " ");
    }

    #region Orchestration Core

    /// <summary>
    /// </summary>
    [HttpPost("execute")]
    public async Task<IActionResult> ExecuteOrchestration([FromBody] OrchestrationRequest request)
    {
        try
        {
            var userEmail = User.Claims.FirstOrDefault(c => c.Type == "email")?.Value;
            var userId = User.Claims.FirstOrDefault(c => c.Type == "sub")?.Value;

            _logger.LogInformation("Executing orchestration for user {Email}, type {Type}", userEmail, request.OrchestrationType);

            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            
            var orchestrationPayload = new
            {
                requestId = Guid.NewGuid().ToString(),
                userId = userId,
                userEmail = userEmail,
                level = "PrimeSovereignInfinityPlusPlusPlus",
                orchestrationType = request.OrchestrationType,
                enableBlockchainIntegration = true,
                enableCrossLevelIntegration = true,
                enableCrossModuleIntegration = true,
                enableAIIntegration = true,
                enableKorePulseIntegration = true,
                enableKoreIDIntegration = true,
                enableKoreRouterIntegration = true,
                enableKoreNowIntegration = true,
                enablePassportIntegration = true,
                enableSymbolicIntegration = true,
                enableOmegaCelestialUltra = true,
                enableQuantumSecurity = true,
                enableSovereignMode = true,
                omegaSecurityLevel = "PrimeSovereignInfinityPlusPlusPlus",
                lickEnabled = true,
                uvEnabled = true,
                omnivisionEnabled = true,
                omegaCelestialUltraEnabled = true,
                parameters = request.Parameters
            };

            var response = await orchestratorClient.PostAsync(
                "/api/orchestrator/execute",
                new StringContent(JsonSerializer.Serialize(orchestrationPayload), Encoding.UTF8, "application/json")
            );

            if (!response.IsSuccessStatusCode)
            {
                var error = await response.Content.ReadAsStringAsync();
                _logger.LogError("Orchestration failed: {Error}", error);
                return StatusCode((int)response.StatusCode, new { error = "Orchestration failed", details = error });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing orchestration");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpGet("capabilities")]
    public async Task<IActionResult> GetCapabilities([FromQuery] string? level = "Military")
    {
        try
        {
            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            var response = await orchestratorClient.GetAsync($"/api/orchestrator/capabilities?level={level}");

            if (!response.IsSuccessStatusCode)
            {
                return StatusCode((int)response.StatusCode, new { error = "Failed to fetch capabilities" });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching capabilities");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    #endregion

    #region KoreRouter Integration

    /// <summary>
    /// </summary>
    [HttpPost("router/intelligent")]
    public async Task<IActionResult> IntelligentRouting([FromBody] RoutingRequest request)
    {
        try
        {
            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            
            var payload = new
            {
                routingData = request.RoutingData,
                optimizationStrategy = "ai_powered",
                loadBalancing = true,
                intelligentFailover = true,
                crossModuleRouting = true,
                performanceMonitoring = true,
                omegaSecurityLevel = "PrimeSovereignInfinityPlusPlusPlus",
                enableOmegaCelestialUltra = true,
                enableQuantumSecurity = true,
                lickEnabled = true,
                uvEnabled = true,
                omnivisionEnabled = true
            };

            var response = await orchestratorClient.PostAsync(
                "/api/orchestrator/korerouter/intelligent",
                new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json")
            );

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error in intelligent routing");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    #endregion

    #region KoreOracle Integration

    /// <summary>
    /// </summary>
    [HttpPost("oracle/enrich")]
    public async Task<IActionResult> OracleEnrichment([FromBody] OracleRequest request)
    {
        try
        {
            var oracleClient = _httpClientFactory.CreateClient("KoreOracleAPI");
            
            var payload = new
            {
                operation = "enrich",
                parameters = request.Parameters
            };

            var response = await oracleClient.PostAsync(
                "/api/oracle/process",
                new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json")
            );

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error in oracle enrichment");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    #endregion

    #region Sovereign Passport / KoreNation

    /// <summary>
    /// </summary>
    [HttpPost("passport/issue")]
    public async Task<IActionResult> IssueSovereignPassport([FromBody] PassportRequest request)
    {
        try
        {
            var userEmail = User.Claims.FirstOrDefault(c => c.Type == "email")?.Value;
            var koreId = User.Claims.FirstOrDefault(c => c.Type == "kore_id")?.Value;

            _logger.LogInformation("Issuing sovereign passport for {Email}", userEmail);

            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            
            var payload = new
            {
                koreId = koreId ?? request.KoreId,
                passportType = "SOVEREIGN_GLOBAL_MILITARY",
                attributes = new
                {
                    level = "PrimeSovereignInfinityPlusPlusPlus",
                    expertStatus = "World Expert Omniversal Military Global Sovereign",
                    globalAccess = true,
                    militaryGrade = true,
                    universalRights = true,
                    omniversalCapabilities = true,
                    citizenshipLevel = "FULL_CITIZEN",
                    omegaCelestialUltraEnabled = true,
                    quantumSecurityEnabled = true
                },
                verifiableCredentials = true,
                biometricRequired = request.BiometricRequired,
                crossReferenceCheck = true,
                omegaSecurityLevel = "PrimeSovereignInfinityPlusPlusPlus",
                enableOmegaCelestialUltra = true,
                enableQuantumSecurity = true,
                lickEnabled = true,
                uvEnabled = true,
                omnivisionEnabled = true
            };

            var response = await orchestratorClient.PostAsync(
                "/api/orchestrator/koreid/verify",
                new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json")
            );

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error issuing sovereign passport");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpPost("nation/validate")]
    public async Task<IActionResult> ValidateCitizenship([FromBody] CitizenshipRequest request)
    {
        try
        {
            var koreNationClient = _httpClientFactory.CreateClient("KoreNationAPI");
            
            var payload = new
            {
                koreId = request.KoreId,
                citizenType = request.CitizenType ?? "FULL_CITIZEN",
                validationLevel = "COMPREHENSIVE"
            };

            var response = await koreNationClient.PostAsync(
                "/api/nation/validate",
                new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json")
            );

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating citizenship");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    #endregion

    #region Escrow & Smart Contracts

    /// <summary>
    /// </summary>
    [HttpPost("escrow/create")]
    public async Task<IActionResult> CreateEscrow([FromBody] EscrowRequest request)
    {
        try
        {
            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            
            var payload = new
            {
                contractAddress = request.ContractAddress,
                operation = "CREATE",
                requireMultiSig = request.RequireMultiSig,
                network = request.Network ?? "ethereum",
                consensusValidation = true,
                auditTrail = true,
                amount = request.Amount,
                currency = request.Currency,
                releaseConditions = request.ReleaseConditions
            };

            var response = await orchestratorClient.PostAsync(
                "/api/orchestrator/escrow/smart-contract",
                new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json")
            );

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating escrow");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpPost("escrow/release")]
    public async Task<IActionResult> ReleaseEscrow([FromBody] EscrowReleaseRequest request)
    {
        try
        {
            var escrowClient = _httpClientFactory.CreateClient("EscrowAPI");
            
            var payload = new
            {
                escrowId = request.EscrowId,
                releaseType = "FULL",
                validationRequired = true,
                multiSigApproval = request.RequireMultiSig
            };

            var response = await escrowClient.PostAsync(
                "/api/escrow/release",
                new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json")
            );

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error releasing escrow");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    #endregion

    #region Blockchain Integration

    /// <summary>
    /// </summary>
    [HttpPost("blockchain/execute")]
    public async Task<IActionResult> ExecuteBlockchainTransaction([FromBody] BlockchainRequest request)
    {
        try
        {
            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            
            var payload = new
            {
                blockchainRequest = new
                {
                    network = request.Network,
                    operation = request.Operation,
                    contractAddress = request.ContractAddress,
                    parameters = request.Parameters
                },
                orchestrationMode = "comprehensive",
                consensusRequired = true,
                smartContractValidation = true
            };

            var response = await orchestratorClient.PostAsync(
                "/api/orchestrator/blockchain",
                new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json")
            );

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing blockchain transaction");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpGet("blockchain/status")]
    public async Task<IActionResult> GetBlockchainStatus()
    {
        try
        {
            var blockchainClient = _httpClientFactory.CreateClient("BlockchainAPI");
            var response = await blockchainClient.GetAsync("/api/blockchain/status");

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching blockchain status");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    #endregion

    #region KoreNow Real-Time Processing

    /// <summary>
    /// </summary>
    [HttpPost("korenow/instant")]
    public async Task<IActionResult> ProcessInstant([FromBody] InstantRequest request)
    {
        try
        {
            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            
            var payload = new
            {
                operation = request.Operation,
                priorityLevel = "critical",
                realTimeProcessing = true,
                crossModuleCoordination = true,
                validationMode = "fast_track"
            };

            var response = await orchestratorClient.PostAsync(
                "/api/orchestrator/korenow/instant",
                new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json")
            );

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing instant transaction");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    #endregion

    #region Monitoring & Validation

    /// <summary>
    /// </summary>
    [HttpGet("monitoring/metrics")]
    public async Task<IActionResult> GetMonitoringMetrics([FromQuery] string? serviceName = null)
    {
        try
        {
            var services = serviceName != null 
                ? new[] { serviceName }
                : new[] { "KoreRouter", "KoreOracle", "KoreNation", "KoreNow", "Escrow", "Blockchain", "KorePulse", "KoreID" };

            var tasks = services.Select(async service =>
            {
                try
                {
                    var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
                    var response = await orchestratorClient.GetAsync($"/api/orchestrator/metrics/{service}");
                    
                    if (response.IsSuccessStatusCode)
                    {
                        var data = await response.Content.ReadAsStringAsync();
                        return (service, data, true);
                    }
                    return (service, "{}", false);
                }
                catch
                {
                    return (service, "{}", false);
                }
            });

            var results = await Task.WhenAll(tasks);
            
            var metrics = results.ToDictionary(
                r => r.service,
                r => new { data = r.Item2, healthy = r.Item3 }
            );

            return Ok(new
            {
                timestamp = DateTime.UtcNow,
                metrics = metrics,
                overallHealth = results.All(r => r.Item3) ? "healthy" : "degraded"
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching monitoring metrics");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpPost("validate")]
    public async Task<IActionResult> ValidateRequest([FromBody] OrchestrationRequest request)
    {
        try
        {
            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            
            var payload = new
            {
                requestId = Guid.NewGuid().ToString(),
                orchestrationType = request.OrchestrationType,
                parameters = request.Parameters
            };

            var response = await orchestratorClient.PostAsync(
                "/api/orchestrator/validate",
                new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json")
            );

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating request");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpGet("ecosystem/comprehensive")]
    public async Task<IActionResult> GetComprehensiveEcosystemStatus()
    {
        try
        {
            var services = new[]
            {
                ("KoreOrchestrator", "KoreOrchestratorAPI", "/api/orchestrator/health"),
                ("KoreRouter", "KoreRouterAPI", "/health"),
                ("KoreOracle", "KoreOracleAPI", "/health"),
                ("KoreNation", "KoreNationAPI", "/health"),
                ("KoreNow", "KoreNowAPI", "/health"),
                ("KoreID", "KoreIDAPI", "/health"),
                ("KorePulse", "KorePulseAPI", "/health"),
                ("Escrow", "EscrowAPI", "/health"),
                ("Blockchain", "BlockchainAPI", "/health"),
                ("Settlement", "SettlementAPI", "/health"),
                ("Compliance", "ComplianceAPI", "/health"),
                ("FraudDetection", "FraudDetectionAPI", "/health")
            };

            var tasks = services.Select(async s =>
            {
                try
                {
                    var client = _httpClientFactory.CreateClient(s.Item2);
                    var response = await client.GetAsync(s.Item3);
                    return (s.Item1, response.IsSuccessStatusCode);
                }
                catch
                {
                    return (s.Item1, false);
                }
            });

            var results = await Task.WhenAll(tasks);
            var status = results.ToDictionary(r => r.Item1, r => r.Item2);

            return Ok(new
            {
                timestamp = DateTime.UtcNow,
                services = status,
                overallHealth = status.Values.All(h => h) ? "healthy" : "degraded",
                integrationStatus = new
                {
                    crossModuleIntegration = "enabled",
                    crossLevelIntegration = "enabled",
                    blockchainIntegration = "enabled",
                    aiIntegration = "enabled",
                    symbolicIntegration = "enabled",
                    universalCapabilities = "enabled",
                    omniversalCapabilities = "enabled"
                }
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching comprehensive ecosystem status");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    #endregion

    #region Cross-Module Coordination

    /// <summary>
    /// </summary>
    [HttpPost("cross-module/coordinate")]
    public async Task<IActionResult> CrossModuleCoordination([FromBody] CrossModuleRequest request)
    {
        try
        {
            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            
            var payload = new
            {
                modules = request.Modules,
                coordinationStrategy = "comprehensive",
                synchronizationMode = "real_time",
                validationLevel = "military_grade",
                aiOptimization = true,
                monitoringEnabled = true
            };

            var response = await orchestratorClient.PostAsync(
                "/api/orchestrator/cross-module/coordinate",
                new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json")
            );

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error in cross-module coordination");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    #endregion

    #region Omega Celestial Portal Integration

    /// <summary>
    /// Get comprehensive omega portal overview with all module statuses
    /// </summary>
    [HttpGet("omega/overview")]
    public async Task<IActionResult> GetOmegaPortalOverview()
    {
        try
        {
            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            var response = await orchestratorClient.GetAsync("/api/orchestrator/omega-portal/auto-approve/overview");

            if (!response.IsSuccessStatusCode)
            {
                _logger.LogWarning("Omega portal overview request failed with status {Status}", response.StatusCode);
                return StatusCode((int)response.StatusCode, new { error = "Failed to fetch omega portal overview" });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching omega portal overview");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// Get omega system health status
    /// </summary>
    [HttpGet("omega/health")]
    public async Task<IActionResult> GetOmegaSystemHealth()
    {
        try
        {
            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            var response = await orchestratorClient.GetAsync("/api/orchestrator/omega-portal/auto-approve/health");

            if (!response.IsSuccessStatusCode)
            {
                return StatusCode((int)response.StatusCode, new { error = "Failed to fetch omega system health" });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching omega system health");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// Get all omega module statuses
    /// </summary>
    [HttpGet("omega/modules")]
    public async Task<IActionResult> GetOmegaModuleStatuses()
    {
        try
        {
            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            var response = await orchestratorClient.GetAsync("/api/orchestrator/omega-portal/auto-approve/modules");

            if (!response.IsSuccessStatusCode)
            {
                return StatusCode((int)response.StatusCode, new { error = "Failed to fetch omega module statuses" });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching omega module statuses");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// Get cross-module integration status
    /// </summary>
    [HttpGet("omega/integration")]
    public async Task<IActionResult> GetOmegaIntegrationStatus()
    {
        try
        {
            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            var response = await orchestratorClient.GetAsync("/api/orchestrator/omega-portal/auto-approve/integration");

            if (!response.IsSuccessStatusCode)
            {
                return StatusCode((int)response.StatusCode, new { error = "Failed to fetch omega integration status" });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching omega integration status");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// Get quantum security status
    /// </summary>
    [HttpGet("omega/quantum")]
    public async Task<IActionResult> GetOmegaQuantumStatus()
    {
        try
        {
            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            var response = await orchestratorClient.GetAsync("/api/orchestrator/omega-portal/auto-approve/quantum");

            if (!response.IsSuccessStatusCode)
            {
                return StatusCode((int)response.StatusCode, new { error = "Failed to fetch quantum security status" });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching quantum security status");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// Get omega blockchain network status
    /// </summary>
    [HttpGet("omega/blockchain")]
    public async Task<IActionResult> GetOmegaBlockchainStatus()
    {
        try
        {
            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            var response = await orchestratorClient.GetAsync("/api/orchestrator/omega-portal/auto-approve/blockchain");

            if (!response.IsSuccessStatusCode)
            {
                return StatusCode((int)response.StatusCode, new { error = "Failed to fetch blockchain status" });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching omega blockchain status");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// Get treasury hub status via omega portal
    /// </summary>
    [HttpGet("omega/treasury")]
    public async Task<IActionResult> GetOmegaTreasuryStatus()
    {
        try
        {
            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            var response = await orchestratorClient.GetAsync("/api/orchestrator/omega-portal/treasury/status");

            if (!response.IsSuccessStatusCode)
            {
                return StatusCode((int)response.StatusCode, new { error = "Failed to fetch treasury status" });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching omega treasury status");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// Execute treasury operation via omega portal
    /// </summary>
    [HttpPost("omega/treasury/execute")]
    public async Task<IActionResult> ExecuteOmegaTreasuryOperation([FromBody] OmegaTreasuryRequest request)
    {
        try
        {
            var userEmail = SanitizeLogInput(User.Claims.FirstOrDefault(c => c.Type == "email")?.Value);
            var operationType = SanitizeLogInput(request.OperationType);
            _logger.LogInformation("Executing omega treasury operation for user {Email}, type {Type}", userEmail, operationType);

            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            var response = await orchestratorClient.PostAsync(
                "/api/orchestrator/omega-portal/treasury/execute",
                new StringContent(JsonSerializer.Serialize(request), Encoding.UTF8, "application/json")
            );

            if (!response.IsSuccessStatusCode)
            {
                var error = await response.Content.ReadAsStringAsync();
                return StatusCode((int)response.StatusCode, new { error = "Treasury operation failed", details = error });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing omega treasury operation");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// Get global audit overview via omega portal
    /// </summary>
    [HttpGet("omega/audit/overview")]
    public async Task<IActionResult> GetOmegaAuditOverview()
    {
        try
        {
            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            var response = await orchestratorClient.GetAsync("/api/orchestrator/omega-portal/audit/overview");

            if (!response.IsSuccessStatusCode)
            {
                return StatusCode((int)response.StatusCode, new { error = "Failed to fetch audit overview" });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching omega audit overview");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// Execute global audit via omega portal
    /// </summary>
    [HttpPost("omega/audit/execute")]
    public async Task<IActionResult> ExecuteOmegaGlobalAudit([FromBody] OmegaAuditRequest request)
    {
        try
        {
            var userEmail = SanitizeLogInput(User.Claims.FirstOrDefault(c => c.Type == "email")?.Value);
            _logger.LogInformation("Executing omega global audit for user {Email}", userEmail);

            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            var response = await orchestratorClient.PostAsync(
                "/api/orchestrator/omega-portal/audit/execute",
                new StringContent(JsonSerializer.Serialize(request), Encoding.UTF8, "application/json")
            );

            if (!response.IsSuccessStatusCode)
            {
                var error = await response.Content.ReadAsStringAsync();
                return StatusCode((int)response.StatusCode, new { error = "Audit execution failed", details = error });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing omega global audit");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// Get comprehensive audit trail via omega portal
    /// </summary>
    [HttpGet("omega/audit/trail")]
    public async Task<IActionResult> GetOmegaAuditTrail(
        [FromQuery] DateTime startDate,
        [FromQuery] DateTime endDate,
        [FromQuery] string? moduleFilter = null)
    {
        try
        {
            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            var url = $"/api/orchestrator/omega-portal/audit/trail?startDate={startDate:O}&endDate={endDate:O}";
            if (!string.IsNullOrEmpty(moduleFilter))
            {
                url += $"&moduleFilter={moduleFilter}";
            }

            var response = await orchestratorClient.GetAsync(url);

            if (!response.IsSuccessStatusCode)
            {
                return StatusCode((int)response.StatusCode, new { error = "Failed to fetch audit trail" });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching omega audit trail");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// Get OneKore status via omega portal
    /// </summary>
    [HttpGet("omega/onekore/status")]
    public async Task<IActionResult> GetOmegaOneKoreStatus()
    {
        try
        {
            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            var response = await orchestratorClient.GetAsync("/api/orchestrator/omega-portal/onekore/status");

            if (!response.IsSuccessStatusCode)
            {
                return StatusCode((int)response.StatusCode, new { error = "Failed to fetch OneKore status" });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching omega OneKore status");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// Get KoreHQ dashboard via omega portal
    /// </summary>
    [HttpGet("omega/korehq/dashboard")]
    public async Task<IActionResult> GetOmegaKoreHQDashboard()
    {
        try
        {
            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            var response = await orchestratorClient.GetAsync("/api/orchestrator/omega-portal/korehq/dashboard");

            if (!response.IsSuccessStatusCode)
            {
                return StatusCode((int)response.StatusCode, new { error = "Failed to fetch KoreHQ dashboard" });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching omega KoreHQ dashboard");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// Get KoreNation status via omega portal
    /// </summary>
    [HttpGet("omega/korenation/status")]
    public async Task<IActionResult> GetOmegaKoreNationStatus()
    {
        try
        {
            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            var response = await orchestratorClient.GetAsync("/api/orchestrator/omega-portal/korenation/status");

            if (!response.IsSuccessStatusCode)
            {
                return StatusCode((int)response.StatusCode, new { error = "Failed to fetch KoreNation status" });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching omega KoreNation status");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// Perform comprehensive omega health check
    /// </summary>
    [HttpPost("omega/health/check")]
    public async Task<IActionResult> PerformOmegaHealthCheck()
    {
        try
        {
            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            var response = await orchestratorClient.PostAsync(
                "/api/orchestrator/omega-portal/health/check",
                new StringContent("{}", Encoding.UTF8, "application/json")
            );

            if (!response.IsSuccessStatusCode)
            {
                return StatusCode((int)response.StatusCode, new { error = "Health check failed" });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error performing omega health check");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// Generate omega report
    /// </summary>
    [HttpPost("omega/reports/generate")]
    public async Task<IActionResult> GenerateOmegaReport([FromBody] OmegaReportRequest request)
    {
        try
        {
            var userEmail = SanitizeLogInput(User.Claims.FirstOrDefault(c => c.Type == "email")?.Value);
            var reportType = SanitizeLogInput(request.ReportType);
            _logger.LogInformation("Generating omega report for user {Email}, type {Type}", userEmail, reportType);

            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            var response = await orchestratorClient.PostAsync(
                "/api/orchestrator/omega-portal/reports/generate",
                new StringContent(JsonSerializer.Serialize(request), Encoding.UTF8, "application/json")
            );

            if (!response.IsSuccessStatusCode)
            {
                var error = await response.Content.ReadAsStringAsync();
                return StatusCode((int)response.StatusCode, new { error = "Report generation failed", details = error });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error generating omega report");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    #endregion
}

#region Request Models

public record OrchestrationRequest(
    string OrchestrationType,
    Dictionary<string, object> Parameters
);

public record RoutingRequest(
    Dictionary<string, object> RoutingData
);

public record OracleRequest(
    Dictionary<string, object> Parameters
);

public record PassportRequest(
    string? KoreId,
    bool BiometricRequired
);

public record CitizenshipRequest(
    string KoreId,
    string? CitizenType
);

public record EscrowRequest(
    string? ContractAddress,
    bool RequireMultiSig,
    string? Network,
    decimal Amount,
    string Currency,
    Dictionary<string, object>? ReleaseConditions
);

public record EscrowReleaseRequest(
    string EscrowId,
    bool RequireMultiSig
);

public record BlockchainRequest(
    string Network,
    string Operation,
    string? ContractAddress,
    Dictionary<string, object> Parameters
);

public record InstantRequest(
    Dictionary<string, object> Operation
);

public record CrossModuleRequest(
    List<string> Modules
);

public record OmegaTreasuryRequest(
    string OperationType,
    string? VaultId,
    decimal? Amount,
    string? Currency,
    Dictionary<string, object>? Parameters
);

public record OmegaAuditRequest(
    string AuditType,
    string? Scope,
    List<string>? Modules,
    Dictionary<string, object>? Parameters
);

public record OmegaReportRequest(
    string ReportType,
    DateTime? StartDate,
    DateTime? EndDate,
    List<string>? Modules,
    string? Format,
    Dictionary<string, object>? Parameters
);

#endregion
