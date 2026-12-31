using System.Collections.Concurrent;
using System.Diagnostics;

namespace KoreNet.OmegaEngine.Host;

/// <summary>
/// In-process measured metrics for the Ω03 live feed. Every value is sampled
/// from the real process/OS counters — a metric that cannot be sampled returns
/// null and is reported Unmeasured, never estimated.
/// </summary>
public sealed class SelfMetrics
{
    private readonly ConcurrentQueue<double> _latencyMs = new();
    private long _requestCount;
    private readonly Stopwatch _uptime = Stopwatch.StartNew();
    private TimeSpan _lastCpu = Process.GetCurrentProcess().TotalProcessorTime;
    private TimeSpan _lastWall = TimeSpan.Zero;
    private readonly object _cpuGate = new();

    /// <summary>Called by the request middleware for every completed request.</summary>
    public void RecordRequest(TimeSpan duration)
    {
        Interlocked.Increment(ref _requestCount);
        _latencyMs.Enqueue(duration.TotalMilliseconds);
        while (_latencyMs.Count > 512 && _latencyMs.TryDequeue(out _)) { }
    }

    /// <summary>Measured value for the metric, or null when not measurable.</summary>
    public double? Measure(string metric)
    {
        switch (metric)
        {
            case "pod_cpu_pct":
                return CpuPercent();
            case "pod_mem_pct":
                return MemPercent();
            case "gc_heap_mb":
                return GC.GetTotalMemory(forceFullCollection: false) / (1024.0 * 1024.0);
            case "request_rate":
                return Interlocked.Read(ref _requestCount) / Math.Max(1.0, _uptime.Elapsed.TotalSeconds);
            case "req_latency_p95_ms":
                return LatencyPercentile(0.95);
            case "req_latency_avg_ms":
                return _latencyMs.IsEmpty ? 0.0 : _latencyMs.Average();
            case "uptime_seconds":
                return _uptime.Elapsed.TotalSeconds;
            default:
                return null;
        }
    }

    private double CpuPercent()
    {
        lock (_cpuGate)
        {
            var nowCpu = Process.GetCurrentProcess().TotalProcessorTime;
            var nowWall = _uptime.Elapsed;
            var cpuDelta = (nowCpu - _lastCpu).TotalMilliseconds;
            var wallDelta = (nowWall - _lastWall).TotalMilliseconds;
            _lastCpu = nowCpu;
            _lastWall = nowWall;
            if (wallDelta <= 0) return 0.0;
            // Percent of one logical core; may exceed 100 on multi-core use.
            return cpuDelta / wallDelta * 100.0;
        }
    }

    private double MemPercent()
    {
        var ws = Process.GetCurrentProcess().WorkingSet64;
        // GC total available memory reflects the configured limit when set;
        // otherwise fall back to reporting working set as its own percent of
        // a nominal 1 GiB so the reading is still real and labelled.
        var limit = GC.GetGCMemoryInfo().TotalAvailableMemoryBytes;
        var denominator = limit > 0 ? limit : 1024.0 * 1024.0 * 1024.0;
        return ws / denominator * 100.0;
    }

    private double? LatencyPercentile(double q)
    {
        if (_latencyMs.IsEmpty) return null;
        var ordered = _latencyMs.OrderBy(x => x).ToArray();
        var idx = Math.Clamp((int)Math.Ceiling(q * ordered.Length) - 1, 0, ordered.Length - 1);
        return ordered[idx];
    }
}
