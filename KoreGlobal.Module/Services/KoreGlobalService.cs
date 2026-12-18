using Microsoft.Extensions.Logging;
using System.Collections.Concurrent;
using System.Security.Cryptography;

namespace KoreGlobal.Module.Services;

public class KoreGlobalService : IKoreGlobalService
{
    private readonly ILogger<KoreGlobalService> _logger;
    private readonly IConfiguration _configuration;

    private static readonly ConcurrentDictionary<string, RouteInfo> _routes = new(new[]
    {
        new KeyValuePair<string, RouteInfo>("ROUTE-001", new RouteInfo("ROUTE-001", "GLOBAL>LOCAL", "beijing-anchor", true)),
        new KeyValuePair<string, RouteInfo>("ROUTE-002", new RouteInfo("ROUTE-002", "LOCAL>GLOBAL", "global-settlement", true)),
        new KeyValuePair<string, RouteInfo>("ROUTE-003", new RouteInfo("ROUTE-003", "MIRROR", "mirror-node-primary", true)),
        new KeyValuePair<string, RouteInfo>("ROUTE-004", new RouteInfo("ROUTE-004", "DIRECT", "direct-settlement", true)),
        new KeyValuePair<string, RouteInfo>("ROUTE-005", new RouteInfo("ROUTE-005", "BRIDGE", "ethereum-bitcoin", true)),
        new KeyValuePair<string, RouteInfo>("ROUTE-006", new RouteInfo("ROUTE-006", "BRIDGE", "tron-ethereum", true)),
        new KeyValuePair<string, RouteInfo>("ROUTE-007", new RouteInfo("ROUTE-007", "BRIDGE", "bsc-polygon", true)),
        new KeyValuePair<string, RouteInfo>("ROUTE-008", new RouteInfo("ROUTE-008", "SWIFT", "swift-gpi", true)),
        new KeyValuePair<string, RouteInfo>("ROUTE-009", new RouteInfo("ROUTE-009", "RTGS", "rtgs-settlement", true)),
        new KeyValuePair<string, RouteInfo>("ROUTE-010", new RouteInfo("ROUTE-010", "ACH", "ach-transfer", true)),
        new KeyValuePair<string, RouteInfo>("ROUTE-011", new RouteInfo("ROUTE-011", "SEPA", "sepa-transfer", true)),
        new KeyValuePair<string, RouteInfo>("ROUTE-012", new RouteInfo("ROUTE-012", "INTERNAL", "internal-ledger", true))
    });

    public KoreGlobalService(ILogger<KoreGlobalService> logger, IConfiguration configuration)
    {
        _logger = logger;
        _configuration = configuration;
    }

    public async Task<RouteResult> RouteAndBroadcastAsync(string token, string auditId, string[] flows)
    {
        _logger.LogInformation("Routing token {Token} with audit {AuditId} through flows: {Flows}",
            token, auditId, string.Join(", ", flows));

        var postId = $"POST-{Guid.NewGuid().ToString("N")[..12].ToUpper()}";

        foreach (var flow in flows)
        {
            _logger.LogInformation("Processing flow {Flow} for post {PostId}", flow, postId);
            await ProcessFlowAsync(flow, token, postId);
        }

        _logger.LogInformation("Post {PostId} status: broadcasting", postId);
        _postStore[postId] = new PostInfo(postId, "broadcasting", auditId);
        return new RouteResult(postId, "broadcasting");
    }

    public async Task<BroadcastResult> BroadcastAsync(string token, string auditSignature, string[] flows, string priority, int mirrorRetry)
    {
        _logger.LogInformation("Broadcasting token {Token} with priority {Priority}, mirror retry: {MirrorRetry}",
            token, priority, mirrorRetry);

        var postId = $"POST-{Guid.NewGuid().ToString("N")[..12].ToUpper()}";

        foreach (var flow in flows)
        {
            await ProcessFlowAsync(flow, token, postId);
        }

        _logger.LogInformation("Broadcast accepted for post {PostId}", postId);
        _postStore[postId] = new PostInfo(postId, "accepted", auditSignature);
        return new BroadcastResult(postId, "accepted");
    }

