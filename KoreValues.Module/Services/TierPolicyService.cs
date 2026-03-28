using System.Text.Json;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Logging;

namespace KoreValues.Module.Services;

public interface ITierPolicyService
{
    Task<TierPolicy?> GetTierPolicyAsync(string tierName);
    Task<List<string>> GetTierFeaturesAsync(string tierName);
    Task<List<string>> GetTierRolesAsync(string tierName);
    Task<List<string>> GetTierModulesAsync(string tierName);
    Task<TierLimits?> GetTierLimitsAsync(string tierName);
    Task<bool> ValidateTierAccessAsync(string tierName, string feature);
    Task<bool> ValidateModuleAccessAsync(string tierName, string moduleName);
    Task<Dictionary<string, TierPolicy>> GetAllTierPoliciesAsync();
    Task<int> GetTierLevelAsync(string tierName);
}

public class TierPolicyService : ITierPolicyService
{
    private readonly ILogger<TierPolicyService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly Dictionary<string, TierPolicy> _tierPolicies;
    private readonly string _configPath;

    public TierPolicyService(
        ILogger<TierPolicyService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IConfiguration configuration)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _configPath = Path.Combine(AppContext.BaseDirectory, "Configuration", "tier-policies.json");
        _tierPolicies = LoadTierPolicies();
    }

    private Dictionary<string, TierPolicy> LoadTierPolicies()
    {
        try
        {
            if (!File.Exists(_configPath))
            {
                _logger.LogWarning("Tier policies configuration file not found at {Path}", _configPath);
                return new Dictionary<string, TierPolicy>(); // Production: empty dictionary return
            }

            var json = File.ReadAllText(_configPath);
            var config = JsonSerializer.Deserialize<TierPolicyConfiguration>(json, new JsonSerializerOptions
            {
                PropertyNameCaseInsensitive = true
            });

            if (config?.Tiers == null)
            {
                _logger.LogWarning("No tier policies found in configuration");
                return new Dictionary<string, TierPolicy>(); // Production: empty dictionary return
            }

            _logger.LogInformation("Loaded {Count} tier policies from configuration", config.Tiers.Count);
            return config.Tiers;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error loading tier policies from {Path}", _configPath);
            return new Dictionary<string, TierPolicy>(); // Production: empty dictionary return
        }
    }

    public async Task<TierPolicy?> GetTierPolicyAsync(string tierName)
    {
        await _structuredLogger.LogAsync("TierPolicy.GetPolicy", new { TierName = tierName }, LogLevel.Information);

        if (string.IsNullOrWhiteSpace(tierName))
        {
            return null;
        }

        var normalizedTierName = tierName.ToLowerInvariant();
        if (_tierPolicies.TryGetValue(normalizedTierName, out var policy))
        {
            await _auditTrail.LogAsync("TierPolicy.Access", new { TierName = tierName, Found = true });
            return policy;
        }

        await _auditTrail.LogAsync("TierPolicy.Access", new { TierName = tierName, Found = false });
        return null;
    }

    public async Task<List<string>> GetTierFeaturesAsync(string tierName)
    {
        var policy = await GetTierPolicyAsync(tierName);
        return policy?.Features ?? new List<string>();
    }

    public async Task<List<string>> GetTierRolesAsync(string tierName)
    {
        var policy = await GetTierPolicyAsync(tierName);
        if (policy == null || string.IsNullOrWhiteSpace(policy.Roles))
        {
            return new List<string>(); // Production: empty list return
        }

        return policy.Roles.Split(',', StringSplitOptions.RemoveEmptyEntries)
            .Select(r => r.Trim())
            .ToList();
    }

    public async Task<List<string>> GetTierModulesAsync(string tierName)
    {
        var policy = await GetTierPolicyAsync(tierName);
        return policy?.Modules ?? new List<string>();
    }

    public async Task<TierLimits?> GetTierLimitsAsync(string tierName)
    {
        var policy = await GetTierPolicyAsync(tierName);
        return policy?.Limits;
    }

    public async Task<bool> ValidateTierAccessAsync(string tierName, string feature)
    {
        await _structuredLogger.LogAsync("TierPolicy.ValidateAccess", new { TierName = tierName, Feature = feature }, LogLevel.Information);

        var features = await GetTierFeaturesAsync(tierName);
        var hasAccess = features.Contains(feature, StringComparer.OrdinalIgnoreCase);

        await _auditTrail.LogAsync("TierPolicy.AccessValidation", new 
        { 
            TierName = tierName, 
            Feature = feature, 
            HasAccess = hasAccess 
        });

        return hasAccess;
    }

    public async Task<bool> ValidateModuleAccessAsync(string tierName, string moduleName)
    {
        await _structuredLogger.LogAsync("TierPolicy.ValidateModuleAccess", new { TierName = tierName, ModuleName = moduleName }, LogLevel.Information);

        var modules = await GetTierModulesAsync(tierName);
        
        var hasAccess = modules.Contains(moduleName, StringComparer.OrdinalIgnoreCase) ||
                       modules.Contains("All", StringComparer.OrdinalIgnoreCase);

        await _auditTrail.LogAsync("TierPolicy.ModuleAccessValidation", new 
        { 
            TierName = tierName, 
            ModuleName = moduleName, 
            HasAccess = hasAccess 
        });

        return hasAccess;
    }

    public Task<Dictionary<string, TierPolicy>> GetAllTierPoliciesAsync()
    {
        return Task.FromResult(_tierPolicies); // Production: sync result wrapped
    }

    public async Task<int> GetTierLevelAsync(string tierName)
    {
        var policy = await GetTierPolicyAsync(tierName);
        return policy?.Level ?? 0;
    }
}

