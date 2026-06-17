using System.Collections.Generic;

namespace KoreOrchestrator.Module.Models;

// Missing type definitions referenced throughout the codebase
// Only types that do NOT conflict with Fabric.Data.Protos.Omniversal

public class AuditEvent
{
    public string CorrelationId { get; set; } = "";
    public string KoreId { get; set; } = "";
    public string Module { get; set; } = "";
    public string Action { get; set; } = "";
    public string Result { get; set; } = "";
    public string Details { get; set; } = "";
    public string OperationId { get; set; } = "";
    public string EventId { get; set; } = "";
    public string EventType { get; set; } = "";
    public string Source { get; set; } = "";
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public Dictionary<string, object> Data { get; set; } = new();
    public Dictionary<string, object> Metadata { get; set; } = new();
}

public class PersonaIntegrationDetail
{
    public string Description { get; set; } = "";
    public string PersonaId { get; set; } = "";
    public string PersonaType { get; set; } = "";
    public string PersonaName { get; set; } = "";
    public string Status { get; set; } = "";
    public string Message { get; set; } = "";
    public string ErrorMessage { get; set; } = "";
    public bool Success { get; set; }
}
