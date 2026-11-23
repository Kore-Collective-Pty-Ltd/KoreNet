using System.Text.Json;
using KoreNetMobileApp.Configuration;
using KoreNetMobileApp.Models;
using KoreNetMobileApp.Services.Api;

namespace KoreNetMobileApp.Services;

/// <summary>
/// Sentinel / tenant-portal client. Shares the <see cref="KoreNetApiClient"/>
/// pipeline (bearer auth, correlation IDs, retry, classified errors) via
/// absolute URLs — the Sentinel host is distinct from the general API host.
/// Read-only: nothing here mutates state.
/// </summary>
public sealed class SentinelApiService : ISentinelApiService
{
    private readonly KoreNetApiClient _client;
    private readonly string _baseUrl;

    public SentinelApiService(KoreNetApiClient client, MobileEnvironmentConfig config)
    {
        _client = client;
        _baseUrl = config.SentinelBaseUrl.TrimEnd('/');
    }

    /// <summary>Verified 200 — full dependency detail (Azure SQL/redis, production mode).</summary>
    public Task<ApiResult<JsonElement>> GetHealthAsync(CancellationToken cancellationToken = default) =>
        _client.GetAsync<JsonElement>($"{_baseUrl}/health", cancellationToken);

    /// <summary>Route exists; returned 500 anonymous — unverified under auth.</summary>
    public async Task<ApiResult<List<SentinelEvent>>> GetSentinelEventsAsync(int count = 50,
        CancellationToken cancellationToken = default)
    {
        var result = await _client.GetAsync<JsonElement>(
            $"{_baseUrl}/api/sentinel/events?count={count}", cancellationToken);
        return TolerantList<SentinelEvent>(result);
    }

    public Task<ApiResult<List<PortalNotification>>> GetPortalNotificationsAsync(
        CancellationToken cancellationToken = default) =>
        TolerantListPath<PortalNotification>($"{_baseUrl}/api/portal/notifications", cancellationToken);

    public Task<ApiResult<List<PortalFeedItem>>> GetPaymentsFeedAsync(CancellationToken cancellationToken = default) =>
        TolerantListPath<PortalFeedItem>($"{_baseUrl}/api/v1/tenants/portal/payments/feed", cancellationToken);

    public Task<ApiResult<List<PortalFeedItem>>> GetSettlementsFeedAsync(CancellationToken cancellationToken = default) =>
        TolerantListPath<PortalFeedItem>($"{_baseUrl}/api/v1/tenants/portal/settlements/feed", cancellationToken);

    public Task<ApiResult<List<PortalFeedItem>>> GetDealsFeedAsync(CancellationToken cancellationToken = default) =>
        TolerantListPath<PortalFeedItem>($"{_baseUrl}/api/v1/tenants/portal/deals/feed", cancellationToken);

    public Task<ApiResult<List<PortalFeedItem>>> GetProofOfReservesFeedAsync(CancellationToken cancellationToken = default) =>
        TolerantListPath<PortalFeedItem>($"{_baseUrl}/api/v1/tenants/portal/proof-of-reserves/feed", cancellationToken);

    /// <summary>Server-issued PoR PDF — raw bytes; the document is authoritative only if the backend says so.</summary>
    public Task<ApiResult<byte[]>> GetProofOfReservesPdfAsync(CancellationToken cancellationToken = default) =>
        _client.GetBytesAsync($"{_baseUrl}/api/v1/tenants/portal/proof-of-reserves/pdf", cancellationToken);

    private async Task<ApiResult<List<T>>> TolerantListPath<T>(string url, CancellationToken cancellationToken)
    {
        var result = await _client.GetAsync<JsonElement>(url, cancellationToken);
        return TolerantList<T>(result);
    }

    /// <summary>Bare array, named envelope, or first array-valued property; mismatch → classified error, never a fabricated list.</summary>
    private static ApiResult<List<T>> TolerantList<T>(ApiResult<JsonElement> result)
    {
        if (!result.Success) return ApiResult<List<T>>.Fail(result.Error!);

        var el = result.Data;
        JsonElement array = default;
        var found = el.ValueKind == JsonValueKind.Array;

        if (found) array = el;
        else if (el.ValueKind == JsonValueKind.Object)
        {
            foreach (var prop in el.EnumerateObject())
            {
                if (prop.Value.ValueKind == JsonValueKind.Array)
                {
                    array = prop.Value;
                    found = true;
                    break;
                }
            }
        }

        if (!found)
            return ApiResult<List<T>>.Fail(new KoreNetError(ApiErrorKind.Server,
                "Endpoint returned no recognisable array.",
                "Received an unexpected response from KoreNet services."));

        try
        {
            var items = array.Deserialize<List<T>>(new JsonSerializerOptions
            { PropertyNameCaseInsensitive = true }) ?? new List<T>();
            return ApiResult<List<T>>.Ok(items);
        }
        catch (JsonException ex)
        {
            return ApiResult<List<T>>.Fail(new KoreNetError(ApiErrorKind.Server,
                $"Parse failure: {ex.Message}",
                "Received an unexpected response from KoreNet services."));
        }
    }
}
