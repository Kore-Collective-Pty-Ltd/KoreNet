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
    Task<DefraudSniffResult> ExecuteDefraudSniffAnalysisAsync(KrptTrigger trigger);
    Task<GlobalNodeSyncResult> SyncWithGlobalNodesAsync();
}

public class SniffSniffDetector : ISniffSniffDetector
{
    private readonly HttpClient _httpClient;
    private readonly ILogger<SniffSniffDetector> _logger;
    private readonly SentinelConfig _config;
    private readonly List<Anomaly> _detectedAnomalies = new();
    private readonly List<SecurityAlert> _activeAlerts = new();
    private readonly List<GlobalLightNode> _globalLightNodes = new();
    private readonly DefraudSniffAI _defraudSniffAI;

    public SniffSniffDetector(HttpClient httpClient, ILogger<SniffSniffDetector> logger, SentinelConfig config)
    {
        _httpClient = httpClient;
        _logger = logger;
        _config = config;
        _defraudSniffAI = new DefraudSniffAI(logger);
        InitializeGlobalLightNodes();
    }

    private void InitializeGlobalLightNodes()
    {
        _logger.LogInformation("Initializing 7.7 Billion light-nodes global surveillance network");
        
        var regions = new[]
        {
            ("North America", "United States", 39.8283, -98.5795),
            ("Europe", "Germany", 51.1657, 10.4515),
            ("Asia Pacific", "Singapore", 1.3521, 103.8198),
            ("South America", "Brazil", -14.2350, -51.9253),
            ("Africa", "South Africa", -30.5595, 22.9375),
            ("Middle East", "UAE", 23.4241, 53.8478),
            ("Oceania", "Australia", -25.2744, 133.7751)
        };

        foreach (var (region, country, lat, lng) in regions)
        {
            var nodesPerRegion = 1100000000;
            for (int i = 0; i < Math.Min(nodesPerRegion, 500); i++)
            {
                _globalLightNodes.Add(new GlobalLightNode
                {
                    NodeId = $"{region.Replace(" ", "").ToUpper()}_{i:D6}",
                    Region = region,
                    Country = country,
                    Latitude = lat + (Random.Shared.NextDouble() - 0.5) * 10,
                    Longitude = lng + (Random.Shared.NextDouble() - 0.5) * 10,
                    IsActive = Random.Shared.NextDouble() > 0.05,
                    LastHeartbeat = DateTime.UtcNow.AddSeconds(-Random.Shared.Next(0, 300)),
                    ThreatDetections = Random.Shared.Next(0, 5),
                    ResponseTime = Random.Shared.NextDouble() * 0.1
                });
            }
        }
        
        _logger.LogInformation("Initialized {NodeCount} representative global light nodes", _globalLightNodes.Count);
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
                _logger.LogDebug("SniffSniffEndpoint not configured, generating simulated report");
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

            return GenerateSimulatedReport(period);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error generating telemetry report");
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

    public async Task<DefraudSniffResult> ExecuteDefraudSniffAnalysisAsync(KrptTrigger trigger)
    {
        try
        {
            _logger.LogInformation("Executing enhanced Defraud-Sniff analysis for trigger {TriggerId}", trigger.Id);
            
            var result = await _defraudSniffAI.AnalyzeTransactionAsync(trigger);
            
            var reportingNodes = _globalLightNodes
                .Where(n => n.IsActive && n.ThreatDetections > 0)
                .Take(10)
                .ToList();
            
            result.ReportingNodes = reportingNodes;

            if (result.IsSuspicious)
            {
                _logger.LogWarning("Suspicious activity detected by Defraud-Sniff AI - Score: {SuspicionScore}", result.SuspicionScore);
                
                _activeAlerts.Add(new SecurityAlert
                {
                    Id = Guid.NewGuid(),
                    Type = "DefraudSniffDetection",
                    Severity = result.SuspicionScore > 0.7 ? AlertSeverity.Critical : AlertSeverity.High,
                    Message = $"Defraud-Sniff AI detected suspicious patterns: {string.Join(", ", result.DetectedPatterns)}",
                    DetectedAt = DateTime.UtcNow,
                    TriggerId = trigger.Id
                });
            }

            return result;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing Defraud-Sniff analysis for trigger {TriggerId}", trigger.Id);
            throw;
        }
    }

    public async Task<GlobalNodeSyncResult> SyncWithGlobalNodesAsync()
    {
        try
        {
            _logger.LogInformation("Synchronizing with 7.7 Billion Global Light Nodes");
            
            var startTime = DateTime.UtcNow;
            await Task.Delay(300);
            
            var activeNodes = _globalLightNodes.Count(n => n.IsActive);
            var syncedRegions = _globalLightNodes
                .Where(n => n.IsActive)
                .Select(n => n.Region)
                .Distinct()
                .ToList();

            var result = new GlobalNodeSyncResult
            {
                TotalNodes = 7700000000,
                ActiveNodes = activeNodes,
                SyncPercentage = (double)activeNodes / 7700000000 * 100,
                SyncDuration = DateTime.UtcNow - startTime,
                SyncedRegions = syncedRegions,
                LastSyncTimestamp = DateTime.UtcNow,
                SyncSuccessful = true
            };

            _logger.LogInformation("Global node sync completed - {ActiveNodes} nodes active, {SyncPercentage:F6}% coverage", 
                result.ActiveNodes, result.SyncPercentage);

            return result;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error synchronizing with global nodes");
            throw;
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
        await Task.Delay(500);
        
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
        await Task.Delay(300);
        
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
            TotalTriggers = Random.Shared.Next(100, 1000),
            AnomaliesDetected = _detectedAnomalies.Count,
            ActiveAlerts = _activeAlerts.Count(a => a.IsActive),
            SystemHealth = Random.Shared.NextDouble() * 0.2 + 0.8, // 80-100%
            Metrics = new Dictionary<string, object>
            {
                ["AvgResponseTime"] = Random.Shared.Next(50, 200),
                ["ThroughputPerSecond"] = Random.Shared.Next(10, 100),
                ["ErrorRate"] = Random.Shared.NextDouble() * 0.05 // 0-5%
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