    public Task<IEnumerable<RouteInfo>> GetRoutesAsync()
    {
        return Task.FromResult<IEnumerable<RouteInfo>>(_routes.Values.ToArray());
    }

    private static readonly ConcurrentDictionary<string, PostInfo> _postStore = new();

    public Task<PostInfo?> GetPostAsync(string postId)
        => Task.FromResult(_postStore.TryGetValue(postId, out var p) ? p : null);

    private Task ProcessFlowAsync(string flow, string token, string postId)
    {
        _logger.LogInformation("Executing flow {Flow} for token {Token} on post {PostId}", flow, token, postId);
        _logger.LogInformation("Flow {Flow} completed for post {PostId}", flow, postId);
        return Task.CompletedTask;
    }

    private static readonly ConcurrentDictionary<string, GlobalConfig> _globalConfigStore = new(
        new Dictionary<string, GlobalConfig>
        {
            ["current"] = new GlobalConfig(
                "7.7.7",
                new[] { "EU-WEST", "US-EAST", "APAC", "AFR-SA", "LATAM" },
                new[] { "rtgs", "swift-gpi", "iso20022", "pasa-cross", "korenet-liquidity" },
                new Dictionary<string, object>
                {
                    ["settlement_mode"] = "T+0",
                    ["lick_enforcement"] = true,
                    ["fail_closed"] = true
                },
                DateTime.UtcNow)
        });

    private static readonly ConcurrentDictionary<string, RegionConfig> _regionConfigStore = new(
        new Dictionary<string, RegionConfig>
        {
            ["AFR-SA"] = new RegionConfig("AFR-SA", "South Africa", new[] { "ZA" }, "ZAR", "Africa/Johannesburg", true, new Dictionary<string, object>()),
            ["EU-WEST"] = new RegionConfig("EU-WEST", "Western Europe", new[] { "DE", "FR", "NL", "IT", "ES" }, "EUR", "Europe/Berlin", true, new Dictionary<string, object>()),
            ["US-EAST"] = new RegionConfig("US-EAST", "United States East", new[] { "US" }, "USD", "America/New_York", true, new Dictionary<string, object>()),
            ["APAC"] = new RegionConfig("APAC", "Asia Pacific", new[] { "SG", "JP", "HK", "AU" }, "SGD", "Asia/Singapore", true, new Dictionary<string, object>()),
            ["LATAM"] = new RegionConfig("LATAM", "Latin America", new[] { "BR", "MX", "AR" }, "USD", "America/Sao_Paulo", true, new Dictionary<string, object>())
        });

    private static readonly ConcurrentDictionary<string, BroadcastStatus> _broadcastStore = new();
    private static readonly ConcurrentBag<BroadcastHistory> _broadcastHistory = new();
    private static readonly ConcurrentDictionary<string, SyncStatus> _syncStore = new();
    private static readonly ConcurrentDictionary<string, SyncConflict> _syncConflicts = new();
    private static readonly ConcurrentDictionary<string, GlobalAlert> _alertStore = new();
    private static readonly ConcurrentDictionary<string, FeatureFlag> _flagStore = new(
        new Dictionary<string, FeatureFlag>
        {
            ["f.lick-enforce"] = new FeatureFlag("f.lick-enforce", "LICK Enforcement", "Require LICK HMAC on all operations", true, new Dictionary<string, bool>(), DateTime.UtcNow),
            ["f.quantum-handshake"] = new FeatureFlag("f.quantum-handshake", "Quantum Handshake", "Require quantum-safe handshake for vault ops", true, new Dictionary<string, bool>(), DateTime.UtcNow),
            ["f.fail-closed"] = new FeatureFlag("f.fail-closed", "Fail Closed", "Halt on any validation error", true, new Dictionary<string, bool>(), DateTime.UtcNow)
        });
    private static readonly ConcurrentDictionary<string, RateLimitConfig> _rateLimitStore = new(
        new Dictionary<string, RateLimitConfig>
        {
            ["korenet.api"] = new RateLimitConfig("korenet.api", 10000, 20000, true, new Dictionary<string, int>()),
            ["rtgs-connector"] = new RateLimitConfig("rtgs-connector", 500, 1000, true, new Dictionary<string, int>()),
            ["swift-connector"] = new RateLimitConfig("swift-connector", 500, 1000, true, new Dictionary<string, int>())
        });
    private static long _totalRequests;
    private static long _totalBroadcasts;

