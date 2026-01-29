using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using StackExchange.Redis;
using KoreNet.JPM.VisibilityGodMode.Models;

namespace KoreNet.JPM.VisibilityGodMode.Services
{
    public interface IVisibilityGodModeService
    {
        Task<VisibilityResult> GetTransactionVisibilityAsync(string transactionId, CancellationToken ct = default);
        Task<VisibilityResult> SetVisibilityLevelAsync(string transactionId, VisibilityLevel level, CancellationToken ct = default);
        Task<VisibilitySearchResult> SearchTransactionsAsync(VisibilitySearchQuery query, CancellationToken ct = default);
        Task<VisibilityTimelineResult> GetTransactionTimelineAsync(string transactionId, CancellationToken ct = default);
        Task<VisibilityAggregateResult> GetAggregateVisibilityAsync(AggregateQuery query, CancellationToken ct = default);
        Task<VisibilityExportResult> ExportVisibilityDataAsync(ExportRequest request, CancellationToken ct = default);
    }

    public class VisibilityGodModeService : IVisibilityGodModeService
    {
        private readonly ILogger<VisibilityGodModeService> _logger;
        private readonly IConnectionMultiplexer _redis;
        private readonly IAPOVisibilityService _apoService;
        private readonly IDeepTraceService _traceService;

        public VisibilityGodModeService(
            ILogger<VisibilityGodModeService> logger,
            IConnectionMultiplexer redis,
            IAPOVisibilityService apoService,
            IDeepTraceService traceService)
        {
            _logger = logger;
            _redis = redis;
            _apoService = apoService;
            _traceService = traceService;
        }

