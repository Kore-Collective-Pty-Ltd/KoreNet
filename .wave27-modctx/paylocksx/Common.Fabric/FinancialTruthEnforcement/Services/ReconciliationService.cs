// ReconciliationService.cs
// Version 7.7.7 - Survivable Financial Operating System
// Phase 2: Financial Truth Enforcement - Reconciliation
// Invariant: No money exists unless it is survivable, settled, posted, reconciled, and legally owned

using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Common.Fabric.FinancialTruthEnforcement.Interfaces;
using Common.Fabric.FinancialTruthEnforcement.Models;
using Common.Fabric.Audit;
using System.Security.Cryptography;

namespace Common.Fabric.FinancialTruthEnforcement.Services;

public class ReconciliationService : IReconciliationService
{
    private readonly ILogger<ReconciliationService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly HttpClient _httpClient;
    private readonly IConfiguration _configuration;
    private const string VERSION = "7.7.7";

    private static readonly JsonSerializerOptions CaseInsensitiveJson = new() { PropertyNameCaseInsensitive = true };

    public ReconciliationService(
        ILogger<ReconciliationService> logger,
        IAuditTrail auditTrail,
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _httpClient = httpClientFactory.CreateClient("FabricGateway");
        _configuration = configuration;
    }

    private string FabricEndpoint => _configuration["FabricData:Endpoint"]
        ?? Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT")
        ?? "https://api.korenet.cloud/api/v1/fabric";