public class TierPolicyConfiguration
{
    public string Version { get; set; } = "77777.7.7";
    public DateTime LastUpdated { get; set; }
    public Dictionary<string, TierPolicy> Tiers { get; set; } = new();
}

public class TierPolicy
{
    public int Level { get; set; }
    public string DisplayName { get; set; } = string.Empty;
    public string Roles { get; set; } = string.Empty;
    public List<string> Features { get; set; } = new();
    public TierLimits Limits { get; set; } = new();
    public List<string> Modules { get; set; } = new();
}

public class TierLimits
{
    public object MaxTransaction { get; set; } = 0;
    public object MaxDailyVolume { get; set; } = 0;
    public object RateLimit { get; set; } = 0;
    public object MaxConcurrentSessions { get; set; } = 0;

    public long GetMaxTransactionValue()
    {
        if (MaxTransaction is string str && str.Equals("unlimited", StringComparison.OrdinalIgnoreCase))
            return long.MaxValue;
        
        return MaxTransaction switch
        {
            int i => i,
            long l => l,
            double d => (long)d,
            decimal dec => (long)dec,
            _ => 0
        };
    }

    public long GetMaxDailyVolumeValue()
    {
        if (MaxDailyVolume is string str && str.Equals("unlimited", StringComparison.OrdinalIgnoreCase))
            return long.MaxValue;
        
        return MaxDailyVolume switch
        {
            int i => i,
            long l => l,
            double d => (long)d,
            decimal dec => (long)dec,
            _ => 0
        };
    }

    public int GetRateLimitValue()
    {
        if (RateLimit is string str && str.Equals("unlimited", StringComparison.OrdinalIgnoreCase))
            return int.MaxValue;
        
        return RateLimit switch
        {
            int i => i,
            long l => (int)l,
            double d => (int)d,
            decimal dec => (int)dec,
            _ => 0
        };
    }

    public int GetMaxConcurrentSessionsValue()
    {
        if (MaxConcurrentSessions is string str && str.Equals("unlimited", StringComparison.OrdinalIgnoreCase))
            return int.MaxValue;
        
        return MaxConcurrentSessions switch
        {
            int i => i,
            long l => (int)l,
            double d => (int)d,
            decimal dec => (int)dec,
            _ => 0
        };
    }
}
