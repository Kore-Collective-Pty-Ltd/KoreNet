using System.Diagnostics;
using Microsoft.ApplicationInsights;
using Microsoft.ApplicationInsights.DataContracts;
using Microsoft.Extensions.Configuration;

namespace KoreNet.Observability.Telemetry;

public interface IKoreNetTelemetry
{
    void TrackEvent(string eventName, IDictionary<string, string>? properties = null, IDictionary<string, double>? metrics = null);
    void TrackMetric(string metricName, double value, IDictionary<string, string>? properties = null);
    void TrackDependency(string dependencyType, string dependencyName, string data, DateTimeOffset startTime, TimeSpan duration, bool success);
    void TrackRequest(string name, DateTimeOffset startTime, TimeSpan duration, string responseCode, bool success);
    void TrackException(Exception exception, IDictionary<string, string>? properties = null);
    void TrackTrace(string message, SeverityLevel severityLevel = SeverityLevel.Information, IDictionary<string, string>? properties = null);
    void Flush();

    IDisposable StartOperation(string operationName);
    IDisposable StartDependency(string dependencyType, string dependencyName, string data);
}

public class KoreNetTelemetry : IKoreNetTelemetry
{
    private readonly TelemetryClient? _telemetryClient;
    private readonly string _serviceName;
    private readonly string _serviceVersion;
    private readonly ActivitySource _activitySource;

    public KoreNetTelemetry(TelemetryClient? telemetryClient, IConfiguration configuration)
    {
        _telemetryClient = telemetryClient;
        _serviceName = configuration["Observability:ServiceName"] ?? "KoreNet";
        _serviceVersion = configuration["Observability:ServiceVersion"] ?? "7777.7.7";
        _activitySource = new ActivitySource(_serviceName, _serviceVersion);
    }

    public void TrackEvent(string eventName, IDictionary<string, string>? properties = null, IDictionary<string, double>? metrics = null)
    {
        if (_telemetryClient == null) return;

        var eventTelemetry = new EventTelemetry(eventName);
        
        AddActivityContext(eventTelemetry.Context);
        AddProperties(eventTelemetry.Properties, properties);
        
        if (metrics != null)
        {
            foreach (var (key, value) in metrics)
            {
                eventTelemetry.Metrics[key] = value;
            }
        }

        _telemetryClient.TrackEvent(eventTelemetry);
    }

    public void TrackMetric(string metricName, double value, IDictionary<string, string>? properties = null)
    {
        if (_telemetryClient == null) return;

        var metricTelemetry = new MetricTelemetry(metricName, value);
        
        AddActivityContext(metricTelemetry.Context);
        AddProperties(metricTelemetry.Properties, properties);

        _telemetryClient.TrackMetric(metricTelemetry);
    }

    public void TrackDependency(string dependencyType, string dependencyName, string data, DateTimeOffset startTime, TimeSpan duration, bool success)
    {
        if (_telemetryClient == null) return;

        var dependencyTelemetry = new DependencyTelemetry(dependencyType, dependencyName, dependencyName, data)
        {
            Timestamp = startTime,
            Duration = duration,
            Success = success
        };

        AddActivityContext(dependencyTelemetry.Context);

        _telemetryClient.TrackDependency(dependencyTelemetry);
    }

    public void TrackRequest(string name, DateTimeOffset startTime, TimeSpan duration, string responseCode, bool success)
    {
        if (_telemetryClient == null) return;

        var requestTelemetry = new RequestTelemetry(name, startTime, duration, responseCode, success);
        
        AddActivityContext(requestTelemetry.Context);

        _telemetryClient.TrackRequest(requestTelemetry);
    }

    public void TrackException(Exception exception, IDictionary<string, string>? properties = null)
    {
        if (_telemetryClient == null) return;

        var exceptionTelemetry = new ExceptionTelemetry(exception);
        
        AddActivityContext(exceptionTelemetry.Context);
        AddProperties(exceptionTelemetry.Properties, properties);

        _telemetryClient.TrackException(exceptionTelemetry);
    }

    public void TrackTrace(string message, SeverityLevel severityLevel = SeverityLevel.Information, IDictionary<string, string>? properties = null)
    {
        if (_telemetryClient == null) return;

        var traceTelemetry = new TraceTelemetry(message, severityLevel);
        
        AddActivityContext(traceTelemetry.Context);
        AddProperties(traceTelemetry.Properties, properties);

        _telemetryClient.TrackTrace(traceTelemetry);
    }

    public void Flush()
    {
        _telemetryClient?.Flush();
    }

    public IDisposable StartOperation(string operationName)
    {
        var activity = _activitySource.StartActivity(operationName, ActivityKind.Internal);
        return new OperationScope(activity, _telemetryClient, operationName);
    }

    public IDisposable StartDependency(string dependencyType, string dependencyName, string data)
    {
        var activity = _activitySource.StartActivity($"{dependencyType}:{dependencyName}", ActivityKind.Client);
        activity?.SetTag("dependency.type", dependencyType);
        activity?.SetTag("dependency.name", dependencyName);
        activity?.SetTag("dependency.data", data);
        
        return new DependencyScope(activity, _telemetryClient, dependencyType, dependencyName, data);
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

        context.Cloud.RoleName = _serviceName;
        context.Component.Version = _serviceVersion;
    }

    private static void AddProperties(IDictionary<string, string> target, IDictionary<string, string>? source)
    {
        if (source == null) return;
        
        foreach (var (key, value) in source)
        {
            target[key] = value;
        }
    }

    private class OperationScope : IDisposable
    {
        private readonly Activity? _activity;
        private readonly TelemetryClient? _telemetryClient;
        private readonly string _operationName;
        private readonly Stopwatch _stopwatch;

        public OperationScope(Activity? activity, TelemetryClient? telemetryClient, string operationName)
        {
            _activity = activity;
            _telemetryClient = telemetryClient;
            _operationName = operationName;
            _stopwatch = Stopwatch.StartNew();
        }

        public void Dispose()
        {
            _stopwatch.Stop();
            _activity?.SetStatus(ActivityStatusCode.Ok);
            _activity?.Dispose();
        }
    }

    private class DependencyScope : IDisposable
    {
        private readonly Activity? _activity;
        private readonly TelemetryClient? _telemetryClient;
        private readonly string _dependencyType;
        private readonly string _dependencyName;
        private readonly string _data;
        private readonly DateTimeOffset _startTime;
        private readonly Stopwatch _stopwatch;

        public DependencyScope(Activity? activity, TelemetryClient? telemetryClient, string dependencyType, string dependencyName, string data)
        {
            _activity = activity;
            _telemetryClient = telemetryClient;
            _dependencyType = dependencyType;
            _dependencyName = dependencyName;
            _data = data;
            _startTime = DateTimeOffset.UtcNow;
            _stopwatch = Stopwatch.StartNew();
        }

        public void Dispose()
        {
            _stopwatch.Stop();
            _activity?.SetStatus(ActivityStatusCode.Ok);
            _activity?.Dispose();

            if (_telemetryClient != null)
            {
                var dependencyTelemetry = new DependencyTelemetry(_dependencyType, _dependencyName, _dependencyName, _data)
                {
                    Timestamp = _startTime,
                    Duration = _stopwatch.Elapsed,
                    Success = true
                };
                _telemetryClient.TrackDependency(dependencyTelemetry);
            }
        }
    }
}
