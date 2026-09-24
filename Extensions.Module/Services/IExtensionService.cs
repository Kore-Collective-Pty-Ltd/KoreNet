namespace Extensions.Module.Services;

public interface IExtensionService
{
    Task<IEnumerable<ExtensionInfo>> GetInstalledExtensionsAsync();
    Task<ExtensionInfo> GetExtensionAsync(string extensionId);
    Task<bool> InstallExtensionAsync(ExtensionInstallRequest request);
    Task<bool> UninstallExtensionAsync(string extensionId);
    Task<bool> EnableExtensionAsync(string extensionId);
    Task<bool> DisableExtensionAsync(string extensionId);
    Task<ExtensionConfiguration> GetExtensionConfigurationAsync(string extensionId);
    Task<bool> UpdateExtensionConfigurationAsync(string extensionId, ExtensionConfiguration config);
    Task<IEnumerable<ExtensionHook>> GetAvailableHooksAsync();
    Task<bool> RegisterHookHandlerAsync(string extensionId, string hookName, string handlerEndpoint);
    Task<HookExecutionResult> ExecuteHookAsync(string hookName, object payload);
    Task<IEnumerable<ExtensionLog>> GetExtensionLogsAsync(string extensionId, DateTime from, DateTime to);
    Task<ExtensionHealthReport> GetExtensionHealthAsync(string extensionId);
    Task<IEnumerable<ExtensionMarketplaceItem>> BrowseMarketplaceAsync(string? category, string? searchTerm);
}

public record ExtensionInfo(
    string ExtensionId, string Name, string Version,
    string Description, string Author, string Category,
    bool IsEnabled, bool IsSystemExtension,
    DateTime InstalledAt, DateTime? LastUpdated,
    Dictionary<string, string> Metadata);

public record ExtensionInstallRequest(
    string ExtensionId, string Version, string Source,
    Dictionary<string, string>? Configuration);

public record ExtensionConfiguration(
    string ExtensionId, Dictionary<string, object> Settings,
    string[] RequiredPermissions, string[] EnabledFeatures);

public record ExtensionHook(
    string HookName, string Description, string TriggerPoint,
    string[] Parameters, bool IsAsync);

public record HookExecutionResult(
    string HookName, bool Success, object? Result,
    TimeSpan Duration, string[] ExecutedHandlers);

public record ExtensionLog(
    DateTime Timestamp, string Level, string ExtensionId,
    string Message, string? StackTrace);

public record ExtensionHealthReport(
    string ExtensionId, string Status, DateTime LastCheck,
    int RequestsHandled, int ErrorCount, double AverageLatencyMs);

public record ExtensionMarketplaceItem(
    string ExtensionId, string Name, string Version,
    string Description, string Author, string Category,
    int Downloads, double Rating, DateTime PublishedAt);
