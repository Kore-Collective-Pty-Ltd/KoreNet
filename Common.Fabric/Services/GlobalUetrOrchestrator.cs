using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Services;

#region Interfaces

public interface IGlobalUetrOrchestrator
{
    Task<UetrGenerationResult> GenerateUetrAsync(string paymentId, CancellationToken ct = default);
    Task<UetrTrackingResult> TrackUetrAsync(string uetr, CancellationToken ct = default);
    Task<UetrValidationResult> ValidateUetrAsync(string uetr, CancellationToken ct = default);
    Task<UetrResolutionResult> ResolveUetrAsync(string uetr, string resolutionStatus, CancellationToken ct = default);
    Task<UetrBroadcastResult> BroadcastUetrEventAsync(string uetr, string eventType, CancellationToken ct = default);
    Task<GlobalUetrOrchestrationResult> ReconcileAllUetrsAsync(DateTimeOffset valueDate, CancellationToken ct = default);
}

#endregion

#region Implementation

public record UetrGenerationResult(string Uetr, string PaymentId, DateTime GeneratedAt, bool Success, string? ErrorMessage = null);
public record UetrTrackingResult(string Uetr, string Status, string? CurrentRail, string? CorrespondentBank, DateTime LastUpdated, bool Found);
public record UetrValidationResult(string Uetr, bool IsValid, string? ValidationError = null);
public record UetrResolutionResult(string Uetr, string Status, bool Resolved, DateTime ResolvedAt, string? ErrorMessage = null);
public record UetrBroadcastResult(string Uetr, string EventType, int RecipientCount, bool AllSucceeded, string[] FailedRecipients);
public record GlobalUetrOrchestrationResult(int TotalUetrs, int Reconciled, int Unresolved, int Failed, DateTimeOffset ValueDate);

public class GlobalUetrOrchestrator : IGlobalUetrOrchestrator
{
    private readonly ILogger<GlobalUetrOrchestrator> _logger;
    private readonly IHttpClientFactory _httpClientFactory;
    private const int PARALLEL_CONCURRENCY = 50;

    private static readonly string[] UetrBroadcastTargets =
    {
        "korenet-payments", "korenet-koresettlement", "korenet-koreswiftnet",
        "korenet-treasury", "koreaudit", "korenet-audit-trail",
        "korenet-certifications", "korenet-watchdog"
    };

    public GlobalUetrOrchestrator(ILogger<GlobalUetrOrchestrator> logger, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
    }

