using System.Collections.Concurrent;
using System.Diagnostics.Metrics;

namespace KoreNet.Observability.Metrics;

public interface IKoreNetMetrics
{
    void IncrementCounter(string name, long value = 1, params KeyValuePair<string, object?>[] tags);
    void RecordHistogram(string name, double value, params KeyValuePair<string, object?>[] tags);
    void SetGauge(string name, double value, params KeyValuePair<string, object?>[] tags);
    
    Counter<long> GetOrCreateCounter(string name, string? unit = null, string? description = null);
    Histogram<double> GetOrCreateHistogram(string name, string? unit = null, string? description = null);
    ObservableGauge<double> GetOrCreateGauge(string name, Func<double> observeValue, string? unit = null, string? description = null);
}

public class KoreNetMetrics : IKoreNetMetrics, IDisposable
{
    private readonly Meter _meter;
    private readonly ConcurrentDictionary<string, Counter<long>> _counters = new();
    private readonly ConcurrentDictionary<string, Histogram<double>> _histograms = new();
    private readonly ConcurrentDictionary<string, ObservableGauge<double>> _gauges = new();
    private readonly ConcurrentDictionary<string, double> _gaugeValues = new();

    public KoreNetMetrics(string serviceName = "KoreNet", string serviceVersion = "7777.7.7")
    {
        _meter = new Meter(serviceName, serviceVersion);
        
        CreateDefaultMetrics();
    }

    private void CreateDefaultMetrics()
    {
        GetOrCreateCounter("korenet_events_published_total", "events", "Total number of events published");
        GetOrCreateCounter("korenet_events_received_total", "events", "Total number of events received");
        GetOrCreateCounter("korenet_events_failed_total", "events", "Total number of failed events");
        
        GetOrCreateHistogram("korenet_event_processing_duration_ms", "ms", "Event processing duration in milliseconds");
        GetOrCreateHistogram("korenet_request_duration_ms", "ms", "Request duration in milliseconds");
        
        GetOrCreateGauge("korenet_active_connections", () => _gaugeValues.GetValueOrDefault("korenet_active_connections", 0), "connections", "Number of active connections");
        GetOrCreateGauge("korenet_queue_depth", () => _gaugeValues.GetValueOrDefault("korenet_queue_depth", 0), "messages", "Number of messages in queue");
    }

    public void IncrementCounter(string name, long value = 1, params KeyValuePair<string, object?>[] tags)
    {
        var counter = GetOrCreateCounter(name);
        counter.Add(value, tags);
    }

    public void RecordHistogram(string name, double value, params KeyValuePair<string, object?>[] tags)
    {
        var histogram = GetOrCreateHistogram(name);
        histogram.Record(value, tags);
    }

    public void SetGauge(string name, double value, params KeyValuePair<string, object?>[] tags)
    {
        _gaugeValues[name] = value;
    }

    public Counter<long> GetOrCreateCounter(string name, string? unit = null, string? description = null)
    {
        return _counters.GetOrAdd(name, n => _meter.CreateCounter<long>(n, unit, description));
    }

    public Histogram<double> GetOrCreateHistogram(string name, string? unit = null, string? description = null)
    {
        return _histograms.GetOrAdd(name, n => _meter.CreateHistogram<double>(n, unit, description));
    }

    public ObservableGauge<double> GetOrCreateGauge(string name, Func<double> observeValue, string? unit = null, string? description = null)
    {
        return _gauges.GetOrAdd(name, n => _meter.CreateObservableGauge(n, observeValue, unit, description));
    }

    public void Dispose()
    {
        _meter.Dispose();
    }
}

public static class MetricNames
{
    public const string EventsPublished = "korenet_events_published_total";
    public const string EventsReceived = "korenet_events_received_total";
    public const string EventsFailed = "korenet_events_failed_total";
    public const string EventProcessingDuration = "korenet_event_processing_duration_ms";
    public const string RequestDuration = "korenet_request_duration_ms";
    public const string ActiveConnections = "korenet_active_connections";
    public const string QueueDepth = "korenet_queue_depth";
    
    public const string LedgerEventsPublished = "korenet_ledger_events_published_total";
    public const string SentinelAlertsPublished = "korenet_sentinel_alerts_published_total";
    public const string ArtifactsGenerated = "korenet_artifacts_generated_total";
    public const string ForensicEventsPublished = "korenet_forensic_events_published_total";
}
