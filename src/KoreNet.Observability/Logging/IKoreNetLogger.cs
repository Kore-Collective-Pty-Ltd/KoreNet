using Microsoft.Extensions.Logging;

namespace KoreNet.Observability.Logging;

public interface IKoreNetLogger
{
    void Log(LogLevel level, string message, params object[] args);
    void LogInformation(string message, params object[] args);
    void LogWarning(string message, params object[] args);
    void LogError(string message, Exception? exception = null, params object[] args);
    void LogCritical(string message, Exception? exception = null, params object[] args);
    void LogDebug(string message, params object[] args);
    void LogTrace(string message, params object[] args);

    IKoreNetLogger WithKoreId(string koreId);
    IKoreNetLogger WithCorrelationId(string correlationId);
    IKoreNetLogger WithProperty(string key, object value);
    IKoreNetLogger WithProperties(IDictionary<string, object> properties);

    IDisposable BeginScope(string scopeName, IDictionary<string, object>? properties = null);
}

public interface IKoreNetLogger<T> : IKoreNetLogger
{
}
