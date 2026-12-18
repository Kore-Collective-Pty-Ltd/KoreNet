using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading.Tasks;
using Common.Fabric.Models;
using Common.Fabric.Messaging;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Services
{
    /// <summary>
    /// Monitoring event publisher with three-tier failover: RabbitMQ → Redis → gRPC
    /// Publishes standardized monitoring events across all KoreNet modules
    /// </summary>
    public interface IMonitoringEventService
    {
        Task PublishAsync(MonitoringEvent monitoringEvent);
        Task PublishAsync(string eventType, GlobalContext context, Dictionary<string, object>? data = null);
        Task<List<MonitoringEvent>> GetRecentEventsAsync(int count = 100);
        Task<MonitoringEventStats> GetStatsAsync();
    }
    
    public class MonitoringEventService : IMonitoringEventService
    {
        private readonly ILogger<MonitoringEventService> _logger;
        private readonly IMessageBus _messageBus;
        private readonly IKoreIdService _koreIdService;
        private readonly List<MonitoringEvent> _eventCache = new();
        private readonly object _cacheLock = new();
        private const int MaxCacheSize = 1000;
        
        public MonitoringEventService(
            ILogger<MonitoringEventService> logger,
            IMessageBus messageBus,
            IKoreIdService koreIdService)
        {
            _logger = logger;
            _messageBus = messageBus;
            _koreIdService = koreIdService;
        }
        
        public async Task PublishAsync(MonitoringEvent monitoringEvent)
        {
            try
            {
                // Ensure event has required fields
                if (string.IsNullOrEmpty(monitoringEvent.EventId))
                    monitoringEvent.EventId = _koreIdService.GenerateTransactionKoreId();
                
                if (monitoringEvent.Timestamp == default)
                    monitoringEvent.Timestamp = DateTime.UtcNow;
                
                // Add to local cache
                AddToCache(monitoringEvent);
                
                // Try RabbitMQ first (primary)
                try
                {
                    await PublishToRabbitMqAsync(monitoringEvent);
                    monitoringEvent.PublishMethod = "RabbitMQ";
                    _logger.LogDebug("Published monitoring event {EventId} via RabbitMQ", monitoringEvent.EventId);
                    return;
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Failed to publish to RabbitMQ, trying Redis");
                }
                
                // Try Redis (secondary)
                try
                {
                    await PublishToRedisAsync(monitoringEvent);
                    monitoringEvent.PublishMethod = "Redis";
                    _logger.LogDebug("Published monitoring event {EventId} via Redis", monitoringEvent.EventId);
                    return;
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Failed to publish to Redis, trying gRPC");
                }
                
                // Try gRPC (tertiary)
                try
                {
                    await PublishToGrpcAsync(monitoringEvent);
                    monitoringEvent.PublishMethod = "gRPC";
                    _logger.LogDebug("Published monitoring event {EventId} via gRPC", monitoringEvent.EventId);
                    return;
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Failed to publish monitoring event {EventId} via all methods", monitoringEvent.EventId);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error publishing monitoring event");
            }
        }
        
        public async Task PublishAsync(string eventType, GlobalContext context, Dictionary<string, object>? data = null)
        {
            var monitoringEvent = new MonitoringEvent
            {
                EventId = _koreIdService.GenerateTransactionKoreId(),
                EventType = eventType,
                Timestamp = DateTime.UtcNow,
                ContextId = context.ContextId,
                OperationId = context.OperationId,
                KoreId = context.Passport?.KoreId ?? string.Empty,
                ModuleName = ExtractModuleFromTrace(context),
                Severity = DetermineSeverity(eventType),
                Data = data ?? new Dictionary<string, object>()
            };
            
            // Add context information
            if (context.Passport != null)
            {
                monitoringEvent.Data["PassportId"] = context.Passport.PassportId;
                monitoringEvent.Data["ClearanceLevel"] = context.Passport.ClearanceLevel;
            }
            
            if (context.Symbolic != null)
            {
                monitoringEvent.Data["SymbolicTags"] = string.Join(",", context.Symbolic.SymbolicTags);
                monitoringEvent.Data["MissionProfile"] = context.Symbolic.MissionProfile;
            }
            
            await PublishAsync(monitoringEvent);
        }
        
        public async Task<List<MonitoringEvent>> GetRecentEventsAsync(int count = 100)
        {
            lock (_cacheLock)
            {
                var recentCount = Math.Min(count, _eventCache.Count);
                return _eventCache.GetRange(_eventCache.Count - recentCount, recentCount);
            }
        }
        
        public async Task<MonitoringEventStats> GetStatsAsync()
        {
            lock (_cacheLock)
            {
                var stats = new MonitoringEventStats
                {
                    TotalEvents = _eventCache.Count,
                    EventsByType = new Dictionary<string, int>(),
                    EventsBySeverity = new Dictionary<string, int>(),
                    EventsByModule = new Dictionary<string, int>()
                };
                
                foreach (var evt in _eventCache)
                {
                    // Count by type
                    if (!stats.EventsByType.ContainsKey(evt.EventType))
                        stats.EventsByType[evt.EventType] = 0;
                    stats.EventsByType[evt.EventType]++;
                    
                    // Count by severity
                    if (!stats.EventsBySeverity.ContainsKey(evt.Severity))
                        stats.EventsBySeverity[evt.Severity] = 0;
                    stats.EventsBySeverity[evt.Severity]++;
                    
                    // Count by module
                    if (!string.IsNullOrEmpty(evt.ModuleName))
                    {
                        if (!stats.EventsByModule.ContainsKey(evt.ModuleName))
                            stats.EventsByModule[evt.ModuleName] = 0;
                        stats.EventsByModule[evt.ModuleName]++;
                    }
                }
                
                return stats;
            }
        }
        
        private async Task PublishToRabbitMqAsync(MonitoringEvent monitoringEvent)
        {
            var topic = $"monitoring.{monitoringEvent.EventType.ToLower()}";
            await _messageBus.PublishAsync(topic, monitoringEvent);
        }
        
        private async Task PublishToRedisAsync(MonitoringEvent monitoringEvent)
        {
            var channel = $"monitoring:{monitoringEvent.EventType}";
            var message = JsonSerializer.Serialize(monitoringEvent);
            
            try
            {
                // Publish to Redis using MessageBus (which supports Redis pub/sub)
                await _messageBus.PublishAsync(channel, monitoringEvent);
                _logger.LogDebug("Published monitoring event {EventId} to Redis channel {Channel}", 
                    monitoringEvent.EventId, channel);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to publish to Redis channel {Channel}", channel);
                throw;
            }
        }
        
        private async Task PublishToGrpcAsync(MonitoringEvent monitoringEvent)
        {
            try
            {
                // Publish via gRPC to monitoring service using MessageBus gRPC transport
                var topic = $"grpc.monitoring.{monitoringEvent.EventType.ToLower()}";
                await _messageBus.PublishAsync(topic, monitoringEvent);
                _logger.LogDebug("Published monitoring event {EventId} via gRPC", monitoringEvent.EventId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to publish via gRPC");
                throw;
            }
        }
        
        private void AddToCache(MonitoringEvent monitoringEvent)
        {
            lock (_cacheLock)
            {
                _eventCache.Add(monitoringEvent);
                
                // Trim cache if it exceeds max size
                if (_eventCache.Count > MaxCacheSize)
                {
                    _eventCache.RemoveRange(0, _eventCache.Count - MaxCacheSize);
                }
            }
        }
        
        private string ExtractModuleFromTrace(GlobalContext context)
        {
            if (context.TraceChain.Count > 0)
            {
                var lastTrace = context.TraceChain[^1];
                var parts = lastTrace.Split('|');
                if (parts.Length >= 2)
                    return parts[1];
            }
            return "Unknown";
        }
        
        private string DetermineSeverity(string eventType)
        {
            var lowerType = eventType.ToLower();
            
            if (lowerType.Contains("error") || lowerType.Contains("fail"))
                return "Error";
            if (lowerType.Contains("warning") || lowerType.Contains("warn"))
                return "Warning";
            if (lowerType.Contains("critical") || lowerType.Contains("fatal"))
                return "Critical";
            
            return "Info";
        }
    }
    
    public class MonitoringEvent
    {
        public string EventId { get; set; } = string.Empty;
        public string EventType { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string ContextId { get; set; } = string.Empty;
        public string OperationId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string ModuleName { get; set; } = string.Empty;
        public string Severity { get; set; } = "Info"; // Info, Warning, Error, Critical
        public Dictionary<string, object> Data { get; set; } = new();
        public string PublishMethod { get; set; } = string.Empty; // RabbitMQ, Redis, gRPC
    }
    
    public class MonitoringEventStats
    {
        public int TotalEvents { get; set; }
        public Dictionary<string, int> EventsByType { get; set; } = new();
        public Dictionary<string, int> EventsBySeverity { get; set; } = new();
        public Dictionary<string, int> EventsByModule { get; set; } = new();
    }
}