    public Task<HealthCheckResult> GetHealthAsync()
    {
        var result = new HealthCheckResult(true, "7.7.7", DateTime.UtcNow,
            _regionConfigStore.Values.Count(r => r.IsEnabled),
            _routes.Values.Count(r => r.Enabled));
        return Task.FromResult(result);
    }

    public Task<GlobalConfig> GetGlobalConfigAsync()
    {
        Interlocked.Increment(ref _totalRequests);
        return Task.FromResult(_globalConfigStore["current"]);
    }

    public Task<bool> UpdateGlobalConfigAsync(GlobalConfigUpdate update)
    {
        var current = _globalConfigStore["current"];
        var merged = new GlobalConfig(
            current.Version,
            update.EnabledRegions ?? current.EnabledRegions,
            update.EnabledFeatures ?? current.EnabledFeatures,
            update.Settings ?? current.Settings,
            DateTime.UtcNow);
        _globalConfigStore["current"] = merged;
        _logger.LogInformation("Global config updated");
        return Task.FromResult(true);
    }

    public Task<IEnumerable<RegionConfig>> GetRegionConfigsAsync()
        => Task.FromResult<IEnumerable<RegionConfig>>(_regionConfigStore.Values.ToArray());

    public Task<RegionConfig> GetRegionConfigAsync(string regionId)
    {
        if (!_regionConfigStore.TryGetValue(regionId, out var rc))
            throw new KeyNotFoundException($"Region not found: {regionId}");
        return Task.FromResult(rc);
    }

    public Task<bool> UpdateRegionConfigAsync(string regionId, RegionConfigUpdate update)
    {
        if (!_regionConfigStore.TryGetValue(regionId, out var current))
            throw new KeyNotFoundException($"Region not found: {regionId}");
        var merged = new RegionConfig(
            current.RegionId,
            update.Name ?? current.Name,
            update.Countries ?? current.Countries,
            update.DefaultCurrency ?? current.DefaultCurrency,
            update.TimeZone ?? current.TimeZone,
            update.IsEnabled ?? current.IsEnabled,
            update.Settings ?? current.Settings);
        _regionConfigStore[regionId] = merged;
        return Task.FromResult(true);
    }

    public Task<RouteResult> CreateRouteAsync(CreateRouteRequest request)
    {
        var routeId = $"ROUTE-{Guid.NewGuid().ToString("N")[..8].ToUpper()}";
        _routes[routeId] = new RouteInfo(routeId, request.Type, request.Destination, request.Enabled);
        return Task.FromResult(new RouteResult(routeId, "created"));
    }

    public Task<bool> UpdateRouteAsync(string routeId, RouteUpdate update)
    {
        while (_routes.TryGetValue(routeId, out var current))
        {
            var replacement = new RouteInfo(
                current.RouteId,
                update.Type ?? current.Type,
                update.Destination ?? current.Destination,
                update.Enabled ?? current.Enabled);
            if (_routes.TryUpdate(routeId, replacement, current))
                return Task.FromResult(true);
        }
        throw new KeyNotFoundException($"Route not found: {routeId}");
    }

    public Task<bool> DeleteRouteAsync(string routeId)
        => Task.FromResult(_routes.TryRemove(routeId, out _));

