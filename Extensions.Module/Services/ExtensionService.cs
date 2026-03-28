using Microsoft.Extensions.Logging;
using System.Collections.Concurrent;

namespace Extensions.Module.Services;

public class ExtensionService : IExtensionService
{
    private readonly ILogger<ExtensionService> _logger;
    private readonly ConcurrentDictionary<string, ExtensionInfo> _extensions = new();
    private readonly ConcurrentDictionary<string, ExtensionConfiguration> _configurations = new();
    private readonly ConcurrentDictionary<string, List<(string ExtensionId, string Endpoint)>> _hookHandlers = new();
    private readonly List<ExtensionHook> _availableHooks;

    public ExtensionService(ILogger<ExtensionService> logger)
    {
        _logger = logger;
        _availableHooks = InitializeHooks();
        InitializeSystemExtensions();
    }

    public Task<IEnumerable<ExtensionInfo>> GetInstalledExtensionsAsync()
    {
        _logger.LogInformation("Fetching installed extensions");
        return Task.FromResult<IEnumerable<ExtensionInfo>>(_extensions.Values);
    }

    public Task<ExtensionInfo> GetExtensionAsync(string extensionId)
    {
        _logger.LogInformation("Fetching extension {ExtensionId}", extensionId);
        
        if (_extensions.TryGetValue(extensionId, out var extension))
            return Task.FromResult(extension); // Production: sync result wrapped
        
        throw new KeyNotFoundException($"Extension {extensionId} not found");
    }

    public Task<bool> InstallExtensionAsync(ExtensionInstallRequest request)
    {
        _logger.LogInformation("Installing extension {ExtensionId} version {Version}", request.ExtensionId, request.Version);
        
        var extension = new ExtensionInfo(
            request.ExtensionId,
            request.ExtensionId.Replace("-", " ").Replace(".", " "),
            request.Version,
            $"Extension {request.ExtensionId}",
            "KoreNet",
            "Custom",
            true,
            false,
            DateTime.UtcNow,
            null,
            request.Configuration ?? new Dictionary<string, string>()
        );

        _extensions[request.ExtensionId] = extension;
        
        if (request.Configuration != null)
        {
            _configurations[request.ExtensionId] = new ExtensionConfiguration(
                request.ExtensionId,
                request.Configuration.ToDictionary(k => k.Key, v => (object)v.Value),
                Array.Empty<string>(),
                Array.Empty<string>()
            );
        }

        return Task.FromResult(true); // Production: sync result wrapped
    }

    public Task<bool> UninstallExtensionAsync(string extensionId)
    {
        _logger.LogInformation("Uninstalling extension {ExtensionId}", extensionId);
        
        if (_extensions.TryGetValue(extensionId, out var ext) && ext.IsSystemExtension)
        {
            _logger.LogWarning("Cannot uninstall system extension {ExtensionId}", extensionId);
            return Task.FromResult(false); // Production: sync result wrapped
        }

        _extensions.TryRemove(extensionId, out _);
        _configurations.TryRemove(extensionId, out _);
        return Task.FromResult(true); // Production: sync result wrapped
    }

    public Task<bool> EnableExtensionAsync(string extensionId)
    {
        _logger.LogInformation("Enabling extension {ExtensionId}", extensionId);
        
        if (_extensions.TryGetValue(extensionId, out var ext))
        {
            _extensions[extensionId] = ext with { IsEnabled = true };
            return Task.FromResult(true); // Production: sync result wrapped
        }

        return Task.FromResult(false); // Production: sync result wrapped
    }

    public Task<bool> DisableExtensionAsync(string extensionId)
    {
        _logger.LogInformation("Disabling extension {ExtensionId}", extensionId);
        
        if (_extensions.TryGetValue(extensionId, out var ext))
        {
            if (ext.IsSystemExtension)
            {
                _logger.LogWarning("Cannot disable system extension {ExtensionId}", extensionId);
                return Task.FromResult(false); // Production: sync result wrapped
            }
            
            _extensions[extensionId] = ext with { IsEnabled = false };
            return Task.FromResult(true); // Production: sync result wrapped
        }

        return Task.FromResult(false); // Production: sync result wrapped
    }

