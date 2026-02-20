using InspectorGadget.Module.Models;

namespace InspectorGadget.Module.Services;

public class OrchestrationService : IOrchestrationService
{
    private readonly HttpClient _httpClient;
    private readonly ILogger<OrchestrationService> _logger;
    private readonly IConfiguration _configuration;

    private static readonly string[] KoreNetModules = new[]
    {
        "KoreRouter", "KoreOracle", "KoreID", "PayLockX", "PayBlockX",
        "KoreNation", "KoreNow", "KoreVault", "AccountsOrchestrator"
    };

    private static readonly (string Chain, string Protocol)[] BlockchainModules = new[]
    {
        ("Bitcoin", "BTC"), ("Ethereum", "ETH"), ("Tron", "TRX"),
        ("Polygon", "MATIC"), ("Solana", "SOL"), ("Avalanche", "AVAX"),
        ("Arbitrum", "ARB"), ("Optimism", "OP"), ("BSC", "BNB")
    };

    public OrchestrationService(
        HttpClient httpClient,
        ILogger<OrchestrationService> logger,
        IConfiguration configuration)
    {
        _httpClient = httpClient;
        _logger = logger;
        _configuration = configuration;
    }

    private static readonly HashSet<string> AllowedOperationTypes = new(StringComparer.OrdinalIgnoreCase)
    {
        "health-check", "restart", "sync", "validate", "status", "configure", "refresh"
    };

    public async Task<OrchestrationStatusResult> GetOrchestrationStatusAsync()
    {
        var orchestrationId = $"ORCH-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        _logger.LogInformation("Gathering orchestration status: {OrchestrationId}", orchestrationId);

        var baseUrl = _configuration["Sentinel:KoreNetApiEndpoint"] ?? "https://api.korenet.cloud";

        var moduleTasks = KoreNetModules.Select(m => CheckModuleHealthAsync(baseUrl, m));
        var blockchainTasks = BlockchainModules.Select(b => CheckBlockchainIntegrationAsync(baseUrl, b.Chain, b.Protocol));

        var moduleStatuses = (await Task.WhenAll(moduleTasks)).ToList();
        var blockchainStatuses = (await Task.WhenAll(blockchainTasks)).ToList();

        var settlementRails = await CheckSettlementRailsAsync(baseUrl);
        var escrow = await CheckEscrowStatusAsync(baseUrl);

        var healthyCount = moduleStatuses.Count(m => m.Healthy);
        var overallState = healthyCount == moduleStatuses.Count
            ? "FULLY_OPERATIONAL"
            : healthyCount > moduleStatuses.Count / 2
                ? "PARTIALLY_DEGRADED"
                : "CRITICAL";

        return new OrchestrationStatusResult
        {
            Success = true,
            OrchestrationId = orchestrationId,
            ModuleStatuses = moduleStatuses,
            BlockchainStatuses = blockchainStatuses,
            SettlementRails = settlementRails,
            Escrow = escrow,
            OverallState = overallState
        };
    }

    public async Task<OrchestrationExecuteResult> ExecuteOrchestrationAsync(OrchestrationExecuteRequest request)
    {
        var operationId = $"ORCH-EXEC-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        _logger.LogInformation("Executing orchestration operation: {OperationType} on {TargetModule}",
            request.OperationType, request.TargetModule);

        try
        {
            if (!AllowedOperationTypes.Contains(request.OperationType) || request.OperationType.Contains('/') || request.OperationType.Contains('\\'))
                return new OrchestrationExecuteResult
                {
                    Success = false,
                    OperationId = operationId,
                    Status = "REJECTED",
                    Message = $"Invalid operation type: {request.OperationType}"
                };

            var baseUrl = _configuration["Sentinel:KoreNetApiEndpoint"] ?? "https://api.korenet.cloud";
            var endpoint = $"{baseUrl}/api/v1/orchestration/{request.OperationType}";

            var payload = new
            {
                targetModule = request.TargetModule,
                parameters = request.Parameters,
                operationId,
                timestamp = DateTime.UtcNow
            };

            var response = await _httpClient.PostAsJsonAsync(endpoint, payload);
            response.EnsureSuccessStatusCode();

            var resultData = await response.Content.ReadFromJsonAsync<Dictionary<string, string>>();

            return new OrchestrationExecuteResult
            {
                Success = true,
                OperationId = operationId,
                Status = "EXECUTED",
                Message = $"Orchestration {request.OperationType} executed on {request.TargetModule}",
                ResultData = resultData ?? new Dictionary<string, string>()
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Orchestration execution failed: {OperationId}", operationId);
            return new OrchestrationExecuteResult
            {
                Success = false,
                OperationId = operationId,
                Status = "FAILED",
                Message = $"Orchestration failed: {ex.Message}"
            };
        }
    }