    public Task<RouteInfo> GetRouteAsync(string routeId)
    {
        if (!_routes.TryGetValue(routeId, out var r))
            throw new KeyNotFoundException($"Route not found: {routeId}");
        return Task.FromResult(r);
    }

    public Task<IEnumerable<RouteInfo>> GetRoutesByDestinationAsync(string destination)
        => Task.FromResult<IEnumerable<RouteInfo>>(_routes.Values.Where(r => r.Destination == destination).ToArray());

    public Task<RouteValidation> ValidateRouteAsync(string routeId)
    {
        _routes.TryGetValue(routeId, out var route);
        var issues = new List<string>();
        if (route == null) issues.Add("route_not_found");
        else if (!route.Enabled) issues.Add("route_disabled");
        var validation = new RouteValidation(routeId, issues.Count == 0, issues, DateTime.UtcNow);
        if (!validation.IsValid)
        {
            var issuesSummary = string.Join(",", issues);
            RaiseAlert("route_validation_failed", "warning",
                $"Route {routeId} failed validation: {issuesSummary}", regionId: null);
        }
        return Task.FromResult(validation);
    }

    public Task<BroadcastResult> BroadcastToAllRegionsAsync(GlobalBroadcastRequest request)
    {
        var broadcastId = $"BCAST-{Guid.NewGuid().ToString("N")[..12].ToUpper()}";
        var regionCount = _regionConfigStore.Values.Count(r => r.IsEnabled);
        _broadcastStore[broadcastId] = new BroadcastStatus(broadcastId, "in_progress", regionCount, 0, DateTime.UtcNow, null);
        _broadcastHistory.Add(new BroadcastHistory(broadcastId, request.MessageType, regionCount, "in_progress", DateTime.UtcNow));
        Interlocked.Increment(ref _totalBroadcasts);
        return Task.FromResult(new BroadcastResult(broadcastId, "in_progress"));
    }

    public Task<BroadcastResult> BroadcastToRegionAsync(string regionId, RegionBroadcastRequest request)
    {
        if (!_regionConfigStore.ContainsKey(regionId))
            throw new KeyNotFoundException($"Region not found: {regionId}");
        var broadcastId = $"BCAST-{Guid.NewGuid().ToString("N")[..12].ToUpper()}";
        _broadcastStore[broadcastId] = new BroadcastStatus(broadcastId, "in_progress", 1, 0, DateTime.UtcNow, null);
        _broadcastHistory.Add(new BroadcastHistory(broadcastId, request.MessageType, 1, "in_progress", DateTime.UtcNow));
        Interlocked.Increment(ref _totalBroadcasts);
        return Task.FromResult(new BroadcastResult(broadcastId, "in_progress"));
    }

    public Task<BroadcastStatus> GetBroadcastStatusAsync(string broadcastId)
    {
        if (!_broadcastStore.TryGetValue(broadcastId, out var status))
            throw new KeyNotFoundException($"Broadcast not found: {broadcastId}");
        return Task.FromResult(status);
    }

    public Task<IEnumerable<BroadcastHistory>> GetBroadcastHistoryAsync(BroadcastQueryRequest query)
    {
        IEnumerable<BroadcastHistory> q = _broadcastHistory.ToArray();
        if (!string.IsNullOrEmpty(query.MessageType)) q = q.Where(h => h.MessageType == query.MessageType);
        if (query.From.HasValue) q = q.Where(h => h.Timestamp >= query.From);
        if (query.To.HasValue) q = q.Where(h => h.Timestamp <= query.To);
        if (!string.IsNullOrEmpty(query.Status)) q = q.Where(h => h.Status == query.Status);
        return Task.FromResult<IEnumerable<BroadcastHistory>>(q.OrderByDescending(h => h.Timestamp).Take(query.Limit).ToList());
    }

