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
    private sealed record DataSourceProbe(
        string Id,
        string Name,
        string Domain,
        string ClientName,
        string HealthPath,
        bool Required);

    private static readonly DataSourceProbe[] DataSourceProbes =
    [
        new("router", "KoreRouter", "Connectivity", "KoreRouterAPI", "/health", true),
        new("oracle", "KoreOracle", "Market data", "KoreOracleAPI", "/health", false),
        new("pulse", "KorePulse", "Monitoring", "KorePulseAPI", "/health", false),
        new("orchestrator", "KoreOrchestrator", "Orchestration", "KoreOrchestratorAPI", "/health", false),
        new("money-supply", "Money Supply", "M0-M4", "MoneySupplyAPI", "/health", false),
        new("vault", "KoreVault", "Custody", "KoreVaultAPI", "/health", true),
        new("ledger", "KoreLedger", "Ledger", "KoreLedgerAPI", "/health", true),
        new("settlement", "KoreSettlement", "Settlement", "SettlementAPI", "/health", true),
        new("corridors", "Corridor Management", "Connectivity", "CorridorAPI", "/health", true),
        new("trading", "Tier One Trading", "Trading", "TierOneTradingAPI", "/health", true),
    ];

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
    /// Creates an HttpClient with the user's Authorization header forwarded for service-to-service authentication
    /// </summary>
    private HttpClient CreateAuthenticatedClient(string clientName)
    {
        var client = _httpClientFactory.CreateClient(clientName);
        
        // Forward the Authorization header from the incoming request to the downstream service
        var authHeader = HttpContext.Request.Headers["Authorization"].ToString();
        if (!string.IsNullOrWhiteSpace(authHeader))
        {
            if (System.Net.Http.Headers.AuthenticationHeaderValue.TryParse(authHeader, out var headerValue))
            {
                client.DefaultRequestHeaders.Authorization = headerValue;
            }
        }
        
        return client;
    }

    private IActionResult EmptyUpstreamResponse(string operation, string source) =>
        StatusCode(StatusCodes.Status502BadGateway, new
        {
            error = "UPSTREAM_RESPONSE_EMPTY",
            operation,
            source,
            success = false
        });

    private new IActionResult Content(string content, string contentType)
    {
        if (string.IsNullOrWhiteSpace(content))
        {
            return EmptyUpstreamResponse("orchestration-response", "downstream-service");
        }

        if (string.Equals(contentType, "application/json", StringComparison.OrdinalIgnoreCase))
        {
            try
            {
                using var _ = JsonDocument.Parse(content);
            }
            catch (JsonException)
            {
                return StatusCode(StatusCodes.Status502BadGateway, new
                {
                    error = "UPSTREAM_RESPONSE_INVALID_JSON",
                    source = "downstream-service",
                    success = false
                });
            }
        }

        return base.Content(content, contentType);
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

            var orchestratorClient = CreateAuthenticatedClient("KoreOrchestratorAPI");
            
            var orchestrationPayload = new
            {
                requestId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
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
            var orchestratorClient = CreateAuthenticatedClient("KoreOrchestratorAPI");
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
            var orchestratorClient = CreateAuthenticatedClient("KoreOrchestratorAPI");
            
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
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("Intelligent routing failed with status {StatusCode}: {Error}", response.StatusCode, result);
                return StatusCode((int)response.StatusCode, new { error = "Intelligent routing failed", details = string.IsNullOrWhiteSpace(result) ? response.ReasonPhrase : result });
            }
            if (string.IsNullOrWhiteSpace(result))
            {
                return EmptyUpstreamResponse("intelligent-routing", "KoreOrchestratorAPI");
            }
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
            var oracleClient = CreateAuthenticatedClient("KoreOracleAPI");
            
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
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("Oracle enrichment failed with status {StatusCode}: {Error}", response.StatusCode, result);
                return StatusCode((int)response.StatusCode, new { error = "Oracle enrichment failed", details = string.IsNullOrWhiteSpace(result) ? response.ReasonPhrase : result });
            }
            if (string.IsNullOrWhiteSpace(result))
            {
                return EmptyUpstreamResponse("oracle-enrichment", "KoreOracleAPI");
            }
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

            var orchestratorClient = CreateAuthenticatedClient("KoreOrchestratorAPI");
            
            var payload = new
            {
                koreId = koreId ?? request.KoreId,
                verifiableCredentials = true,
                biometricRequired = request.BiometricRequired,
                crossReferenceCheck = true
            };

            var response = await orchestratorClient.PostAsync(
                "/api/orchestrator/koreid/verify",
                new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json")
            );

            var result = await response.Content.ReadAsStringAsync();
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("Passport issuance failed with status {StatusCode}: {Error}", response.StatusCode, result);
                return StatusCode((int)response.StatusCode, new { error = "Passport issuance failed", details = string.IsNullOrWhiteSpace(result) ? response.ReasonPhrase : result });
            }
            if (string.IsNullOrWhiteSpace(result))
            {
                return EmptyUpstreamResponse("passport-issuance", "KoreOrchestratorAPI");
            }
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
            var koreNationClient = CreateAuthenticatedClient("KoreNationAPI");
            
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
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("Citizenship validation failed with status {StatusCode}: {Error}", response.StatusCode, result);
                return StatusCode((int)response.StatusCode, new { error = "Citizenship validation failed", details = string.IsNullOrWhiteSpace(result) ? response.ReasonPhrase : result });
            }
            if (string.IsNullOrWhiteSpace(result))
            {
                return EmptyUpstreamResponse("citizenship-validation", "KoreNationAPI");
            }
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
            var orchestratorClient = CreateAuthenticatedClient("KoreOrchestratorAPI");
            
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
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("Escrow creation failed with status {StatusCode}: {Error}", response.StatusCode, result);
                return StatusCode((int)response.StatusCode, new { error = "Escrow creation failed", details = string.IsNullOrWhiteSpace(result) ? response.ReasonPhrase : result });
            }
            if (string.IsNullOrWhiteSpace(result))
            {
                return EmptyUpstreamResponse("escrow-create", "KoreOrchestratorAPI");
            }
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
            var escrowClient = CreateAuthenticatedClient("EscrowAPI");
            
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
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("Escrow release failed with status {StatusCode}: {Error}", response.StatusCode, result);
                return StatusCode((int)response.StatusCode, new { error = "Escrow release failed", details = string.IsNullOrWhiteSpace(result) ? response.ReasonPhrase : result });
            }
            if (string.IsNullOrWhiteSpace(result))
            {
                return EmptyUpstreamResponse("escrow-release", "EscrowAPI");
            }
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
            var orchestratorClient = CreateAuthenticatedClient("KoreOrchestratorAPI");
            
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
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("Blockchain transaction failed with status {StatusCode}: {Error}", response.StatusCode, result);
                return StatusCode((int)response.StatusCode, new { error = "Blockchain transaction failed", details = string.IsNullOrWhiteSpace(result) ? response.ReasonPhrase : result });
            }
            if (string.IsNullOrWhiteSpace(result))
            {
                return EmptyUpstreamResponse("blockchain-execute", "KoreOrchestratorAPI");
            }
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
            var blockchainClient = CreateAuthenticatedClient("BlockchainAPI");
            var response = await blockchainClient.GetAsync("/api/blockchain/status");

            var result = await response.Content.ReadAsStringAsync();
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("Blockchain status fetch failed with status {StatusCode}: {Error}", response.StatusCode, result);
                return StatusCode((int)response.StatusCode, new { error = "Blockchain status fetch failed", details = string.IsNullOrWhiteSpace(result) ? response.ReasonPhrase : result });
            }
            if (string.IsNullOrWhiteSpace(result))
            {
                return EmptyUpstreamResponse("blockchain-status", "BlockchainAPI");
            }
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
            var orchestratorClient = CreateAuthenticatedClient("KoreOrchestratorAPI");
            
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
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("Instant processing failed with status {StatusCode}: {Error}", response.StatusCode, result);
                return StatusCode((int)response.StatusCode, new { error = "Instant processing failed", details = string.IsNullOrWhiteSpace(result) ? response.ReasonPhrase : result });
            }
            if (string.IsNullOrWhiteSpace(result))
            {
                return EmptyUpstreamResponse("instant-processing", "KoreOrchestratorAPI");
            }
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

    [HttpGet("data-sources")]
    public async Task<IActionResult> GetDataSources(CancellationToken cancellationToken)
    {
        var correlationId = HttpContext.Request.Headers["X-Correlation-ID"].FirstOrDefault()
            ?? Guid.NewGuid().ToString();
        var tasks = DataSourceProbes.Select(async source =>
        {
            try
            {
                var client = CreateAuthenticatedClient(source.ClientName);
                using var response = await client.GetAsync(source.HealthPath, cancellationToken);
                return new
                {
                    source.Id,
                    source.Name,
                    source.Domain,
                    source.Required,
                    State = response.IsSuccessStatusCode ? "ACTIVE" : "UNAVAILABLE",
                    StatusCode = (int)response.StatusCode,
                };
            }
            catch (Exception ex)
            {
                _logger.LogWarning(
                    ex,
                    "Datasource probe failed for {SourceId} with correlation {CorrelationId}",
                    source.Id,
                    correlationId);
                return new
                {
                    source.Id,
                    source.Name,
                    source.Domain,
                    source.Required,
                    State = "UNAVAILABLE",
                    StatusCode = 0,
                };
            }
        });

        var sources = await Task.WhenAll(tasks);
        return Ok(new
        {
            correlationId,
            observedAtUtc = DateTime.UtcNow,
            sources,
            monetaryAggregates = new[]
            {
                new { code = "M0", state = "CALCULATOR_AVAILABLE_SOURCE_REQUIRED", valueProvided = false, sourceIds = new[] { "money-supply" } },
                new { code = "M1", state = "CALCULATOR_AVAILABLE_SOURCE_REQUIRED", valueProvided = false, sourceIds = new[] { "ledger", "vault" } },
                new { code = "M2", state = "CALCULATOR_AVAILABLE_SOURCE_REQUIRED", valueProvided = false, sourceIds = new[] { "ledger", "vault" } },
                new { code = "M3", state = "CALCULATOR_AVAILABLE_SOURCE_REQUIRED", valueProvided = false, sourceIds = new[] { "ledger", "vault" } },
                new { code = "M4", state = "CALCULATOR_AVAILABLE_SOURCE_REQUIRED", valueProvided = false, sourceIds = new[] { "ledger", "vault", "oracle" } },
            },
            allRequiredActive = sources.Where(source => source.Required).All(source => source.State == "ACTIVE"),
            financialMutationEnabled = false,
            autonomousMintingEnabled = false,
        });
    }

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
                    var orchestratorClient = CreateAuthenticatedClient("KoreOrchestratorAPI");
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
            var orchestratorClient = CreateAuthenticatedClient("KoreOrchestratorAPI");
            
            var payload = new
            {
                requestId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                orchestrationType = request.OrchestrationType,
                parameters = request.Parameters
            };

            var response = await orchestratorClient.PostAsync(
                "/api/orchestrator/validate",
                new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json")
            );

            var result = await response.Content.ReadAsStringAsync();
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("Request validation failed with status {StatusCode}: {Error}", response.StatusCode, result);
                return StatusCode((int)response.StatusCode, new { error = "Request validation failed", details = string.IsNullOrWhiteSpace(result) ? response.ReasonPhrase : result });
            }
            if (string.IsNullOrWhiteSpace(result))
            {
                return EmptyUpstreamResponse("request-validation", "KoreOrchestratorAPI");
            }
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
                    var client = CreateAuthenticatedClient(s.Item2);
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
            var orchestratorClient = CreateAuthenticatedClient("KoreOrchestratorAPI");
            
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
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("Cross-module coordination failed with status {StatusCode}: {Error}", response.StatusCode, result);
                return StatusCode((int)response.StatusCode, new { error = "Cross-module coordination failed", details = string.IsNullOrWhiteSpace(result) ? response.ReasonPhrase : result });
            }
            if (string.IsNullOrWhiteSpace(result))
            {
                return EmptyUpstreamResponse("cross-module-coordination", "KoreOrchestratorAPI");
            }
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
            var userId = User.Claims.FirstOrDefault(c => c.Type == "sub")?.Value ?? "unknown";
            var hasOperationType = !string.IsNullOrEmpty(request.OperationType);
            _logger.LogInformation("Executing omega treasury operation for user {UserId}, operationTypeProvided={HasOperationType}", userId, hasOperationType);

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
            var userId = User.Claims.FirstOrDefault(c => c.Type == "sub")?.Value ?? "unknown";
            _logger.LogInformation("Executing omega global audit for user {UserId}", userId);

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
            var userId = User.Claims.FirstOrDefault(c => c.Type == "sub")?.Value ?? "unknown";
            var hasReportType = !string.IsNullOrEmpty(request.ReportType);
            _logger.LogInformation("Generating omega report for user {UserId}, reportTypeProvided={HasReportType}", userId, hasReportType);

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

    #region Portal Spine v2 - QUEST, Grandmaster, Omniversal Operations

    /// <summary>
    /// Get QUEST status
    /// </summary>
    [HttpGet("omega/quest/status")]
    public async Task<IActionResult> GetQuestStatus()
    {
        try
        {
            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            var response = await orchestratorClient.GetAsync("/api/orchestrator/omega-portal/quest/status");

            if (!response.IsSuccessStatusCode)
            {
                var error = await response.Content.ReadAsStringAsync();
                _logger.LogWarning("QUEST status request failed with status {StatusCode}: {Error}", response.StatusCode, error);
                return StatusCode((int)response.StatusCode, new { error = "QUEST service unavailable", details = error, statusCode = (int)response.StatusCode });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting QUEST status");
            return StatusCode(503, new { error = "QUEST service unavailable", message = ex.Message });
        }
    }

    /// <summary>
    /// Execute QUEST operation
    /// </summary>
    [HttpPost("omega/quest/execute")]
    public async Task<IActionResult> ExecuteQuestOperation([FromBody] QuestOperationRequest request)
    {
        try
        {
            var userId = User.Claims.FirstOrDefault(c => c.Type == "sub")?.Value ?? "unknown";
            _logger.LogInformation("Executing QUEST operation for user {UserId}", userId);

            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            var response = await orchestratorClient.PostAsync(
                "/api/orchestrator/omega-portal/quest/execute",
                new StringContent(JsonSerializer.Serialize(request), Encoding.UTF8, "application/json")
            );

            if (!response.IsSuccessStatusCode)
            {
                var error = await response.Content.ReadAsStringAsync();
                _logger.LogWarning("QUEST execute request failed with status {StatusCode}: {Error}", response.StatusCode, error);
                return StatusCode((int)response.StatusCode, new { error = "QUEST operation failed", details = error, statusCode = (int)response.StatusCode });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing QUEST operation");
            return StatusCode(503, new { error = "QUEST service unavailable", message = ex.Message });
        }
    }

    /// <summary>
    /// Get Grandmaster status
    /// </summary>
    [HttpGet("omega/grandmaster/status")]
    public async Task<IActionResult> GetGrandmasterStatus()
    {
        try
        {
            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            var response = await orchestratorClient.GetAsync("/api/orchestrator/omega-portal/grandmaster/status");

            if (!response.IsSuccessStatusCode)
            {
                var error = await response.Content.ReadAsStringAsync();
                _logger.LogWarning("Grandmaster status request failed with status {StatusCode}: {Error}", response.StatusCode, error);
                return StatusCode((int)response.StatusCode, new { error = "Grandmaster service unavailable", details = error, statusCode = (int)response.StatusCode });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting Grandmaster status");
            return StatusCode(503, new { error = "Grandmaster service unavailable", message = ex.Message });
        }
    }

    /// <summary>
    /// Execute Grandmaster orchestration
    /// </summary>
    [HttpPost("omega/grandmaster/orchestrate")]
    public async Task<IActionResult> ExecuteGrandmasterOrchestration([FromBody] GrandmasterOrchestrationRequest request)
    {
        try
        {
            var userId = User.Claims.FirstOrDefault(c => c.Type == "sub")?.Value ?? "unknown";
            _logger.LogInformation("Executing Grandmaster orchestration for user {UserId}", userId);

            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            var response = await orchestratorClient.PostAsync(
                "/api/orchestrator/omega-portal/grandmaster/orchestrate",
                new StringContent(JsonSerializer.Serialize(request), Encoding.UTF8, "application/json")
            );

            if (!response.IsSuccessStatusCode)
            {
                var error = await response.Content.ReadAsStringAsync();
                _logger.LogWarning("Grandmaster orchestration request failed with status {StatusCode}: {Error}", response.StatusCode, error);
                return StatusCode((int)response.StatusCode, new { error = "Grandmaster orchestration failed", details = error, statusCode = (int)response.StatusCode });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing Grandmaster orchestration");
            return StatusCode(503, new { error = "Grandmaster service unavailable", message = ex.Message });
        }
    }

    /// <summary>
    /// Get Omniversal status
    /// </summary>
    [HttpGet("omega/omniversal/status")]
    public async Task<IActionResult> GetOmniversalStatus()
    {
        try
        {
            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            var response = await orchestratorClient.GetAsync("/api/orchestrator/omega-portal/omniversal/status");

            if (!response.IsSuccessStatusCode)
            {
                var error = await response.Content.ReadAsStringAsync();
                _logger.LogWarning("Omniversal status request failed with status {StatusCode}: {Error}", response.StatusCode, error);
                return StatusCode((int)response.StatusCode, new { error = "Omniversal service unavailable", details = error, statusCode = (int)response.StatusCode });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting Omniversal status");
            return StatusCode(503, new { error = "Omniversal service unavailable", message = ex.Message });
        }
    }

    /// <summary>
    /// Execute Omniversal command
    /// </summary>
    [HttpPost("omega/omniversal/command")]
    public async Task<IActionResult> ExecuteOmniversalCommand([FromBody] OmniversalCommandRequest request)
    {
        try
        {
            var userId = User.Claims.FirstOrDefault(c => c.Type == "sub")?.Value ?? "unknown";
            _logger.LogInformation("Executing Omniversal command for user {UserId}", userId);

            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            var response = await orchestratorClient.PostAsync(
                "/api/orchestrator/omega-portal/omniversal/command",
                new StringContent(JsonSerializer.Serialize(request), Encoding.UTF8, "application/json")
            );

            if (!response.IsSuccessStatusCode)
            {
                var error = await response.Content.ReadAsStringAsync();
                _logger.LogWarning("Omniversal command request failed with status {StatusCode}: {Error}", response.StatusCode, error);
                return StatusCode((int)response.StatusCode, new { error = "Omniversal command failed", details = error, statusCode = (int)response.StatusCode });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing Omniversal command");
            return StatusCode(503, new { error = "Omniversal service unavailable", message = ex.Message });
        }
    }

    /// <summary>
    /// Get Primeval audit trail
    /// </summary>
    [HttpGet("omega/primeval/audit")]
    public async Task<IActionResult> GetPrimevalAuditTrail([FromQuery] DateTime? startDate, [FromQuery] DateTime? endDate, [FromQuery] int? limit)
    {
        try
        {
            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            var queryParams = new List<string>();
            if (startDate.HasValue) queryParams.Add($"startDate={startDate.Value:O}");
            if (endDate.HasValue) queryParams.Add($"endDate={endDate.Value:O}");
            if (limit.HasValue) queryParams.Add($"limit={limit.Value}");
            
            var queryString = queryParams.Count > 0 ? "?" + string.Join("&", queryParams) : "";
            var response = await orchestratorClient.GetAsync($"/api/orchestrator/omega-portal/primeval/audit{queryString}");

            if (!response.IsSuccessStatusCode)
            {
                var error = await response.Content.ReadAsStringAsync();
                _logger.LogWarning("Primeval audit request failed with status {StatusCode}: {Error}", response.StatusCode, error);
                return StatusCode((int)response.StatusCode, new { error = "Primeval audit service unavailable", details = error, statusCode = (int)response.StatusCode });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting Primeval audit trail");
            return StatusCode(503, new { error = "Primeval audit service unavailable", message = ex.Message });
        }
    }

    /// <summary>
    /// Get IMAX monitoring data
    /// </summary>
    [HttpGet("omega/imax/monitoring")]
    public async Task<IActionResult> GetImaxMonitoringData()
    {
        try
        {
            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            var response = await orchestratorClient.GetAsync("/api/orchestrator/omega-portal/imax/monitoring");

            if (!response.IsSuccessStatusCode)
            {
                var error = await response.Content.ReadAsStringAsync();
                _logger.LogWarning("IMAX monitoring request failed with status {StatusCode}: {Error}", response.StatusCode, error);
                return StatusCode((int)response.StatusCode, new { error = "IMAX monitoring service unavailable", details = error, statusCode = (int)response.StatusCode });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting IMAX monitoring data");
            return StatusCode(503, new { error = "IMAX monitoring service unavailable", message = ex.Message });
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

public record QuestOperationRequest(
    string? OperationType,
    string? SecurityLevel,
    Dictionary<string, object>? Parameters
);

public record GrandmasterOrchestrationRequest(
    string? Mode,
    bool AiOptimization,
    bool CrossModuleIntegration,
    bool TotalityControl,
    Dictionary<string, object>? Parameters
);

public record OmniversalCommandRequest(
    string? CommandType,
    string? TotalityMode,
    bool UniversalScope,
    Dictionary<string, object>? Parameters
);

#endregion
