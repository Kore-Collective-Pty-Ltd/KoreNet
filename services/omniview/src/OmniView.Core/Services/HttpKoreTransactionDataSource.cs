using System.Net.Http.Headers;
using System.Runtime.CompilerServices;
using System.Text.Json;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using OmniView.Core.Models;

namespace OmniView.Core.Services;

/// <summary>
/// HTTP-based implementation of IKoreTransactionDataSource.
/// Fetches transaction data from the KoreNet API (Fabric.Data service).
/// </summary>
public sealed class HttpKoreTransactionDataSource : IKoreTransactionDataSource
{
    private readonly HttpClient _httpClient;
    private readonly ILogger<HttpKoreTransactionDataSource>? _logger;
    private readonly string _baseUrl;
    private readonly string? _apiToken;
    private readonly JsonSerializerOptions _jsonOptions;

    public HttpKoreTransactionDataSource(
        HttpClient httpClient,
        IConfiguration configuration,
        ILogger<HttpKoreTransactionDataSource>? logger = null)
    {
        _httpClient = httpClient;
        _logger = logger;

        _baseUrl = Environment.GetEnvironmentVariable("KORENET_API_URL")
            ?? configuration.GetValue<string>("KoreNet:ApiUrl")
            ?? "https://api.korenet.cloud/api/v1";

        _apiToken = Environment.GetEnvironmentVariable("KORENET_API_TOKEN")
            ?? configuration.GetValue<string>("KoreNet:ApiToken");

        _jsonOptions = new JsonSerializerOptions
        {
            PropertyNameCaseInsensitive = true,
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase
        };

        _logger?.LogInformation("HttpKoreTransactionDataSource initialized for: {BaseUrl}", _baseUrl);
    }

    public async Task<KoreTransaction?> GetByIdAsync(Guid transactionId, CancellationToken ct = default)
    {
        try
        {
            using var request = CreateRequest(HttpMethod.Get, $"/transactions/{transactionId}");
            var response = await _httpClient.SendAsync(request, ct);

            if (!response.IsSuccessStatusCode)
            {
                if (response.StatusCode == System.Net.HttpStatusCode.NotFound)
                {
                    return null;
                }

                _logger?.LogWarning(
                    "Failed to fetch transaction {TransactionId}. Status: {StatusCode}",
                    transactionId, response.StatusCode);
                return null;
            }

            var json = await response.Content.ReadAsStringAsync(ct);
            return DeserializeTransaction(json);
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Error fetching transaction {TransactionId}", transactionId);
            return null;
        }
    }

    public async Task<IReadOnlyList<KoreTransaction>> GetByIdsAsync(IEnumerable<Guid> transactionIds, CancellationToken ct = default)
    {
        var results = new List<KoreTransaction>();
        var ids = transactionIds.ToList();

        if (ids.Count == 0)
        {
            return results.AsReadOnly();
        }

        try
        {
            // Try batch endpoint first
            var idsParam = string.Join(",", ids);
            using var request = CreateRequest(HttpMethod.Get, $"/transactions/batch?ids={idsParam}");
            var response = await _httpClient.SendAsync(request, ct);

            if (response.IsSuccessStatusCode)
            {
                var json = await response.Content.ReadAsStringAsync(ct);
                var transactions = DeserializeTransactions(json);
                if (transactions != null)
                {
                    return transactions;
                }
            }

            // Fallback to individual fetches
            _logger?.LogDebug("Batch endpoint not available, falling back to individual fetches");
            foreach (var id in ids)
            {
                var tx = await GetByIdAsync(id, ct);
                if (tx != null)
                {
                    results.Add(tx);
                }
            }
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Error fetching transactions by IDs");
        }

        return results.AsReadOnly();
    }

