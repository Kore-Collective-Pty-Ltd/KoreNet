using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using KoreNet.API.Services;

namespace KoreNet.API.Orchestration.Interfaces
{
    public interface IOrchestrationEngine
    {
        Task<OrchestrationResult> ExecuteAsync(OrchestrationCommand command);
        Task<IntegrationStatus> GetStatusAsync(string orchestrationId);
    }
    
    public class OrchestrationCommand
    {
        public CommandType CommandType { get; set; }
        public object Payload { get; set; }
        public SecurityLevel SecurityLevel { get; set; }
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        public string IdempotencyKey { get; set; } = string.Empty;
        public Dictionary<string, string> Metadata { get; set; } = new();
    }
    
    public class OrchestrationResult
    {
        public bool Success { get; set; }
        public string OrchestrationId { get; set; }
        public string Message { get; set; }
        public string CorrelationId { get; set; }
        public object Result { get; set; }
        public DateTime ExecutedAt { get; set; } = DateTime.UtcNow;
        public Dictionary<string, object> Metadata { get; set; }
    }
    
    public class IntegrationStatus
    {
        public string OrchestrationId { get; set; }
        public string Status { get; set; }
        public Dictionary<string, object> Details { get; set; }
        public string CorrelationId { get; set; }
    }
}
