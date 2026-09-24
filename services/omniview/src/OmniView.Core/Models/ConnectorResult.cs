namespace OmniView.Core.Models;

/// <summary>
/// Result returned by a visibility connector after executing a repair action.
/// </summary>
public sealed class ConnectorResult
{
    public bool Success { get; set; }
    public string? Message { get; set; }
    public string? ExternalRef { get; set; }

    public static ConnectorResult Ok(string? message = null, string? externalRef = null) =>
        new() { Success = true, Message = message, ExternalRef = externalRef };

    public static ConnectorResult Fail(string message) =>
        new() { Success = false, Message = message };
}
