using System;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.RetroOps.Models;

namespace Common.Fabric.RetroOps.Throttling
{
    public interface IChannelThrottle
    {
        Task<bool> TryAcquireAsync(ConnectorType connectorType, CancellationToken cancellationToken = default);
        Task ReleaseAsync(ConnectorType connectorType);
        Task<T> ExecuteWithThrottleAsync<T>(
            ConnectorType connectorType,
            Func<CancellationToken, Task<T>> operation,
            CancellationToken cancellationToken = default);
        ThrottleStatus GetStatus(ConnectorType connectorType);
        void UpdateConfig(ThrottleConfig config);
    }

    public class ThrottleStatus
    {
        public ConnectorType ConnectorType { get; set; }
        public int MaxRps { get; set; }
        public int MaxConcurrency { get; set; }
        public int CurrentConcurrency { get; set; }
        public int AvailableTokens { get; set; }
        public DateTime LastRefillAt { get; set; }
        public long TotalRequestsProcessed { get; set; }
        public long TotalRequestsThrottled { get; set; }
    }
}