    public async Task<CrossIntegrationValidationResult> ValidateCrossIntegrationAsync()
    {
        var validationId = $"VAL-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        _logger.LogInformation("Running cross-integration validation: {ValidationId}", validationId);

        var baseUrl = _configuration["Sentinel:KoreNetApiEndpoint"] ?? "https://api.korenet.cloud";

        var moduleTasks = KoreNetModules.Select(m => RunModuleValidationCheckAsync(baseUrl, m));
        var railTasks = new[] { "SWIFT", "SEPA", "FEDWIRE", "CHAPS", "RTP" }.Select(r => RunSettlementRailValidationAsync(baseUrl, r));
        var infraTasks = new[]
        {
            RunLedgerValidationCheckAsync(baseUrl),
            RunHubNodeValidationCheckAsync(baseUrl),
            RunEscrowValidationCheckAsync(baseUrl)
        };

        var allTasks = moduleTasks.Concat(railTasks).Concat(infraTasks);
        var checks = (await Task.WhenAll(allTasks)).ToList();

        var passed = checks.Count(c => c.Passed);
        var failed = checks.Count(c => !c.Passed);

        return new CrossIntegrationValidationResult
        {
            Success = failed == 0,
            ValidationId = validationId,
            Checks = checks,
            TotalChecks = checks.Count,
            PassedChecks = passed,
            FailedChecks = failed,
            OverallStatus = failed == 0 ? "ALL_PASSED" : failed <= 2 ? "MINOR_ISSUES" : "VALIDATION_FAILED"
        };
    }

    private string GetModuleBaseUrl(string moduleName)
    {
        var configuredUrl = _configuration[$"ModuleEndpoints:{moduleName}"];
        if (!string.IsNullOrEmpty(configuredUrl))
            return configuredUrl;

        var fallbackBase = _configuration["Sentinel:KoreNetApiEndpoint"] ?? "https://api.korenet.cloud";
        return fallbackBase;
    }

    private string GetModuleHealthEndpoint(string moduleName)
    {
        var configuredUrl = _configuration[$"ModuleEndpoints:{moduleName}"];
        if (!string.IsNullOrEmpty(configuredUrl))
            return $"{configuredUrl}/health";

        var fallbackBase = _configuration["Sentinel:KoreNetApiEndpoint"] ?? "https://api.korenet.cloud";
        return $"{fallbackBase}/api/v1/{moduleName.ToLowerInvariant()}/health";
    }

    private async Task<ModuleIntegrationStatus> CheckModuleHealthAsync(string baseUrl, string moduleName)
    {
        var sw = System.Diagnostics.Stopwatch.StartNew();
        var endpoint = GetModuleHealthEndpoint(moduleName);
        try
        {
            var response = await _httpClient.GetAsync(endpoint);
            sw.Stop();

            return new ModuleIntegrationStatus
            {
                ModuleName = moduleName,
                Endpoint = endpoint,
                Status = response.IsSuccessStatusCode ? "HEALTHY" : $"HTTP_{(int)response.StatusCode}",
                LatencyMs = sw.Elapsed.TotalMilliseconds,
                Healthy = response.IsSuccessStatusCode,
                Version = "7.7.7"
            };
        }
        catch (Exception ex)
        {
            sw.Stop();
            _logger.LogWarning(ex, "Health check failed for module: {ModuleName}", moduleName);
            return new ModuleIntegrationStatus
            {
                ModuleName = moduleName,
                Endpoint = endpoint,
                Status = "UNREACHABLE",
                LatencyMs = sw.Elapsed.TotalMilliseconds,
                Healthy = false,
                Version = "unknown"
            };
        }
    }

