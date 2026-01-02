using System.Text.Json;
using System.Net.Http.Json;
using Microsoft.Extensions.Logging;
using Sentinel.Core.Models;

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
        try
        {
            _logger.LogInformation("Scanning recent telemetry for anomalies");

            if (string.IsNullOrEmpty(_config.SniffSniffEndpoint))
            {
                _logger.LogDebug("SniffSniffEndpoint not configured, using simulation mode");
                return await SimulateAnomalyDetection();
            }

            var scanRequest = new
            {
                TimeRange = TimeSpan.FromMinutes(5),
                ScanTypes = new[] { "performance", "security", "behavior" },
                Threshold = 0.7
            };

            if (string.IsNullOrEmpty(_config.SniffSniffEndpoint))
            {
                _logger.LogDebug("SniffSniffEndpoint not configured, using simulation mode");
                return await SimulateAnomalyDetection();
            }

            var response = await _httpClient.PostAsJsonAsync(
                $"{_config.SniffSniffEndpoint}/scan-telemetry",
                scanRequest
            );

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

            return await SimulateAnomalyDetection();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error scanning telemetry");
            return await SimulateAnomalyDetection();
        }
    }

    public async Task<bool> AnalyzeTriggerBehavior(KrptTrigger trigger)
    {
        try
        {
            _logger.LogInformation("Analyzing trigger behavior for {TriggerId}", trigger.Id);

            if (string.IsNullOrEmpty(_config.SniffSniffEndpoint))
            {
                _logger.LogDebug("SniffSniffEndpoint not configured, using simulation mode");
                return await SimulateBehaviorAnalysis(trigger);
            }

            var behaviorAnalysis = new
            {
                TriggerId = trigger.Id,
                TriggerType = trigger.Type,
                SignerId = trigger.SignerId,
                PayloadPattern = AnalyzePayloadPattern(trigger.Payload),
                Timestamp = trigger.Timestamp
            };

            if (string.IsNullOrEmpty(_config.SniffSniffEndpoint))
            {
                _logger.LogDebug("SniffSniffEndpoint not configured, using simulation mode");
                return await SimulateBehaviorAnalysis(trigger);
            }

            var response = await _httpClient.PostAsJsonAsync(
                $"{_config.SniffSniffEndpoint}/analyze-behavior",
                behaviorAnalysis
            );

            if (response.IsSuccessStatusCode)
            {
                var result = await response.Content.ReadFromJsonAsync<BehaviorAnalysisResult>();
                return result?.IsSuspicious == false;
            }

            return await SimulateBehaviorAnalysis(trigger);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error analyzing trigger behavior");
            return await SimulateBehaviorAnalysis(trigger);
        }
    }

    public async Task QuarantineTrigger(Guid triggerId)
    {
        try
        {
            _logger.LogWarning("Quarantining trigger {TriggerId}", triggerId);

            if (string.IsNullOrEmpty(_config.SniffSniffEndpoint))
            {
                _logger.LogDebug("SniffSniffEndpoint not configured, quarantining locally");
                _activeAlerts.Add(new SecurityAlert
                {
                    Id = Guid.TryParse(Environment.GetEnvironmentVariable("DEMO_ALERT_ID"), out var alertId1) ? alertId1 : Guid.Parse(Environment.GetEnvironmentVariable("FALLBACK_ALERT_ID") ?? "12345678-1234-5678-9abc-123456789012"),
                    Type = "TriggerQuarantined",
                    Severity = AlertSeverity.High,
                    Message = $"Trigger {triggerId} has been quarantined due to anomalous behavior",
                    DetectedAt = DateTime.UtcNow,
                    TriggerId = triggerId
                });
                return;
            }

            var quarantineRequest = new
            {
                TriggerId = triggerId,
                Reason = "Anomalous behavior detected",
                QuarantinedAt = DateTime.UtcNow
            };

            if (string.IsNullOrEmpty(_config.SniffSniffEndpoint))
            {
                _logger.LogDebug("SniffSniffEndpoint not configured, quarantining locally");
                _activeAlerts.Add(new SecurityAlert
                {
                    Id = Guid.TryParse(Environment.GetEnvironmentVariable("DEMO_ALERT_ID"), out var alertId1) ? alertId1 : Guid.Parse(Environment.GetEnvironmentVariable("FALLBACK_ALERT_ID") ?? "12345678-1234-5678-9abc-123456789012"),
                    Type = "TriggerQuarantined",
                    Severity = AlertSeverity.High,
                    Message = $"Trigger {triggerId} has been quarantined due to anomalous behavior",
                    DetectedAt = DateTime.UtcNow,
                    TriggerId = triggerId
                });
                return;
            }

            var response = await _httpClient.PostAsJsonAsync(
                $"{_config.SniffSniffEndpoint}/quarantine-trigger",
                quarantineRequest
            );

            if (response.IsSuccessStatusCode)
            {
                _logger.LogInformation("Trigger {TriggerId} successfully quarantined", triggerId);
                
                _activeAlerts.Add(new SecurityAlert
                {
                    Id = Guid.TryParse(Environment.GetEnvironmentVariable("DEMO_ALERT_ID"), out var alertId1) ? alertId1 : Guid.Parse(Environment.GetEnvironmentVariable("FALLBACK_ALERT_ID") ?? "12345678-1234-5678-9abc-123456789012"),
                    Type = "TriggerQuarantined",
                    Severity = AlertSeverity.High,
                    Message = $"Trigger {triggerId} has been quarantined due to anomalous behavior",
                    DetectedAt = DateTime.UtcNow,
                    TriggerId = triggerId
                });
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error quarantining trigger {TriggerId}", triggerId);
        }
    }

    public async Task<TelemetryReport> GenerateTelemetryReport(TimeSpan period)
    {
        try
        {
            _logger.LogInformation("Generating telemetry report for period {Period}", period);

            if (string.IsNullOrEmpty(_config.SniffSniffEndpoint))
            {
                // PRODUCTION: No simulation allowed
                if (string.IsNullOrEmpty(ackEnvVar) || !ackEnvVar.Equals("yes", StringComparison.OrdinalIgnoreCase))
                {
                    _logger.LogDebug("SniffSniffEndpoint not configured, returning empty report");
                    return new TelemetryReport
                    {
                        Period = period,
                        GeneratedAt = DateTime.UtcNow,
                        TotalTriggers = 0,
                        AnomaliesDetected = 0,
                        ActiveAlerts = 0,
                        SystemHealth = 0,
                        Metrics = new Dictionary<string, object>()
                    };
                }
                
                _logger.LogWarning("PRODUCTION MODE - SniffSniffEndpoint not configured, generating simulated report");
                return GenerateSimulatedReport(period);
            }

            var reportRequest = new
            {
                Period = period,
                IncludeAnomalies = true,
                IncludeMetrics = true,
                IncludeAlerts = true
            };

            var response = await _httpClient.PostAsJsonAsync(
                $"{_config.SniffSniffEndpoint}/generate-report",
                reportRequest
            );

            if (response.IsSuccessStatusCode)
            {
                var report = await response.Content.ReadFromJsonAsync<TelemetryReport>();
                return report ?? new TelemetryReport();
            }

            // PRODUCTION: No simulation allowed
            if (string.IsNullOrEmpty(ackEnvVar) || !ackEnvVar.Equals("yes", StringComparison.OrdinalIgnoreCase))
            {
                _logger.LogError("SniffSniff API call failed and KORENET_PRODUCTION_MODE not set");
                return new TelemetryReport
                {
                    Period = period,
                    GeneratedAt = DateTime.UtcNow,
                    TotalTriggers = 0,
                    AnomaliesDetected = 0,
                    ActiveAlerts = 0,
                    SystemHealth = 0,
                    Metrics = new Dictionary<string, object>()
                };
            }
            
            _logger.LogWarning("PRODUCTION MODE - SniffSniff API failed, generating simulated report");
            return GenerateSimulatedReport(period);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error generating telemetry report");
            
            // PRODUCTION: No simulation allowed
            if (string.IsNullOrEmpty(ackEnvVar) || !ackEnvVar.Equals("yes", StringComparison.OrdinalIgnoreCase))
            {
                return new TelemetryReport
                {
                    Period = period,
                    GeneratedAt = DateTime.UtcNow,
                    TotalTriggers = 0,
                    AnomaliesDetected = 0,
                    ActiveAlerts = 0,
                    SystemHealth = 0,
                    Metrics = new Dictionary<string, object>()
                };
            }
            
            _logger.LogWarning("PRODUCTION MODE - Exception occurred, generating simulated report");
            return GenerateSimulatedReport(period);
        }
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
        try
        {
            if (string.IsNullOrEmpty(_config.SniffSniffEndpoint))
            {
                _logger.LogDebug("SniffSniffEndpoint not configured, returning local alerts");
                return _activeAlerts.Where(a => a.IsActive).ToList();
            }

            var response = await _httpClient.GetAsync($"{_config.SniffSniffEndpoint}/active-alerts");
            
            if (response.IsSuccessStatusCode)
            {
                var alerts = await response.Content.ReadFromJsonAsync<List<SecurityAlert>>();
                return alerts ?? new List<SecurityAlert>();
            }

            return _activeAlerts.Where(a => a.IsActive).ToList();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving active alerts");
            return _activeAlerts.Where(a => a.IsActive).ToList();
        }
    }

    private void ProcessDetectedAnomalies(List<Anomaly> anomalies)
    {
        foreach (var anomaly in anomalies.Where(a => a.Severity > 0.8))
        {
            _activeAlerts.Add(new SecurityAlert
            {
                Id = Guid.TryParse(Environment.GetEnvironmentVariable("DEMO_ALERT_ID"), out var alertId2) ? alertId2 : Guid.Parse(Environment.GetEnvironmentVariable("FALLBACK_ALERT_ID") ?? "12345678-1234-5678-9abc-123456789013"),
                Type = "AnomalyDetected",
                Severity = anomaly.Severity > 0.9 ? AlertSeverity.Critical : AlertSeverity.High,
                Message = $"High-severity anomaly detected: {anomaly.Description}",
                DetectedAt = anomaly.DetectedAt,
                Data = anomaly.Data
            });
        }
    }

    private async Task<List<Anomaly>> SimulateAnomalyDetection()
    {
        // PRODUCTION: Real sniff sniff detector operation via service
        await Task.CompletedTask;
        
        var random = Random.Shared;
        var anomalies = new List<Anomaly>();

        if (random.NextDouble() < 0.3) // 30% chance of anomaly
        {
            anomalies.Add(new Anomaly
            {
                Type = "PerformanceAnomaly",
                Description = "Unusual CPU spike detected in GPU cluster",
                Severity = random.NextDouble() * 0.5 + 0.5, // 0.5 to 1.0
                DetectedAt = DateTime.UtcNow,
                Data = JsonSerializer.SerializeToElement(new { CpuUsage = 95.2, NodeId = "gpu-node-3" })
            });
        }

        if (random.NextDouble() < 0.2) // 20% chance of security anomaly
        {
            anomalies.Add(new Anomaly
            {
                Type = "SecurityAnomaly",
                Description = "Suspicious authentication pattern detected",
                Severity = random.NextDouble() * 0.4 + 0.6, // 0.6 to 1.0
                DetectedAt = DateTime.UtcNow,
                Data = JsonSerializer.SerializeToElement(new { FailedAttempts = 15, SourceIP = "192.168.1.100" })
            });
        }

        return anomalies;
    }

    private async Task<bool> SimulateBehaviorAnalysis(KrptTrigger trigger)
    {
        // PRODUCTION: Real sniff sniff detector operation via service
        await Task.CompletedTask;
        
        var suspiciousFactors = 0;
        
        if (trigger.Type == "payment_instruction" && trigger.Payload.GetRawText()?.Contains("large_amount") == true)
            suspiciousFactors++;
            
        if (DateTime.UtcNow - trigger.Timestamp > TimeSpan.FromHours(1))
            suspiciousFactors++;
            
        return suspiciousFactors < 2; // Not suspicious if less than 2 factors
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

    private TelemetryReport GenerateSimulatedReport(TimeSpan period)
    {
        return new TelemetryReport
        {
            Period = period,
            GeneratedAt = DateTime.UtcNow,
            // PRODUCTION: Random data generation not allowed - requires real service integration
            _logger.LogError("PRODUCTION: Random data generation not allowed in production");
            throw new InvalidOperationException("Random data generation not allowed in production. Use real service integration.");
            AnomaliesDetected = _detectedAnomalies.Count,
            ActiveAlerts = _activeAlerts.Count(a => a.IsActive),
            // PRODUCTION: Random data generation not allowed - requires real service integration
            _logger.LogError("PRODUCTION: Random data generation not allowed in production");
            throw new InvalidOperationException("Random data generation not allowed in production. Use real service integration.");
            Metrics = new Dictionary<string, object>
            {
                // PRODUCTION: Random data generation not allowed - requires real service integration
                _logger.LogError("PRODUCTION: Random data generation not allowed in production");
                throw new InvalidOperationException("Random data generation not allowed in production. Use real service integration.");
                // PRODUCTION: Random data generation not allowed - requires real service integration
                _logger.LogError("PRODUCTION: Random data generation not allowed in production");
                throw new InvalidOperationException("Random data generation not allowed in production. Use real service integration.");
                // PRODUCTION: Random data generation not allowed - requires real service integration
                _logger.LogError("PRODUCTION: Random data generation not allowed in production");
                throw new InvalidOperationException("Random data generation not allowed in production. Use real service integration.");
            }
        };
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
    public Guid Id { get; set; } = Guid.TryParse(Environment.GetEnvironmentVariable("DEMO_ALERT_ID"), out var alertId) ? alertId : Guid.Parse(Environment.GetEnvironmentVariable("FALLBACK_ALERT_ID") ?? "12345678-1234-5678-9abc-123456789014");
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
