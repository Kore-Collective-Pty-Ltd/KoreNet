using Microsoft.Extensions.Logging;

namespace UMA.Module.Infrastructure;

/// <summary>
/// Standalone audit trail implementation for UMA module
/// </summary>
public interface IAuditTrail
{
    Task LogAsync(string operation, object data);
}

public class AuditTrail : IAuditTrail
{
    private readonly ILogger<AuditTrail> _logger;

    public AuditTrail(ILogger<AuditTrail> logger)
    {
        _logger = logger;
    }

    public Task LogAsync(string operation, object data)
    {
        _logger.LogInformation("AUDIT: {Operation} - {Data}", operation, System.Text.Json.JsonSerializer.Serialize(data));
        return Task.CompletedTask;
    }
}