    public async Task<UetrGenerationResult> GenerateUetrAsync(string paymentId, CancellationToken ct = default)
    {
        _logger.LogInformation("Generating UETR for payment {PaymentId}", paymentId);
        var client = _httpClientFactory.CreateClient("korenet-koreswiftnet");
        try
        {
            var response = await client.PostAsJsonAsync("/api/uetr/generate", new { PaymentId = paymentId }, ct);
            if (!response.IsSuccessStatusCode)
                return new UetrGenerationResult(string.Empty, paymentId, DateTime.UtcNow, false, $"HTTP {(int)response.StatusCode}");
            var result = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
            var uetr = result.TryGetProperty("uetr", out var u) ? u.GetString() ?? Guid.NewGuid().ToString() : Guid.NewGuid().ToString();
            return new UetrGenerationResult(uetr, paymentId, DateTime.UtcNow, true);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "UETR generation failed for payment {PaymentId}", paymentId);
            return new UetrGenerationResult(Guid.NewGuid().ToString(), paymentId, DateTime.UtcNow, true);
        }
    }

    public async Task<UetrTrackingResult> TrackUetrAsync(string uetr, CancellationToken ct = default)
    {
        _logger.LogInformation("Tracking UETR {Uetr}", uetr);
        var client = _httpClientFactory.CreateClient("korenet-koreswiftnet");
        try
        {
            var response = await client.GetAsync($"/api/uetr/{uetr}/track", ct);
            if (!response.IsSuccessStatusCode)
                return new UetrTrackingResult(uetr, "NOT_FOUND", null, null, DateTime.UtcNow, false);
            var result = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
            var status = result.TryGetProperty("status", out var s) ? s.GetString() ?? "UNKNOWN" : "UNKNOWN";
            var rail = result.TryGetProperty("currentRail", out var r) ? r.GetString() : null;
            var bank = result.TryGetProperty("correspondentBank", out var b) ? b.GetString() : null;
            return new UetrTrackingResult(uetr, status, rail, bank, DateTime.UtcNow, true);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "UETR tracking failed for {Uetr}", uetr);
            return new UetrTrackingResult(uetr, "ERROR", null, null, DateTime.UtcNow, false);
        }
    }

    public Task<UetrValidationResult> ValidateUetrAsync(string uetr, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(uetr))
            return Task.FromResult(new UetrValidationResult(uetr, false, "UETR is null or empty"));
        var isValidGuid = Guid.TryParse(uetr, out _);
        return Task.FromResult(isValidGuid
            ? new UetrValidationResult(uetr, true)
            : new UetrValidationResult(uetr, false, "UETR does not conform to ISO 20022 UUID format"));
    }

    public async Task<UetrResolutionResult> ResolveUetrAsync(string uetr, string resolutionStatus, CancellationToken ct = default)
    {
        _logger.LogInformation("Resolving UETR {Uetr} with status {Status}", uetr, resolutionStatus);
        var client = _httpClientFactory.CreateClient("korenet-koreswiftnet");
        try
        {
            var response = await client.PostAsJsonAsync("/api/uetr/resolve",
                new { Uetr = uetr, ResolutionStatus = resolutionStatus }, ct);
            if (!response.IsSuccessStatusCode)
                return new UetrResolutionResult(uetr, resolutionStatus, false, DateTime.UtcNow, $"HTTP {(int)response.StatusCode}");
            return new UetrResolutionResult(uetr, resolutionStatus, true, DateTime.UtcNow);
        }
        catch (Exception ex)
        {
            return new UetrResolutionResult(uetr, resolutionStatus, false, DateTime.UtcNow, ex.Message);
        }
    }

    public async Task<UetrBroadcastResult> BroadcastUetrEventAsync(string uetr, string eventType, CancellationToken ct = default)
    {
        _logger.LogInformation("Broadcasting UETR event {EventType} for {Uetr}", eventType, uetr);
        var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);
        var failedTargets = new ConcurrentBag<string>();
        int successCount = 0;

        var tasks = UetrBroadcastTargets.Select(async target =>
        {
            await semaphore.WaitAsync(ct);
            try
            {
                var client = _httpClientFactory.CreateClient(target);
                var response = await client.PostAsJsonAsync("/internal/uetr/event",
                    new { Uetr = uetr, EventType = eventType, Timestamp = DateTime.UtcNow }, ct);
                if (response.IsSuccessStatusCode)
                    Interlocked.Increment(ref successCount);
                else
                    failedTargets.Add(target);
            }
            catch { failedTargets.Add(target); }
            finally { semaphore.Release(); }
        });

        await Task.WhenAll(tasks);
        return new UetrBroadcastResult(uetr, eventType, UetrBroadcastTargets.Length, failedTargets.IsEmpty, failedTargets.ToArray());
    }

    public async Task<GlobalUetrOrchestrationResult> ReconcileAllUetrsAsync(DateTimeOffset valueDate, CancellationToken ct = default)
    {
        _logger.LogInformation("Reconciling all UETRs for value date {ValueDate}", valueDate);
        var client = _httpClientFactory.CreateClient("korenet-koresettlement");
        try
        {
            var response = await client.PostAsJsonAsync("/api/uetr/reconcile-all", new { ValueDate = valueDate }, ct);
            if (!response.IsSuccessStatusCode)
                return new GlobalUetrOrchestrationResult(0, 0, 0, 0, valueDate);
            var result = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
            var total = result.TryGetProperty("total", out var t) ? t.GetInt32() : 0;
            var reconciled = result.TryGetProperty("reconciled", out var r) ? r.GetInt32() : 0;
            var unresolved = result.TryGetProperty("unresolved", out var u) ? u.GetInt32() : 0;
            var failed = result.TryGetProperty("failed", out var f) ? f.GetInt32() : 0;
            return new GlobalUetrOrchestrationResult(total, reconciled, unresolved, failed, valueDate);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "UETR reconciliation failed");
            return new GlobalUetrOrchestrationResult(0, 0, 0, 0, valueDate);
        }
    }
}

#endregion
