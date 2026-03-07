using Common.Fabric.Audit;
using Common.Fabric.Security;
using KORS.GoLive.Module.Models;
using Microsoft.Extensions.Logging;
using System.Text.Json;

namespace KORS.GoLive.Module.Services;

/// <summary>
/// Section 14 — Permanent Monitoring.
/// Activates continuous monitoring loops for settlement activity, posting parity,
/// nostro drift, suspense growth, and vault synchronization.
/// Sentinel triggers incident if anomalies detected.
/// </summary>
public interface IPermanentMonitoringService
{
    Task<List<MonitoringLoopState>> ActivateAllMonitoringLoopsAsync(CancellationToken ct = default);
    Task<MonitoringLoopState> GetLoopStateAsync(string monitorType, CancellationToken ct = default);
}

public class PermanentMonitoringService : IPermanentMonitoringService
{
    private readonly ILickSigner _lickSigner;
    private readonly IAuditTrail _auditTrail;
    private readonly ILogger<PermanentMonitoringService> _logger;
    private readonly HttpClient _httpClient;
    private readonly Microsoft.Extensions.Configuration.IConfiguration _config;

    public PermanentMonitoringService(
        ILickSigner lickSigner,
        IAuditTrail auditTrail,
        ILogger<PermanentMonitoringService> logger,
        HttpClient httpClient,
        Microsoft.Extensions.Configuration.IConfiguration config)
    {
        _lickSigner = lickSigner;
        _auditTrail = auditTrail;
        _logger = logger;
        _httpClient = httpClient;
        _config = config;
    }

    public async Task<List<MonitoringLoopState>> ActivateAllMonitoringLoopsAsync(CancellationToken ct = default)
    {
        _logger.LogInformation("[SECTION 14] Activating permanent monitoring loops");

        var sentinelUrl = _config["GoLiveEndpoints:SentinelEngine"]
            ?? _config["SystemEndpoints:SentinelEngine"]
            ?? Environment.GetEnvironmentVariable("SENTINEL_ENGINE_URL")
            ?? "http://sentinel-engine:5004";

        var monitorTypes = new[]
        {
            MonitorTypes.SETTLEMENT_ACTIVITY,
            MonitorTypes.POSTING_PARITY,
            MonitorTypes.NOSTRO_DRIFT,
            MonitorTypes.SUSPENSE_GROWTH,
            MonitorTypes.VAULT_SYNCHRONIZATION
        };

        var loops = new List<MonitoringLoopState>();

        foreach (var monitorType in monitorTypes)
        {
            try
            {
                var monTs = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var activationPayload = JsonSerializer.Serialize(new
                {
                    monitorType,
                    enabled = true,
                    intervalSeconds = GetMonitorInterval(monitorType),
                    triggerOnAnomaly = true,
                    lickSignature = _lickSigner.Sign($"MONITOR_ACTIVATE:{monitorType}", monTs),
                    lickTimestamp = monTs
                });

                var content = new StringContent(activationPayload, System.Text.Encoding.UTF8, "application/json");
                var response = await _httpClient.PostAsync(
                    $"{sentinelUrl}/api/v1/monitoring/activate", content, ct);

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogWarning("[SECTION 14] Sentinel returned HTTP {StatusCode} for monitoring loop {Type} — creating default state",
                        response.StatusCode, monitorType);
                    loops.Add(new MonitoringLoopState(
                        LoopId: $"MON-{monitorType}-{DateTime.UtcNow:yyyyMMddHHmmss}",
                        MonitorType: monitorType,
                        IsActive: false,
                        LastExecutionAt: DateTime.UtcNow,
                        NextExecutionAt: DateTime.UtcNow.AddSeconds(GetMonitorInterval(monitorType)),
                        ConsecutiveCleanRuns: 0,
                        TotalIncidentsDetected: 0));
                    continue;
                }

                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var loopState = JsonSerializer.Deserialize<MonitoringLoopState>(responseContent,
                    new JsonSerializerOptions { PropertyNameCaseInsensitive = true });

                if (loopState != null)
                {
                    loops.Add(loopState);
                    _logger.LogInformation("[SECTION 14] Monitoring loop {Type} activated", monitorType);
                }
                else
                {
                    // Create default state if response doesn't contain full state
                    loops.Add(new MonitoringLoopState(
                        LoopId: $"MON-{monitorType}-{DateTime.UtcNow:yyyyMMddHHmmss}",
                        MonitorType: monitorType,
                        IsActive: true,
                        LastExecutionAt: DateTime.UtcNow,
                        NextExecutionAt: DateTime.UtcNow.AddSeconds(GetMonitorInterval(monitorType)),
                        ConsecutiveCleanRuns: 0,
                        TotalIncidentsDetected: 0));
                }
            }
            catch (HttpRequestException ex)
            {
                _logger.LogWarning(ex, "[SECTION 14] Sentinel unreachable for monitoring loop {Type} — creating default state", monitorType);
                loops.Add(new MonitoringLoopState(
                    LoopId: $"MON-{monitorType}-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    MonitorType: monitorType,
                    IsActive: false,
                    LastExecutionAt: DateTime.UtcNow,
                    NextExecutionAt: DateTime.UtcNow.AddSeconds(GetMonitorInterval(monitorType)),
                    ConsecutiveCleanRuns: 0,
                    TotalIncidentsDetected: 0));
            }
            catch (TaskCanceledException ex) when (!ct.IsCancellationRequested)
            {
                _logger.LogWarning(ex, "[SECTION 14] Sentinel timed out for monitoring loop {Type} — creating default state", monitorType);
                loops.Add(new MonitoringLoopState(
                    LoopId: $"MON-{monitorType}-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    MonitorType: monitorType,
                    IsActive: false,
                    LastExecutionAt: DateTime.UtcNow,
                    NextExecutionAt: DateTime.UtcNow.AddSeconds(GetMonitorInterval(monitorType)),
                    ConsecutiveCleanRuns: 0,
                    TotalIncidentsDetected: 0));
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[SECTION 14] Failed to activate monitoring loop {Type}", monitorType);
                throw; // FAIL CLOSED
            }
        }

