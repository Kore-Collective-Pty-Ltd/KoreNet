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

public interface IGlobalCreditLineOrchestrator
{
    Task<CreditLineProvisionResult> ProvisionCreditLineAsync(string accountId, string institutionId, decimal limit, string currency, CancellationToken ct = default);
    Task<CreditLineUtilizationResult> GetCreditLineUtilizationAsync(string accountId, CancellationToken ct = default);
    Task<CreditLineAdjustmentResult> AdjustCreditLineLimitAsync(string accountId, decimal newLimit, string actor, CancellationToken ct = default);
    Task<CreditLineSuspensionResult> SuspendCreditLineAsync(string accountId, string reason, string actor, CancellationToken ct = default);
    Task<CreditLineReinstatementResult> ReinstateCreditLineAsync(string accountId, string actor, CancellationToken ct = default);
    Task<GlobalCreditLineOrchestrationResult> ReconcileAllCreditLinesAsync(CancellationToken ct = default);
}

#endregion

#region Implementation

public record CreditLineProvisionResult(string CreditLineId, string AccountId, string InstitutionId, decimal Limit, string Currency, bool Provisioned, DateTime Timestamp);
public record CreditLineUtilizationResult(string AccountId, decimal Limit, decimal Utilized, decimal Available, decimal UtilizationPct, string Status, DateTime Timestamp);
public record CreditLineAdjustmentResult(string AccountId, decimal OldLimit, decimal NewLimit, string Actor, string AuditId, bool Adjusted, DateTime Timestamp);
public record CreditLineSuspensionResult(string AccountId, string Reason, string Actor, bool Suspended, DateTime Timestamp);
public record CreditLineReinstatementResult(string AccountId, string Actor, bool Reinstated, string AuditId, DateTime Timestamp);
public record GlobalCreditLineOrchestrationResult(int TotalCreditLines, int Reconciled, int Suspended, decimal TotalExposure, string Currency, DateTime Timestamp);

public class GlobalCreditLineOrchestrator : IGlobalCreditLineOrchestrator
{
    private readonly ILogger<GlobalCreditLineOrchestrator> _logger;
    private readonly IHttpClientFactory _httpClientFactory;
    private const int PARALLEL_CONCURRENCY = 50;

    private static readonly Dictionary<string, string> CreditLineServiceEndpoints = new()
    {
        { "korenet-accounts", "http://korenet-accounts.default.svc.cluster.local" },
        { "korenet-accounts-orchestrator", "http://korenet-accounts-orchestrator.default.svc.cluster.local" },
        { "korenet-treasury", "http://korenet-treasury.default.svc.cluster.local" },
        { "korenet-korevault-ledger", "http://korenet-korevault-ledger.default.svc.cluster.local" },
        { "korenet-certifications", "http://korenet-certifications.default.svc.cluster.local" }
    };

    public GlobalCreditLineOrchestrator(ILogger<GlobalCreditLineOrchestrator> logger, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
    }

    public async Task<CreditLineProvisionResult> ProvisionCreditLineAsync(string accountId, string institutionId, decimal limit, string currency, CancellationToken ct = default)
    {
        _logger.LogInformation("Provisioning credit line account={AccountId} institution={InstitutionId} limit={Limit} currency={Currency}",
            accountId, institutionId, limit, currency);
        var client = _httpClientFactory.CreateClient("korenet-accounts");
        try
        {
            var response = await client.PostAsJsonAsync("/api/credit-lines/provision",
                new { AccountId = accountId, InstitutionId = institutionId, Limit = limit, Currency = currency }, ct);
            var creditLineId = $"CL-{Guid.NewGuid():N}".Substring(0, 24);
            if (!response.IsSuccessStatusCode)
                return new CreditLineProvisionResult(creditLineId, accountId, institutionId, limit, currency, false, DateTime.UtcNow);
            return new CreditLineProvisionResult(creditLineId, accountId, institutionId, limit, currency, true, DateTime.UtcNow);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Credit line provisioning failed for {AccountId}", accountId);
            return new CreditLineProvisionResult(string.Empty, accountId, institutionId, limit, currency, false, DateTime.UtcNow);
        }
    }

