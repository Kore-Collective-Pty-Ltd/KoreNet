namespace KoreNet.Config.Options;

/// <summary>
/// Omega Omega Prime Infinity++ Portal configuration options
/// </summary>
public class OmegaPortalOptions
{
    public const string SectionName = "OmegaPortal";
    
    public string Title { get; set; } = "Omega Omega Prime Infinity++ Portal";
    public string Version { get; set; } = "77777.7.7";
    public bool EnableCinematicMode { get; set; } = true;
    public bool EnableRoleSelector { get; set; } = true;
    public string DefaultRole { get; set; } = "Admin";
    
    public VisibilityOptions Visibility { get; set; } = new();
    public InfinityDashboardOptions InfinityDashboard { get; set; } = new();
    public IntegrationOptions Integration { get; set; } = new();
}

/// <summary>
/// Visibility Matrix configuration options
/// </summary>
public class VisibilityOptions
{
    public bool EnableRealTimeUpdates { get; set; } = true;
    public int RefreshIntervalSeconds { get; set; } = 30;
    public int MaxRecordsPerPage { get; set; } = 100;
    public bool ShowExceptionDetails { get; set; } = true;
}

/// <summary>
/// Infinity++ Dashboard configuration options
/// </summary>
public class InfinityDashboardOptions
{
    public bool EnableVaultSummaries { get; set; } = true;
    public bool EnableRailSummaries { get; set; } = true;
    public bool EnableKPIs { get; set; } = true;
    public int KpiRefreshIntervalSeconds { get; set; } = 60;
}

/// <summary>
/// Integration configuration options for connecting to KoreNet services
/// </summary>
public class IntegrationOptions
{
    public bool UseFabricData { get; set; } = true;
    public string FabricDataEndpoint { get; set; } = "fabric-data.korenet.svc.cluster.local:50051";
    public bool UseInMemoryServices { get; set; } = false;
    public bool EnableKoreAuth { get; set; } = true;
    public string KoreAuthEndpoint { get; set; } = "https://auth.korenet.cloud";
}