    public async Task<IReadOnlyList<KoreTransaction>> GetPageAsync(int skip, int take, CancellationToken ct = default)
    {
        try
        {
            using var request = CreateRequest(HttpMethod.Get, $"/transactions?skip={skip}&take={take}");
            var response = await _httpClient.SendAsync(request, ct);

            if (!response.IsSuccessStatusCode)
            {
                _logger?.LogWarning(
                    "Failed to fetch transactions page (skip={Skip}, take={Take}). Status: {StatusCode}",
                    skip, take, response.StatusCode);
                return Array.Empty<KoreTransaction>(); // Production: empty array return
            }

            var json = await response.Content.ReadAsStringAsync(ct);
            return DeserializeTransactions(json) ?? Array.Empty<KoreTransaction>();
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Error fetching transactions page (skip={Skip}, take={Take})", skip, take);
            return Array.Empty<KoreTransaction>(); // Production: empty array return
        }
    }

    public async Task<int> GetCountAsync(CancellationToken ct = default)
    {
        try
        {
            using var request = CreateRequest(HttpMethod.Get, "/transactions/count");
            var response = await _httpClient.SendAsync(request, ct);

            if (!response.IsSuccessStatusCode)
            {
                _logger?.LogWarning("Failed to fetch transaction count. Status: {StatusCode}", response.StatusCode);
                return 0;
            }

            var json = await response.Content.ReadAsStringAsync(ct);
            var countResponse = JsonSerializer.Deserialize<CountResponse>(json, _jsonOptions);
            return countResponse?.Count ?? 0;
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Error fetching transaction count");
            return 0;
        }
    }

    public async IAsyncEnumerable<IReadOnlyList<KoreTransaction>> StreamAllAsync(
        int batchSize,
        [EnumeratorCancellation] CancellationToken ct = default)
    {
        var skip = 0;
        var hasMore = true;

        while (hasMore && !ct.IsCancellationRequested)
        {
            var batch = await GetPageAsync(skip, batchSize, ct);

            if (batch.Count == 0)
            {
                hasMore = false;
            }
            else
            {
                yield return batch;
                skip += batch.Count;

                if (batch.Count < batchSize)
                {
                    hasMore = false;
                }
            }
        }
    }

    private HttpRequestMessage CreateRequest(HttpMethod method, string path)
    {
        var request = new HttpRequestMessage(method, $"{_baseUrl}{path}");

        if (!string.IsNullOrWhiteSpace(_apiToken))
        {
            request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", _apiToken);
        }

        return request;
    }

    private KoreTransaction? DeserializeTransaction(string json)
    {
        try
        {
            // Try direct deserialization first
            var tx = JsonSerializer.Deserialize<KoreTransaction>(json, _jsonOptions);
            if (tx != null)
            {
                return tx;
            }

            // Try wrapped response
            var wrapped = JsonSerializer.Deserialize<TransactionResponse>(json, _jsonOptions);
            return wrapped?.Data ?? wrapped?.Transaction;
        }
        catch (Exception ex)
        {
            _logger?.LogWarning(ex, "Failed to deserialize transaction JSON");
            return null;
        }
    }

    private IReadOnlyList<KoreTransaction>? DeserializeTransactions(string json)
    {
        try
        {
            // Try direct array deserialization first
            var txs = JsonSerializer.Deserialize<List<KoreTransaction>>(json, _jsonOptions);
            if (txs != null)
            {
                return txs.AsReadOnly();
            }

            // Try wrapped response
            var wrapped = JsonSerializer.Deserialize<TransactionsResponse>(json, _jsonOptions);
            return wrapped?.Data?.AsReadOnly() ?? wrapped?.Transactions?.AsReadOnly();
        }
        catch (Exception ex)
        {
            _logger?.LogWarning(ex, "Failed to deserialize transactions JSON");
            return null;
        }
    }

    private sealed class CountResponse
    {
        public int Count { get; set; }
    }

    private sealed class TransactionResponse
    {
        public KoreTransaction? Data { get; set; }
        public KoreTransaction? Transaction { get; set; }
    }

    private sealed class TransactionsResponse
    {
        public List<KoreTransaction>? Data { get; set; }
        public List<KoreTransaction>? Transactions { get; set; }
    }
}
