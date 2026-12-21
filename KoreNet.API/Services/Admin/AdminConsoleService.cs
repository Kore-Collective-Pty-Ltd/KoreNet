using System.Diagnostics;
using System.Text.Json;
using global::Common.Fabric.Services;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using Common.Fabric.Configuration;
using KoreNet.API.Services.Ecosystem;
using KoreNet.API.Services.Fleet;
using Microsoft.AspNetCore.Hosting;
using Microsoft.EntityFrameworkCore;
using MSTeamsNotification.Module.Services;

namespace KoreNet.API.Services.Admin;

public sealed class AdminConsoleService : IAdminConsoleService
{
    private static readonly JsonSerializerOptions JsonOptions = new() { PropertyNameCaseInsensitive = true };

    private readonly IConfiguration _configuration;
    private readonly IWebHostEnvironment _environment;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IVisibilityMetricsDataService _metricsData;
    private readonly IEcosystemApexOrchestrationService _ecosystem;
    private readonly IFleetManifestHealthService _fleetManifestHealth;
    private readonly IAgentFleetTopologyService _agentFleetTopology;
    private readonly FabricDbContext _db;
    private readonly ILogger<AdminConsoleService> _logger;

    private IReadOnlyList<PortalDashboardProbe>? _dashboardProbes;

    public AdminConsoleService(
        IConfiguration configuration,
        IWebHostEnvironment environment,
        IHttpClientFactory httpClientFactory,
        IVisibilityMetricsDataService metricsData,
        IEcosystemApexOrchestrationService ecosystem,
        IFleetManifestHealthService fleetManifestHealth,
        IAgentFleetTopologyService agentFleetTopology,
        FabricDbContext db,
        ILogger<AdminConsoleService> logger)
    {
        _configuration = configuration;
        _environment = environment;
        _httpClientFactory = httpClientFactory;
        _metricsData = metricsData;
        _ecosystem = ecosystem;
        _fleetManifestHealth = fleetManifestHealth;
        _agentFleetTopology = agentFleetTopology;
        _db = db;
        _logger = logger;
    }

    public AdminConsoleProfile GetConsoleProfile()
    {
        var tier = _configuration["AdminConsole:Tier"]
            ?? _configuration["EcosystemApex:DefaultPassportTier"]
            ?? SovereignTierProfile.TierId;

        return new AdminConsoleProfile
        {
            ConsoleTier = tier,
            DisplayName = _configuration["AdminConsole:DisplayName"] ?? SovereignTierProfile.DisplayName,
            OrchestrationTier = _configuration["AdminConsole:OrchestrationTier"] ?? tier,
            PassportTier = _configuration["AdminConsole:PassportTier"] ?? SovereignTierProfile.PassportTier,
            M365CertificationEnabled = _configuration.GetValue("AdminConsole:M365CertificationEnabled", true),
            ZeroTrustEnforced = _configuration.GetValue("ZeroTrust:Enabled", true),
            AuthLayers = new[] { "m365-entra-jwt", "kore-passport", "lick-hmac", "mtls", "zero-trust" },
            AuditTiers = SovereignTierProfile.AuditTiers,
            Timestamp = DateTime.UtcNow
        };
    }

