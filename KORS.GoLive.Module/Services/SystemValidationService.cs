using Common.Fabric.Audit;
using Common.Fabric.Security;
using CoreBanking.Connectors.Module.Services;
using KORS.GoLive.Module.Models;
using Microsoft.Extensions.Logging;

namespace KORS.GoLive.Module.Services;

/// <summary>
/// Section 1 — Initial System Validation.
/// Verifies health of all KoreNet systems and infrastructure.
/// FAIL CLOSED: If any system is unhealthy → HALT.
/// </summary>
public interface ISystemValidationService
{
    Task<SystemValidationResult> ValidateAllSystemsAsync(CancellationToken ct = default);
}

public class SystemValidationService : ISystemValidationService
{
    private readonly IConnectorRegistryService _connectorRegistry;
    private readonly ILickSigner _lickSigner;
    private readonly IAuditTrail _auditTrail;
    private readonly ILogger<SystemValidationService> _logger;
    private readonly HttpClient _httpClient;
    private readonly Microsoft.Extensions.Configuration.IConfiguration _config;

    public SystemValidationService(
        IConnectorRegistryService connectorRegistry,
        ILickSigner lickSigner,
        IAuditTrail auditTrail,
        ILogger<SystemValidationService> logger,
        HttpClient httpClient,
        Microsoft.Extensions.Configuration.IConfiguration config)
    {
        _connectorRegistry = connectorRegistry;
        _lickSigner = lickSigner;
        _auditTrail = auditTrail;
        _logger = logger;
        _httpClient = httpClient;
        _config = config;
    }

