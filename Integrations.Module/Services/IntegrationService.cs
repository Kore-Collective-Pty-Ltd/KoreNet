using Microsoft.Extensions.Logging;
using System.Collections.Concurrent;

namespace Integrations.Module.Services;

public class IntegrationService : IIntegrationService
{
    private readonly ILogger<IntegrationService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly ConcurrentDictionary<string, IntegrationConfig> _integrations = new();
    private readonly ConcurrentDictionary<string, WebhookConfig> _webhooks = new();
    private readonly ConcurrentDictionary<string, List<IntegrationEvent>> _pendingEvents = new();

    public IntegrationService(ILogger<IntegrationService> logger, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
        InitializeDefaultIntegrations();
    }

    public Task<IEnumerable<IntegrationConfig>> GetAllIntegrationsAsync()
    {
        _logger.LogInformation("Fetching all integrations");
        return Task.FromResult<IEnumerable<IntegrationConfig>>(_integrations.Values);
    }

    public Task<IntegrationConfig> GetIntegrationAsync(string integrationId)
    {
        _logger.LogInformation("Fetching integration {IntegrationId}", integrationId);
        
        if (_integrations.TryGetValue(integrationId, out var config))
            return Task.FromResult(config);
        
        throw new KeyNotFoundException($"Integration {integrationId} not found");
    }

    public Task<bool> CreateIntegrationAsync(IntegrationCreateRequest request)
    {
        _logger.LogInformation("Creating integration {Name} of type {Type}", request.Name, request.Type);
        
        var integrationId = $"int-{Guid.NewGuid():N}".Substring(0, 16);
        var config = new IntegrationConfig(
            integrationId,
            request.Name,
            request.Type,
            request.Provider,
            request.Endpoint,
            true,
            request.Settings,
            DateTime.UtcNow,
            null,
            "Active"
        );

        _integrations[integrationId] = config;
        return Task.FromResult(true);
    }

    public Task<bool> UpdateIntegrationAsync(string integrationId, IntegrationUpdateRequest request)
    {
        _logger.LogInformation("Updating integration {IntegrationId}", integrationId);
        
        if (!_integrations.TryGetValue(integrationId, out var existing))
            return Task.FromResult(false);

        var updated = existing with
        {
            Name = request.Name ?? existing.Name,
            Endpoint = request.Endpoint ?? existing.Endpoint,
            Settings = request.Settings ?? existing.Settings
        };

        _integrations[integrationId] = updated;
        return Task.FromResult(true);
    }

    public Task<bool> DeleteIntegrationAsync(string integrationId)
    {
        _logger.LogInformation("Deleting integration {IntegrationId}", integrationId);
        return Task.FromResult(_integrations.TryRemove(integrationId, out _));
    }

    public async Task<bool> TestConnectionAsync(string integrationId)
    {
        _logger.LogInformation("Testing connection for integration {IntegrationId}", integrationId);
        
        if (!_integrations.TryGetValue(integrationId, out var config))
            return false;

        try
        {
            var client = _httpClientFactory.CreateClient();
            var response = await client.GetAsync($"{config.Endpoint}/health");
            return response.IsSuccessStatusCode;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Connection test failed for {IntegrationId}", integrationId);
            return false;
        }
    }

    public Task<IntegrationStatus> GetIntegrationStatusAsync(string integrationId)
    {
        _logger.LogInformation("Fetching status for integration {IntegrationId}", integrationId);
        
        var pendingCount = _pendingEvents.TryGetValue(integrationId, out var events) ? events.Count(e => e.Status == "Pending") : 0;
        var failedCount = events?.Count(e => e.Status == "Failed") ?? 0;

        return Task.FromResult(new IntegrationStatus(
            integrationId,
            _integrations.TryGetValue(integrationId, out var config) && config.IsEnabled ? "Active" : "Inactive",
            true,
            DateTime.UtcNow,
            pendingCount,
            failedCount,
            null,
            new Dictionary<string, object>
            {
                ["requestsToday"] = 1250,
                ["averageLatencyMs"] = 45.5,
                ["successRate"] = 99.8
            }
        ));
    }

    public Task<bool> EnableIntegrationAsync(string integrationId)
    {
        _logger.LogInformation("Enabling integration {IntegrationId}", integrationId);
        
        if (_integrations.TryGetValue(integrationId, out var config))
        {
            _integrations[integrationId] = config with { IsEnabled = true, Status = "Active" };
            return Task.FromResult(true);
        }

        return Task.FromResult(false);
    }

    public Task<bool> DisableIntegrationAsync(string integrationId)
    {
        _logger.LogInformation("Disabling integration {IntegrationId}", integrationId);
        
        if (_integrations.TryGetValue(integrationId, out var config))
        {
            _integrations[integrationId] = config with { IsEnabled = false, Status = "Disabled" };
            return Task.FromResult(true);
        }

        return Task.FromResult(false);
    }

    public Task<SyncResult> SyncIntegrationAsync(string integrationId)
    {
        _logger.LogInformation("Syncing integration {IntegrationId}", integrationId);
        
        if (_integrations.TryGetValue(integrationId, out var config))
        {
            _integrations[integrationId] = config with { LastSyncAt = DateTime.UtcNow };
        }

        return Task.FromResult(new SyncResult(
            integrationId,
            true,
            ItemsSynced: 150,
            ItemsFailed: 2,
            Duration: TimeSpan.FromSeconds(12.5),
            ErrorMessage: null
        ));
    }

