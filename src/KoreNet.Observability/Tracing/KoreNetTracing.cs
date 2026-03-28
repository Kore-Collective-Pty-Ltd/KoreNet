using System.Diagnostics;

namespace KoreNet.Observability.Tracing;

public interface IKoreNetTracing
{
    Activity? StartActivity(string name, ActivityKind kind = ActivityKind.Internal);
    Activity? StartActivity(string name, ActivityKind kind, ActivityContext parentContext);
    
    IDisposable StartSpan(string name, IDictionary<string, object?>? tags = null);
    IDisposable StartSpan(string name, string koreId, IDictionary<string, object?>? tags = null);
    
    void AddEvent(string name, IDictionary<string, object?>? attributes = null);
    void SetTag(string key, object? value);
    void SetStatus(ActivityStatusCode status, string? description = null);
    
    string? GetCurrentTraceId();
    string? GetCurrentSpanId();
    string? GetCurrentKoreId();
}

public class KoreNetTracing : IKoreNetTracing
{
    private readonly ActivitySource _activitySource;
    private static readonly AsyncLocal<string?> _currentKoreId = new();

    public KoreNetTracing(string serviceName = "KoreNet", string serviceVersion = "7777.7.7")
    {
        _activitySource = new ActivitySource(serviceName, serviceVersion);
    }

    public Activity? StartActivity(string name, ActivityKind kind = ActivityKind.Internal)
    {
        return _activitySource.StartActivity(name, kind);
    }

    public Activity? StartActivity(string name, ActivityKind kind, ActivityContext parentContext)
    {
        return _activitySource.StartActivity(name, kind, parentContext);
    }

    public IDisposable StartSpan(string name, IDictionary<string, object?>? tags = null)
    {
        var activity = _activitySource.StartActivity(name, ActivityKind.Internal);
        
        if (activity != null && tags != null)
        {
            foreach (var (key, value) in tags)
            {
                activity.SetTag(key, value);
            }
        }

        return new SpanScope(activity);
    }

    public IDisposable StartSpan(string name, string koreId, IDictionary<string, object?>? tags = null)
    {
        var previousKoreId = _currentKoreId.Value;
        _currentKoreId.Value = koreId;

        var activity = _activitySource.StartActivity(name, ActivityKind.Internal);
        
        if (activity != null)
        {
            activity.SetTag("kore.id", koreId);
            
            if (tags != null)
            {
                foreach (var (key, value) in tags)
                {
                    activity.SetTag(key, value);
                }
            }
        }

        return new SpanScope(activity, () => _currentKoreId.Value = previousKoreId);
    }

    public void AddEvent(string name, IDictionary<string, object?>? attributes = null)
    {
        var activity = Activity.Current;
        if (activity == null) return;

        if (attributes != null)
        {
            var tags = new ActivityTagsCollection(
                attributes.Select(kvp => new KeyValuePair<string, object?>(kvp.Key, kvp.Value)));
            activity.AddEvent(new ActivityEvent(name, tags: tags));
        }
        else
        {
            activity.AddEvent(new ActivityEvent(name));
        }
    }

    public void SetTag(string key, object? value)
    {
        Activity.Current?.SetTag(key, value);
    }

    public void SetStatus(ActivityStatusCode status, string? description = null)
    {
        Activity.Current?.SetStatus(status, description);
    }

    public string? GetCurrentTraceId()
    {
        return Activity.Current?.TraceId.ToString();
    }

    public string? GetCurrentSpanId()
    {
        return Activity.Current?.SpanId.ToString();
    }

    public string? GetCurrentKoreId()
    {
        return _currentKoreId.Value ?? Activity.Current?.GetTagItem("kore.id")?.ToString();
    }

    private class SpanScope : IDisposable
    {
        private readonly Activity? _activity;
        private readonly Action? _onDispose;

        public SpanScope(Activity? activity, Action? onDispose = null)
        {
            _activity = activity;
            _onDispose = onDispose;
        }

        public void Dispose()
        {
            _onDispose?.Invoke();
            _activity?.Dispose();
        }
    }
}

public static class ActivityExtensions
{
    public static Activity? SetKoreId(this Activity? activity, string koreId)
    {
        activity?.SetTag("kore.id", koreId);
        return activity;
    }

    public static Activity? SetCorrelationId(this Activity? activity, string correlationId)
    {
        activity?.SetTag("correlation.id", correlationId);
        return activity;
    }

    public static Activity? SetVaultId(this Activity? activity, string vaultId)
    {
        activity?.SetTag("vault.id", vaultId);
        return activity;
    }

    public static Activity? SetTransactionId(this Activity? activity, string transactionId)
    {
        activity?.SetTag("transaction.id", transactionId);
        return activity;
    }

    public static Activity? SetEventType(this Activity? activity, string eventType)
    {
        activity?.SetTag("event.type", eventType);
        return activity;
    }

    public static Activity? SetTopic(this Activity? activity, string topic)
    {
        activity?.SetTag("messaging.topic", topic);
        return activity;
    }
}
