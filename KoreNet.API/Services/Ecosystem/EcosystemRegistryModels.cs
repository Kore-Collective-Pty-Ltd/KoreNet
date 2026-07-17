namespace KoreNet.API.Services.Ecosystem;

public sealed class EcosystemRegistryDocument
{
    public string Version { get; set; } = "7.7.7";
    public string OrchestrationTier { get; set; } = string.Empty;
    public List<string> AuthLayers { get; set; } = new();
    public List<string> AuditTiers { get; set; } = new();
    public List<EcosystemModuleEntry> Modules { get; set; } = new();
}

public sealed class EcosystemModuleEntry
{
    public string Id { get; set; } = string.Empty;
    public string Category { get; set; } = string.Empty;
    public string ClusterHost { get; set; } = string.Empty;
    public int Port { get; set; } = 80;
    public string HealthPath { get; set; } = "/health";
    public List<string> Auth { get; set; } = new();
    public List<string> Capabilities { get; set; } = new();
    public string? ExternalUrl { get; set; }
}

public sealed class EcosystemModuleHealth
{
    public string Id { get; set; } = string.Empty;
    public string Category { get; set; } = string.Empty;
    public string Status { get; set; } = "UNKNOWN";
    public bool Reachable { get; set; }
    public int? HttpStatusCode { get; set; }
    public long LatencyMs { get; set; }
    public string Endpoint { get; set; } = string.Empty;
    public List<string> AuthLayers { get; set; } = new();
    public List<string> Capabilities { get; set; } = new();
    public string? Error { get; set; }
}

public sealed class EcosystemHealthReport
{
    public string CorrelationId { get; set; } = string.Empty;
    public string Version { get; set; } = "7.7.7";
    public string OverallStatus { get; set; } = "DEGRADED";
    public int TotalModules { get; set; }
    public int HealthyCount { get; set; }
    public int UnreachableCount { get; set; }
    public List<EcosystemModuleHealth> Modules { get; set; } = new();
    public DateTime ReportedAt { get; set; }
}

public sealed class M365AuthContext
{
    public string CorrelationId { get; set; } = string.Empty;
    public bool Authenticated { get; set; }
    public string? ObjectId { get; set; }
    public string? TenantId { get; set; }
    public string? UserPrincipalName { get; set; }
    public string? DisplayName { get; set; }
    public List<string> Roles { get; set; } = new();
    public string AuthScheme { get; set; } = string.Empty;
    public string PassportTier { get; set; } = "OMEGA_ULTRA_INFINITY";
    public List<string> EnabledAuthLayers { get; set; } = new();
}

public sealed class EcosystemCrossIntegrateRequest
{
    public string? EntityId { get; set; }
    public string? AuditPassportTier { get; set; }
    public bool IncludeOmegaOrchestration { get; set; }
    public string CorrelationId { get; set; } = Guid.NewGuid().ToString("N");
}

public sealed class EcosystemCrossIntegrateResult
{
    public string CorrelationId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string EntityId { get; set; } = string.Empty;
    public int TargetsProcessed { get; set; }
    public int TargetsSucceeded { get; set; }
    public List<EcosystemIntegrationItem> Integrations { get; set; } = new();
    public EcosystemHealthReport? Health { get; set; }
    public object? OmegaResult { get; set; }
    public DateTime CompletedAt { get; set; }
}

public sealed class EcosystemIntegrationItem
{
    public string Target { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string Status { get; set; } = string.Empty;
}
