using System;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.RetroOps.Models;

namespace Common.Fabric.RetroOps.Resilience
{
    public interface IConnectorResilience
    {
        Task<ConnectorResult> ExecuteWithResilienceAsync(
            ConnectorType connectorType,
            Func<CancellationToken, Task<ConnectorResult>> operation,
            string operationName,
            CancellationToken cancellationToken = default);

        bool IsCircuitBreakerOpen(ConnectorType connectorType);
        void ResetCircuitBreaker(ConnectorType connectorType);
        ConnectorHealthStatus GetHealthStatus(ConnectorType connectorType);
    }

    public class ConnectorHealthStatus
    {
        public ConnectorType ConnectorType { get; set; }
        public bool IsHealthy { get; set; }
        public bool CircuitBreakerOpen { get; set; }
        public int FailureCount { get; set; }
        public int SuccessCount { get; set; }
        public double FailureRate { get; set; }
        public DateTime? LastFailureAt { get; set; }
        public DateTime? LastSuccessAt { get; set; }
        public TimeSpan? CircuitBreakerRemainingTime { get; set; }
    }

    public interface IRetryBudget
    {
        bool TryConsume(string runId, ConnectorType connectorType);
        int GetRemainingBudget(string runId, ConnectorType connectorType);
        void Reset(string runId);
    }
}