    public async Task<SystemValidationResult> ValidateAllSystemsAsync(CancellationToken ct = default)
    {
        _logger.LogInformation("[SECTION 1] Starting system validation");

        var components = new Dictionary<string, ComponentHealth>();
        var infrastructure = new Dictionary<string, InfrastructureHealth>();

        // Check KoreNet system components
        var componentEndpoints = new Dictionary<string, string>
        {
            ["KoreNet.API"] = _config["SystemEndpoints:KoreNetApi"] ?? Environment.GetEnvironmentVariable("KORENET_API_URL") ?? "http://korenet-api:5000",
            ["CoreAdapters"] = _config["SystemEndpoints:CoreAdapters"] ?? Environment.GetEnvironmentVariable("CORE_ADAPTERS_URL") ?? "http://core-adapters:5001",
            ["MessagingAdapters"] = _config["SystemEndpoints:MessagingAdapters"] ?? Environment.GetEnvironmentVariable("MESSAGING_ADAPTERS_URL") ?? "http://messaging-adapters:5002",
            ["VaultServices"] = _config["SystemEndpoints:VaultServices"] ?? Environment.GetEnvironmentVariable("VAULT_SERVICES_URL") ?? "http://vault-services:5003",
            ["SentinelEngine"] = _config["SystemEndpoints:SentinelEngine"] ?? Environment.GetEnvironmentVariable("SENTINEL_ENGINE_URL") ?? "http://sentinel-engine:5004",
            ["LICKSigningLayer"] = _config["SystemEndpoints:LickSigning"] ?? Environment.GetEnvironmentVariable("LICK_SIGNING_URL") ?? "http://lick-signing:5005",
            ["AuditPipeline"] = _config["SystemEndpoints:AuditPipeline"] ?? Environment.GetEnvironmentVariable("AUDIT_PIPELINE_URL") ?? "http://audit-pipeline:5006",
        };

        var componentTasks = componentEndpoints.Select(async kvp =>
        {
            try
            {
                var response = await _httpClient.GetAsync($"{kvp.Value}/health", ct);
                return new KeyValuePair<string, ComponentHealth>(kvp.Key, new ComponentHealth(
                    kvp.Key, response.IsSuccessStatusCode,
                    response.IsSuccessStatusCode ? "HEALTHY" : $"HTTP_{response.StatusCode}",
                    DateTime.UtcNow,
                    response.IsSuccessStatusCode ? null : $"Health check returned {response.StatusCode}"));
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[SECTION 1] Component {Component} health check failed", kvp.Key);
                return new KeyValuePair<string, ComponentHealth>(kvp.Key, new ComponentHealth(
                    kvp.Key, false, "UNREACHABLE", DateTime.UtcNow, ex.Message));
            }
        });

        foreach (var result in await Task.WhenAll(componentTasks))
        {
            components[result.Key] = result.Value;
        }

        // Check LICK signing layer specifically
        try
        {
            var lickPayload = $"HEALTH_CHECK:{DateTime.UtcNow:O}";
            var lickSignature = _lickSigner.Sign(lickPayload, DateTimeOffset.UtcNow.ToUnixTimeSeconds());
            var lickValid = _lickSigner.Verify(lickPayload, DateTimeOffset.UtcNow.ToUnixTimeSeconds(), lickSignature);
            components["LICK_Crypto"] = new ComponentHealth("LICK_Crypto", lickValid,
                lickValid ? "HEALTHY" : "SIGNATURE_MISMATCH", DateTime.UtcNow,
                lickValid ? null : "LICK signature verification failed");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[SECTION 1] LICK signing validation failed");
            components["LICK_Crypto"] = new ComponentHealth("LICK_Crypto", false, "FAILED", DateTime.UtcNow, ex.Message);
        }

        // Check connector registry
        var connectorHealth = await _connectorRegistry.CheckAllHealthAsync(ct);
        foreach (var (id, health) in connectorHealth)
        {
            components[$"Connector_{id}"] = new ComponentHealth(
                $"Connector_{id}", health.IsHealthy,
                health.IsHealthy ? "HEALTHY" : "UNHEALTHY",
                DateTime.UtcNow, health.ErrorMessage);
        }

        // Check infrastructure components
        var infraEndpoints = new Dictionary<string, (string Url, string Type)>
        {
            ["AzureAKS"] = (_config["Infrastructure:AKS:Url"] ?? Environment.GetEnvironmentVariable("AKS_API_URL") ?? "http://aks-api:443", "AzureAKS"),
            ["ServiceBus"] = (_config["Infrastructure:ServiceBus:Url"] ?? Environment.GetEnvironmentVariable("SERVICE_BUS_URL") ?? "http://servicebus:5671", "AzureServiceBus"),
            ["CosmosDB"] = (_config["Infrastructure:CosmosDB:Url"] ?? Environment.GetEnvironmentVariable("COSMOS_DB_URL") ?? "http://cosmosdb:443", "AzureCosmosDB"),
            ["KeyVault"] = (_config["Infrastructure:KeyVault:Url"] ?? Environment.GetEnvironmentVariable("KEY_VAULT_URL") ?? "http://keyvault:443", "AzureKeyVault"),
            ["LogicApps"] = (_config["Infrastructure:LogicApps:Url"] ?? Environment.GetEnvironmentVariable("LOGIC_APPS_URL") ?? "http://logicapps:443", "AzureLogicApps"),
        };

        var infraTasks = infraEndpoints.Select(async kvp =>
        {
            try
            {
                var response = await _httpClient.GetAsync($"{kvp.Value.Url}/health", ct);
                return new KeyValuePair<string, InfrastructureHealth>(kvp.Key, new InfrastructureHealth(
                    kvp.Key, kvp.Value.Type, response.IsSuccessStatusCode,
                    response.IsSuccessStatusCode ? "HEALTHY" : $"HTTP_{response.StatusCode}",
                    DateTime.UtcNow,
                    response.IsSuccessStatusCode ? null : $"Infrastructure health check returned {response.StatusCode}"));
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[SECTION 1] Infrastructure {Resource} health check failed", kvp.Key);
                return new KeyValuePair<string, InfrastructureHealth>(kvp.Key, new InfrastructureHealth(
                    kvp.Key, kvp.Value.Type, false, "UNREACHABLE", DateTime.UtcNow, ex.Message));
            }
        });

        foreach (var result in await Task.WhenAll(infraTasks))
        {
            infrastructure[result.Key] = result.Value;
        }

        var postgres = await PostgreSqlHealthProbe.CheckAsync(
            _config["KORENET_PG_CONNECTION_STRING"] ?? Environment.GetEnvironmentVariable("KORENET_PG_CONNECTION_STRING"),
            _logger, ct);
        infrastructure["PostgreSQL"] = new InfrastructureHealth("PostgreSQL", "PostgreSQL",
            postgres.IsHealthy, postgres.Status, DateTime.UtcNow, postgres.ErrorMessage);

        var allHealthy = components.All(c => c.Value.IsHealthy) && infrastructure.All(i => i.Value.IsHealthy);
        string? haltReason = null;

        if (!allHealthy)
        {
            var unhealthyComponents = components.Where(c => !c.Value.IsHealthy).Select(c => c.Key).ToList();
            var unhealthyInfra = infrastructure.Where(i => !i.Value.IsHealthy).Select(i => i.Key).ToList();
            haltReason = $"HALT: Unhealthy components: [{string.Join(", ", unhealthyComponents)}], " +
                         $"Unhealthy infrastructure: [{string.Join(", ", unhealthyInfra)}]";
            _logger.LogCritical("[SECTION 1] SYSTEM VALIDATION FAILED — {Reason}", haltReason);
        }
        else
        {
            _logger.LogInformation("[SECTION 1] All systems healthy. Proceeding with go-live.");
        }

        var validationResult = new SystemValidationResult(allHealthy, DateTime.UtcNow, components, infrastructure, haltReason);

        await _auditTrail.LogAsync("SystemValidation", new
        {
            validationResult.AllHealthy,
            ComponentCount = components.Count,
            InfraCount = infrastructure.Count,
            PostgreSQL = infrastructure["PostgreSQL"],
            HaltReason = haltReason
        });

        return validationResult;
    }
}
