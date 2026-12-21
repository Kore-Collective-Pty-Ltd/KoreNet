using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Sentinel.Core.Services.Advanced.Scalability;

public interface IMultiRegionService
{
    Task<RegionDeploymentResult> DeployToRegionAsync(string regionId, DeploymentConfig config, CancellationToken cancellationToken = default);
    Task<FailoverResult> PerformFailoverAsync(string fromRegion, string toRegion, CancellationToken cancellationToken = default);
    Task<RegionHealthStatus> CheckRegionHealthAsync(string regionId, CancellationToken cancellationToken = default);
    Task<List<RegionMetrics>> GetAllRegionMetricsAsync(CancellationToken cancellationToken = default);
    Task<DataReplicationStatus> GetReplicationStatusAsync(CancellationToken cancellationToken = default);
}

public interface IEdgeComputingService
{
    Task<EdgeDeploymentResult> DeployToEdgeAsync(string edgeNodeId, EdgeWorkload workload, CancellationToken cancellationToken = default);
    Task<EdgeProcessingResult> ProcessAtEdgeAsync(string edgeNodeId, byte[] data, CancellationToken cancellationToken = default);
    Task<List<EdgeNode>> GetEdgeNodesAsync(CancellationToken cancellationToken = default);
    Task<EdgeSyncResult> SyncEdgeToCloudAsync(string edgeNodeId, CancellationToken cancellationToken = default);
}

public interface IAutoScalingService
{
    Task<ScalingDecision> EvaluateScalingNeedAsync(string resourceId, CancellationToken cancellationToken = default);
    Task<ScalingResult> ScaleResourceAsync(string resourceId, ScalingAction action, CancellationToken cancellationToken = default);
    Task<PredictiveScalingResult> PredictScalingNeedsAsync(string resourceId, TimeSpan forecastPeriod, CancellationToken cancellationToken = default);
    Task RegisterScalingPolicyAsync(string resourceId, ScalingPolicy policy, CancellationToken cancellationToken = default);
}

public class RegionDeploymentResult
{
    public string RegionId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public List<string> DeployedServices { get; set; } = new();
    public DateTime DeployedAt { get; set; }
}

public class DeploymentConfig
{
    public string ApplicationId { get; set; } = string.Empty;
    public Dictionary<string, string> Configuration { get; set; } = new();
    public List<string> Services { get; set; } = new();
}

public class FailoverResult
{
    public bool Success { get; set; }
    public string FromRegion { get; set; } = string.Empty;
    public string ToRegion { get; set; } = string.Empty;
    public TimeSpan Duration { get; set; }
    public int AffectedConnections { get; set; }
}

public class RegionHealthStatus
{
    public string RegionId { get; set; } = string.Empty;
    public bool IsHealthy { get; set; }
    public double HealthScore { get; set; }
    public Dictionary<string, string> ServiceStatus { get; set; } = new();
}

public class RegionMetrics
{
    public string RegionId { get; set; } = string.Empty;
    public long RequestsPerSecond { get; set; }
    public double AverageLatency { get; set; }
    public double ErrorRate { get; set; }
    public double CpuUtilization { get; set; }
    public double MemoryUtilization { get; set; }
}

public class DataReplicationStatus
{
    public bool IsFullySynced { get; set; }
    public long ReplicationLag { get; set; }
    public Dictionary<string, RegionSyncStatus> RegionStatus { get; set; } = new();
}

public class RegionSyncStatus
{
    public string RegionId { get; set; } = string.Empty;
    public bool IsSynced { get; set; }
    public long LagInMs { get; set; }
}

public class EdgeDeploymentResult
{
    public string EdgeNodeId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string WorkloadId { get; set; } = string.Empty;
}

public class EdgeWorkload
{
    public string WorkloadId { get; set; } = string.Empty;
    public byte[] WorkloadData { get; set; } = Array.Empty<byte>();
    public Dictionary<string, string> Configuration { get; set; } = new();
}

public class EdgeProcessingResult
{
    public byte[] Result { get; set; } = Array.Empty<byte>();
    public TimeSpan ProcessingTime { get; set; }
    public bool ProcessedLocally { get; set; }
}

public class EdgeNode
{
    public string NodeId { get; set; } = string.Empty;
    public string Location { get; set; } = string.Empty;
    public bool IsOnline { get; set; }
    public Dictionary<string, double> Capabilities { get; set; } = new();
}

public class EdgeSyncResult
{
    public bool Success { get; set; }
    public long DataSynced { get; set; }
    public TimeSpan Duration { get; set; }
}

public class ScalingDecision
{
    public bool ShouldScale { get; set; }
    public ScalingDirection Direction { get; set; }
    public int TargetInstances { get; set; }
    public string Reason { get; set; } = string.Empty;
}

public enum ScalingDirection
{
    Up,
    Down,
    NoChange
}

public class ScalingAction
{
    public ScalingDirection Direction { get; set; }
    public int InstanceCount { get; set; }
}

public class ScalingResult
{
    public bool Success { get; set; }
    public int PreviousInstances { get; set; }
    public int CurrentInstances { get; set; }
    public TimeSpan Duration { get; set; }
}

public class PredictiveScalingResult
{
    public List<ScalingPrediction> Predictions { get; set; } = new();
    public double Confidence { get; set; }
}

public class ScalingPrediction
{
    public DateTime Time { get; set; }
    public int RecommendedInstances { get; set; }
    public double ExpectedLoad { get; set; }
}

public class ScalingPolicy
{
    public string PolicyId { get; set; } = string.Empty;
    public int MinInstances { get; set; }
    public int MaxInstances { get; set; }
    public Dictionary<string, double> Thresholds { get; set; } = new();
}
