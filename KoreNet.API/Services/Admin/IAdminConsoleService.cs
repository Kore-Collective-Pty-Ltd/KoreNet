namespace KoreNet.API.Services.Admin;

public interface IAdminConsoleService
{
    AdminConsoleProfile GetConsoleProfile();
    Task<AdminMetricsSnapshot> GetMetricsAsync(CancellationToken ct = default);
    Task<IReadOnlyList<AdminClusterRegion>> GetClustersAsync(CancellationToken ct = default);
    Task<IReadOnlyList<AdminActivityEntry>> GetActivityAsync(int limit, CancellationToken ct = default);
    Task<IReadOnlyDictionary<string, string>> GetOrchestrationStatusAsync(CancellationToken ct = default);
    Task<M365CertificationSnapshot> GetM365CertificationAsync(CancellationToken ct = default);
    Task<object> GetMlPredictionsAsync(CancellationToken ct = default);
    Task<object> GetAiTriageAsync(CancellationToken ct = default);
    Task<AdminSystemHealthPayload> GetSystemHealthAsync(CancellationToken ct = default);
    Task<AdminSecurityRightsSnapshot> GetSecurityRightsAsync(CancellationToken ct = default);
    Task<IReadOnlyList<AdminDirectoryUser>> GetDirectoryUsersAsync(CancellationToken ct = default);
    Task<AdminDirectoryUser?> CreateDirectoryUserAsync(AdminCreateUserRequest request, CancellationToken ct = default);
    Task<bool> DeactivateDirectoryUserAsync(string userId, CancellationToken ct = default);
}

public sealed class AdminCreateUserRequest
{
    public string Username { get; init; } = string.Empty;
    public string Email { get; init; } = string.Empty;
    public string Role { get; init; } = "Operator";
    public bool MfaEnabled { get; init; }
}

public sealed class AdminConsoleProfile
{
    public string ConsoleTier { get; init; } = "primeval-grandmaster-omega-ultra";
    public string DisplayName { get; init; } = "Primeval Grandmaster Omega Ultra";
    public string OrchestrationTier { get; init; } = "primeval-grandmaster-omega-ultra";
    public string PassportTier { get; init; } = "PRIMEVAL_GRANDMASTER_OMEGA_ULTRA";
    public bool M365CertificationEnabled { get; init; } = true;
    public bool ZeroTrustEnforced { get; init; } = true;
    public IReadOnlyList<string> AuthLayers { get; init; } = Array.Empty<string>();
    public IReadOnlyList<string> AuditTiers { get; init; } = Array.Empty<string>();
    public DateTime Timestamp { get; init; } = DateTime.UtcNow;
}

public sealed class AdminMetricsSnapshot
{
    public int TotalUsers { get; init; }
    public int ActiveUsers { get; init; }
    public int SecurityAlerts { get; init; }
    public double SystemHealth { get; init; }
    public double DataIntegrity { get; init; }
    public double ComplianceScore { get; init; }
    public long TotalTransactions { get; init; }
    public int ActiveVaults { get; init; }
    public int PendingApprovals { get; init; }
    public int OrchestrationNodes { get; init; }
}

public sealed class AdminClusterRegion
{
    public string Name { get; init; } = string.Empty;
    public string Label { get; init; } = string.Empty;
    public int Pods { get; init; }
    public int Healthy { get; init; }
    public string Status { get; init; } = "loading";
    public int Latency { get; init; }
    public DateTime LastCheck { get; init; } = DateTime.UtcNow;
}

public sealed class AdminActivityEntry
{
    public long Id { get; init; }
    public string Action { get; init; } = string.Empty;
    public string User { get; init; } = string.Empty;
    public string Module { get; init; } = string.Empty;
    public DateTime Timestamp { get; init; }
    public string Severity { get; init; } = "info";
}

public sealed class M365CertificationSnapshot
{
    public string CorrelationId { get; init; } = string.Empty;
    public string Status { get; init; } = "pending";
    public bool GraphApiConfigured { get; init; }
    public bool EntraDeclared { get; init; }
    public bool CopilotEnabled { get; init; }
    public bool Agents365Enabled { get; init; }
    public int CertifiedAgents { get; init; }
    public int TotalAgents { get; init; }
    public double CertificationScore { get; init; }
    public IReadOnlyList<M365AgentCertification> Agents { get; init; } = Array.Empty<M365AgentCertification>();
    public DateTime Timestamp { get; init; } = DateTime.UtcNow;
}

public sealed class M365AgentCertification
{
    public string AgentId { get; init; } = string.Empty;
    public string Name { get; init; } = string.Empty;
    public string OverallHealth { get; init; } = string.Empty;
    public bool GraphApiDeclared { get; init; }
    public bool EntraDeclared { get; init; }
    public bool SchemaValid { get; init; }
}

public sealed class AdminSystemHealthPayload
{
    public IReadOnlyList<AdminServiceHealth> Services { get; init; } = Array.Empty<AdminServiceHealth>();
    public AdminInfraMetrics Metrics { get; init; } = new();
    public DateTime GeneratedAt { get; init; } = DateTime.UtcNow;
}

public sealed class AdminServiceHealth
{
    public string Name { get; init; } = string.Empty;
    public string Status { get; init; } = "offline";
    public string Uptime { get; init; } = "N/A";
    public int ResponseTime { get; init; }
    public DateTime LastCheck { get; init; } = DateTime.UtcNow;
}

public sealed class AdminInfraMetrics
{
    public double CpuUsage { get; init; }
    public double MemoryUsage { get; init; }
    public double DiskUsage { get; init; }
    public double NetworkThroughput { get; init; }
    public int ActiveConnections { get; init; }
    public double RequestsPerSecond { get; init; }
}

public sealed class AdminSecurityRightsSnapshot
{
    public IReadOnlyList<AdminPermission> Permissions { get; init; } = Array.Empty<AdminPermission>();
    public IReadOnlyList<AdminRole> Roles { get; init; } = Array.Empty<AdminRole>();
    public IReadOnlyList<AdminAuditEvent> AuditEvents { get; init; } = Array.Empty<AdminAuditEvent>();
}

public sealed class AdminPermission
{
    public string Id { get; init; } = string.Empty;
    public string Name { get; init; } = string.Empty;
    public string Description { get; init; } = string.Empty;
    public string Category { get; init; } = string.Empty;
    public string RiskLevel { get; init; } = "medium";
}

public sealed class AdminRole
{
    public string Id { get; init; } = string.Empty;
    public string Name { get; init; } = string.Empty;
    public string Description { get; init; } = string.Empty;
    public IReadOnlyList<string> Permissions { get; init; } = Array.Empty<string>();
    public int UserCount { get; init; }
}

public sealed class AdminAuditEvent
{
    public string Id { get; init; } = string.Empty;
    public DateTime Timestamp { get; init; }
    public string Actor { get; init; } = string.Empty;
    public string Action { get; init; } = string.Empty;
    public string Target { get; init; } = string.Empty;
    public string Outcome { get; init; } = "success";
}

public sealed class AdminDirectoryUser
{
    public string Id { get; init; } = string.Empty;
    public string Username { get; init; } = string.Empty;
    public string Email { get; init; } = string.Empty;
    public string Role { get; init; } = "Operator";
    public string Status { get; init; } = "active";
    public DateTime? LastLogin { get; init; }
    public string KoreId { get; init; } = string.Empty;
    public string VipAddress { get; init; } = string.Empty;
    public IReadOnlyList<string> Permissions { get; init; } = Array.Empty<string>();
    public bool MfaEnabled { get; init; }
}
