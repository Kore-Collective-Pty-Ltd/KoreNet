using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Sentinel.Core.Services.Advanced.Observability;

public interface IAdvancedObservabilityService
{
    Task<DistributedTraceResult> TraceRequestAsync(string requestId, CancellationToken cancellationToken = default);
    Task<PerformanceMetrics> GetApplicationPerformanceAsync(string applicationId, CancellationToken cancellationToken = default);
    Task<List<ServiceDependency>> MapServiceDependenciesAsync(CancellationToken cancellationToken = default);
    Task<LogAnalysisResult> AnalyzeLogsAsync(LogQuery query, CancellationToken cancellationToken = default);
    Task<RealTimeMetrics> GetRealTimeMetricsAsync(string metricName, CancellationToken cancellationToken = default);
}

public interface IBusinessMetricsService
{
    Task<BusinessMetrics> GetBusinessMetricsAsync(string metricCategory, TimeSpan period, CancellationToken cancellationToken = default);
    Task TrackBusinessEventAsync(BusinessEvent businessEvent, CancellationToken cancellationToken = default);
    Task<ConversionFunnelAnalysis> AnalyzeConversionFunnelAsync(string funnelId, CancellationToken cancellationToken = default);
    Task<CustomerJourneyInsights> GetCustomerJourneyInsightsAsync(string customerId, CancellationToken cancellationToken = default);
}

public class DistributedTraceResult
{
    public string TraceId { get; set; } = string.Empty;
    public List<TraceSpan> Spans { get; set; } = new();
    public TimeSpan TotalDuration { get; set; }
    public Dictionary<string, string> Metadata { get; set; } = new();
}

public class TraceSpan
{
    public string SpanId { get; set; } = string.Empty;
    public string ServiceName { get; set; } = string.Empty;
    public string OperationName { get; set; } = string.Empty;
    public DateTime StartTime { get; set; }
    public TimeSpan Duration { get; set; }
    public Dictionary<string, string> Tags { get; set; } = new();
}

public class PerformanceMetrics
{
    public string ApplicationId { get; set; } = string.Empty;
    public double AverageResponseTime { get; set; }
    public double P95ResponseTime { get; set; }
    public double P99ResponseTime { get; set; }
    public double Throughput { get; set; }
    public double ErrorRate { get; set; }
    public Dictionary<string, double> CustomMetrics { get; set; } = new();
}

public class ServiceDependency
{
    public string FromService { get; set; } = string.Empty;
    public string ToService { get; set; } = string.Empty;
    public string DependencyType { get; set; } = string.Empty;
    public int CallCount { get; set; }
    public double AverageLatency { get; set; }
}

public class LogQuery
{
    public string Query { get; set; } = string.Empty;
    public DateTime StartTime { get; set; }
    public DateTime EndTime { get; set; }
    public List<string> LogLevels { get; set; } = new();
}

public class LogAnalysisResult
{
    public List<LogEntry> Logs { get; set; } = new();
    public Dictionary<string, int> LogLevelDistribution { get; set; } = new();
    public List<string> DetectedPatterns { get; set; } = new();
}

public class LogEntry
{
    public DateTime Timestamp { get; set; }
    public string Level { get; set; } = string.Empty;
    public string Message { get; set; } = string.Empty;
    public Dictionary<string, string> Fields { get; set; } = new();
}

public class RealTimeMetrics
{
    public string MetricName { get; set; } = string.Empty;
    public double CurrentValue { get; set; }
    public List<MetricDataPoint> TimeSeries { get; set; } = new();
}

public class MetricDataPoint
{
    public DateTime Timestamp { get; set; }
    public double Value { get; set; }
}

public class BusinessMetrics
{
    public string Category { get; set; } = string.Empty;
    public Dictionary<string, double> Metrics { get; set; } = new();
    public TimeSpan Period { get; set; }
}

public class BusinessEvent
{
    public string EventId { get; set; } = string.Empty;
    public string EventType { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public Dictionary<string, object> Data { get; set; } = new();
}

public class ConversionFunnelAnalysis
{
    public string FunnelId { get; set; } = string.Empty;
    public List<FunnelStep> Steps { get; set; } = new();
    public double OverallConversionRate { get; set; }
}

public class FunnelStep
{
    public string StepName { get; set; } = string.Empty;
    public int EntriesCount { get; set; }
    public int ExitsCount { get; set; }
    public double ConversionRate { get; set; }
}

public class CustomerJourneyInsights
{
    public string CustomerId { get; set; } = string.Empty;
    public List<CustomerTouchpoint> Touchpoints { get; set; } = new();
    public Dictionary<string, int> EngagementMetrics { get; set; } = new();
}

public class CustomerTouchpoint
{
    public string TouchpointId { get; set; } = string.Empty;
    public string Channel { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public Dictionary<string, object> Data { get; set; } = new();
}
