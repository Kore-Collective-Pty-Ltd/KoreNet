using System;
using System.Threading.Tasks;

namespace Common.Fabric.Logging
{
    public interface IStructuredLogger
    {
        Task LogAsync(string message, object? data = null, Microsoft.Extensions.Logging.LogLevel logLevel = Microsoft.Extensions.Logging.LogLevel.Information);
        Task LogInformationAsync(string message, object? data = null);
        Task LogWarningAsync(string message, object? data = null);
        Task LogErrorAsync(string message, Exception? exception = null, object? data = null);
        Task LogDebugAsync(string message, object? data = null);
        Task LogCriticalAsync(string message, Exception? exception = null, object? data = null);
    }
}
