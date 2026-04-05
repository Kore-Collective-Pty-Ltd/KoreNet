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

public interface IGlobalTreasuryOrchestrator
{
    Task<TreasuryPositionResult> GetTreasuryPositionAsync(string currency, CancellationToken ct = default);
    Task<TreasuryAllocationResult> AllocateTreasuryFundsAsync(string destinationId, decimal amount, string currency, string purpose, CancellationToken ct = default);
    Task<TreasuryReserveResult> SetTreasuryReserveAsync(string currency, decimal reserveAmount, string actor, CancellationToken ct = default);
    Task<TreasuryReconciliationResult> ReconcileTreasuryAsync(DateTimeOffset valueDate, CancellationToken ct = default);
    Task<TreasurySovereigntyResult> AssertTreasurySovereigntyAsync(string actor, CancellationToken ct = default);
    Task<GlobalTreasuryOrchestrationResult> ExecuteFullTreasuryOrchestrationAsync(CancellationToken ct = default);
}

#endregion

#region Implementation

public record TreasuryPositionResult(string Currency, decimal TotalAssets, decimal TotalLiabilities, decimal NetPosition, decimal ReserveBalance, DateTime Timestamp);
public record TreasuryAllocationResult(string DestinationId, decimal Amount, string Currency, string Purpose, bool Allocated, string AllocationId, DateTime Timestamp);
public record TreasuryReserveResult(string Currency, decimal ReserveAmount, string Actor, bool Set, string AuditId, DateTime Timestamp);
public record TreasuryReconciliationResult(int InstrumentsReconciled, int Discrepancies, decimal TotalValue, bool Balanced, DateTimeOffset ValueDate, DateTime Timestamp);
public record TreasurySovereigntyResult(string SovereigntyId, string Actor, bool Asserted, string[] SignatoryAcknowledgements, DateTime Timestamp);
public record GlobalTreasuryOrchestrationResult(string OrchestrationId, int PositionsFetched, int AllocationsProcessed, bool SovereigntyAsserted, bool Success, DateTime CompletedAt);

public class GlobalTreasuryOrchestrator : IGlobalTreasuryOrchestrator
{
    private readonly ILogger<GlobalTreasuryOrchestrator> _logger;
    private readonly HttpClient _httpClient;
    private const int PARALLEL_CONCURRENCY = 50;
    private const string VERSION = "7.7.8";

    private static readonly string[] SupportedCurrencies = { "ZAR", "USD", "EUR", "GBP", "JPY", "CHF", "AUD", "BTC", "ETH" };

    private static readonly string[] FourSignatories =
    {
        "Bryan Wayne Maiden", "Governor", "Kore Society", "General Benjii"
    };

    private static readonly Dictionary<string, string> TreasuryServiceEndpoints = new()
    {
        { "treasury", "http://korenet-treasury.default.svc.cluster.local" },
        { "treasury-module", "http://korenet-treasury-module.default.svc.cluster.local" },
        { "korevault-master", "http://korenet-korevault-master.default.svc.cluster.local" },
        { "korevault-ledger", "http://korenet-korevault-ledger.default.svc.cluster.local" },
        { "koresettlement", "http://korenet-koresettlement.default.svc.cluster.local" },
        { "masterledger", "http://korenet-masterledger.default.svc.cluster.local" }
    };

    public GlobalTreasuryOrchestrator(ILogger<GlobalTreasuryOrchestrator> logger, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _httpClient = httpClientFactory.CreateClient("GlobalTreasuryOrchestrator");
        _logger.LogInformation("[GlobalTreasuryOrchestrator] v{Version} initialized — {Currencies} currencies, {Signatories} signatories",
            VERSION, SupportedCurrencies.Length, FourSignatories.Length);
    }

    public async Task<TreasuryPositionResult> GetTreasuryPositionAsync(string currency, CancellationToken ct = default)
    {
        _logger.LogInformation("[GlobalTreasuryOrchestrator] GET POSITION currency={Currency}", currency);
        try
        {
            var response = await _httpClient.GetAsync(
                $"http://korenet-treasury.default.svc.cluster.local/api/treasury/position/{currency}", ct);
            if (!response.IsSuccessStatusCode)
                return new TreasuryPositionResult(currency, 0m, 0m, 0m, 0m, DateTime.UtcNow);
            var result = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
            var assets = result.TryGetProperty("totalAssets", out var a) ? a.GetDecimal() : 0m;
            var liabilities = result.TryGetProperty("totalLiabilities", out var l) ? l.GetDecimal() : 0m;
            var reserve = result.TryGetProperty("reserveBalance", out var r) ? r.GetDecimal() : 0m;
            return new TreasuryPositionResult(currency, assets, liabilities, assets - liabilities, reserve, DateTime.UtcNow);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[GlobalTreasuryOrchestrator] GetTreasuryPosition failed currency={Currency}", currency);
            return new TreasuryPositionResult(currency, 0m, 0m, 0m, 0m, DateTime.UtcNow);
        }
    }