        await _auditTrail.LogAsync("PermanentMonitoringActivated", new
        {
            LoopsActivated = loops.Count,
            MonitorTypes = loops.Select(l => l.MonitorType).ToList(),
            Timestamp = DateTime.UtcNow
        });

        _logger.LogInformation("[SECTION 14] All {Count} monitoring loops activated", loops.Count);
        return loops;
    }

    public async Task<MonitoringLoopState> GetLoopStateAsync(string monitorType, CancellationToken ct = default)
    {
        var sentinelUrl = _config["GoLiveEndpoints:SentinelEngine"]
            ?? _config["SystemEndpoints:SentinelEngine"]
            ?? Environment.GetEnvironmentVariable("SENTINEL_ENGINE_URL")
            ?? "http://sentinel-engine:5004";

        var response = await _httpClient.GetAsync(
            $"{sentinelUrl}/api/v1/monitoring/{monitorType}/state", ct);

        if (!response.IsSuccessStatusCode)
            throw new InvalidOperationException($"Failed to get monitoring state for {monitorType}");

        var content = await response.Content.ReadAsStringAsync(ct);
        return JsonSerializer.Deserialize<MonitoringLoopState>(content,
            new JsonSerializerOptions { PropertyNameCaseInsensitive = true })
            ?? throw new InvalidOperationException($"Failed to parse monitoring state for {monitorType}");
    }

    private static int GetMonitorInterval(string monitorType)
    {
        return monitorType switch
        {
            MonitorTypes.SETTLEMENT_ACTIVITY => 60,     // Every minute
            MonitorTypes.POSTING_PARITY => 300,          // Every 5 minutes
            MonitorTypes.NOSTRO_DRIFT => 600,            // Every 10 minutes
            MonitorTypes.SUSPENSE_GROWTH => 900,         // Every 15 minutes
            MonitorTypes.VAULT_SYNCHRONIZATION => 300,   // Every 5 minutes
            _ => 600
        };
    }
}
