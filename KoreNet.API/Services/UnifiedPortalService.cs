using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services;

/// <summary>
/// </summary>
public interface IUnifiedPortalService
{
    Task<PortalConfiguration> GetPortalConfigAsync(string portalId, bool vipMode = false);
    Task<List<PortalModule>> GetAvailableModulesAsync(string userId, bool vipMode = false);
    Task<PortalNavigationResult> NavigateToModuleAsync(string userId, string moduleId);
    Task<PortalHealthStatus> GetPortalHealthAsync();
}

public class UnifiedPortalService : IUnifiedPortalService
{
    private readonly ILogger<UnifiedPortalService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IKoreIdService _koreIdService;
    private readonly IConfiguration _configuration;

    public UnifiedPortalService(
        ILogger<UnifiedPortalService> logger,
        IAuditTrail auditTrail,
        IKoreIdService koreIdService,
        IConfiguration configuration)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _koreIdService = koreIdService;
        _configuration = configuration;
    }

    public async Task<PortalConfiguration> GetPortalConfigAsync(string portalId, bool vipMode = false)
    {
        _logger.LogInformation("Getting portal configuration for {PortalId} (VIP: {VipMode})", portalId, vipMode);

        try
        {
            var config = new PortalConfiguration
            {
                PortalId = portalId,
                VipMode = vipMode,
                Theme = vipMode ? "vip" : "default",
                BrandingColor = vipMode ? "#ffd700" : "#00d4ff",
                LogoUrl = vipMode ? "/images/korenet-vip-logo.png" : "/images/korenet-logo.png",
                Navigation = GetNavigationItems(vipMode),
                Features = GetEnabledFeatures(vipMode),
                ChatEnabled = true,
                QuantumSecurityEnabled = true,
                KoreCardIntegrationEnabled = true
            };

            await _auditTrail.LogAsync("PortalConfigRetrieved", new
            {
                PortalId = portalId,
                VipMode = vipMode,
                Timestamp = DateTime.UtcNow
            });

            return config;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting portal configuration for {PortalId}", portalId);
            throw;
        }
    }

    public async Task<List<PortalModule>> GetAvailableModulesAsync(string userId, bool vipMode = false)
    {
        _logger.LogInformation("Getting available modules for user {UserId} (VIP: {VipMode})", userId, vipMode);

        try
        {
            var modules = new List<PortalModule>
            {
                new PortalModule
                {
                    ModuleId = "dashboard",
                    Name = "Dashboard",
                    Description = "Main dashboard with overview and metrics",
                    Url = "/dashboard",
                    Icon = "📊",
                    Category = "Core",
                    RequiresVip = false
                },
                new PortalModule
                {
                    ModuleId = "vaults",
                    Name = "Vaults",
                    Description = "Vault management and operations",
                    Url = "/vaults",
                    Icon = "🏦",
                    Category = "Core",
                    RequiresVip = false
                },
                new PortalModule
                {
                    ModuleId = "cards",
                    Name = "KoreCard",
                    Description = "Card issuance and management with full ecosystem integration (KoreNation, KorePulse, KoreOrchestrator, Settlement, Compliance, Governance, KoreID, Blockchain, Escrow)",
                    Url = "/cards",
                    Icon = "💳",
                    Category = "Core",
                    RequiresVip = false
                },
                new PortalModule
                {
                    ModuleId = "payments",
                    Name = "Payments",
                    Description = "Payment processing and tracking",
                    Url = "/payments",
                    Icon = "💰",
                    Category = "Core",
                    RequiresVip = false
                },
                new PortalModule
                {
                    ModuleId = "compliance",
                    Name = "Compliance",
                    Description = "Regulatory compliance and reporting",
                    Url = "/compliance",
                    Icon = "📋",
                    Category = "Core",
                    RequiresVip = false
                },
                
                new PortalModule
                {
                    ModuleId = "swift",
                    Name = "SWIFT Dashboard",
                    Description = "SWIFT message tracking and management",
                    Url = "/swift-dashboard.html",
                    Icon = "🌐",
                    Category = "Advanced",
                    RequiresVip = false
                },
                new PortalModule
                {
                    ModuleId = "blockchain",
                    Name = "Blockchain",
                    Description = "Multi-chain blockchain operations",
                    Url = "/blockchain",
                    Icon = "⛓️",
                    Category = "Advanced",
                    RequiresVip = false
                },
                new PortalModule
                {
                    ModuleId = "quest",
                    Name = "Quest",
                    Description = "Quest system and objectives",
                    Url = "/quest",
                    Icon = "🎯",
                    Category = "Advanced",
                    RequiresVip = false
                },
                new PortalModule
                {
                    ModuleId = "korehq",
                    Name = "KoreHQ",
                    Description = "Strategic operations center",
                    Url = "/korehq",
                    Icon = "🏢",
                    Category = "Advanced",
                    RequiresVip = false
                },
                
                new PortalModule
                {
                    ModuleId = "sovereign",
                    Name = "Sovereign Onboarding",
                    Description = "Sovereign entity onboarding and management",
                    Url = "/sovereign-onboarding.html",
                    Icon = "👑",
                    Category = "VIP",
                    RequiresVip = true
                },
                new PortalModule
                {
                    ModuleId = "treasury",
                    Name = "Treasury",
                    Description = "Advanced treasury operations",
                    Url = "/treasury",
                    Icon = "💎",
                    Category = "VIP",
                    RequiresVip = true
                },
                new PortalModule
                {
                    ModuleId = "quantum",
                    Name = "Quantum Operations",
                    Description = "Quantum-secured operations",
                    Url = "/quantum",
                    Icon = "⚛️",
                    Category = "VIP",
                    RequiresVip = true
                }
            };

            var availableModules = vipMode 
                ? modules 
                : modules.Where(m => !m.RequiresVip).ToList();

            await _auditTrail.LogAsync("PortalModulesRetrieved", new
            {
                UserId = userId,
                VipMode = vipMode,
                ModuleCount = availableModules.Count,
                Timestamp = DateTime.UtcNow
            });

            return availableModules;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting available modules for user {UserId}", userId);
            throw;
        }
    }

    public async Task<PortalNavigationResult> NavigateToModuleAsync(string userId, string moduleId)
    {
        _logger.LogInformation("User {UserId} navigating to module {ModuleId}", userId, moduleId);

        try
        {
            var navigationId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);

            await _auditTrail.LogAsync("PortalNavigation", new
            {
                NavigationId = navigationId,
                UserId = userId,
                ModuleId = moduleId,
                Timestamp = DateTime.UtcNow
            });

            return new PortalNavigationResult
            {
                NavigationId = navigationId,
                Success = true,
                ModuleId = moduleId,
                Timestamp = DateTime.UtcNow
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error navigating to module {ModuleId} for user {UserId}", moduleId, userId);
            
            return new PortalNavigationResult
            {
                Success = false,
                ModuleId = moduleId,
                ErrorMessage = ex.Message,
                Timestamp = DateTime.UtcNow
            };
        }
    }

    public async Task<PortalHealthStatus> GetPortalHealthAsync()
    {
        try
        {
            return new PortalHealthStatus
            {
                Healthy = true,
                CoreModulesOnline = 5,
                AdvancedModulesOnline = 4,
                VipModulesOnline = 3,
                ChatServiceOnline = true,
                QuantumLayersOnline = true,
                KoreCardIntegrationOnline = true,
                LastHealthCheck = DateTime.UtcNow
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error checking portal health");
            return new PortalHealthStatus
            {
                Healthy = false,
                ErrorMessage = ex.Message,
                LastHealthCheck = DateTime.UtcNow
            };
        }
    }

    private List<NavigationItem> GetNavigationItems(bool vipMode)
    {
        var items = new List<NavigationItem>
        {
            new NavigationItem { Name = "Dashboard", Url = "/dashboard", Icon = "📊" },
            new NavigationItem { Name = "Vaults", Url = "/vaults", Icon = "🏦" },
            new NavigationItem { Name = "Cards", Url = "/cards", Icon = "💳" },
            new NavigationItem { Name = "Payments", Url = "/payments", Icon = "💰" },
            new NavigationItem { Name = "Compliance", Url = "/compliance", Icon = "📋" }
        };

        if (vipMode)
        {
            items.Add(new NavigationItem { Name = "VIP Portal", Url = "/vip", Icon = "👑" });
            items.Add(new NavigationItem { Name = "Treasury", Url = "/treasury", Icon = "💎" });
            items.Add(new NavigationItem { Name = "Quantum", Url = "/quantum", Icon = "⚛️" });
        }

        return items;
    }

    private List<string> GetEnabledFeatures(bool vipMode)
    {
        var features = new List<string>
        {
            "Chat",
            "Notifications",
            "Quantum Security",
            "KoreCard Integration",
            "Multi-Currency Support",
            "Real-Time Updates"
        };

        if (vipMode)
        {
            features.AddRange(new[]
            {
                "Priority Support",
                "Advanced Analytics",
                "Custom Branding",
                "Dedicated Account Manager",
                "Enhanced Security",
                "Sovereign Operations"
            });
        }

        return features;
    }
}