    public Task<SyncResult> SyncGlobalStateAsync(SyncRequest request)
    {
        var syncId = $"SYNC-{Guid.NewGuid().ToString("N")[..12].ToUpper()}";
        var targets = request.TargetRegions?.ToList() ?? _regionConfigStore.Keys.ToList();
        var conflictIds = new List<string>();
        var failedRegionIds = new List<string>();
        foreach (var regionId in targets)
        {
            if (!_regionConfigStore.TryGetValue(regionId, out var rc))
            {
                conflictIds.Add(AddSyncConflict(syncId, regionId, "region_unknown",
                    $"Sync target region {regionId} is not configured"));
                failedRegionIds.Add(regionId);
            }
            else if (!rc.IsEnabled)
            {
                conflictIds.Add(AddSyncConflict(syncId, regionId, "region_disabled",
                    $"Sync target region {regionId} is disabled"));
                failedRegionIds.Add(regionId);
            }
        }
        _syncStore[syncId] = new SyncStatus(syncId, conflictIds.Count > 0 ? "conflicted" : "in_progress",
            targets.Count, 0, DateTime.UtcNow, null);
        if (conflictIds.Count > 0)
            RaiseAlert("sync_conflict", "warning",
                $"Sync {syncId} raised {conflictIds.Count} conflict(s) across regions [{string.Join(",", failedRegionIds)}]; conflict ids=[{string.Join(",", conflictIds)}]",
                regionId: null);
        return Task.FromResult(new SyncResult(conflictIds.Count == 0, syncId, targets.Count,
            failedRegionIds.ToArray(), conflictIds.Count > 0 ? "region_validation" : null));
    }

    private string AddSyncConflict(string syncId, string regionId, string conflictType, string details)
    {
        // LocalValue / RemoteValue on SyncConflict are reserved for real local-vs-remote
        // data-comparison conflicts. For structural conflicts (region_unknown, region_disabled)
        // there is no data pair to compare — keep both empty and surface the human-readable
        // details via the structured log line and the raised GlobalAlert.
        var conflictId = $"CONFLICT-{Guid.NewGuid().ToString("N")[..12].ToUpper()}";
        _syncConflicts[conflictId] = new SyncConflict(conflictId, syncId, regionId, conflictType,
            new Dictionary<string, object>(), new Dictionary<string, object>(), DateTime.UtcNow);
        _logger.LogWarning("Sync conflict {Id} raised for sync {SyncId} region {Region}: {Type} — {Details}",
            conflictId, syncId, regionId, conflictType, details);
        return conflictId;
    }

    private string RaiseAlert(string type, string severity, string message, string? regionId)
    {
        var alertId = $"ALERT-{Guid.NewGuid().ToString("N")[..12].ToUpper()}";
        _alertStore[alertId] = new GlobalAlert(alertId, type, severity, message, regionId, DateTime.UtcNow, false);
        _logger.LogWarning("Global alert {Id} raised: [{Severity}] {Type} — {Message}", alertId, severity, type, message);
        return alertId;
    }

    public Task<SyncStatus> GetSyncStatusAsync(string syncId)
    {
        if (!_syncStore.TryGetValue(syncId, out var status))
            throw new KeyNotFoundException($"Sync not found: {syncId}");
        return Task.FromResult(status);
    }

    public Task<IEnumerable<SyncConflict>> GetSyncConflictsAsync()
        => Task.FromResult<IEnumerable<SyncConflict>>(_syncConflicts.Values.ToArray());

    public Task<bool> ResolveSyncConflictAsync(string conflictId, ConflictResolution resolution)
    {
        var removed = _syncConflicts.TryRemove(conflictId, out _);
        if (removed)
            _logger.LogInformation("Resolved sync conflict {Id} with strategy {Strategy}", conflictId, resolution.Strategy);
        else
            _logger.LogWarning("Sync conflict {Id} not found; nothing resolved", conflictId);
        return Task.FromResult(removed);
    }

    public Task<GlobalMetrics> GetGlobalMetricsAsync()
    {
        var m = new GlobalMetrics(
            _regionConfigStore.Count,
            _regionConfigStore.Values.Count(r => r.IsEnabled),
            Interlocked.Read(ref _totalRequests),
            Interlocked.Read(ref _totalBroadcasts),
            0.0,
            DateTime.UtcNow);
        return Task.FromResult(m);
    }

