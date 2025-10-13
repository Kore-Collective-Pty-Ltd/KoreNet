using System.Collections.Generic;
using System.Threading.Tasks;

namespace Common.Fabric.Services.AI
{
    public interface IPersonaEngagementService
    {
        Task<PersonaEngagementResponse> ChatWithPersonaAsync(string personaName, string message, Dictionary<string, object>? context = null);
        Task<PersonaExecutionResponse> ExecutePersonaActionAsync(string personaName, string action, Dictionary<string, object>? parameters = null);
        Task<PersonaBroadcastResponse> BroadcastToAllPersonasAsync(string message, Dictionary<string, object>? context = null);
        Task<PersonaStatusResponse> GetPersonaStatusAsync(string personaName);
        Task<List<PersonaInfo>> GetAllPersonasAsync();
    }

    public class PersonaEngagementResponse
    {
        public string Persona { get; set; } = string.Empty;
        public string Response { get; set; } = string.Empty;
        public double Confidence { get; set; }
        public string Recommendation { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }

    public class PersonaExecutionResponse
    {
        public string Persona { get; set; } = string.Empty;
        public string Action { get; set; } = string.Empty;
        public bool Success { get; set; }
        public List<string> Results { get; set; } = new();
        public double Confidence { get; set; }
        public DateTime Timestamp { get; set; }
    }

    public class PersonaBroadcastResponse
    {
        public string RequestId { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public Dictionary<string, PersonaResult> PersonaResponses { get; set; } = new();
        public bool ConsensusReached { get; set; }
        public string RecommendedAction { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }

    public class PersonaStatusResponse
    {
        public string Persona { get; set; } = string.Empty;
        public bool Available { get; set; }
        public int ActiveSessions { get; set; }
        public int QueuedRequests { get; set; }
        public DateTime LastActivity { get; set; }
        public Dictionary<string, bool> Interfaces { get; set; } = new();
    }

    public class PersonaInfo
    {
        public string Name { get; set; } = string.Empty;
        public string Role { get; set; } = string.Empty;
        public string[] Specialties { get; set; } = Array.Empty<string>();
        public string[] Capabilities { get; set; } = Array.Empty<string>();
        public string[] AvailableInterfaces { get; set; } = Array.Empty<string>();
    }
}