    public async Task<TreasuryAllocationResult> AllocateTreasuryFundsAsync(string destinationId, decimal amount, string currency, string purpose, CancellationToken ct = default)
    {
        var allocationId = $"TALLOC-{Guid.NewGuid():N}".Substring(0, 24);
        _logger.LogInformation("[GlobalTreasuryOrchestrator] ALLOCATE dest={DestinationId} amount={Amount} currency={Currency} purpose={Purpose}",
            destinationId, amount, currency, purpose);
        try
        {
            var response = await _httpClient.PostAsJsonAsync(
                "http://korenet-treasury.default.svc.cluster.local/api/treasury/allocate",
                new { DestinationId = destinationId, Amount = amount, Currency = currency, Purpose = purpose, AllocationId = allocationId }, ct);
            return new TreasuryAllocationResult(destinationId, amount, currency, purpose, response.IsSuccessStatusCode, allocationId, DateTime.UtcNow);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[GlobalTreasuryOrchestrator] AllocateTreasuryFunds failed dest={DestinationId}", destinationId);
            return new TreasuryAllocationResult(destinationId, amount, currency, purpose, false, string.Empty, DateTime.UtcNow);
        }
    }

    public async Task<TreasuryReserveResult> SetTreasuryReserveAsync(string currency, decimal reserveAmount, string actor, CancellationToken ct = default)
    {
        var auditId = $"TRES-{Guid.NewGuid():N}".Substring(0, 24);
        _logger.LogInformation("[GlobalTreasuryOrchestrator] SET RESERVE currency={Currency} amount={Amount} actor={Actor}", currency, reserveAmount, actor);
        try
        {
            var response = await _httpClient.PostAsJsonAsync(
                "http://korenet-treasury.default.svc.cluster.local/api/treasury/reserve",
                new { Currency = currency, ReserveAmount = reserveAmount, Actor = actor, AuditId = auditId }, ct);
            return new TreasuryReserveResult(currency, reserveAmount, actor, response.IsSuccessStatusCode, auditId, DateTime.UtcNow);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[GlobalTreasuryOrchestrator] SetTreasuryReserve failed currency={Currency}", currency);
            return new TreasuryReserveResult(currency, reserveAmount, actor, false, string.Empty, DateTime.UtcNow);
        }
    }

    public async Task<TreasuryReconciliationResult> ReconcileTreasuryAsync(DateTimeOffset valueDate, CancellationToken ct = default)
    {
        _logger.LogInformation("[GlobalTreasuryOrchestrator] RECONCILE valueDate={ValueDate}", valueDate);
        try
        {
            var response = await _httpClient.PostAsJsonAsync(
                "http://korenet-treasury.default.svc.cluster.local/api/treasury/reconcile",
                new { ValueDate = valueDate }, ct);
            if (!response.IsSuccessStatusCode)
                return new TreasuryReconciliationResult(0, 0, 0m, false, valueDate, DateTime.UtcNow);
            var result = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
            var instruments = result.TryGetProperty("instrumentsReconciled", out var i) ? i.GetInt32() : 0;
            var discrepancies = result.TryGetProperty("discrepancies", out var d) ? d.GetInt32() : 0;
            var total = result.TryGetProperty("totalValue", out var t) ? t.GetDecimal() : 0m;
            return new TreasuryReconciliationResult(instruments, discrepancies, total, discrepancies == 0, valueDate, DateTime.UtcNow);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[GlobalTreasuryOrchestrator] ReconcileTreasury failed valueDate={ValueDate}", valueDate);
            return new TreasuryReconciliationResult(0, 0, 0m, false, valueDate, DateTime.UtcNow);
        }
    }

    public async Task<TreasurySovereigntyResult> AssertTreasurySovereigntyAsync(string actor, CancellationToken ct = default)
    {
        var sovereigntyId = $"TSOV-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}".Substring(0, 32);
        _logger.LogInformation("[GlobalTreasuryOrchestrator] ASSERT SOVEREIGNTY sovereigntyId={SovereigntyId} actor={Actor}", sovereigntyId, actor);
        try
        {
            var response = await _httpClient.PostAsJsonAsync(
                "http://korenet-treasury.default.svc.cluster.local/api/treasury/sovereignty/assert",
                new { SovereigntyId = sovereigntyId, Actor = actor, Signatories = FourSignatories }, ct);
            return new TreasurySovereigntyResult(sovereigntyId, actor, response.IsSuccessStatusCode, FourSignatories, DateTime.UtcNow);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[GlobalTreasuryOrchestrator] AssertTreasurySovereignty failed actor={Actor}", actor);
            return new TreasurySovereigntyResult(sovereigntyId, actor, false, FourSignatories, DateTime.UtcNow);
        }
    }

    public async Task<GlobalTreasuryOrchestrationResult> ExecuteFullTreasuryOrchestrationAsync(CancellationToken ct = default)
    {
        var orchId = $"TRESORCH-{DateTime.UtcNow:yyyyMMddHHmmss}";
        _logger.LogInformation("[GlobalTreasuryOrchestrator] FULL ORCHESTRATION {OrchId}", orchId);
        var positions = new ConcurrentBag<TreasuryPositionResult>();
        var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);
        var tasks = SupportedCurrencies.Select(async currency =>
        {
            await semaphore.WaitAsync(ct);
            try { positions.Add(await GetTreasuryPositionAsync(currency, ct)); }
            finally { semaphore.Release(); }
        });
        await Task.WhenAll(tasks);
        await ReconcileTreasuryAsync(DateTimeOffset.UtcNow, ct);
        var sovereignty = await AssertTreasurySovereigntyAsync("GlobalTreasuryOrchestrator", ct);
        return new GlobalTreasuryOrchestrationResult(orchId, positions.Count, 0, sovereignty.Asserted, true, DateTime.UtcNow);
    }
}

#endregion
