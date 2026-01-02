using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

namespace Common.Fabric.Services
{
    /// <summary>
    /// APO Visibility Pipeline Service
    /// Manages transaction visibility states: VISIBLE -> DEPENDABLE -> AVAILABLE -> SPENDABLE
    /// Version: 7.7.7
    /// </summary>
    public interface IAPOVisibilityPipelineService
    {
        Task<APOVisibilityState> GetVisibilityStateAsync(string transactionId);
        Task<bool> TransitionStateAsync(string transactionId, APOState targetState, string authorizedBy);
        Task<List<APOStateTransition>> GetStateHistoryAsync(string transactionId);
        Task<APOVisibilityMetrics> GetMetricsAsync();
    }

    public enum APOState
    {
        VISIBLE = 0,      // Transaction is visible in the system
        DEPENDABLE = 1,   // Transaction has been validated and is dependable
        AVAILABLE = 2,    // Funds are available but may have holds
        SPENDABLE = 3     // Funds are fully cleared and spendable
    }

    public class APOVisibilityState
    {
        public string TransactionId { get; set; } = string.Empty;
        public APOState CurrentState { get; set; }
        public DateTime StateChangedAt { get; set; }
        public string TraceId { get; set; } = string.Empty;
        public string AuthorizedBy { get; set; } = string.Empty;
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class APOStateTransition
    {
        public APOState FromState { get; set; }
        public APOState ToState { get; set; }
        public DateTime TransitionedAt { get; set; }
        public string Reason { get; set; } = string.Empty;
        public string AuthorizedBy { get; set; } = string.Empty;
        public string TraceId { get; set; } = string.Empty;
    }

    public class APOVisibilityMetrics
    {
        public int TotalTransactions { get; set; }
        public int VisibleCount { get; set; }
        public int DependableCount { get; set; }
        public int AvailableCount { get; set; }
        public int SpendableCount { get; set; }
        public double AverageTransitionTimeMs { get; set; }
        public DateTime LastUpdated { get; set; }
    }

    public class APOVisibilityPipelineService : IAPOVisibilityPipelineService
    {
        private readonly ILogger<APOVisibilityPipelineService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly Dictionary<string, APOVisibilityState> _stateCache = new();
        private readonly Dictionary<string, List<APOStateTransition>> _historyCache = new();

        public APOVisibilityPipelineService(
            ILogger<APOVisibilityPipelineService> logger,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
        }

        public async Task<APOVisibilityState> GetVisibilityStateAsync(string transactionId)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
            _logger.LogInformation("Getting APO visibility state for {TransactionId}, TraceId: {TraceId}", 
                transactionId, traceId);

            if (_stateCache.TryGetValue(transactionId, out var cachedState))
            {
                return cachedState;
            }

            // Default to VISIBLE state for new transactions
            var state = new APOVisibilityState
            {
                TransactionId = transactionId,
                CurrentState = APOState.VISIBLE,
                StateChangedAt = DateTime.UtcNow,
                TraceId = traceId
            };

            _stateCache[transactionId] = state;

            await _auditTrail.LogAsync("APOStateQueried", new
            {
                transactionId,
                currentState = state.CurrentState.ToString(),
                traceId
            });

            return state;
        }

        public async Task<bool> TransitionStateAsync(string transactionId, APOState targetState, string authorizedBy)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
            var currentState = await GetVisibilityStateAsync(transactionId);
            var previousState = currentState.CurrentState;

            _logger.LogInformation("Transitioning {TransactionId} from {FromState} to {ToState}, AuthorizedBy: {AuthorizedBy}, TraceId: {TraceId}",
                transactionId, previousState, targetState, authorizedBy, traceId);

            // Validate transition
            if (!IsValidTransition(previousState, targetState))
            {
                _logger.LogWarning("Invalid APO state transition from {FromState} to {ToState} for {TransactionId}",
                    previousState, targetState, transactionId);
                return false;
            }

            // Record transition
            var transition = new APOStateTransition
            {
                FromState = previousState,
                ToState = targetState,
                TransitionedAt = DateTime.UtcNow,
                AuthorizedBy = authorizedBy,
                TraceId = traceId,
                Reason = $"State transition from {previousState} to {targetState}"
            };

            if (!_historyCache.ContainsKey(transactionId))
            {
                _historyCache[transactionId] = new List<APOStateTransition>();
            }
            _historyCache[transactionId].Add(transition);

            // Update current state
            currentState.CurrentState = targetState;
            currentState.StateChangedAt = DateTime.UtcNow;
            currentState.AuthorizedBy = authorizedBy;
            currentState.TraceId = traceId;

            await _auditTrail.LogAsync("APOStateTransition", new
            {
                transactionId,
                fromState = previousState.ToString(),
                toState = targetState.ToString(),
                authorizedBy,
                traceId,
                timestamp = DateTime.UtcNow
            });

            _logger.LogInformation("APO state transition completed for {TransactionId}: {FromState} -> {ToState}",
                transactionId, previousState, targetState);

            return true;
        }

        public async Task<List<APOStateTransition>> GetStateHistoryAsync(string transactionId)
        {
            _logger.LogInformation("Getting APO state history for {TransactionId}", transactionId);

            if (_historyCache.TryGetValue(transactionId, out var history))
            {
                return history;
            }

            return new List<APOStateTransition>();
        }

        public async Task<APOVisibilityMetrics> GetMetricsAsync()
        {
            var metrics = new APOVisibilityMetrics
            {
                TotalTransactions = _stateCache.Count,
                LastUpdated = DateTime.UtcNow
            };

            foreach (var state in _stateCache.Values)
            {
                switch (state.CurrentState)
                {
                    case APOState.VISIBLE:
                        metrics.VisibleCount++;
                        break;
                    case APOState.DEPENDABLE:
                        metrics.DependableCount++;
                        break;
                    case APOState.AVAILABLE:
                        metrics.AvailableCount++;
                        break;
                    case APOState.SPENDABLE:
                        metrics.SpendableCount++;
                        break;
                }
            }

            _logger.LogInformation("APO Visibility Metrics: Total={Total}, Visible={Visible}, Dependable={Dependable}, Available={Available}, Spendable={Spendable}",
                metrics.TotalTransactions, metrics.VisibleCount, metrics.DependableCount, metrics.AvailableCount, metrics.SpendableCount);

            return metrics;
        }

        private bool IsValidTransition(APOState from, APOState to)
        {
            // Forward transitions (normal flow)
            if ((int)to == (int)from + 1)
                return true;

            // Backward transitions (rollback)
            if ((int)to == (int)from - 1)
                return true;

            // Same state (no-op)
            if (from == to)
                return true;

            return false;
        }
    }
}