    public async Task<CreditLineUtilizationResult> GetCreditLineUtilizationAsync(string accountId, CancellationToken ct = default)
    {
        _logger.LogInformation("Getting credit line utilization for account={AccountId}", accountId);
        var client = _httpClientFactory.CreateClient("korenet-accounts");
        try
        {
            var response = await client.GetAsync($"/api/credit-lines/{accountId}/utilization", ct);
            if (!response.IsSuccessStatusCode)
                return new CreditLineUtilizationResult(accountId, 0, 0, 0, 0, "UNKNOWN", DateTime.UtcNow);
            var result = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
            var limit = result.TryGetProperty("limit", out var l) ? l.GetDecimal() : 0m;
            var utilized = result.TryGetProperty("utilized", out var u) ? u.GetDecimal() : 0m;
            var available = limit - utilized;
            var pct = limit > 0 ? Math.Round((utilized / limit) * 100, 2) : 0m;
            return new CreditLineUtilizationResult(accountId, limit, utilized, available, pct, "ACTIVE", DateTime.UtcNow);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Credit line utilization check failed for {AccountId}", accountId);
            return new CreditLineUtilizationResult(accountId, 0, 0, 0, 0, "ERROR", DateTime.UtcNow);
        }
    }

    public async Task<CreditLineAdjustmentResult> AdjustCreditLineLimitAsync(string accountId, decimal newLimit, string actor, CancellationToken ct = default)
    {
        _logger.LogInformation("Adjusting credit line account={AccountId} newLimit={NewLimit} actor={Actor}", accountId, newLimit, actor);
        var client = _httpClientFactory.CreateClient("korenet-accounts");
        var auditId = $"CLAJ-{Guid.NewGuid():N}".Substring(0, 24);
        try
        {
            var response = await client.PostAsJsonAsync("/api/credit-lines/adjust",
                new { AccountId = accountId, NewLimit = newLimit, Actor = actor, AuditId = auditId }, ct);
            return new CreditLineAdjustmentResult(accountId, 0m, newLimit, actor, auditId, response.IsSuccessStatusCode, DateTime.UtcNow);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Credit line adjustment failed for {AccountId}", accountId);
            return new CreditLineAdjustmentResult(accountId, 0m, newLimit, actor, auditId, false, DateTime.UtcNow);
        }
    }

    public async Task<CreditLineSuspensionResult> SuspendCreditLineAsync(string accountId, string reason, string actor, CancellationToken ct = default)
    {
        _logger.LogInformation("Suspending credit line account={AccountId} reason={Reason} actor={Actor}", accountId, reason, actor);
        var client = _httpClientFactory.CreateClient("korenet-accounts");
        try
        {
            var response = await client.PostAsJsonAsync("/api/credit-lines/suspend",
                new { AccountId = accountId, Reason = reason, Actor = actor }, ct);
            return new CreditLineSuspensionResult(accountId, reason, actor, response.IsSuccessStatusCode, DateTime.UtcNow);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Credit line suspension failed for {AccountId}", accountId);
            return new CreditLineSuspensionResult(accountId, reason, actor, false, DateTime.UtcNow);
        }
    }

    public async Task<CreditLineReinstatementResult> ReinstateCreditLineAsync(string accountId, string actor, CancellationToken ct = default)
    {
        _logger.LogInformation("Reinstating credit line account={AccountId} actor={Actor}", accountId, actor);
        var client = _httpClientFactory.CreateClient("korenet-accounts");
        var auditId = $"CLRI-{Guid.NewGuid():N}".Substring(0, 24);
        try
        {
            var response = await client.PostAsJsonAsync("/api/credit-lines/reinstate",
                new { AccountId = accountId, Actor = actor, AuditId = auditId }, ct);
            return new CreditLineReinstatementResult(accountId, actor, response.IsSuccessStatusCode, auditId, DateTime.UtcNow);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Credit line reinstatement failed for {AccountId}", accountId);
            return new CreditLineReinstatementResult(accountId, actor, false, string.Empty, DateTime.UtcNow);
        }
    }

    public async Task<GlobalCreditLineOrchestrationResult> ReconcileAllCreditLinesAsync(CancellationToken ct = default)
    {
        _logger.LogInformation("Reconciling all credit lines across {Count} services", CreditLineServiceEndpoints.Count);
        var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);
        int reconciled = 0;
        int suspended = 0;

        var tasks = CreditLineServiceEndpoints.Select(async kvp =>
        {
            await semaphore.WaitAsync(ct);
            try
            {
                var client = _httpClientFactory.CreateClient(kvp.Key);
                var response = await client.PostAsJsonAsync($"{kvp.Value}/internal/credit-lines/reconcile-all",
                    new { Timestamp = DateTime.UtcNow }, ct);
                if (response.IsSuccessStatusCode)
                {
                    Interlocked.Increment(ref reconciled);
                    var result = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
                    if (result.TryGetProperty("suspendedLines", out var s))
                        Interlocked.Add(ref suspended, s.GetInt32());
                }
            }
            catch { }
            finally { semaphore.Release(); }
        });

        await Task.WhenAll(tasks);
        return new GlobalCreditLineOrchestrationResult(0, reconciled, suspended, 0m, "ZAR", DateTime.UtcNow);
    }
}

#endregion