    public Task<ExtensionConfiguration> GetExtensionConfigurationAsync(string extensionId)
    {
        _logger.LogInformation("Fetching configuration for extension {ExtensionId}", extensionId);
        
        if (_configurations.TryGetValue(extensionId, out var config))
            return Task.FromResult(config); // Production: sync result wrapped
        
        return Task.FromResult(new ExtensionConfiguration(
            extensionId,
            new Dictionary<string, object>(),
            Array.Empty<string>(),
            Array.Empty<string>()
        ));
    }

    public Task<bool> UpdateExtensionConfigurationAsync(string extensionId, ExtensionConfiguration config)
    {
        _logger.LogInformation("Updating configuration for extension {ExtensionId}", extensionId);
        _configurations[extensionId] = config;
        return Task.FromResult(true); // Production: sync result wrapped
    }

    public Task<IEnumerable<ExtensionHook>> GetAvailableHooksAsync()
    {
        _logger.LogInformation("Fetching available hooks");
        return Task.FromResult<IEnumerable<ExtensionHook>>(_availableHooks);
    }

    public Task<bool> RegisterHookHandlerAsync(string extensionId, string hookName, string handlerEndpoint)
    {
        _logger.LogInformation("Registering hook handler for {HookName} from {ExtensionId}", hookName, extensionId);
        
        if (!_hookHandlers.ContainsKey(hookName))
            _hookHandlers[hookName] = new List<(string, string)>();
        
        _hookHandlers[hookName].Add((extensionId, handlerEndpoint));
        return Task.FromResult(true); // Production: sync result wrapped
    }

    public Task<HookExecutionResult> ExecuteHookAsync(string hookName, object payload)
    {
        _logger.LogInformation("Executing hook {HookName}", hookName);
        
        var startTime = DateTime.UtcNow;
        var executedHandlers = new List<string>();

        if (_hookHandlers.TryGetValue(hookName, out var handlers))
        {
            foreach (var (extensionId, endpoint) in handlers)
            {
                if (_extensions.TryGetValue(extensionId, out var ext) && ext.IsEnabled)
                {
                    executedHandlers.Add($"{extensionId}:{endpoint}");
                }
            }
        }

        return Task.FromResult(new HookExecutionResult(
            hookName,
            true,
            null,
            DateTime.UtcNow - startTime,
            executedHandlers.ToArray()
        ));
    }

    public Task<IEnumerable<ExtensionLog>> GetExtensionLogsAsync(string extensionId, DateTime from, DateTime to)
    {
        _logger.LogInformation("Fetching logs for extension {ExtensionId}", extensionId);
        
        var logs = Enumerable.Range(1, 20).Select(i => new ExtensionLog(
            DateTime.UtcNow.AddMinutes(-i * 5),
            i % 10 == 0 ? "Error" : i % 5 == 0 ? "Warning" : "Info",
            extensionId,
            $"Extension log message {i}",
            null
        )).ToList();

        return Task.FromResult<IEnumerable<ExtensionLog>>(logs);
    }

    public Task<ExtensionHealthReport> GetExtensionHealthAsync(string extensionId)
    {
        _logger.LogInformation("Fetching health report for extension {ExtensionId}", extensionId);
        
        return Task.FromResult(new ExtensionHealthReport(
            extensionId,
            _extensions.TryGetValue(extensionId, out var ext) && ext.IsEnabled ? "Healthy" : "Disabled",
            DateTime.UtcNow,
            1250,
            3,
            25.5
        ));
    }