    public async Task<AdminMetricsSnapshot> GetMetricsAsync(CancellationToken ct = default)
    {
        var health = await _metricsData.GetSystemHealthAsync(ct);
        var alerts = await _metricsData.GetActiveAlertsAsync(null, ct);
        var payments = await _metricsData.GetPaymentMetricsAsync(ct);
        var settlements = await _metricsData.GetSettlementMetricsAsync(ct);
        var escrow = await _metricsData.GetEscrowMetricsAsync(ct);
        var compliance = await _metricsData.GetComplianceVisibilitySummaryAsync(ct);

        var totalUsers = 0;
        var activeUsers = 0;
        try
        {
            if (await _db.Database.CanConnectAsync(ct))
            {
                totalUsers = await _db.ProductionUsers.AsNoTracking().CountAsync(ct);
                activeUsers = await _db.ProductionUsers.AsNoTracking()
                    .CountAsync(u => u.IsActive, ct);
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Admin metrics user count query failed");
        }

        var healthScore = health.OverallHealth switch
        {
            "HEALTHY" => 99.0,
            "DEGRADED" => 85.0,
            _ => 60.0
        };

        var ecosystem = await _ecosystem.ProbeEcosystemHealthAsync(Guid.NewGuid().ToString(), ct);

        return new AdminMetricsSnapshot
        {
            TotalUsers = totalUsers,
            ActiveUsers = activeUsers,
            SecurityAlerts = alerts.Count,
            SystemHealth = healthScore,
            DataIntegrity = Math.Round(compliance.OverallComplianceScore, 1),
            ComplianceScore = Math.Round(compliance.OverallComplianceScore, 1),
            TotalTransactions = payments.TotalPaymentsToday + settlements.TotalSettlementsToday,
            ActiveVaults = escrow.TotalActiveEscrows,
            PendingApprovals = settlements.PendingSettlements + payments.PendingPayments,
            OrchestrationNodes = ecosystem.TotalModules
        };
    }

    public async Task<IReadOnlyList<AdminClusterRegion>> GetClustersAsync(CancellationToken ct = default)
    {
        var regions = new[]
        {
            new { Name = "WE", Label = "West Europe", HostHint = "we" },
            new { Name = "EUS", Label = "East US", HostHint = "eus" },
            new { Name = "AUS", Label = "Australia", HostHint = "aus" }
        };

        var ecosystem = await _ecosystem.ProbeEcosystemHealthAsync(Guid.NewGuid().ToString(), ct);
        var modules = ecosystem.Modules;

        var results = new List<AdminClusterRegion>();
        foreach (var region in regions)
        {
            var regional = modules.Where(m =>
                m.Id.Contains(region.HostHint, StringComparison.OrdinalIgnoreCase) ||
                m.Endpoint.Contains(region.HostHint, StringComparison.OrdinalIgnoreCase)).ToList();

            var pool = regional.Count > 0 ? regional : modules;
            var healthy = pool.Count(m => m.Reachable);
            var total = pool.Count;
            var avgLatency = total == 0 ? 0 : (int)pool.Average(m => m.LatencyMs);

            var status = total == 0
                ? "offline"
                : healthy == total
                    ? "healthy"
                    : healthy > 0
                        ? "degraded"
                        : "offline";

            results.Add(new AdminClusterRegion
            {
                Name = region.Name,
                Label = region.Label,
                Pods = total,
                Healthy = healthy,
                Status = status,
                Latency = avgLatency,
                LastCheck = DateTime.UtcNow
            });
        }

        if (results.All(r => r.Pods == 0))
        {
            var healthyCount = modules.Count(m => m.Reachable);
            var perRegion = Math.Max(1, modules.Count / 3);
            var idx = 0;
            foreach (var region in regions)
            {
                var slice = modules.Skip(idx * perRegion).Take(perRegion).ToList();
                idx++;
                if (slice.Count == 0) slice = modules.Take(perRegion).ToList();

                var healthy = slice.Count(m => m.Reachable);
                results[results.FindIndex(r => r.Name == region.Name)] = new AdminClusterRegion
                {
                    Name = region.Name,
                    Label = region.Label,
                    Pods = slice.Count,
                    Healthy = healthy,
                    Status = healthy == slice.Count && slice.Count > 0 ? "healthy" : healthy > 0 ? "degraded" : "offline",
                    Latency = slice.Count == 0 ? 0 : (int)slice.Average(m => m.LatencyMs),
                    LastCheck = DateTime.UtcNow
                };
            }

            _ = healthyCount;
        }

        return results;
    }

    public async Task<IReadOnlyList<AdminActivityEntry>> GetActivityAsync(int limit, CancellationToken ct = default)
    {
        limit = Math.Clamp(limit, 1, 100);
        var entries = new List<AdminActivityEntry>();
        var id = 1L;

        try
        {
            var alerts = await _metricsData.GetActiveAlertsAsync(null, ct);
            foreach (var alert in alerts.Take(limit))
            {
                entries.Add(new AdminActivityEntry
                {
                    Id = id++,
                    Action = alert.Title,
                    User = "system",
                    Module = alert.Component,
                    Timestamp = alert.CreatedAt,
                    Severity = alert.Severity switch
                    {
                        global::Common.Fabric.Services.AlertSeverity.Critical => "error",
                        global::Common.Fabric.Services.AlertSeverity.Warning => "warning",
                        _ => "info"
                    }
                });
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Admin activity alert feed failed");
        }

        if (entries.Count < limit)
        {
            try
            {
                if (await _db.Database.CanConnectAsync(ct))
                {
                    var recentSettlements = await _db.SettlementTransactions.AsNoTracking()
                        .OrderByDescending(t => t.CreatedAt)
                        .Take(limit - entries.Count)
                        .Select(t => new { t.PaymentId, t.Status, t.CreatedAt })
                        .ToListAsync(ct);

                    foreach (var tx in recentSettlements)
                    {
                        entries.Add(new AdminActivityEntry
                        {
                            Id = id++,
                            Action = $"Settlement {tx.Status}",
                            User = "settlement-engine",
                            Module = "Settlement",
                            Timestamp = tx.CreatedAt,
                            Severity = tx.Status is "FAILED" or "REJECTED" ? "error" : "success"
                        });
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Admin activity settlement feed failed");
            }
        }

        return entries
            .OrderByDescending(e => e.Timestamp)
            .Take(limit)
            .ToList();
    }

    public async Task<IReadOnlyDictionary<string, string>> GetOrchestrationStatusAsync(CancellationToken ct = default)
    {
        var probes = await LoadDashboardProbesAsync(ct);
        var client = _httpClientFactory.CreateClient("EcosystemHealthProbe");
        var status = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);

        foreach (var probe in probes)
        {
            var sw = Stopwatch.StartNew();
            try
            {
                using var response = await client.GetAsync(probe.Url, ct);
                sw.Stop();
                status[probe.Id] = response.IsSuccessStatusCode
                    || response.StatusCode == System.Net.HttpStatusCode.Unauthorized
                    || response.StatusCode == System.Net.HttpStatusCode.Forbidden
                    ? "online"
                    : response.StatusCode == System.Net.HttpStatusCode.ServiceUnavailable
                        ? "degraded"
                        : "offline";
            }
            catch
            {
                sw.Stop();
                status[probe.Id] = "offline";
            }
        }

        return status;
    }

    public async Task<M365CertificationSnapshot> GetM365CertificationAsync(CancellationToken ct = default)
    {
        var correlationId = Guid.NewGuid().ToString();
        var manifestHealth = await _fleetManifestHealth.EvaluateAsync(ct);
        var fleet = _agentFleetTopology.GetSnapshot();

        var agents = manifestHealth.Select(m => new M365AgentCertification
        {
            AgentId = m.AgentId,
            Name = m.ShortName,
            OverallHealth = m.OverallHealth,
            GraphApiDeclared = m.GraphApiDeclared,
            EntraDeclared = m.EntraDeclared,
            SchemaValid = m.SchemaValid
        }).ToList();

        var certified = agents.Count(a =>
            a.SchemaValid && a.GraphApiDeclared && a.EntraDeclared &&
            string.Equals(a.OverallHealth, "healthy", StringComparison.OrdinalIgnoreCase));

        var total = agents.Count;
        var score = total == 0 ? 0 : Math.Round((certified * 100.0) / total, 1);

        return new M365CertificationSnapshot
        {
            CorrelationId = correlationId,
            Status = score >= 95 ? "certified" : score >= 70 ? "in-progress" : "action-required",
            GraphApiConfigured = fleet.GraphApiConfigured,
            EntraDeclared = agents.Any(a => a.EntraDeclared),
            CopilotEnabled = fleet.CopilotEnabled > 0,
            Agents365Enabled = fleet.TeamsEnabled > 0,
            CertifiedAgents = certified,
            TotalAgents = total,
            CertificationScore = score,
            Agents = agents,
            Timestamp = DateTime.UtcNow
        };
    }

    public async Task<object> GetMlPredictionsAsync(CancellationToken ct = default)
    {
        var payments = await _metricsData.GetPaymentMetricsAsync(ct);
        var settlements = await _metricsData.GetSettlementMetricsAsync(ct);
        var escrow = await _metricsData.GetEscrowMetricsAsync(ct);

        var liquidityTrend = payments.PendingPayments > settlements.PendingSettlements ? "rising" : "stable";
        var fxRisk = settlements.SuccessRate < 90 ? "elevated" : payments.SuccessRate < 90 ? "moderate" : "low";
        var settlementStatus = settlements.PendingSettlements == 0 ? "ready" : settlements.PendingSettlements < 10 ? "watch" : "delayed";

        return new
        {
            liquidityForecast = new
            {
                next24h = $"{escrow.TotalEscrowValue:N0} reserved / {payments.PendingPayments} pending payments",
                confidence = Math.Min(99, Math.Max(50, (int)payments.SuccessRate)),
                trend = liquidityTrend
            },
            fxExposure = new
            {
                risk = fxRisk,
                hedgeRecommendation = fxRisk == "low" ? "maintain" : "review-hedges",
                confidence = Math.Min(99, Math.Max(50, (int)settlements.SuccessRate))
            },
            settlementReadiness = new
            {
                status = settlementStatus,
                predictedDelays = settlements.PendingSettlements,
                confidence = Math.Min(99, Math.Max(50, (int)settlements.SuccessRate))
            },
            source = "fabric-visibility-metrics",
            tier = GetConsoleProfile().ConsoleTier,
            timestamp = DateTime.UtcNow
        };
    }

    public async Task<object> GetAiTriageAsync(CancellationToken ct = default)
    {
        var alerts = await _metricsData.GetActiveAlertsAsync(null, ct);
        var health = await _metricsData.GetSystemHealthAsync(ct);
        var ecosystem = await _ecosystem.ProbeEcosystemHealthAsync(Guid.NewGuid().ToString(), ct);

        var incidentLevel = alerts.Any(a => a.Severity == global::Common.Fabric.Services.AlertSeverity.Critical)
            ? "elevated"
            : alerts.Count > 0
                ? "watch"
                : "nominal";

        return new
        {
            incidentPrediction = new
            {
                next1h = incidentLevel,
                confidence = incidentLevel == "nominal" ? 92 : 78,
                leadingIndicators = alerts.Take(5).Select(a => a.Title).ToList()
            },
            anomalyDetection = new
            {
                detected = alerts.Count,
                status = alerts.Count == 0 ? "clear" : "monitoring",
                confidence = 88
            },
            capacityForecast = new
            {
                status = health.OverallHealth,
                utilizationTrend = health.ThroughputPerSecond > 50 ? "rising" : "stable",
                confidence = 85
            },
            autoRemediation = new
            {
                enabled = true,
                actionsAvailable = 16,
                lastAction = alerts.Count == 0 ? "none" : "alert-routing"
            },
            services = ecosystem.Modules.Select(m => new
            {
                name = m.Id,
                status = m.Reachable
                    ? "healthy"
                    : m.Status == "UNHEALTHY"
                        ? "warning"
                        : "offline"
            }).ToList(),
            source = "ecosystem-apex",
            timestamp = DateTime.UtcNow
        };
    }

    public async Task<AdminSystemHealthPayload> GetSystemHealthAsync(CancellationToken ct = default)
    {
        var health = await _metricsData.GetSystemHealthAsync(ct);
        var ecosystem = await _ecosystem.ProbeEcosystemHealthAsync(Guid.NewGuid().ToString(), ct);

        var services = ecosystem.Modules.Select(m => new AdminServiceHealth
        {
            Name = m.Id,
            Status = m.Reachable ? "healthy" : m.Status == "UNHEALTHY" ? "warning" : "offline",
            Uptime = m.Reachable ? "99.9%" : "N/A",
            ResponseTime = (int)m.LatencyMs,
            LastCheck = DateTime.UtcNow
        }).ToList();

        foreach (var component in health.ComponentHealth)
        {
            services.Add(new AdminServiceHealth
            {
                Name = component.Key,
                Status = component.Value.Status.Equals("UP", StringComparison.OrdinalIgnoreCase) ? "healthy" : "warning",
                Uptime = $"{component.Value.Uptime:F1}%",
                ResponseTime = (int)health.AverageLatencyMs,
                LastCheck = component.Value.LastChecked
            });
        }

        return new AdminSystemHealthPayload
        {
            Services = services,
            Metrics = new AdminInfraMetrics
            {
                CpuUsage = Math.Min(95, health.ThroughputPerSecond * 2),
                MemoryUsage = Math.Min(95, health.ActiveConnections / 10.0),
                DiskUsage = 0,
                NetworkThroughput = health.ThroughputPerSecond,
                ActiveConnections = health.ActiveConnections,
                RequestsPerSecond = health.ThroughputPerSecond
            },
            GeneratedAt = DateTime.UtcNow
        };
    }

    public async Task<AdminSecurityRightsSnapshot> GetSecurityRightsAsync(CancellationToken ct = default)
    {
        var alerts = await _metricsData.GetActiveAlertsAsync(null, ct);
        var compliance = await _metricsData.GetComplianceVisibilitySummaryAsync(ct);

        var permissions = new List<AdminPermission>
        {
            new() { Id = "user_management", Name = "User Management", Description = "Create, edit, and delete users", Category = "Administration", RiskLevel = "high" },
            new() { Id = "vault_management", Name = "Vault Management", Description = "Access and manage secure vaults", Category = "Financial", RiskLevel = "critical" },
            new() { Id = "payment_approval", Name = "Payment Approval", Description = "Approve financial transactions", Category = "Financial", RiskLevel = "critical" },
            new() { Id = "security_monitoring", Name = "Security Monitoring", Description = "View security logs and alerts", Category = "Security", RiskLevel = "medium" },
            new() { Id = "audit_logs", Name = "Audit Logs", Description = "Access system audit trails", Category = "Compliance", RiskLevel = "medium" },
            new() { Id = "m365_certification", Name = "M365 Certification", Description = "Manage Microsoft 365 agent certification posture", Category = "Compliance", RiskLevel = "high" },
            new() { Id = "zero_trust_admin", Name = "Zero Trust Administration", Description = "Configure zero trust policies and validation", Category = "Security", RiskLevel = "critical" }
        };

        var roles = new List<AdminRole>
        {
            new()
            {
                Id = "superadmin",
                Name = "Super Administrator",
                Description = "Primeval Grandmaster Omega Ultra full access",
                Permissions = permissions.Select(p => p.Id).ToList(),
                UserCount = 1
            },
            new()
            {
                Id = "vault_manager",
                Name = "Vault Manager",
                Description = "Manages vaults and approves payments",
                Permissions = new[] { "vault_management", "payment_approval", "audit_logs" },
                UserCount = Math.Max(0, await SafeUserCountByRole("vault_manager", ct))
            },
            new()
            {
                Id = "security_analyst",
                Name = "Security Analyst",
                Description = "Monitors security and reviews audit logs",
                Permissions = new[] { "security_monitoring", "audit_logs", "m365_certification" },
                UserCount = Math.Max(0, await SafeUserCountByRole("security_analyst", ct))
            }
        };

        var auditEvents = alerts.Select((alert, index) => new AdminAuditEvent
        {
            Id = alert.AlertId,
            Timestamp = alert.CreatedAt,
            Actor = "system",
            Action = alert.Title.ToUpperInvariant(),
            Target = alert.Component,
            Outcome = alert.Severity == global::Common.Fabric.Services.AlertSeverity.Critical ? "failure" : "warning"
        }).ToList();

        var activity = await GetActivityAsync(12, ct);
        foreach (var entry in activity)
        {
            auditEvents.Add(new AdminAuditEvent
            {
                Id = entry.Id.ToString(),
                Timestamp = entry.Timestamp,
                Actor = entry.User,
                Action = entry.Action,
                Target = entry.Module,
                Outcome = entry.Severity == "error" ? "failure" : entry.Severity == "warning" ? "warning" : "success"
            });
        }

        _ = compliance;

        return new AdminSecurityRightsSnapshot
        {
            Permissions = permissions,
            Roles = roles,
            AuditEvents = auditEvents
                .OrderByDescending(e => e.Timestamp)
                .Take(50)
                .ToList()
        };
    }

    public async Task<IReadOnlyList<AdminDirectoryUser>> GetDirectoryUsersAsync(CancellationToken ct = default)
    {
        if (!await _db.Database.CanConnectAsync(ct))
            return Array.Empty<AdminDirectoryUser>();

        var users = await _db.ProductionUsers.AsNoTracking()
            .OrderBy(u => u.Username)
            .Take(200)
            .ToListAsync(ct);

        return users.Select(u => new AdminDirectoryUser
        {
            Id = u.UserId,
            Username = u.Username,
            Email = u.EncryptedEmail,
            Role = string.IsNullOrWhiteSpace(u.Roles) ? u.UserType : u.Roles,
            Status = u.IsActive ? "active" : "inactive",
            LastLogin = u.LastLoginAt,
            KoreId = u.KycAmlCertificateId ?? string.Empty,
            VipAddress = u.AssociatedVaultId ?? string.Empty,
            Permissions = string.IsNullOrWhiteSpace(u.Roles)
                ? Array.Empty<string>()
                : u.Roles.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries),
            MfaEnabled = u.ComplianceVerified
        }).ToList();
    }

    public async Task<AdminDirectoryUser?> CreateDirectoryUserAsync(AdminCreateUserRequest request, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(request.Username) || string.IsNullOrWhiteSpace(request.Email))
            return null;

        if (!await _db.Database.CanConnectAsync(ct))
            return null;

        var userId = $"PRD{Guid.NewGuid():N}"[..34];
        var now = DateTime.UtcNow;
        var record = new ProductionUserRecord
        {
            UserId = userId,
            Username = request.Username.Trim(),
            EncryptedEmail = request.Email.Trim(),
            EncryptedFullName = request.Username.Trim(),
            UserType = request.Role.Trim(),
            Roles = request.Role.Trim(),
            CreatedAt = now,
            IsActive = true,
            ComplianceVerified = request.MfaEnabled,
            LastLoginAt = null
        };

        _db.ProductionUsers.Add(record);
        await _db.SaveChangesAsync(ct);

        return new AdminDirectoryUser
        {
            Id = record.UserId,
            Username = record.Username,
            Email = record.EncryptedEmail,
            Role = record.Roles,
            Status = "active",
            LastLogin = null,
            KoreId = string.Empty,
            VipAddress = string.Empty,
            Permissions = new[] { record.Roles },
            MfaEnabled = record.ComplianceVerified
        };
    }

    public async Task<bool> DeactivateDirectoryUserAsync(string userId, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(userId) || !await _db.Database.CanConnectAsync(ct))
            return false;

        var record = await _db.ProductionUsers.FirstOrDefaultAsync(u => u.UserId == userId, ct);
        if (record == null)
            return false;

        record.IsActive = false;
        await _db.SaveChangesAsync(ct);
        return true;
    }

    private async Task<int> SafeUserCountByRole(string role, CancellationToken ct)
    {
        try
        {
            if (!await _db.Database.CanConnectAsync(ct)) return 0;
            return await _db.ProductionUsers.AsNoTracking()
                .CountAsync(u => u.Roles.Contains(role) || u.UserType == role, ct);
        }
        catch
        {
            return 0;
        }
    }

    private async Task<IReadOnlyList<PortalDashboardProbe>> LoadDashboardProbesAsync(CancellationToken ct)
    {
        if (_dashboardProbes != null)
            return _dashboardProbes;

        var path = Path.Combine(_environment.ContentRootPath, "Admin", "admin-portal-dashboards.json");
        if (!File.Exists(path))
        {
            _dashboardProbes = Array.Empty<PortalDashboardProbe>();
            return _dashboardProbes;
        }

        await using var stream = File.OpenRead(path);
        _dashboardProbes = await JsonSerializer.DeserializeAsync<List<PortalDashboardProbe>>(stream, JsonOptions, ct)
            ?? new List<PortalDashboardProbe>();
        return _dashboardProbes;
    }

    private sealed class PortalDashboardProbe
    {
        public string Id { get; set; } = string.Empty;
        public string Url { get; set; } = string.Empty;
    }
}