    private async Task<BlockchainIntegrationStatus> CheckBlockchainIntegrationAsync(
        string baseUrl, string chain, string protocol)
    {
        try
        {
            var endpoint = $"{baseUrl}/api/v1/blockchain/{protocol.ToLowerInvariant()}/status";
            var response = await _httpClient.GetAsync(endpoint);

            return new BlockchainIntegrationStatus
            {
                Chain = chain,
                Protocol = protocol,
                Connected = response.IsSuccessStatusCode,
                LatestBlock = 0,
                SettlementTimeMs = 0,
                BridgeStatus = response.IsSuccessStatusCode ? "KoreBridge-2.0-ACTIVE" : "DISCONNECTED"
            };
        }
        catch
        {
            return new BlockchainIntegrationStatus
            {
                Chain = chain,
                Protocol = protocol,
                Connected = false,
                BridgeStatus = "UNREACHABLE"
            };
        }
    }

    private async Task<SettlementRailStatus> CheckSettlementRailsAsync(string baseUrl)
    {
        var swiftTask = CheckSingleRailAsync(baseUrl, "swift");
        var sepaTask = CheckSingleRailAsync(baseUrl, "sepa");
        var fedwireTask = CheckSingleRailAsync(baseUrl, "fedwire");
        var chapsTask = CheckSingleRailAsync(baseUrl, "chaps");
        var rtpTask = CheckSingleRailAsync(baseUrl, "rtp");
        await Task.WhenAll(swiftTask, sepaTask, fedwireTask, chapsTask, rtpTask);

        return new SettlementRailStatus
        {
            SWIFT = swiftTask.Result,
            SEPA = sepaTask.Result,
            FEDWIRE = fedwireTask.Result,
            CHAPS = chapsTask.Result,
            RTP = rtpTask.Result
        };
    }

    private async Task<RailStatus> CheckSingleRailAsync(string baseUrl, string rail)
    {
        try
        {
            var endpoint = $"{baseUrl}/api/v1/settlement/{rail}/status";
            var response = await _httpClient.GetAsync(endpoint);
            return new RailStatus
            {
                Active = response.IsSuccessStatusCode,
                Status = response.IsSuccessStatusCode ? "ACTIVE" : "DEGRADED",
                LatencyMs = 0,
                PendingSettlements = 0
            };
        }
        catch
        {
            return new RailStatus { Active = false, Status = "UNREACHABLE" };
        }
    }

    private async Task<EscrowStatus> CheckEscrowStatusAsync(string baseUrl)
    {
        try
        {
            var endpoint = $"{baseUrl}/api/v1/escrow/status";
            var response = await _httpClient.GetAsync(endpoint);
            return new EscrowStatus
            {
                ActiveContracts = 0,
                PendingReleases = 0,
                TotalLockedValueUSD = 0,
                SmartContractState = response.IsSuccessStatusCode ? "DEPLOYED" : "UNKNOWN",
                Healthy = response.IsSuccessStatusCode
            };
        }
        catch
        {
            return new EscrowStatus { SmartContractState = "UNREACHABLE", Healthy = false };
        }
    }

    private async Task<ValidationCheckResult> RunModuleValidationCheckAsync(string baseUrl, string moduleName)
    {
        var sw = System.Diagnostics.Stopwatch.StartNew();
        var endpoint = GetModuleHealthEndpoint(moduleName);
        try
        {
            var response = await _httpClient.GetAsync(endpoint);
            sw.Stop();
            return new ValidationCheckResult
            {
                CheckName = $"{moduleName} Integration",
                Category = "MODULE",
                Passed = response.IsSuccessStatusCode,
                Message = response.IsSuccessStatusCode ? "Healthy" : $"HTTP {(int)response.StatusCode}",
                DurationMs = sw.Elapsed.TotalMilliseconds
            };
        }
        catch (Exception ex)
        {
            sw.Stop();
            return new ValidationCheckResult
            {
                CheckName = $"{moduleName} Integration",
                Category = "MODULE",
                Passed = false,
                Message = $"Unreachable: {ex.Message}",
                DurationMs = sw.Elapsed.TotalMilliseconds
            };
        }
    }

