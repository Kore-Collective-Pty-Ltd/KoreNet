using System;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Security;

namespace Common.Fabric.Logging
{
    public class StructuredLogger : IStructuredLogger
    {
        private readonly ILogger<StructuredLogger> _logger;
        private readonly IEncryptionService _encryption;

        public StructuredLogger(ILogger<StructuredLogger> logger, IEncryptionService encryption)
        {
            _logger = logger;
            _encryption = encryption;
        }

        public async Task LogAsync(string message, object? data = null, LogLevel logLevel = LogLevel.Information)
        {
            switch (logLevel)
            {
                case LogLevel.Critical:
                    await LogCriticalAsync(message, null, data);
                    break;
                case LogLevel.Error:
                    await LogErrorAsync(message, null, data);
                    break;
                case LogLevel.Warning:
                    await LogWarningAsync(message, data);
                    break;
                case LogLevel.Debug:
                    await LogDebugAsync(message, data);
                    break;
                case LogLevel.Information:
                default:
                    await LogInformationAsync(message, data);
                    break;
            }
        }

        public async Task LogInformationAsync(string message, object? data = null)
        {
            var logEntry = await CreateLogEntryAsync("INFO", message, data);
            _logger.LogInformation("{LogEntry}", logEntry);
        }

        public async Task LogWarningAsync(string message, object? data = null)
        {
            var logEntry = await CreateLogEntryAsync("WARN", message, data);
            _logger.LogWarning("{LogEntry}", logEntry);
        }

        public async Task LogErrorAsync(string message, Exception? exception = null, object? data = null)
        {
            var logEntry = await CreateLogEntryAsync("ERROR", message, data, exception);
            _logger.LogError(exception, "{LogEntry}", logEntry);
        }

        public async Task LogDebugAsync(string message, object? data = null)
        {
            var logEntry = await CreateLogEntryAsync("DEBUG", message, data);
            _logger.LogDebug("{LogEntry}", logEntry);
        }

        public async Task LogCriticalAsync(string message, Exception? exception = null, object? data = null)
        {
            var logEntry = await CreateLogEntryAsync("CRITICAL", message, data, exception);
            _logger.LogCritical(exception, "{LogEntry}", logEntry);
        }

        private async Task<string> CreateLogEntryAsync(string level, string message, object? data = null, Exception? exception = null)
        {
            var entry = new
            {
                Timestamp = DateTime.UtcNow,
                Level = level,
                Message = message,
                Data = data,
                Exception = exception?.ToString(),
                TraceId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                Immutable = true
            };

            var serialized = JsonSerializer.Serialize(entry);
            return await _encryption.EncryptAsync(serialized);
        }
    }
}
