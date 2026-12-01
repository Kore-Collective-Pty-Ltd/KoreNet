using System.Collections.Concurrent;
using System.Text.Json;
using System.Net.Http.Json;

namespace Hummingbird.Module;

public interface ITracingService
{
    Task<TraceResult> ExecuteTraceAsync(TraceRequest request);
    Task<List<TraceHop>> GetTraceHopsAsync(string uetr, int level);
}

public class TracingService : ITracingService
{
    private readonly ILogger<TracingService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly ConcurrentDictionary<string, List<TraceHop>> _traceCache = new();

    public TracingService(ILogger<TracingService> logger, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
    }

    public async Task<TraceResult> ExecuteTraceAsync(TraceRequest request)
    {
        _logger.LogInformation("Executing Hummingbird trace: UETR={Uetr}, Level={Level}, Mode={Mode}",
            request.Uetr, request.Level, request.Mode);

        if (string.IsNullOrWhiteSpace(request.Uetr) || request.Level is < 1 or > 6)
            throw new ArgumentException("A non-empty UETR and Hummingbird trace level 1-6 are required.");

        var hops = new List<TraceHop>();
        var level = request.Level;
        var missingLevels = 0;

        for (int i = 1; i <= level; i++)
        {
            var observed = await GenerateTraceLevelAsync(request.Uetr, i, request.Mode);
            if (observed.Count == 0)
                missingLevels++;
            hops.AddRange(observed);
        }

        // Internal trace hops are observations, not an external bank ACK.
        _traceCache[request.Uetr] = hops;

        return await Task.FromResult(new TraceResult
        {
            Uetr = request.Uetr,
            Level = level,
            Mode = request.Mode,
            TotalHops = hops.Count,
            Hops = hops,
            ExecutedAt = DateTime.UtcNow,
            Status = missingLevels == level ? "UNVERIFIED_NO_EXTERNAL_HOPS"
                : missingLevels > 0 ? "PARTIAL_UNVERIFIED"
                : "INTERNAL_TRACE_OBSERVED"
        });
    }

    public async Task<List<TraceHop>> GetTraceHopsAsync(string uetr, int level)
    {
        if (_traceCache.TryGetValue(uetr, out var hops))
        {
            return await Task.FromResult(hops.Where(h => h.Level <= level).ToList());
        }

        return await Task.FromResult(new List<TraceHop>());
    }

    private async Task<List<TraceHop>> GenerateTraceLevelAsync(string uetr, int level, string mode)
    {
        _logger.LogInformation("Generating trace level {Level} for UETR {Uetr} in mode {Mode}", level, uetr, mode);
        var tracingEndpoint = Environment.GetEnvironmentVariable("HUMMINGBIRD_TRACING_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/tracing";
        
        try
        {
            var client = _httpClientFactory.CreateClient();
            var response = await client.PostAsJsonAsync($"{tracingEndpoint}/trace-level", new { uetr, level, mode });
            
            if (response.IsSuccessStatusCode)
            {
                var hops = await response.Content.ReadFromJsonAsync<List<TraceHop>>();
                if (hops != null)
                {
                    _logger.LogInformation("Retrieved {HopCount} trace hops for UETR {Uetr} level {Level}", hops.Count, uetr, level);
                    return hops;
                }
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to retrieve trace hops via API for UETR {Uetr}", uetr);
        }
        
        // Return empty list if API call fails - no simulated data
        return new List<TraceHop>(); // Production: empty list return
    }

    private string GetNodeType(int level, int hop)
    {
        return level switch
        {
            1 => hop switch
            {
                0 => "API_GATEWAY",
                1 => "SETTLEMENT_ENGINE",
                2 => "SWIFT_GATEWAY",
                _ => "BENEFICIARY_BANK"
            },
            2 => "INTERMEDIARY_BANK",
            3 => "CORRESPONDENT_BANK",
            4 => "CLEARING_HOUSE",
            5 => "CENTRAL_BANK",
            6 => "BIS_SETTLEMENT",
            _ => "UNKNOWN"
        };
    }

    private string GetLocation(int level, int hop)
    {
        var locations = new[]
        {
            "London, UK", "New York, USA", "Hong Kong, HK", "Singapore, SG",
            "Frankfurt, DE", "Tokyo, JP", "Zurich, CH", "Dubai, UAE",
            "Sydney, AU", "Toronto, CA", "Mumbai, IN", "Seoul, KR"
        };

        return locations[hop % locations.Length];
    }

    private Dictionary<string, object> GenerateMetadata(int level, string mode)
    {
        return new Dictionary<string, object>
        {
            { "trace_level", level },
            { "trace_mode", mode },
            { "protocol", "SWIFT-gpi" },
            { "security_level", "MILITARY_GRADE" },
            { "encryption", "AES-256-GCM" },
            { "signature_algorithm", "ECDSA-P521" }
        };
    }
}

public class TraceRequest
{
    public string Uetr { get; set; } = string.Empty;
    public int Level { get; set; } = 1;
    public string Mode { get; set; } = "standard";
    public List<string> Tags { get; set; } = new();
}

public class TraceResult
{
    public string Uetr { get; set; } = string.Empty;
    public int Level { get; set; }
    public string Mode { get; set; } = string.Empty;
    public int TotalHops { get; set; }
    public List<TraceHop> Hops { get; set; } = new();
    public DateTime ExecutedAt { get; set; }
    public string Status { get; set; } = string.Empty;
}

public class TraceHop
{
    public int Level { get; set; }
    public int HopNumber { get; set; }
    public string NodeId { get; set; } = string.Empty;
    public string NodeType { get; set; } = string.Empty;
    public string Location { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public string Status { get; set; } = string.Empty;
    public int ProcessingTime { get; set; }
    public Dictionary<string, object> Metadata { get; set; } = new();
}