    public Task<IEnumerable<IntegrationLog>> GetIntegrationLogsAsync(string integrationId, DateTime from, DateTime to)
    {
        _logger.LogInformation("Fetching logs for integration {IntegrationId}", integrationId);
        
        var logs = Enumerable.Range(1, 50).Select(i => new IntegrationLog(
            DateTime.UtcNow.AddMinutes(-i * 2),
            i % 20 == 0 ? "Error" : i % 10 == 0 ? "Warning" : "Info",
            integrationId,
            i % 3 == 0 ? "Sync" : i % 2 == 0 ? "Request" : "Response",
            $"Integration operation {i} completed",
            $"REQ-{Guid.NewGuid():N}".Substring(0, 12),
            200,
            TimeSpan.FromMilliseconds(25 + i * 2)
        )).ToList();

        return Task.FromResult<IEnumerable<IntegrationLog>>(logs);
    }

    public Task<WebhookConfig> GetWebhookConfigAsync(string integrationId)
    {
        _logger.LogInformation("Fetching webhook config for integration {IntegrationId}", integrationId);
        
        if (_webhooks.TryGetValue(integrationId, out var config))
            return Task.FromResult(config);
        
        return Task.FromResult(new WebhookConfig(
            integrationId,
            $"https://webhooks.korenet.cloud/{integrationId}",
            Guid.NewGuid().ToString("N"),
            new[] { "transaction.created", "transaction.completed", "transaction.failed" },
            true,
            3,
            TimeSpan.FromSeconds(30)
        ));
    }

    public Task<bool> UpdateWebhookConfigAsync(string integrationId, WebhookConfig config)
    {
        _logger.LogInformation("Updating webhook config for integration {IntegrationId}", integrationId);
        _webhooks[integrationId] = config;
        return Task.FromResult(true);
    }

    public Task<IEnumerable<IntegrationEvent>> GetPendingEventsAsync(string integrationId)
    {
        _logger.LogInformation("Fetching pending events for integration {IntegrationId}", integrationId);
        
        if (_pendingEvents.TryGetValue(integrationId, out var events))
            return Task.FromResult<IEnumerable<IntegrationEvent>>(events.Where(e => e.Status == "Pending"));
        
        return Task.FromResult<IEnumerable<IntegrationEvent>>(Enumerable.Empty<IntegrationEvent>());
    }

    public Task<bool> RetryFailedEventsAsync(string integrationId)
    {
        _logger.LogInformation("Retrying failed events for integration {IntegrationId}", integrationId);
        
        if (_pendingEvents.TryGetValue(integrationId, out var events))
        {
            var failedEvents = events.Where(e => e.Status == "Failed").ToList();
            foreach (var evt in failedEvents)
            {
                var index = events.IndexOf(evt);
                events[index] = evt with { Status = "Pending", RetryCount = evt.RetryCount + 1 };
            }
        }

        return Task.FromResult(true);
    }

    private void InitializeDefaultIntegrations()
    {
        var defaults = new[]
        {
            new IntegrationConfig("int-swift-alliance", "SWIFT Alliance", "Messaging", "SWIFT", "https://swift.korenet.cloud", true, new Dictionary<string, string> { ["queue"] = "korenet.swift" }, DateTime.UtcNow.AddYears(-1), DateTime.UtcNow, "Active"),
            new IntegrationConfig("int-ovex", "OVEX Exchange", "Crypto", "OVEX", "https://api.ovex.io", true, new Dictionary<string, string> { ["market"] = "ZAR" }, DateTime.UtcNow.AddYears(-1), DateTime.UtcNow, "Active"),
            new IntegrationConfig("int-wise", "Wise Payments", "Payments", "Wise", "https://api.wise.com", true, new Dictionary<string, string> { ["profile"] = "business" }, DateTime.UtcNow.AddYears(-1), DateTime.UtcNow, "Active"),
            new IntegrationConfig("int-sendgrid", "SendGrid", "Notifications", "SendGrid", "https://api.sendgrid.com", true, new Dictionary<string, string> { ["template"] = "korenet" }, DateTime.UtcNow.AddYears(-1), DateTime.UtcNow, "Active"),
            new IntegrationConfig("int-azure-keyvault", "Azure Key Vault", "Security", "Azure", "https://korenet-vault.vault.azure.net", true, new Dictionary<string, string>(), DateTime.UtcNow.AddYears(-1), DateTime.UtcNow, "Active"),
            new IntegrationConfig("int-valr", "VALR Exchange", "Crypto", "VALR", "https://api.valr.com", true, new Dictionary<string, string> { ["market"] = "ZAR" }, DateTime.UtcNow.AddMonths(-6), DateTime.UtcNow, "Active"),
            new IntegrationConfig("int-binance", "Binance", "Crypto", "Binance", "https://api.binance.com", true, new Dictionary<string, string>(), DateTime.UtcNow.AddMonths(-6), DateTime.UtcNow, "Active")
        };

        foreach (var config in defaults)
            _integrations[config.IntegrationId] = config;
    }
}
