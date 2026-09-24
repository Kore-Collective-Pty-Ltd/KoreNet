namespace KoreGlobal.Module.Services;

public interface IKoreGlobalService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Original Operations
    Task<RouteResult> RouteAndBroadcastAsync(string token, string auditId, string[] flows);
    Task<BroadcastResult> BroadcastAsync(string token, string auditSignature, string[] flows, string priority, int mirrorRetry);
    Task<IEnumerable<RouteInfo>> GetRoutesAsync();
    Task<PostInfo?> GetPostAsync(string postId);
    
    // Global Configuration
    Task<GlobalConfig> GetGlobalConfigAsync();
    Task<bool> UpdateGlobalConfigAsync(GlobalConfigUpdate update);
    Task<IEnumerable<RegionConfig>> GetRegionConfigsAsync();
    Task<RegionConfig> GetRegionConfigAsync(string regionId);
    Task<bool> UpdateRegionConfigAsync(string regionId, RegionConfigUpdate update);
    
    // Global Routing
    Task<RouteResult> CreateRouteAsync(CreateRouteRequest request);
    Task<bool> UpdateRouteAsync(string routeId, RouteUpdate update);
    Task<bool> DeleteRouteAsync(string routeId);
    Task<RouteInfo> GetRouteAsync(string routeId);
    Task<IEnumerable<RouteInfo>> GetRoutesByDestinationAsync(string destination);
    Task<RouteValidation> ValidateRouteAsync(string routeId);
    
    // Global Broadcasting
    Task<BroadcastResult> BroadcastToAllRegionsAsync(GlobalBroadcastRequest request);
    Task<BroadcastResult> BroadcastToRegionAsync(string regionId, RegionBroadcastRequest request);
    Task<BroadcastStatus> GetBroadcastStatusAsync(string broadcastId);
    Task<IEnumerable<BroadcastHistory>> GetBroadcastHistoryAsync(BroadcastQueryRequest query);
    
    // Global Synchronization
    Task<SyncResult> SyncGlobalStateAsync(SyncRequest request);
    Task<SyncStatus> GetSyncStatusAsync(string syncId);
    Task<IEnumerable<SyncConflict>> GetSyncConflictsAsync();
    Task<bool> ResolveSyncConflictAsync(string conflictId, ConflictResolution resolution);
    
    // Global Metrics & Monitoring
    Task<GlobalMetrics> GetGlobalMetricsAsync();
    Task<RegionMetrics> GetRegionMetricsAsync(string regionId);
    Task<IEnumerable<GlobalAlert>> GetActiveAlertsAsync();
    Task<bool> AcknowledgeAlertAsync(string alertId);
    
    // Global Feature Flags
    Task<IEnumerable<FeatureFlag>> GetFeatureFlagsAsync();
    Task<FeatureFlag> GetFeatureFlagAsync(string flagId);
    Task<bool> SetFeatureFlagAsync(string flagId, bool enabled, string? regionId = null);
    
    // Global Rate Limiting
    Task<RateLimitConfig> GetRateLimitConfigAsync(string serviceId);
    Task<bool> UpdateRateLimitConfigAsync(string serviceId, RateLimitUpdate update);
    Task<IEnumerable<RateLimitStatus>> GetRateLimitStatusesAsync();
}

// Original Types
public record RouteResult(string PostId, string Status);
public record BroadcastResult(string PostId, string Status);
public record PostInfo(string PostId, string Status, string? AuditId = null, string? TokenId = null, string? Route = null);
public record RouteInfo(string RouteId, string Type, string Destination, bool Enabled);

// Configuration Types
public record GlobalConfig(string Version, IEnumerable<string> EnabledRegions, IEnumerable<string> EnabledFeatures, Dictionary<string, object> Settings, DateTime LastUpdated);
public record GlobalConfigUpdate(IEnumerable<string>? EnabledRegions = null, IEnumerable<string>? EnabledFeatures = null, Dictionary<string, object>? Settings = null);
// Note: RegionConfig and RegionConfigUpdate are defined in IGlobalService.cs

// Routing Types
public record CreateRouteRequest(string Type, string Destination, int Priority, Dictionary<string, object>? Conditions = null, bool Enabled = true);
public record RouteUpdate(string? Type = null, string? Destination = null, int? Priority = null, Dictionary<string, object>? Conditions = null, bool? Enabled = null);
public record RouteValidation(string RouteId, bool IsValid, IEnumerable<string> Issues, DateTime ValidatedAt);

// Broadcasting Types
public record GlobalBroadcastRequest(string MessageType, Dictionary<string, object> Payload, string Priority = "normal", bool RequireAck = false);
public record RegionBroadcastRequest(string MessageType, Dictionary<string, object> Payload, string Priority = "normal");
public record BroadcastStatus(string BroadcastId, string Status, int TotalRegions, int AcknowledgedRegions, DateTime InitiatedAt, DateTime? CompletedAt);
public record BroadcastHistory(string BroadcastId, string MessageType, int RegionsReached, string Status, DateTime Timestamp);
public record BroadcastQueryRequest(string? MessageType = null, DateTime? From = null, DateTime? To = null, string? Status = null, int Limit = 50);

// Synchronization Types
public record SyncRequest(string SyncType, IEnumerable<string>? TargetRegions = null, bool Force = false);
public record SyncResult(bool Success, string? SyncId, int RegionsSynced, IEnumerable<string> FailedRegions, string? ErrorMessage);
public record SyncStatus(string SyncId, string Status, int TotalRegions, int CompletedRegions, DateTime StartedAt, DateTime? CompletedAt);
public record SyncConflict(string ConflictId, string SyncId, string RegionId, string ConflictType, Dictionary<string, object> LocalValue, Dictionary<string, object> RemoteValue, DateTime DetectedAt);
public record ConflictResolution(string Strategy, Dictionary<string, object>? ResolvedValue = null);

// Metrics Types
public record GlobalMetrics(int TotalRegions, int ActiveRegions, long TotalRequests, long TotalBroadcasts, double AvgLatencyMs, DateTime AsOf);
public record RegionMetrics(string RegionId, long Requests, long Broadcasts, double AvgLatencyMs, double ErrorRate, DateTime AsOf);
public record GlobalAlert(string AlertId, string Type, string Severity, string Message, string? RegionId, DateTime CreatedAt, bool IsAcknowledged);

// Feature Flag Types
public record FeatureFlag(string FlagId, string Name, string Description, bool GlobalEnabled, Dictionary<string, bool> RegionOverrides, DateTime LastUpdated);

// Rate Limiting Types
public record RateLimitConfig(string ServiceId, int RequestsPerSecond, int BurstSize, bool IsEnabled, Dictionary<string, int> RegionOverrides);
public record RateLimitUpdate(int? RequestsPerSecond = null, int? BurstSize = null, bool? IsEnabled = null, Dictionary<string, int>? RegionOverrides = null);
public record RateLimitStatus(string ServiceId, int CurrentRate, int Limit, bool IsThrottled, DateTime AsOf);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int ActiveRegions, int ActiveRoutes);
