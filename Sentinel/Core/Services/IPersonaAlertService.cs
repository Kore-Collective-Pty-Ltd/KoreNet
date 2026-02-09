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
    // PRODUCTION: ID generation requires real KoreID service integration
    // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
    public string PersonaName { get; set; } = string.Empty;
    public string AlertType { get; set; } = string.Empty;
    public string Message { get; set; } = string.Empty;
    public object? Context { get; set; }
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public bool IsAutonomous { get; set; }
    public string Severity { get; set; } = "Medium";
}