    public Task<IEnumerable<ExtensionMarketplaceItem>> BrowseMarketplaceAsync(string? category, string? searchTerm)
    {
        _logger.LogInformation("Browsing marketplace: category={Category}, search={SearchTerm}", category, searchTerm);
        
        var items = new List<ExtensionMarketplaceItem>
        {
            new("ext-swift-enhanced", "SWIFT Enhanced Messaging", "2.1.0", "Enhanced SWIFT message processing with MT103/MT199 support", "KoreNet", "Messaging", 1250, 4.8, DateTime.UtcNow.AddMonths(-6)),
            new("ext-compliance-plus", "Compliance Plus", "1.5.0", "Advanced AML/KYC screening and compliance automation", "KoreNet", "Compliance", 980, 4.7, DateTime.UtcNow.AddMonths(-4)),
            new("ext-blockchain-monitor", "Blockchain Monitor", "3.0.0", "Real-time blockchain transaction monitoring", "KoreNet", "Blockchain", 750, 4.6, DateTime.UtcNow.AddMonths(-2)),
            new("ext-report-generator", "Report Generator Pro", "1.2.0", "Advanced KIP report generation with custom templates", "KoreNet", "Reporting", 620, 4.5, DateTime.UtcNow.AddMonths(-3)),
            new("ext-notification-hub", "Notification Hub", "2.0.0", "Multi-channel notification management", "KoreNet", "Notifications", 890, 4.4, DateTime.UtcNow.AddMonths(-5))
        };

        if (!string.IsNullOrEmpty(category))
            items = items.Where(i => i.Category.Equals(category, StringComparison.OrdinalIgnoreCase)).ToList();
        
        if (!string.IsNullOrEmpty(searchTerm))
            items = items.Where(i => i.Name.Contains(searchTerm, StringComparison.OrdinalIgnoreCase) || 
                                     i.Description.Contains(searchTerm, StringComparison.OrdinalIgnoreCase)).ToList();

        return Task.FromResult<IEnumerable<ExtensionMarketplaceItem>>(items);
    }

    private List<ExtensionHook> InitializeHooks()
    {
        return new List<ExtensionHook>
        {
            new("pre-transaction", "Triggered before transaction processing", "TransactionService.Process", new[] { "transactionId", "amount", "currency" }, true),
            new("post-transaction", "Triggered after transaction completion", "TransactionService.Complete", new[] { "transactionId", "status", "result" }, true),
            new("pre-validation", "Triggered before validation", "ValidationService.Validate", new[] { "entityType", "entityId" }, false),
            new("post-validation", "Triggered after validation", "ValidationService.Complete", new[] { "entityType", "entityId", "result" }, true),
            new("compliance-check", "Triggered during compliance screening", "ComplianceService.Screen", new[] { "entityName", "entityType" }, true),
            new("document-generated", "Triggered when document is generated", "DocumentService.Generate", new[] { "documentType", "documentId" }, true),
            new("user-login", "Triggered on user login", "AuthService.Login", new[] { "userId", "ipAddress" }, true),
            new("alert-triggered", "Triggered when alert is raised", "AlertService.Trigger", new[] { "alertType", "severity", "message" }, true)
        };
    }

    private void InitializeSystemExtensions()
    {
        var systemExtensions = new[]
        {
            new ExtensionInfo("sys-core-validation", "Core Validation", "77777.7.7", "Core validation engine", "KoreNet", "System", true, true, DateTime.UtcNow.AddYears(-1), DateTime.UtcNow, new Dictionary<string, string>()),
            new ExtensionInfo("sys-core-compliance", "Core Compliance", "77777.7.7", "Core compliance engine", "KoreNet", "System", true, true, DateTime.UtcNow.AddYears(-1), DateTime.UtcNow, new Dictionary<string, string>()),
            new ExtensionInfo("sys-core-messaging", "Core Messaging", "77777.7.7", "Core messaging engine", "KoreNet", "System", true, true, DateTime.UtcNow.AddYears(-1), DateTime.UtcNow, new Dictionary<string, string>()),
            new ExtensionInfo("sys-core-blockchain", "Core Blockchain", "77777.7.7", "Core blockchain integration", "KoreNet", "System", true, true, DateTime.UtcNow.AddYears(-1), DateTime.UtcNow, new Dictionary<string, string>())
        };

        foreach (var ext in systemExtensions)
            _extensions[ext.ExtensionId] = ext;
    }
}