    public Task<RegionMetrics> GetRegionMetricsAsync(string regionId)
    {
        if (!_regionConfigStore.ContainsKey(regionId))
            throw new KeyNotFoundException($"Region not found: {regionId}");
        return Task.FromResult(new RegionMetrics(regionId, 0, 0, 0.0, 0.0, DateTime.UtcNow));
    }

    public Task<IEnumerable<GlobalAlert>> GetActiveAlertsAsync()
        => Task.FromResult<IEnumerable<GlobalAlert>>(_alertStore.Values.Where(a => !a.IsAcknowledged).ToArray());

    public Task<bool> AcknowledgeAlertAsync(string alertId)
    {
        // Atomic compare-and-replace loop keyed by AlertId; returns false when alertId is absent.
        while (_alertStore.TryGetValue(alertId, out var current))
        {
            if (current.IsAcknowledged)
                return Task.FromResult(true);
            var replacement = new GlobalAlert(current.AlertId, current.Type, current.Severity, current.Message, current.RegionId, current.CreatedAt, true);
            if (_alertStore.TryUpdate(alertId, replacement, current))
                return Task.FromResult(true);
        }
        return Task.FromResult(false);
    }

    public Task<IEnumerable<FeatureFlag>> GetFeatureFlagsAsync()
        => Task.FromResult<IEnumerable<FeatureFlag>>(_flagStore.Values.ToArray());

    public Task<FeatureFlag> GetFeatureFlagAsync(string flagId)
    {
        if (!_flagStore.TryGetValue(flagId, out var f))
            throw new KeyNotFoundException($"Feature flag not found: {flagId}");
        return Task.FromResult(f);
    }

    public Task<bool> SetFeatureFlagAsync(string flagId, bool enabled, string? regionId = null)
    {
        if (!_flagStore.TryGetValue(flagId, out var current))
            throw new KeyNotFoundException($"Feature flag not found: {flagId}");
        if (regionId != null)
        {
            var overrides = new Dictionary<string, bool>(current.RegionOverrides) { [regionId] = enabled };
            _flagStore[flagId] = new FeatureFlag(current.FlagId, current.Name, current.Description, current.GlobalEnabled, overrides, DateTime.UtcNow);
        }
        else
        {
            _flagStore[flagId] = new FeatureFlag(current.FlagId, current.Name, current.Description, enabled, current.RegionOverrides, DateTime.UtcNow);
        }
        return Task.FromResult(true);
    }

    public Task<RateLimitConfig> GetRateLimitConfigAsync(string serviceId)
    {
        if (!_rateLimitStore.TryGetValue(serviceId, out var c))
            throw new KeyNotFoundException($"Rate limit config not found: {serviceId}");
        return Task.FromResult(c);
    }

    public Task<bool> UpdateRateLimitConfigAsync(string serviceId, RateLimitUpdate update)
    {
        if (!_rateLimitStore.TryGetValue(serviceId, out var current))
            throw new KeyNotFoundException($"Rate limit config not found: {serviceId}");
        _rateLimitStore[serviceId] = new RateLimitConfig(
            current.ServiceId,
            update.RequestsPerSecond ?? current.RequestsPerSecond,
            update.BurstSize ?? current.BurstSize,
            update.IsEnabled ?? current.IsEnabled,
            update.RegionOverrides ?? current.RegionOverrides);
        return Task.FromResult(true);
    }

    public Task<IEnumerable<RateLimitStatus>> GetRateLimitStatusesAsync()
    {
        var statuses = _rateLimitStore.Values
            .Select(c => new RateLimitStatus(c.ServiceId, 0, c.RequestsPerSecond, false, DateTime.UtcNow))
            .ToList();
        return Task.FromResult<IEnumerable<RateLimitStatus>>(statuses);
    }
}
