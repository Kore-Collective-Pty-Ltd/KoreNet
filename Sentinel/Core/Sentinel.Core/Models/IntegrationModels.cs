using System;
using System.Collections.Generic;

namespace Sentinel.Core.Models;

public class Message<T>
{
    public string MessageId { get; set; } = string.Empty;
    public T? Payload { get; set; }
    public DateTime Timestamp { get; set; }
}

public class PublishResult
{
    public bool Success { get; set; }
    public string MessageId { get; set; } = string.Empty;
}

public class TopicDefinition
{
    public string TopicName { get; set; } = string.Empty;
    public int Partitions { get; set; }
}

public class TopicInfo
{
    public string TopicName { get; set; } = string.Empty;
    public int Partitions { get; set; }
    public long MessageCount { get; set; }
    public DateTime CreatedAt { get; set; }
}

public interface ISubscription : IDisposable
{
    string SubscriptionId { get; }
}

public class StreamEvent<T>
{
    public string EventId { get; set; } = string.Empty;
    public T? Data { get; set; }
    public DateTime Timestamp { get; set; }
}

public class StreamPosition
{
    public long Offset { get; set; }
    public int Partition { get; set; }
    public long Position { get; set; }
    public DateTime Timestamp { get; set; }
}

public class StreamMetadata
{
    public string StreamName { get; set; } = string.Empty;
    public long EventCount { get; set; }
}

public class ServiceCallRequest<T>
{
    public string ServiceName { get; set; } = string.Empty;
    public string Method { get; set; } = string.Empty;
    public T? RequestData { get; set; }
}

public class ServiceCallResult<T>
{
    public bool Success { get; set; }
    public int StatusCode { get; set; }
    public T? Response { get; set; }
    public string? ErrorMessage { get; set; }
    public TimeSpan Duration { get; set; }
}

public class CircuitBreakerStatus
{
    public string ServiceName { get; set; } = string.Empty;
    public CircuitBreakerState State { get; set; }
    public int FailureCount { get; set; }
}

public enum CircuitBreakerState
{
    Closed,
    Open,
    HalfOpen
}

public class ServiceRegistration
{
    public string ServiceId { get; set; } = string.Empty;
    public string ServiceName { get; set; } = string.Empty;
    public string Address { get; set; } = string.Empty;
    public int Port { get; set; }
}

public class ServiceInstance
{
    public string InstanceId { get; set; } = string.Empty;
    public string ServiceName { get; set; } = string.Empty;
    public string Address { get; set; } = string.Empty;
    public int Port { get; set; }
    public InstanceStatus Status { get; set; }
}

public enum InstanceStatus
{
    Healthy,
    Unhealthy,
    Starting
}

public class LoadBalancingDecision
{
    public ServiceInstance? SelectedInstance { get; set; }
    public LoadBalancingStrategy Strategy { get; set; }
}

public enum LoadBalancingStrategy
{
    RoundRobin,
    LeastConnections,
    Random
}

public class RetryPolicy
{
    public int MaxRetries { get; set; }
    public TimeSpan RetryDelay { get; set; }
}

public class MeshMetrics
{
    public long TotalRequests { get; set; }
    public long FailedRequests { get; set; }
    public TimeSpan AverageLatency { get; set; }
}
