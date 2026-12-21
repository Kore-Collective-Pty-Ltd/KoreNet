using System.Text.Json;
using System.Net.Http.Json;
using Microsoft.Extensions.Logging;
using Sentinel.Core.Models;
using Sentinel.Core.Security;
using System.Security.Cryptography;

namespace Sentinel.Core.Services;

public interface ISniffSniffDetector
{
    Task<List<Anomaly>> ScanRecentTelemetry();
    Task AnalyzeTelemetry(KrptTrigger trigger);
    Task<bool> AnalyzeTriggerBehavior(KrptTrigger trigger);
    Task QuarantineTrigger(Guid triggerId);
    Task<TelemetryReport> GenerateTelemetryReport(TimeSpan period);
    Task<List<SecurityAlert>> GetActiveAlerts();
}

public class SniffSniffDetector : ISniffSniffDetector
{
    private readonly HttpClient _httpClient;
    private readonly ILogger<SniffSniffDetector> _logger;
    private readonly SentinelConfig _config;
    private readonly List<Anomaly> _detectedAnomalies = new();
    private readonly List<SecurityAlert> _activeAlerts = new();

    public SniffSniffDetector(HttpClient httpClient, ILogger<SniffSniffDetector> logger, SentinelConfig config)
    {
        _httpClient = httpClient;
        _logger = logger;
        _config = config;
    }

    public async Task<List<Anomaly>> ScanRecentTelemetry()
    {
        _logger.LogInformation("Scanning recent telemetry for anomalies");

        if (string.IsNullOrEmpty(_config.SniffSniffEndpoint))
        {
            var _idBytes = new byte[16];

            RandomNumberGenerator.Fill(_idBytes);

            var operationId = $"OP-{Convert.ToHexString(_idBytes).ToLowerInvariant()}";
            throw new InvalidOperationException(
                "Telemetry scanning requires SniffSniffEndpoint to be configured. " +
                "No simulation fallback allowed in production.");
        }

        var scanRequest = new
        {
            TimeRange = TimeSpan.FromMinutes(5),
            ScanTypes = new[] { "performance", "security", "behavior" },
            Threshold = 0.7
        };

        var response = await PostSignedJsonAsync($"{_config.SniffSniffEndpoint}/scan-telemetry", scanRequest);

        if (response.IsSuccessStatusCode)
        {
            var anomalies = await response.Content.ReadFromJsonAsync<List<Anomaly>>();
            if (anomalies != null)
            {
                _detectedAnomalies.AddRange(anomalies);
                ProcessDetectedAnomalies(anomalies);
                return anomalies;
            }
        }

        _logger.LogError("PRODUCTION: Telemetry scan failed with status {StatusCode}", response.StatusCode);
        throw new InvalidOperationException(
            $"Telemetry scan failed with status {response.StatusCode}. " +
            "No simulation fallback allowed in production.");
    }

    public async Task<bool> AnalyzeTriggerBehavior(KrptTrigger trigger)
    {
        _logger.LogInformation("Analyzing trigger behavior for {TriggerId}", trigger.Id);

        if (string.IsNullOrEmpty(_config.SniffSniffEndpoint))
        {
            var _idBytes = new byte[16];

            RandomNumberGenerator.Fill(_idBytes);

            var operationId = $"OP-{Convert.ToHexString(_idBytes).ToLowerInvariant()}";
            throw new InvalidOperationException(
                "Trigger behavior analysis requires SniffSniffEndpoint to be configured. " +
                "No simulation fallback allowed in production.");
        }

        var behaviorAnalysis = new
        {
            TriggerId = trigger.Id,
            TriggerType = trigger.Type,
            SignerId = trigger.SignerId,
            PayloadPattern = AnalyzePayloadPattern(trigger.Payload),
            Timestamp = trigger.Timestamp
        };

        var response = await PostSignedJsonAsync($"{_config.SniffSniffEndpoint}/analyze-behavior", behaviorAnalysis);

        if (response.IsSuccessStatusCode)
        {
            var result = await response.Content.ReadFromJsonAsync<BehaviorAnalysisResult>();
            return result?.IsSuspicious == false;
        }

        _logger.LogError("PRODUCTION: Behavior analysis failed with status {StatusCode}", response.StatusCode);
        throw new InvalidOperationException(
            $"Behavior analysis failed with status {response.StatusCode}. " +
            "No simulation fallback allowed in production.");
    }

    public async Task QuarantineTrigger(Guid triggerId)
    {
        _logger.LogWarning("Quarantining trigger {TriggerId}", triggerId);

        if (string.IsNullOrEmpty(_config.SniffSniffEndpoint))
        {
            var _idBytes = new byte[16];

            RandomNumberGenerator.Fill(_idBytes);

            var operationId = $"OP-{Convert.ToHexString(_idBytes).ToLowerInvariant()}";
            throw new InvalidOperationException(
                "Trigger quarantine requires SniffSniffEndpoint to be configured. " +
                "No local-only quarantine allowed in production.");
        }

        var quarantineRequest = new
        {
            TriggerId = triggerId,
            Reason = "Anomalous behavior detected",
            QuarantinedAt = DateTime.UtcNow
        };

        var response = await PostSignedJsonAsync($"{_config.SniffSniffEndpoint}/quarantine-trigger", quarantineRequest);

        if (response.IsSuccessStatusCode)
        {
            _logger.LogInformation("Trigger {TriggerId} successfully quarantined", triggerId);
            
            _activeAlerts.Add(new SecurityAlert
            {
                Id = Guid.NewGuid(),
                Type = "TriggerQuarantined",
                Severity = AlertSeverity.High,
                Message = $"Trigger {triggerId} has been quarantined due to anomalous behavior",
                DetectedAt = DateTime.UtcNow,
                TriggerId = triggerId
            });
            return;
        }

        _logger.LogError("PRODUCTION: Trigger quarantine failed with status {StatusCode}", response.StatusCode);
        throw new InvalidOperationException(
            $"Trigger quarantine failed with status {response.StatusCode}. " +
            "No local-only quarantine allowed in production.");
    }

