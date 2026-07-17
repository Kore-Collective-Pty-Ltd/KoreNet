using System.Diagnostics;
using Microsoft.ApplicationInsights;
using Microsoft.ApplicationInsights.DataContracts;
using Microsoft.Extensions.Logging;

namespace KoreNet.Observability.Logging;

public class KoreNetLogger<T> : IKoreNetLogger<T>
{
    private readonly ILogger<T> _logger;
    private readonly TelemetryClient? _telemetryClient;
    private readonly Dictionary<string, object> _contextProperties = new();

    public KoreNetLogger(ILogger<T> logger, TelemetryClient? telemetryClient = null)
    {
        _logger = logger;
        _telemetryClient = telemetryClient;
    }

    public void Log(LogLevel level, string message, params object[] args)
    {
        using var scope = CreateScope();
        _logger.Log(level, message, args);
        TrackToAppInsights(level, message, null, args);
    }

    public void LogInformation(string message, params object[] args)
    {
        using var scope = CreateScope();
        _logger.LogInformation(message, args);
        TrackToAppInsights(LogLevel.Information, message, null, args);
    }

    public void LogWarning(string message, params object[] args)
    {
        using var scope = CreateScope();
        _logger.LogWarning(message, args);
        TrackToAppInsights(LogLevel.Warning, message, null, args);
    }

    public void LogError(string message, Exception? exception = null, params object[] args)
    {
        using var scope = CreateScope();
        if (exception != null)
        {
            _logger.LogError(exception, message, args);
        }
        else
        {
            _logger.LogError(message, args);
        }
        TrackToAppInsights(LogLevel.Error, message, exception, args);
    }

    public void LogCritical(string message, Exception? exception = null, params object[] args)
    {
        using var scope = CreateScope();
        if (exception != null)
        {
            _logger.LogCritical(exception, message, args);
        }
        else
        {
            _logger.LogCritical(message, args);
        }
        TrackToAppInsights(LogLevel.Critical, message, exception, args);
    }

    public void LogDebug(string message, params object[] args)
    {
        using var scope = CreateScope();
        _logger.LogDebug(message, args);
    }

    public void LogTrace(string message, params object[] args)
    {
        using var scope = CreateScope();
        _logger.LogTrace(message, args);
    }

    public IKoreNetLogger WithKoreId(string koreId)
    {
        _contextProperties["KoreId"] = koreId;
        return this;
    }

    public IKoreNetLogger WithCorrelationId(string correlationId)
    {
        _contextProperties["CorrelationId"] = correlationId;
        return this;
    }

    public IKoreNetLogger WithProperty(string key, object value)
    {
        _contextProperties[key] = value;
        return this;
    }

    public IKoreNetLogger WithProperties(IDictionary<string, object> properties)
    {
        foreach (var (key, value) in properties)
        {
            _contextProperties[key] = value;
        }
        return this;
    }

    public IDisposable BeginScope(string scopeName, IDictionary<string, object>? properties = null)
    {
        var scopeProperties = new Dictionary<string, object>(_contextProperties)
        {
            ["ScopeName"] = scopeName
        };

        if (properties != null)
        {
            foreach (var (key, value) in properties)
            {
                scopeProperties[key] = value;
            }
        }

        return _logger.BeginScope(scopeProperties);
    }

    private IDisposable? CreateScope()
    {
        if (_contextProperties.Count == 0) return null;
        return _logger.BeginScope(_contextProperties);
    }

    private void TrackToAppInsights(LogLevel level, string message, Exception? exception, object[] args)
    {
        if (_telemetryClient == null) return;

        try
        {
            var formattedMessage = args.Length > 0 ? string.Format(message, args) : message;

            if (exception != null)
            {
                var exceptionTelemetry = new ExceptionTelemetry(exception)
                {
                    Message = formattedMessage,
                    SeverityLevel = MapToSeverityLevel(level)
                };

                AddContextProperties(exceptionTelemetry.Properties);
                AddActivityContext(exceptionTelemetry.Context);
                _telemetryClient.TrackException(exceptionTelemetry);
            }
            else if (level >= LogLevel.Warning)
            {
                var traceTelemetry = new TraceTelemetry(formattedMessage, MapToSeverityLevel(level));
                AddContextProperties(traceTelemetry.Properties);
                AddActivityContext(traceTelemetry.Context);
                _telemetryClient.TrackTrace(traceTelemetry);
            }
        }
        catch
        {
            // Ignore telemetry errors
        }
    }

    private void AddContextProperties(IDictionary<string, string> properties)
    {
        foreach (var (key, value) in _contextProperties)
        {
            properties[key] = value?.ToString() ?? string.Empty;
        }
    }

    private void AddActivityContext(TelemetryContext context)
    {
        var activity = Activity.Current;
        if (activity != null)
        {
            context.Operation.Id = activity.TraceId.ToString();
            context.Operation.ParentId = activity.ParentSpanId.ToString();
            context.Operation.Name = activity.OperationName;
        }
    }

    private static SeverityLevel MapToSeverityLevel(LogLevel level)
    {
        return level switch
        {
            LogLevel.Trace => SeverityLevel.Verbose,
            LogLevel.Debug => SeverityLevel.Verbose,
            LogLevel.Information => SeverityLevel.Information,
            LogLevel.Warning => SeverityLevel.Warning,
            LogLevel.Error => SeverityLevel.Error,
            LogLevel.Critical => SeverityLevel.Critical,
            _ => SeverityLevel.Information
        };
    }
}