        public async Task<VisibilityResult> GetTransactionVisibilityAsync(string transactionId, CancellationToken ct = default)
        {
            _logger.LogInformation("Getting visibility for transaction {TransactionId}", transactionId);

            try
            {
                var db = _redis.GetDatabase();
                var visibilityKey = $"visibility:transaction:{transactionId}";
                var visibilityJson = await db.StringGetAsync(visibilityKey);

                TransactionVisibility visibility;
                if (visibilityJson.HasValue)
                {
                    visibility = JsonSerializer.Deserialize<TransactionVisibility>(visibilityJson!) ?? new TransactionVisibility();
                }
                else
                {
                    visibility = await BuildTransactionVisibilityAsync(transactionId, ct);
                    await db.StringSetAsync(visibilityKey, JsonSerializer.Serialize(visibility), TimeSpan.FromMinutes(5));
                }

                var apoState = await _apoService.GetAPOStateAsync(transactionId, ct);
                var traces = await _traceService.GetAllTracesAsync(transactionId, ct);

                visibility.APOState = apoState.CurrentState;
                visibility.Traces = traces;

                return new VisibilityResult
                {
                    Success = true,
                    TransactionId = transactionId,
                    Visibility = visibility
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get visibility for {TransactionId}", transactionId);
                return new VisibilityResult
                {
                    Success = false,
                    TransactionId = transactionId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<VisibilityResult> SetVisibilityLevelAsync(string transactionId, VisibilityLevel level, CancellationToken ct = default)
        {
            _logger.LogInformation("Setting visibility level for {TransactionId} to {Level}", transactionId, level);

            try
            {
                var db = _redis.GetDatabase();
                var visibilityKey = $"visibility:transaction:{transactionId}";
                var visibilityJson = await db.StringGetAsync(visibilityKey);

                var visibility = visibilityJson.HasValue
                    ? JsonSerializer.Deserialize<TransactionVisibility>(visibilityJson!) ?? new TransactionVisibility()
                    : new TransactionVisibility { TransactionId = transactionId };

                visibility.Level = level;
                visibility.LastUpdated = DateTime.UtcNow;
                visibility.ViewableBy = GetViewersForLevel(level);

                await db.StringSetAsync(visibilityKey, JsonSerializer.Serialize(visibility));

                var channel = db.Multiplexer.GetSubscriber();
                await channel.PublishAsync("visibility:updated", JsonSerializer.Serialize(new
                {
                    transactionId,
                    level = level.ToString(),
                    timestamp = DateTime.UtcNow
                }));

                return new VisibilityResult
                {
                    Success = true,
                    TransactionId = transactionId,
                    Visibility = visibility
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to set visibility level for {TransactionId}", transactionId);
                return new VisibilityResult
                {
                    Success = false,
                    TransactionId = transactionId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<VisibilitySearchResult> SearchTransactionsAsync(VisibilitySearchQuery query, CancellationToken ct = default)
        {
            _logger.LogInformation("Searching transactions with query: {Query}", JsonSerializer.Serialize(query));

            try
            {
                var db = _redis.GetDatabase();
                var results = new List<TransactionVisibility>();

                var keys = await GetTransactionKeysAsync(query, ct);
                foreach (var key in keys.Take(query.Limit ?? 100))
                {
                    var visibilityJson = await db.StringGetAsync(key);
                    if (visibilityJson.HasValue)
                    {
                        var visibility = JsonSerializer.Deserialize<TransactionVisibility>(visibilityJson!);
                        if (visibility != null && MatchesQuery(visibility, query))
                        {
                            results.Add(visibility);
                        }
                    }
                }

                return new VisibilitySearchResult
                {
                    Success = true,
                    Results = results,
                    TotalCount = results.Count,
                    Query = query
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to search transactions");
                return new VisibilitySearchResult
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<VisibilityTimelineResult> GetTransactionTimelineAsync(string transactionId, CancellationToken ct = default)
        {
            _logger.LogInformation("Getting timeline for transaction {TransactionId}", transactionId);

            try
            {
                var db = _redis.GetDatabase();
                var events = new List<TimelineEvent>();

                var eventKeys = await db.ListRangeAsync($"visibility:timeline:{transactionId}");
                foreach (var eventKey in eventKeys)
                {
                    var eventJson = await db.StringGetAsync($"visibility:event:{eventKey}");
                    if (eventJson.HasValue)
                    {
                        var evt = JsonSerializer.Deserialize<TimelineEvent>(eventJson!);
                        if (evt != null)
                        {
                            events.Add(evt);
                        }
                    }
                }

                events = events.OrderBy(e => e.Timestamp).ToList();

                return new VisibilityTimelineResult
                {
                    Success = true,
                    TransactionId = transactionId,
                    Events = events,
                    StartTime = events.FirstOrDefault()?.Timestamp ?? DateTime.UtcNow,
                    EndTime = events.LastOrDefault()?.Timestamp ?? DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get timeline for {TransactionId}", transactionId);
                return new VisibilityTimelineResult
                {
                    Success = false,
                    TransactionId = transactionId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<VisibilityAggregateResult> GetAggregateVisibilityAsync(AggregateQuery query, CancellationToken ct = default)
        {
            _logger.LogInformation("Getting aggregate visibility for period {From} to {To}", query.FromDate, query.ToDate);

            try
            {
                var searchResult = await SearchTransactionsAsync(new VisibilitySearchQuery
                {
                    FromDate = query.FromDate,
                    ToDate = query.ToDate,
                    Limit = 10000
                }, ct);

                var transactions = searchResult.Results ?? new List<TransactionVisibility>();

                var aggregate = new VisibilityAggregate
                {
                    TotalTransactions = transactions.Count,
                    ByLevel = transactions.GroupBy(t => t.Level)
                        .ToDictionary(g => g.Key, g => g.Count()),
                    ByAPOState = transactions.GroupBy(t => t.APOState)
                        .ToDictionary(g => g.Key, g => g.Count()),
                    TotalVolume = transactions.Sum(t => t.Amount),
                    AverageProcessingTime = transactions.Any() 
                        ? TimeSpan.FromMilliseconds(transactions.Average(t => t.ProcessingTime.TotalMilliseconds))
                        : TimeSpan.Zero,
                    GeneratedAt = DateTime.UtcNow
                };

                return new VisibilityAggregateResult
                {
                    Success = true,
                    Aggregate = aggregate,
                    Query = query
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get aggregate visibility");
                return new VisibilityAggregateResult
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<VisibilityExportResult> ExportVisibilityDataAsync(ExportRequest request, CancellationToken ct = default)
        {
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var exportId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            _logger.LogInformation("Exporting visibility data {ExportId}", exportId);

            try
            {
                var searchResult = await SearchTransactionsAsync(new VisibilitySearchQuery
                {
                    FromDate = request.FromDate,
                    ToDate = request.ToDate,
                    AccountId = request.AccountId,
                    Limit = request.MaxRecords ?? 10000
                }, ct);

                var exportData = new VisibilityExport
                {
                    ExportId = exportId,
                    Format = request.Format,
                    RecordCount = searchResult.Results?.Count ?? 0,
                    Data = searchResult.Results,
                    GeneratedAt = DateTime.UtcNow,
                    ExpiresAt = DateTime.UtcNow.AddHours(24)
                };

                var db = _redis.GetDatabase();
                await db.StringSetAsync(
                    $"visibility:export:{exportId}",
                    JsonSerializer.Serialize(exportData),
                    TimeSpan.FromHours(24));

                return new VisibilityExportResult
                {
                    Success = true,
                    ExportId = exportId,
                    RecordCount = exportData.RecordCount,
                    DownloadUrl = $"https://omniview.korenet.cloud/exports/{exportId}"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to export visibility data {ExportId}", exportId);
                return new VisibilityExportResult
                {
                    Success = false,
                    ExportId = exportId,
                    ErrorMessage = ex.Message
                };
            }
        }

        private async Task<TransactionVisibility> BuildTransactionVisibilityAsync(string transactionId, CancellationToken ct)
        {
            var endpoint = Environment.GetEnvironmentVariable("VISIBILITY_SERVICE_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/visibility";
            using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
            var response = await httpClient.GetAsync($"{endpoint}/transactions/{transactionId}/visibility", ct);
            response.EnsureSuccessStatusCode();
            var visibility = await response.Content.ReadFromJsonAsync<TransactionVisibility>(cancellationToken: ct);
            return visibility ?? new TransactionVisibility { TransactionId = transactionId, CreatedAt = DateTime.UtcNow };
        }

        private List<string> GetViewersForLevel(VisibilityLevel level)
        {
            return level switch
            {
                VisibilityLevel.None => new List<string>(),
                VisibilityLevel.Limited => new List<string> { "Sovereign" },
                VisibilityLevel.Standard => new List<string> { "Sovereign", "Regulator" },
                VisibilityLevel.Full => new List<string> { "Sovereign", "Regulator", "BankOfficer", "Compliance" },
                VisibilityLevel.GodMode => new List<string> { "Sovereign", "Regulator", "BankOfficer", "Compliance", "Auditor", "System" },
                _ => new List<string>()
            };
        }

        private async Task<List<string>> GetTransactionKeysAsync(VisibilitySearchQuery query, CancellationToken ct)
        {
            var endpoint = Environment.GetEnvironmentVariable("VISIBILITY_SERVICE_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/visibility";
            using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
            var queryParams = $"?fromDate={query.FromDate:o}&toDate={query.ToDate:o}&limit={query.Limit ?? 100}";
            var response = await httpClient.GetAsync($"{endpoint}/transactions/keys{queryParams}", ct);
            response.EnsureSuccessStatusCode();
            var keys = await response.Content.ReadFromJsonAsync<List<string>>(cancellationToken: ct);
            return keys ?? new List<string>();
        }

        private bool MatchesQuery(TransactionVisibility visibility, VisibilitySearchQuery query)
        {
            if (query.FromDate.HasValue && visibility.CreatedAt < query.FromDate.Value) return false;
            if (query.ToDate.HasValue && visibility.CreatedAt > query.ToDate.Value) return false;
            if (query.Level.HasValue && visibility.Level != query.Level.Value) return false;
            if (query.APOState.HasValue && visibility.APOState != query.APOState.Value) return false;
            return true;
        }
    }
}
