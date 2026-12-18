using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace OmegaOmega.KoreNet.Infrastructure.Services.Integration
{
    public interface IKorePulseClient
    {
        Task<PulseHealthDashboard> GetHealthDashboardAsync(CancellationToken ct = default);
        Task<List<ServiceHealth>> GetAllServicesHealthAsync(CancellationToken ct = default);
        Task<ServiceHealth> GetServiceHealthAsync(string serviceName, CancellationToken ct = default);
        Task<List<PulseAlert>> GetActiveAlertsAsync(CancellationToken ct = default);
        Task<PulseAlertResult> AcknowledgeAlertAsync(string alertId, CancellationToken ct = default);
        Task<PulseAlertResult> ResolveAlertAsync(string alertId, string resolution, CancellationToken ct = default);
        Task<List<PulseMetric>> GetMetricsAsync(PulseMetricsQuery query, CancellationToken ct = default);
        Task<HeartbeatResult> SendHeartbeatAsync(HeartbeatRequest request, CancellationToken ct = default);
        Task<List<IncidentReport>> GetIncidentsAsync(IncidentQuery query, CancellationToken ct = default);
        Task<IncidentReport> CreateIncidentAsync(CreateIncidentRequest request, CancellationToken ct = default);
    }

    public class PulseHealthDashboard
    {
        public string OverallHealth { get; set; } = string.Empty;
        public int TotalServices { get; set; }
        public int HealthyServices { get; set; }
        public int DegradedServices { get; set; }
        public int UnhealthyServices { get; set; }
        public List<ServiceHealth> Services { get; set; } = new();
        public List<PulseAlert> ActiveAlerts { get; set; } = new();
        public SystemMetrics SystemMetrics { get; set; } = new();
        public DateTime LastUpdated { get; set; }
    }

    public class ServiceHealth
    {
        public string ServiceName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public double Uptime { get; set; }
        public DateTime LastHeartbeat { get; set; }
        public string Version { get; set; } = string.Empty;
        public int ActiveInstances { get; set; }
        public double ResponseTimeMs { get; set; }
        public double ErrorRate { get; set; }
        public Dictionary<string, string> Endpoints { get; set; } = new();
        public List<string> Dependencies { get; set; } = new();
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class SystemMetrics
    {
        public double CpuUsage { get; set; }
        public double MemoryUsage { get; set; }
        public double DiskUsage { get; set; }
        public double NetworkThroughput { get; set; }
        public int ActiveConnections { get; set; }
        public double RequestsPerSecond { get; set; }
        public double AverageLatencyMs { get; set; }
        public DateTime Timestamp { get; set; }
    }

    public class PulseAlert
    {
        public string AlertId { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public string Title { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public string ServiceName { get; set; } = string.Empty;
        public string AlertType { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public DateTime? AcknowledgedAt { get; set; }
        public DateTime? ResolvedAt { get; set; }
        public string AcknowledgedBy { get; set; } = string.Empty;
        public string ResolvedBy { get; set; } = string.Empty;
        public string Resolution { get; set; } = string.Empty;
    }

    public class PulseAlertResult
    {
        public bool Success { get; set; }
        public string AlertId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class PulseMetricsQuery
    {
        public string ServiceName { get; set; } = string.Empty;
        public string MetricType { get; set; } = string.Empty;
        public DateTime StartTime { get; set; }
        public DateTime EndTime { get; set; }
        public string Aggregation { get; set; } = "avg";
        public TimeSpan Interval { get; set; } = TimeSpan.FromMinutes(5);
    }

    public class PulseMetric
    {
        public string MetricName { get; set; } = string.Empty;
        public string ServiceName { get; set; } = string.Empty;
        public double Value { get; set; }
        public string Unit { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public Dictionary<string, string> Tags { get; set; } = new();
    }

    public class HeartbeatRequest
    {
        public string ServiceName { get; set; } = string.Empty;
        public string InstanceId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Version { get; set; } = string.Empty;
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class HeartbeatResult
    {
        public bool Success { get; set; }
        public DateTime ReceivedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class IncidentQuery
    {
        public string ServiceName { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime? StartDate { get; set; }
        public DateTime? EndDate { get; set; }
        public int PageSize { get; set; } = 50;
        public int PageNumber { get; set; } = 1;
    }

    public class IncidentReport
    {
        public string IncidentId { get; set; } = string.Empty;
        public string Title { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string ServiceName { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public DateTime? ResolvedAt { get; set; }
        public string CreatedBy { get; set; } = string.Empty;
        public string ResolvedBy { get; set; } = string.Empty;
        public string RootCause { get; set; } = string.Empty;
        public string Resolution { get; set; } = string.Empty;
        public List<IncidentUpdate> Updates { get; set; } = new();
    }

    public class IncidentUpdate
    {
        public DateTime Timestamp { get; set; }
        public string Author { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class CreateIncidentRequest
    {
        public string Title { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public string ServiceName { get; set; } = string.Empty;
        public string CreatedBy { get; set; } = string.Empty;
    }
}
