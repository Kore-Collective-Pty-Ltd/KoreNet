using Sentinel.Core.Models;

namespace Sentinel.Core.Services;

public interface IPersonaAlertService
{
    Task TriggerPersonaAlert(string personaName, string alertType, string message, object? context = null);
    Task<IEnumerable<PersonaAlert>> GetRecentAutonomousAlerts();
    Task EnableAutonomousAlerting(string personaName);
    Task DisableAutonomousAlerting(string personaName);
}

public class PersonaAlert
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string PersonaName { get; set; } = string.Empty;
    public string AlertType { get; set; } = string.Empty;
    public string Message { get; set; } = string.Empty;
    public object? Context { get; set; }
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public bool IsAutonomous { get; set; }
    public string Severity { get; set; } = "Medium";
}