    private async Task<ValidationCheckResult> RunSettlementRailValidationAsync(string baseUrl, string rail)
    {
        var sw = System.Diagnostics.Stopwatch.StartNew();
        try
        {
            var endpoint = $"{baseUrl}/api/v1/settlement/{rail.ToLowerInvariant()}/status";
            var response = await _httpClient.GetAsync(endpoint);
            sw.Stop();
            return new ValidationCheckResult
            {
                CheckName = $"{rail} Settlement Rail",
                Category = "SETTLEMENT",
                Passed = response.IsSuccessStatusCode,
                Message = response.IsSuccessStatusCode ? "Active" : $"HTTP {(int)response.StatusCode}",
                DurationMs = sw.Elapsed.TotalMilliseconds
            };
        }
        catch (Exception ex)
        {
            sw.Stop();
            return new ValidationCheckResult
            {
                CheckName = $"{rail} Settlement Rail",
                Category = "SETTLEMENT",
                Passed = false,
                Message = $"Unreachable: {ex.Message}",
                DurationMs = sw.Elapsed.TotalMilliseconds
            };
        }
    }

    private async Task<ValidationCheckResult> RunLedgerValidationCheckAsync(string baseUrl)
    {
        var sw = System.Diagnostics.Stopwatch.StartNew();
        try
        {
            var endpoint = $"{baseUrl}/api/v1/ledger/validation";
            var response = await _httpClient.GetAsync(endpoint);
            sw.Stop();
            return new ValidationCheckResult
            {
                CheckName = "Ledger Validation (CoreStatus POSTED/SETTLED + KoreStatus SYNCED/ANCHORED/VERIFIED)",
                Category = "LEDGER",
                Passed = response.IsSuccessStatusCode,
                Message = response.IsSuccessStatusCode ? "Ledger states valid" : $"HTTP {(int)response.StatusCode}",
                DurationMs = sw.Elapsed.TotalMilliseconds
            };
        }
        catch (Exception ex)
        {
            sw.Stop();
            return new ValidationCheckResult
            {
                CheckName = "Ledger Validation",
                Category = "LEDGER",
                Passed = false,
                Message = $"Unreachable: {ex.Message}",
                DurationMs = sw.Elapsed.TotalMilliseconds
            };
        }
    }

    private async Task<ValidationCheckResult> RunHubNodeValidationCheckAsync(string baseUrl)
    {
        var sw = System.Diagnostics.Stopwatch.StartNew();
        try
        {
            var endpoint = $"{baseUrl}/api/v1/uetr/hub-node/status";
            var response = await _httpClient.GetAsync(endpoint);
            sw.Stop();
            return new ValidationCheckResult
            {
                CheckName = "Hub Node Connectivity for UETR Approval",
                Category = "UETR",
                Passed = response.IsSuccessStatusCode,
                Message = response.IsSuccessStatusCode ? "Hub node connected" : $"HTTP {(int)response.StatusCode}",
                DurationMs = sw.Elapsed.TotalMilliseconds
            };
        }
        catch (Exception ex)
        {
            sw.Stop();
            return new ValidationCheckResult
            {
                CheckName = "Hub Node Connectivity for UETR Approval",
                Category = "UETR",
                Passed = false,
                Message = $"Unreachable: {ex.Message}",
                DurationMs = sw.Elapsed.TotalMilliseconds
            };
        }
    }

    private async Task<ValidationCheckResult> RunEscrowValidationCheckAsync(string baseUrl)
    {
        var sw = System.Diagnostics.Stopwatch.StartNew();
        try
        {
            var endpoint = $"{baseUrl}/api/v1/escrow/validate";
            var response = await _httpClient.GetAsync(endpoint);
            sw.Stop();
            return new ValidationCheckResult
            {
                CheckName = "Escrow Smart Contract Validation",
                Category = "ESCROW",
                Passed = response.IsSuccessStatusCode,
                Message = response.IsSuccessStatusCode ? "Escrow contracts valid" : $"HTTP {(int)response.StatusCode}",
                DurationMs = sw.Elapsed.TotalMilliseconds
            };
        }
        catch (Exception ex)
        {
            sw.Stop();
            return new ValidationCheckResult
            {
                CheckName = "Escrow Smart Contract Validation",
                Category = "ESCROW",
                Passed = false,
                Message = $"Unreachable: {ex.Message}",
                DurationMs = sw.Elapsed.TotalMilliseconds
            };
        }
    }
}
