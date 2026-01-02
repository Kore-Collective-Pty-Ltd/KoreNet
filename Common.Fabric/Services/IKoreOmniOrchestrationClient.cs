using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Services
{
    public interface IKoreOmniOrchestrationClient
    {
        Task PublishEventAsync(KoreOmniEvent omniEvent, CancellationToken ct = default);
        Task<List<KoreOmniEvent>> QueryEventsAsync(KoreOmniEventQuery query, CancellationToken ct = default);
        Task<KoreOmniHealthStatus> GetSystemHealthAsync(CancellationToken ct = default);
    }

    public class KoreOmniEvent
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        public string KoreId { get; set; } = string.Empty;
        public string ServiceName { get; set; } = string.Empty;
        public string ModuleName { get; set; } = string.Empty;
        public string OperationType { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
        public Dictionary<string, object> Context { get; set; } = new();
        public Dictionary<string, string> Metadata { get; set; } = new();
        public string CorrelationId { get; set; } = string.Empty;
        public string ParentEventId { get; set; } = string.Empty;
        public double? Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public List<string> Networks { get; set; } = new();
        public double? RiskScore { get; set; }
        public string Environment { get; set; } = "Production";
        public string Outcome { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public int RetryCount { get; set; }
        public string PersonaLevel { get; set; } = string.Empty;
        public bool RequiresAIAnalysis { get; set; }
        public bool RequiresComplianceCheck { get; set; }
        public bool RequiresMultiSignature { get; set; }
    }

    public class KoreOmniEventQuery
    {
        public string? KoreId { get; set; }
        public string? ServiceName { get; set; }
        public string? OperationType { get; set; }
        public DateTime? StartTime { get; set; }
        public DateTime? EndTime { get; set; }
        public string? Status { get; set; }
        public int Limit { get; set; } = 100;
    }

    public class KoreOmniHealthStatus
    {
        public string OverallStatus { get; set; } = "HEALTHY";
        public Dictionary<string, ServiceHealth> Services { get; set; } = new();
        public DateTime CheckedAt { get; set; } = DateTime.UtcNow;
        public int TotalServices { get; set; }
        public int HealthyServices { get; set; }
        public int DegradedServices { get; set; }
        public int UnhealthyServices { get; set; }
    }

    public class ServiceHealth
    {
        public string ServiceName { get; set; } = string.Empty;
        public string Status { get; set; } = "HEALTHY";
        public DateTime LastHeartbeat { get; set; }
        public Dictionary<string, object> Metrics { get; set; } = new();
    }
}
