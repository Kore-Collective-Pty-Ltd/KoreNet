using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.RetroOps.Models;

namespace Common.Fabric.RetroOps.Observability
{
    public interface IRetroOpsObservability
    {
        IDisposable StartRunSpan(string runId, RetroOpsRunConfig config);
        IDisposable StartTransactionSpan(string runId, string txId, RetroOpsStage stage);
        void RecordMetric(string metricName, double value, Dictionary<string, string>? tags = null);
        void RecordCounter(string metricName, long increment = 1, Dictionary<string, string>? tags = null);
        void RecordLatency(string operationName, long latencyMs, Dictionary<string, string>? tags = null);
        Task RaiseAlertAsync(AlertEvent alert, CancellationToken cancellationToken = default);
        RetroOpsMetrics GetCurrentMetrics(string runId);
    }

    public interface IAlertSink
    {
        Task SendAlertAsync(AlertEvent alert, CancellationToken cancellationToken = default);
        string SinkType { get; }
    }

    public class AlertEvent
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        public string RunId { get; set; } = string.Empty;
        public AlertSeverity Severity { get; set; } = AlertSeverity.Warning;
        public string AlertType { get; set; } = string.Empty;
        public string Title { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
        public Dictionary<string, string> Tags { get; set; } = new();
        public Dictionary<string, object> Context { get; set; } = new();
    }

    public enum AlertSeverity
    {
        Info,
        Warning,
        Error,
        Critical
    }

    public class RetroOpsMetrics
    {
        public string RunId { get; set; } = string.Empty;
        public int ScannedCount { get; set; }
        public int QualifiedCount { get; set; }
        public int ReconciledCount { get; set; }
        public int SkippedSettledCount { get; set; }
        public int SkippedAlreadyExecutedCount { get; set; }
        public int ExceptionCount { get; set; }
        public Dictionary<string, double> AvgLatencyMsPerStage { get; set; } = new();
        public Dictionary<string, double> ConnectorFailureRates { get; set; } = new();
        public DateTime LastUpdated { get; set; } = DateTime.UtcNow;
    }
}