    private void AddLickHeaders(HttpRequestMessage request, string body)
    {
        var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
        if (string.IsNullOrEmpty(lickKey)) return;
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
        var canonical = body + "\n" + timestamp;
        using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(lickKey));
        var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(canonical));
        var signature = BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();
        request.Headers.Add("x-lick-ts", timestamp);
        request.Headers.Add("x-lick-sig", signature);
    }

    public async Task<ReconciliationResult> ReconcileAsync(string sourceId, string targetId, ReconciliationRule rule, CancellationToken ct = default)
    {
        var reconciliationId = Guid.NewGuid().ToString("N")[..16].ToUpperInvariant();
        var startTime = DateTime.UtcNow;
        _logger.LogInformation("[{ReconciliationId}] Starting reconciliation: Source={Source}, Target={Target}, Rule={Rule}",
            reconciliationId, sourceId, targetId, rule.RuleName);

        var result = new ReconciliationResult
        {
            ReconciliationId = reconciliationId,
            ReconciliationType = rule.RuleName,
            PerformedBy = "SYSTEM"
        };

        try
        {
            var sourceBalance = await GetSourceBalanceAsync(sourceId, ct);
            var targetBalance = await GetTargetBalanceAsync(targetId, ct);

            result.ExpectedBalance = sourceBalance;
            result.ActualBalance = targetBalance;
            result.Difference = sourceBalance - targetBalance;

            var sourceItems = await GetSourceItemsAsync(sourceId, ct);
            var targetItems = await GetTargetItemsAsync(targetId, ct);

            result.TotalItems = sourceItems.Count;

            foreach (var sourceItem in sourceItems)
            {
                var matchingTarget = targetItems.FirstOrDefault(t =>
                    t.Reference == sourceItem.Reference &&
                    Math.Abs(t.Amount - sourceItem.Amount) <= rule.Tolerance);

                if (matchingTarget != null)
                {
                    result.MatchedItems++;
                    targetItems.Remove(matchingTarget);
                }
                else
                {
                    result.UnmatchedItems++;
                    var breakItem = new ReconciliationBreak
                    {
                        BreakId = Guid.NewGuid().ToString("N")[..8].ToUpperInvariant(),
                        BreakType = "SOURCE_UNMATCHED",
                        Description = $"Source item {sourceItem.Reference} not found in target",
                        Amount = sourceItem.Amount,
                        SourceReference = sourceItem.Reference,
                        TargetReference = string.Empty,
                        DetectedAt = DateTime.UtcNow,
                        IsResolved = false
                    };
                    result.Breaks.Add(breakItem);
                }
            }

            foreach (var unmatchedTarget in targetItems)
            {
                result.UnmatchedItems++;
                var breakItem = new ReconciliationBreak
                {
                    BreakId = Guid.NewGuid().ToString("N")[..8].ToUpperInvariant(),
                    BreakType = "TARGET_UNMATCHED",
                    Description = $"Target item {unmatchedTarget.Reference} not found in source",
                    Amount = unmatchedTarget.Amount,
                    SourceReference = string.Empty,
                    TargetReference = unmatchedTarget.Reference,
                    DetectedAt = DateTime.UtcNow,
                    IsResolved = false
                };
                result.Breaks.Add(breakItem);
            }

            // Persist all breaks via Fabric API
            if (result.Breaks.Count > 0)
            {
                try
                {
                    var breaksPayload = JsonSerializer.Serialize(new
                    {
                        reconciliationId,
                        breaks = result.Breaks
                    });
                    using var breaksRequest = new HttpRequestMessage(HttpMethod.Post,
                        $"{FabricEndpoint}/reconciliation/breaks");
                    breaksRequest.Content = new StringContent(breaksPayload, Encoding.UTF8, "application/json");
                    AddLickHeaders(breaksRequest, breaksPayload);
                    using var breaksResp = await _httpClient.SendAsync(breaksRequest, ct);
                    if (!breaksResp.IsSuccessStatusCode)
                        _logger.LogWarning("[{ReconciliationId}] Break persistence returned {StatusCode}", reconciliationId, breaksResp.StatusCode);
                }
                catch (Exception bex)
                {
                    _logger.LogWarning(bex, "[{ReconciliationId}] Failed to persist reconciliation breaks", reconciliationId);
                }
            }

            // Guard against vacuous match: if no data was retrieved (all APIs failed),
            // do not report Matched — flag as Disputed to prevent false-positive reconciliation
            if (result.TotalItems == 0 && result.ExpectedBalance == 0m && result.ActualBalance == 0m)
            {
                _logger.LogWarning("[{ReconciliationId}] No data retrieved from source/target — marking as Disputed (possible API outage)", reconciliationId);
                result.Status = ReconciliationStatus.Disputed;
            }
            else
            {
                result.Status = result.UnmatchedItems == 0 && Math.Abs(result.Difference) <= rule.Tolerance
                    ? ReconciliationStatus.Matched
                    : result.MatchedItems > 0
                        ? ReconciliationStatus.PartialMatch
                        : ReconciliationStatus.Unmatched;
            }

            result.Duration = DateTime.UtcNow - startTime;

            await _auditTrail.LogAsync($"[{reconciliationId}] Reconciliation completed: Status={result.Status}, Matched={result.MatchedItems}/{result.TotalItems}, Breaks={result.Breaks.Count}",
                new { reconciliationId, sourceId, targetId, result.Status, result.MatchedItems, result.TotalItems, result.Breaks.Count });

            _logger.LogInformation("[{ReconciliationId}] Reconciliation completed: Status={Status}, Matched={Matched}/{Total}",
                reconciliationId, result.Status, result.MatchedItems, result.TotalItems);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[{ReconciliationId}] Reconciliation failed", reconciliationId);
            result.Status = ReconciliationStatus.Disputed;
        }

        return result;
    }

    public async Task<ReconciliationResult> RunFullReconciliationAsync(CancellationToken ct = default)
    {
        var reconciliationId = Guid.NewGuid().ToString("N")[..16].ToUpperInvariant();
        var startTime = DateTime.UtcNow;
        _logger.LogInformation("[{ReconciliationId}] Starting full system reconciliation", reconciliationId);

        var result = new ReconciliationResult
        {
            ReconciliationId = reconciliationId,
            ReconciliationType = "FULL_SYSTEM_RECONCILIATION",
            PerformedBy = "SYSTEM"
        };

        try
        {
            var reconciliationTasks = new List<Task<ReconciliationResult>>
            {
                ReconcileAsync("GL-ASSETS", "SUBLEDGER-ASSETS", new ReconciliationRule { RuleId = "GL-SL-ASSETS", RuleName = "GL to SubLedger Assets", Tolerance = 0.01m }, ct),
                ReconcileAsync("GL-LIABILITIES", "SUBLEDGER-LIABILITIES", new ReconciliationRule { RuleId = "GL-SL-LIAB", RuleName = "GL to SubLedger Liabilities", Tolerance = 0.01m }, ct),
                ReconcileAsync("NOSTRO-INTERNAL", "NOSTRO-EXTERNAL", new ReconciliationRule { RuleId = "NOSTRO-RECON", RuleName = "Nostro Reconciliation", Tolerance = 0.01m }, ct),
                ReconcileAsync("CLIENT-LEDGER", "CLIENT-STATEMENTS", new ReconciliationRule { RuleId = "CLIENT-RECON", RuleName = "Client Reconciliation", Tolerance = 0.01m }, ct),
                ReconcileAsync("SETTLEMENT-PENDING", "SETTLEMENT-CONFIRMED", new ReconciliationRule { RuleId = "SETTLE-RECON", RuleName = "Settlement Reconciliation", Tolerance = 0.01m }, ct)
            };

            var subResults = await Task.WhenAll(reconciliationTasks);

            foreach (var subResult in subResults)
            {
                result.TotalItems += subResult.TotalItems;
                result.MatchedItems += subResult.MatchedItems;
                result.UnmatchedItems += subResult.UnmatchedItems;
                result.Breaks.AddRange(subResult.Breaks);
                result.ExpectedBalance += subResult.ExpectedBalance;
                result.ActualBalance += subResult.ActualBalance;
            }

            result.Difference = result.ExpectedBalance - result.ActualBalance;

            // If any sub-reconciliation returned Disputed (e.g., API outage / no data),
            // the aggregate must also be Disputed to prevent false-positive Matched
            if (subResults.Any(r => r.Status == ReconciliationStatus.Disputed))
            {
                _logger.LogWarning("[{ReconciliationId}] One or more sub-reconciliations returned Disputed — marking full reconciliation as Disputed", reconciliationId);
                result.Status = ReconciliationStatus.Disputed;
            }
            else
            {
                result.Status = result.UnmatchedItems == 0
                    ? ReconciliationStatus.Matched
                    : result.MatchedItems > result.UnmatchedItems
                        ? ReconciliationStatus.PartialMatch
                        : ReconciliationStatus.Unmatched;
            }

            result.Duration = DateTime.UtcNow - startTime;

            await _auditTrail.LogAsync($"[{reconciliationId}] Full reconciliation completed: Status={result.Status}, Matched={result.MatchedItems}/{result.TotalItems}",
                new { reconciliationId, result.Status, result.MatchedItems, result.TotalItems, result.Breaks.Count, result.Duration.TotalSeconds });

            _logger.LogInformation("[{ReconciliationId}] Full reconciliation completed in {Duration}s: Status={Status}",
                reconciliationId, result.Duration.TotalSeconds, result.Status);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[{ReconciliationId}] Full reconciliation failed", reconciliationId);
            result.Status = ReconciliationStatus.Disputed;
        }

        return result;
    }

    public async Task<List<ReconciliationBreak>> GetOpenBreaksAsync(CancellationToken ct = default)
    {
        try
        {
            using var request = new HttpRequestMessage(HttpMethod.Get,
                $"{FabricEndpoint}/reconciliation/breaks/open");
            AddLickHeaders(request, "open-breaks");

            using var response = await _httpClient.SendAsync(request, ct);
            if (response.IsSuccessStatusCode)
            {
                var content = await response.Content.ReadAsStringAsync(ct);
                return JsonSerializer.Deserialize<List<ReconciliationBreak>>(content, CaseInsensitiveJson)
                    ?? new List<ReconciliationBreak>();
            }

            _logger.LogWarning("GetOpenBreaks returned {StatusCode}", response.StatusCode);
            return new List<ReconciliationBreak>();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get open reconciliation breaks");
            return new List<ReconciliationBreak>();
        }
    }

    public async Task<bool> ResolveBreakAsync(string breakId, string resolution, CancellationToken ct = default)
    {
        try
        {
            var payload = JsonSerializer.Serialize(new
            {
                breakId,
                resolution,
                resolvedAt = DateTime.UtcNow
            });

            using var request = new HttpRequestMessage(HttpMethod.Post,
                $"{FabricEndpoint}/reconciliation/breaks/resolve");
            request.Content = new StringContent(payload, Encoding.UTF8, "application/json");
            AddLickHeaders(request, payload);

            using var response = await _httpClient.SendAsync(request, ct);

            if (response.IsSuccessStatusCode)
            {
                await _auditTrail.LogAsync($"Break {breakId} resolved: {resolution}",
                    new { breakId, resolution, resolvedAt = DateTime.UtcNow });
                _logger.LogInformation("Break {BreakId} resolved: {Resolution}", breakId, resolution);
                return true;
            }

            if (response.StatusCode == System.Net.HttpStatusCode.NotFound)
            {
                _logger.LogWarning("Break {BreakId} not found", breakId);
                return false;
            }

            _logger.LogWarning("ResolveBreak returned {StatusCode} for {BreakId}", response.StatusCode, breakId);
            return false;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to resolve break {BreakId}", breakId);
            return false;
        }
    }

    public async Task<ReconciliationTruthStatus> GetReconciliationTruthStatusAsync(CancellationToken ct = default)
    {
        try
        {
            using var request = new HttpRequestMessage(HttpMethod.Get,
                $"{FabricEndpoint}/reconciliation/truth-status");
            AddLickHeaders(request, "truth-status");

            using var response = await _httpClient.SendAsync(request, ct);
            if (response.IsSuccessStatusCode)
            {
                var content = await response.Content.ReadAsStringAsync(ct);
                var status = JsonSerializer.Deserialize<ReconciliationTruthStatus>(content, CaseInsensitiveJson);
                if (status != null)
                {
                    var openBreaks = await GetOpenBreaksAsync(ct);
                    status.OpenBreaks = openBreaks.Count;
                    status.OpenBreakAmount = openBreaks.Sum(b => b.Amount);
                    return status;
                }

                _logger.LogWarning("GetReconciliationTruthStatus returned 200 but deserialized to null");
            }
            else
            {
                _logger.LogWarning("GetReconciliationTruthStatus returned {StatusCode}", response.StatusCode);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get reconciliation truth status");
        }

        var fallbackBreaks = await GetOpenBreaksAsync(ct);
        return new ReconciliationTruthStatus
        {
            OpenBreaks = fallbackBreaks.Count,
            OpenBreakAmount = fallbackBreaks.Sum(b => b.Amount)
        };
    }

    #region Private Helper Methods

    private async Task<decimal> GetSourceBalanceAsync(string sourceId, CancellationToken ct)
    {
        try
        {
            using var request = new HttpRequestMessage(HttpMethod.Get,
                $"{FabricEndpoint}/ledger/balance?ledgerId={Uri.EscapeDataString(sourceId)}");
            AddLickHeaders(request, sourceId);

            using var response = await _httpClient.SendAsync(request, ct);
            if (response.IsSuccessStatusCode)
            {
                var content = await response.Content.ReadAsStringAsync(ct);
                var result = JsonSerializer.Deserialize<JsonElement>(content, CaseInsensitiveJson);
                return result.TryGetProperty("balance", out var b) ? b.GetDecimal() : 0m;
            }

            _logger.LogWarning("GetSourceBalance returned {StatusCode} for {SourceId}", response.StatusCode, sourceId);
            return 0m;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get source balance for {SourceId}", sourceId);
            return 0m;
        }
    }

    private async Task<decimal> GetTargetBalanceAsync(string targetId, CancellationToken ct)
    {
        try
        {
            using var request = new HttpRequestMessage(HttpMethod.Get,
                $"{FabricEndpoint}/ledger/balance?ledgerId={Uri.EscapeDataString(targetId)}");
            AddLickHeaders(request, targetId);

            using var response = await _httpClient.SendAsync(request, ct);
            if (response.IsSuccessStatusCode)
            {
                var content = await response.Content.ReadAsStringAsync(ct);
                var result = JsonSerializer.Deserialize<JsonElement>(content, CaseInsensitiveJson);
                return result.TryGetProperty("balance", out var b) ? b.GetDecimal() : 0m;
            }

            _logger.LogWarning("GetTargetBalance returned {StatusCode} for {TargetId}", response.StatusCode, targetId);
            return 0m;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get target balance for {TargetId}", targetId);
            return 0m;
        }
    }

    private async Task<List<ReconciliationItem>> GetSourceItemsAsync(string sourceId, CancellationToken ct)
    {
        try
        {
            using var request = new HttpRequestMessage(HttpMethod.Get,
                $"{FabricEndpoint}/ledger/items?ledgerId={Uri.EscapeDataString(sourceId)}");
            AddLickHeaders(request, sourceId);

            using var response = await _httpClient.SendAsync(request, ct);
            if (response.IsSuccessStatusCode)
            {
                var content = await response.Content.ReadAsStringAsync(ct);
                return JsonSerializer.Deserialize<List<ReconciliationItem>>(content, CaseInsensitiveJson)
                    ?? new List<ReconciliationItem>();
            }

            _logger.LogWarning("GetSourceItems returned {StatusCode} for {SourceId}", response.StatusCode, sourceId);
            return new List<ReconciliationItem>();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get source items for {SourceId}", sourceId);
            return new List<ReconciliationItem>();
        }
    }

    private async Task<List<ReconciliationItem>> GetTargetItemsAsync(string targetId, CancellationToken ct)
    {
        try
        {
            using var request = new HttpRequestMessage(HttpMethod.Get,
                $"{FabricEndpoint}/ledger/items?ledgerId={Uri.EscapeDataString(targetId)}");
            AddLickHeaders(request, targetId);

            using var response = await _httpClient.SendAsync(request, ct);
            if (response.IsSuccessStatusCode)
            {
                var content = await response.Content.ReadAsStringAsync(ct);
                return JsonSerializer.Deserialize<List<ReconciliationItem>>(content, CaseInsensitiveJson)
                    ?? new List<ReconciliationItem>();
            }

            _logger.LogWarning("GetTargetItems returned {StatusCode} for {TargetId}", response.StatusCode, targetId);
            return new List<ReconciliationItem>();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get target items for {TargetId}", targetId);
            return new List<ReconciliationItem>();
        }
    }

    private class ReconciliationItem
    {
        public string Reference { get; set; } = string.Empty;
        public decimal Amount { get; set; }
    }

    #endregion
}