public class PortalConfiguration
{
    public string PortalId { get; set; } = string.Empty;
    public bool VipMode { get; set; }
    public string Theme { get; set; } = string.Empty;
    public string BrandingColor { get; set; } = string.Empty;
    public string LogoUrl { get; set; } = string.Empty;
    public List<NavigationItem> Navigation { get; set; } = new();
    public List<string> Features { get; set; } = new();
    public bool ChatEnabled { get; set; }
    public bool QuantumSecurityEnabled { get; set; }
    public bool KoreCardIntegrationEnabled { get; set; }
}

public class NavigationItem
{
    public string Name { get; set; } = string.Empty;
    public string Url { get; set; } = string.Empty;
    public string Icon { get; set; } = string.Empty;
}

public class PortalModule
{
    public string ModuleId { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string Url { get; set; } = string.Empty;
    public string Icon { get; set; } = string.Empty;
    public string Category { get; set; } = string.Empty;
    public bool RequiresVip { get; set; }
}

public class PortalNavigationResult
{
    public string NavigationId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string ModuleId { get; set; } = string.Empty;
    public string? ErrorMessage { get; set; }
    public DateTime Timestamp { get; set; }
}

public class PortalHealthStatus
{
    public bool Healthy { get; set; }
    public int CoreModulesOnline { get; set; }
    public int AdvancedModulesOnline { get; set; }
    public int VipModulesOnline { get; set; }
    public bool ChatServiceOnline { get; set; }
    public bool QuantumLayersOnline { get; set; }
    public bool KoreCardIntegrationOnline { get; set; }
    public string? ErrorMessage { get; set; }
    public DateTime LastHealthCheck { get; set; }
}
