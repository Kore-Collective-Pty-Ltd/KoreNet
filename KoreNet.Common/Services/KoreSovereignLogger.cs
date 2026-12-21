using System.Text.Json;
using System.Text.Json.Serialization;
using KoreNet.Common.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.Common.Services;

/// <summary>
/// Sovereign structured logger for the KoreNet ecosystem.
/// Wraps ILogger with mandatory correlation IDs, structured JSON output,
/// and automatic error bus publishing for errors/criticals.
/// </summary>
public sealed class KoreSovereignLogger : IKoreSovereignLogger
{
    private readonly ILogger _logger;
    private readonly IErrorEventBus? _errorBus;
    private readonly ICorrelationContextAccessor _correlationAccessor;
    private readonly string _serviceName;

    private static readonly JsonSerializerOptions JsonOpts = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
        WriteIndented = false,
        DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull
    };

    public string CorrelationId =>
        _correlationAccessor.Context?.CorrelationId ?? "no-correlation";

    public KoreSovereignLogger(
        ILogger logger,
        ICorrelationContextAccessor correlationAccessor,
        string serviceName,
        IErrorEventBus? errorBus = null)
    {
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
        _correlationAccessor = correlationAccessor ?? throw new ArgumentNullException(nameof(correlationAccessor));
        _serviceName = serviceName ?? throw new ArgumentNullException(nameof(serviceName));
        _errorBus = errorBus;
    }

    public void LogInfo(string message, string operation, object? context = null)
    {
        _logger.LogInformation(
            "{@LogEntry}",
            BuildEntry("INFO", message, operation, context));
    }

    public void LogWarning(string message, string operation, object? context = null)
    {
        _logger.LogWarning(
            "{@LogEntry}",
            BuildEntry("WARNING", message, operation, context));
    }

    public async Task LogErrorAsync(string message, string operation, Exception? ex = null, object? context = null)
    {
        var entry = BuildEntry("ERROR", message, operation, context, ex);
        _logger.LogError(ex, "{@LogEntry}", entry);

        if (_errorBus is not null)
        {
            await _errorBus.PublishErrorAsync(new ErrorEvent
            {
                ServiceName = _serviceName,
                Operation = operation,
                ErrorMessage = message,
                StackTrace = ex?.StackTrace,
                CorrelationId = CorrelationId,
                Severity = "Error"
            });
        }
    }

    public async Task LogCriticalAsync(string message, string operation, Exception? ex = null, object? context = null)
    {
        var entry = BuildEntry("CRITICAL", message, operation, context, ex);
        _logger.LogCritical(ex, "{@LogEntry}", entry);

        if (_errorBus is not null)
        {
            await _errorBus.PublishCriticalErrorAsync(new ErrorEvent
            {
                ServiceName = _serviceName,
                Operation = operation,
                ErrorMessage = message,
                StackTrace = ex?.StackTrace,
                CorrelationId = CorrelationId,
                Severity = "Critical"
            });
        }
    }

    public void LogAudit(
        string action,
        string resource,
        string outcome,
        string? actorId = null,
        string? koreId = null,
        object? metadata = null)
    {
        var ctx = _correlationAccessor.Context;
        var auditEntry = new KoreAuditEntry
        {
            CorrelationId = CorrelationId,
            Action = action,
            Resource = resource,
            Outcome = outcome,
            ActorId = actorId ?? ctx?.UserId,
            KoreId = koreId ?? ctx?.KoreId,
            Uetr = ctx?.Uetr,
            ServiceName = _serviceName,
            Timestamp = DateTime.UtcNow,
            Metadata = metadata is not null
                ? JsonSerializer.Deserialize<Dictionary<string, object?>>(
                    JsonSerializer.Serialize(metadata, JsonOpts), JsonOpts) ?? new()
                : new()
        };

        _logger.LogInformation("AUDIT {@AuditEntry}", auditEntry);
    }

    public void LogChainEvent(string eventType, string eventId, object? payload = null)
    {
        _logger.LogInformation(
            "CHAIN_EVENT {@ChainEventLog}",
            new
            {
                eventType,
                eventId,
                correlationId = CorrelationId,
                serviceName = _serviceName,
                timestamp = DateTime.UtcNow,
                payload
            });
    }

    private object BuildEntry(string severity, string message, string operation, object? context, Exception? ex = null)
    {
        return new
        {
            severity,
            message,
            operation,
            correlationId = CorrelationId,
            source = _serviceName,
            timestamp = DateTime.UtcNow,
            koreId = _correlationAccessor.Context?.KoreId,
            uetr = _correlationAccessor.Context?.Uetr,
            corridor = _correlationAccessor.Context?.Corridor,
            userId = _correlationAccessor.Context?.UserId,
            context,
            error = ex is null ? null : new
            {
                type = ex.GetType().Name,
                message = ex.Message,
                stackTrace = ex.StackTrace
            }
        };
    }
}

/// <summary>
/// Typed factory for creating sovereign loggers within a specific service.
/// </summary>
public sealed class KoreSovereignLoggerFactory
{
    private readonly ILoggerFactory _loggerFactory;
    private readonly ICorrelationContextAccessor _correlationAccessor;
    private readonly IErrorEventBus? _errorBus;

    public KoreSovereignLoggerFactory(
        ILoggerFactory loggerFactory,
        ICorrelationContextAccessor correlationAccessor,
        IErrorEventBus? errorBus = null)
    {
        _loggerFactory = loggerFactory;
        _correlationAccessor = correlationAccessor;
        _errorBus = errorBus;
    }

    public IKoreSovereignLogger Create<T>(string? serviceNameOverride = null) =>
        new KoreSovereignLogger(
            _loggerFactory.CreateLogger<T>(),
            _correlationAccessor,
            serviceNameOverride ?? typeof(T).FullName ?? typeof(T).Name,
            _errorBus);

    public IKoreSovereignLogger Create(string serviceName) =>
        new KoreSovereignLogger(
            _loggerFactory.CreateLogger(serviceName),
            _correlationAccessor,
            serviceName,
            _errorBus);
}