    public async Task<TelemetryReport> GenerateTelemetryReport(TimeSpan period)
    {
        _logger.LogInformation("Generating telemetry report for period {Period}", period);

        if (string.IsNullOrEmpty(_config.SniffSniffEndpoint))
        {
            var _idBytes = new byte[16];

            RandomNumberGenerator.Fill(_idBytes);

            var operationId = $"OP-{Convert.ToHexString(_idBytes).ToLowerInvariant()}";
            throw new InvalidOperationException(
                "Telemetry report generation requires SniffSniffEndpoint to be configured. " +
                "No simulation fallback allowed in production.");
        }

        var reportRequest = new
        {
            Period = period,
            IncludeAnomalies = true,
            IncludeMetrics = true,
            IncludeAlerts = true
        };

        var response = await PostSignedJsonAsync($"{_config.SniffSniffEndpoint}/generate-report", reportRequest);

        if (response.IsSuccessStatusCode)
        {
            var report = await response.Content.ReadFromJsonAsync<TelemetryReport>();
            return report ?? new TelemetryReport();
        }

        _logger.LogError("PRODUCTION: Telemetry report generation failed with status {StatusCode}", response.StatusCode);
        throw new InvalidOperationException(
            $"Telemetry report generation failed with status {response.StatusCode}. " +
            "No simulation fallback allowed in production.");
    }

    public async Task AnalyzeTelemetry(KrptTrigger trigger)
    {
        try
        {
            _logger.LogInformation("Analyzing telemetry for trigger {TriggerId}", trigger.Id);
            
            var isNormalBehavior = await AnalyzeTriggerBehavior(trigger);
            if (!isNormalBehavior)
            {
                await QuarantineTrigger(trigger.Id);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error analyzing telemetry for trigger {TriggerId}", trigger.Id);
        }
    }

    public async Task<List<SecurityAlert>> GetActiveAlerts()
    {
        if (string.IsNullOrEmpty(_config.SniffSniffEndpoint))
        {
            var _idBytes = new byte[16];

            RandomNumberGenerator.Fill(_idBytes);

            var operationId = $"OP-{Convert.ToHexString(_idBytes).ToLowerInvariant()}";
            throw new InvalidOperationException(
                "Active alerts retrieval requires SniffSniffEndpoint to be configured. " +
                "No local-only alerts allowed in production.");
        }

        using var alertsRequest = LickMachineAuth.CreateSignedPost($"{_config.SniffSniffEndpoint}/active-alerts", string.Empty);
        alertsRequest.Method = HttpMethod.Get;
        alertsRequest.Content = null;
        var response = await _httpClient.SendAsync(alertsRequest);
        
        if (response.IsSuccessStatusCode)
        {
            var alerts = await response.Content.ReadFromJsonAsync<List<SecurityAlert>>();
            return alerts ?? new List<SecurityAlert>();
        }

        _logger.LogError("PRODUCTION: Active alerts retrieval failed with status {StatusCode}", response.StatusCode);
        throw new InvalidOperationException(
            $"Active alerts retrieval failed with status {response.StatusCode}. " +
            "No local-only alerts allowed in production.");
    }


    private async Task<HttpResponseMessage> PostSignedJsonAsync<T>(string url, T payload)
    {
        var json = JsonSerializer.Serialize(payload);
        using var request = LickMachineAuth.CreateSignedPost(url, json);
        return await _httpClient.SendAsync(request);
    }

    private void ProcessDetectedAnomalies(List<Anomaly> anomalies)
    {
        foreach (var anomaly in anomalies.Where(a => a.Severity > 0.8))
        {
            _activeAlerts.Add(new SecurityAlert
            {
                Id = Guid.NewGuid(),
                Type = "AnomalyDetected",
                Severity = anomaly.Severity > 0.9 ? AlertSeverity.Critical : AlertSeverity.High,
                Message = $"High-severity anomaly detected: {anomaly.Description}",
                DetectedAt = anomaly.DetectedAt,
                Data = anomaly.Data
            });
        }
    }

    private string AnalyzePayloadPattern(JsonElement payload)
    {
        var payloadText = payload.GetRawText() ?? "";
        
        if (payloadText.Contains("payment"))
            return "financial";
        if (payloadText.Contains("deploy"))
            return "infrastructure";
        if (payloadText.Contains("chat"))
            return "communication";
            
        return "unknown";
    }
}

public class BehaviorAnalysisResult
{
    public bool IsSuspicious { get; set; }
    public double SuspicionScore { get; set; }
    public List<string> SuspiciousFactors { get; set; } = new();
}

public class SecurityAlert
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string Type { get; set; } = string.Empty;
    public AlertSeverity Severity { get; set; }
    public string Message { get; set; } = string.Empty;
    public DateTime DetectedAt { get; set; }
    public bool IsActive { get; set; } = true;
    public Guid? TriggerId { get; set; }
    public JsonElement Data { get; set; }
}

public class TelemetryReport
{
    public TimeSpan Period { get; set; }
    public DateTime GeneratedAt { get; set; }
    public int TotalTriggers { get; set; }
    public int AnomaliesDetected { get; set; }
    public int ActiveAlerts { get; set; }
    public double SystemHealth { get; set; }
    public Dictionary<string, object> Metrics { get; set; } = new();
}

public enum AlertSeverity
{
    Low,
    Medium,
    High,
    Critical
}
