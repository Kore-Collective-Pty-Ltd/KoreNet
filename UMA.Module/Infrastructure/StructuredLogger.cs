using Microsoft.Extensions.Logging;

namespace UMA.Module.Infrastructure;

/// <summary>
/// Standalone structured logger implementation for UMA module
/// </summary>
public interface IStructuredLogger
{
    Task LogAsync(string category, object data, LogLevel level);
}

public class StructuredLogger : IStructuredLogger
{
    private readonly ILogger<StructuredLogger> _logger;

    public StructuredLogger(ILogger<StructuredLogger> logger)
    {
        _logger = logger;
    }

    public Task LogAsync(string category, object data, LogLevel level)
    {
        _logger.Log(level, "{Category}: {Data}", category, System.Text.Json.JsonSerializer.Serialize(data));
        return Task.CompletedTask;
    }
}
