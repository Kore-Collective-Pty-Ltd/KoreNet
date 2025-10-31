using System.Threading.Tasks;

namespace KoreNet.API.Orchestration.Interfaces
{
    public interface IOrchestrationEngine
    {
        Task<OrchestrationResult> ExecuteAsync(OrchestrationCommand command);
        Task<IntegrationStatus> GetStatusAsync(string orchestrationId);
    }
    
    public class OrchestrationCommand
    {
        public string CommandType { get; set; }
        public object Payload { get; set; }
        public SecurityLevel SecurityLevel { get; set; }
    }
    
    public class OrchestrationResult
    {
        public bool Success { get; set; }
        public string OrchestrationId { get; set; }
        public string Message { get; set; }
    }
    
    public class IntegrationStatus
    {
        public string OrchestrationId { get; set; }
        public string Status { get; set; }
        public Dictionary<string, object> Details { get; set; }
    }
    
    public enum SecurityLevel
    {
        Basic,
        Advanced,
        Expert,
        Master,
        Enterprise,
        WorldExpert,
        Military
    }
}
