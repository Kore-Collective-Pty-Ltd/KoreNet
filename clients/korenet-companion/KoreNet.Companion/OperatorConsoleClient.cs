using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text.Json;

namespace KoreNet.Companion;

public sealed class OperatorConsoleClient
{
    private const string CacheKey = "operator-overview-cache-v1";
    private const string TokenKey = "korenet-operator-access-token";
    private readonly HttpClient _httpClient;

    public OperatorConsoleClient(HttpClient httpClient)
    {
        _httpClient = httpClient;
    }

    public async Task<OperatorOverviewSnapshot> GetOverviewAsync(CancellationToken cancellationToken = default)
    {
        var token = await SecureStorage.Default.GetAsync(TokenKey);
        if (string.IsNullOrWhiteSpace(token))
        {
            return await ReadCacheAsync("Sign in is required for live operator data.");
        }

        try
        {
            using var request = new HttpRequestMessage(HttpMethod.Get, "/api/v1/operator-console/overview");
            request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token);
            request.Headers.TryAddWithoutValidation("X-Correlation-Id", Guid.NewGuid().ToString());
            using var response = await _httpClient.SendAsync(request, cancellationToken);
            if (!response.IsSuccessStatusCode)
            {
                return await ReadCacheAsync($"Operator API returned HTTP {(int)response.StatusCode}.");
            }

            var overview = await response.Content.ReadFromJsonAsync<OperatorOverview>(cancellationToken: cancellationToken)
                ?? throw new InvalidOperationException("Operator API returned an empty response.");
            Preferences.Default.Set(CacheKey, JsonSerializer.Serialize(overview));
            return new OperatorOverviewSnapshot(overview, false, "Live");
        }
        catch (Exception exception)
        {
            return await ReadCacheAsync($"Offline: {exception.Message}");
        }
    }

    private static Task<OperatorOverviewSnapshot> ReadCacheAsync(string reason)
    {
        var json = Preferences.Default.Get(CacheKey, string.Empty);
        if (string.IsNullOrWhiteSpace(json))
        {
            return Task.FromResult(new OperatorOverviewSnapshot(null, true, $"{reason} No cached evidence is available."));
        }

        try
        {
            return Task.FromResult(new OperatorOverviewSnapshot(
                JsonSerializer.Deserialize<OperatorOverview>(json),
                true,
                reason));
        }
        catch (JsonException)
        {
            Preferences.Default.Remove(CacheKey);
            return Task.FromResult(new OperatorOverviewSnapshot(null, true, $"{reason} Cached evidence was invalid and has been removed."));
        }
    }
}

public sealed record OperatorOverviewSnapshot(OperatorOverview? Overview, bool FromCache, string Status);
public sealed record OperatorOverview(
    string CorrelationId,
    DateTime GeneratedAt,
    string Mode,
    IReadOnlyList<OperatorGateCheck> Gates,
    IReadOnlyList<OperatorRunbook> Runbooks,
    IReadOnlyList<OperatorDlqSummary> Dlq);
public sealed record OperatorGateCheck(string Id, string Label, string State, string Detail, DateTime? ObservedAt);
public sealed record OperatorRunbook(string RunbookId, string Title, bool Executable, bool DisabledForExecution, bool ExecutionIntentRequired, string ConfirmationPhrase);
public sealed record OperatorDlqSummary(string Entity, long DeadLetterCount, DateTimeOffset? OldestEnqueuedAt, string Status);