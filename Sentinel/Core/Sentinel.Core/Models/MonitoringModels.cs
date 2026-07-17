using System;
using System.Collections.Generic;

namespace Sentinel.Core.Models;

public class MetricData
{
    public string MetricName { get; set; } = string.Empty;
    public double Value { get; set; }
    public DateTime Timestamp { get; set; }
    public Dictionary<string, string> Tags { get; set; } = new();
}

public class TraceData
{
    public string TraceId { get; set; } = string.Empty;
    public string SpanId { get; set; } = string.Empty;
    public DateTime StartTime { get; set; }
    public TimeSpan Duration { get; set; }
}

public class HealthCheckResult
{
    public string ServiceName { get; set; } = string.Empty;
    public HealthStatus Status { get; set; }
    public DateTime Timestamp { get; set; }
}

public enum HealthStatus
{
    Healthy,
    Degraded,
    Unhealthy
}

public class AlertRule
{
    public string RuleId { get; set; } = string.Empty;
    public string Condition { get; set; } = string.Empty;
}

public class AlertNotification
{
    public string AlertId { get; set; } = string.Empty;
    public string Message { get; set; } = string.Empty;
}

public class MetricQuery
{
    public string MetricName { get; set; } = string.Empty;
    public DateTime? StartTime { get; set; }
    public DateTime? EndTime { get; set; }
}

public class TraceQuery
{
    public string? TraceId { get; set; }
    public DateTime? StartTime { get; set; }
}

public class ServiceHealthStatus
{
    public string ServiceName { get; set; } = string.Empty;
    public HealthStatus Status { get; set; }
}

public class SystemHealthStatus
{
    public HealthStatus OverallStatus { get; set; }
    public List<ServiceHealthStatus> Services { get; set; } = new();
}
