using System;
using System.Collections.Generic;

namespace Sentinel.Core.Models;

public class DeploymentRequest
{
    public string DeploymentId { get; set; } = string.Empty;
    public string ServiceName { get; set; } = string.Empty;
    public string Version { get; set; } = string.Empty;
    public Dictionary<string, string> Configuration { get; set; } = new();
}

public class DeploymentResult
{
    public string DeploymentId { get; set; } = string.Empty;
    public string ServiceName { get; set; } = string.Empty;
    public string Version { get; set; } = string.Empty;
    public DeploymentState State { get; set; }
    public DateTime? StartedAt { get; set; }
    public DateTime? CompletedAt { get; set; }
}

public enum DeploymentState
{
    Pending,
    InProgress,
    Completed,
    Failed,
    RolledBack
}

public class RollingUpdateRequest
{
    public string ServiceName { get; set; } = string.Empty;
    public string NewVersion { get; set; } = string.Empty;
    public int BatchSize { get; set; } = 1;
}

public class RolloutResult
{
    public string RolloutId { get; set; } = string.Empty;
    public string ServiceName { get; set; } = string.Empty;
    public string FromVersion { get; set; } = string.Empty;
    public string ToVersion { get; set; } = string.Empty;
    public RolloutState State { get; set; }
    public int TotalReplicas { get; set; }
    public int UpdatedReplicas { get; set; }
    public int ReadyReplicas { get; set; }
    public TimeSpan Duration { get; set; }
}

public enum RolloutState
{
    NotStarted,
    InProgress,
    Completed,
    Failed,
    RolledBack
}

public class BlueGreenRequest
{
    public string ServiceName { get; set; } = string.Empty;
    public string BlueVersion { get; set; } = string.Empty;
    public string GreenVersion { get; set; } = string.Empty;
}

public class BlueGreenDeploymentResult
{
    public string DeploymentId { get; set; } = string.Empty;
    public BlueGreenState State { get; set; }
    public string ActiveEnvironment { get; set; } = string.Empty;
}

public enum BlueGreenState
{
    BlueActive,
    GreenActive,
    Transitioning,
    Failed
}

public class CanaryRequest
{
    public string ServiceName { get; set; } = string.Empty;
    public string CanaryVersion { get; set; } = string.Empty;
    public int TrafficPercentage { get; set; }
}

public class CanaryDeploymentResult
{
    public string DeploymentId { get; set; } = string.Empty;
    public CanaryState State { get; set; }
    public int CurrentTrafficPercentage { get; set; }
}

public enum CanaryState
{
    NotStarted,
    Ramping,
    Monitoring,
    Completed,
    RolledBack
}

public class RollbackResult
{
    public string RollbackId { get; set; } = string.Empty;
    public string DeploymentId { get; set; } = string.Empty;
    public RollbackState State { get; set; }
    public string PreviousVersion { get; set; } = string.Empty;
}

public enum RollbackState
{
    NotStarted,
    InProgress,
    Completed,
    Failed
}

public class DeploymentStatus
{
    public string Status { get; set; } = "ACTIVE";
    public int ServicesDeployed { get; set; }
    public string Environment { get; set; } = "PRODUCTION";
    public string InfrastructureMode { get; set; } = "FULL_SOVEREIGN";
    public string DeploymentId { get; set; } = string.Empty;
    public DeploymentState State { get; set; }
    public string Message { get; set; } = string.Empty;
}

public class DeploymentHistory
{
    public string DeploymentId { get; set; } = string.Empty;
    public string ServiceName { get; set; } = string.Empty;
    public string Version { get; set; } = string.Empty;
    public DateTime DeployedAt { get; set; }
}
