using System.Net.Http.Headers;
using System.Text.Json;
using Azure.Core;
using Microsoft.Extensions.Options;

namespace MicrosoftFabric.Integration.Module.Services;

public sealed record FabricWorkspace(
    string Id,
    string DisplayName,
    string Type,
    string? Description,
    string? CapacityId,
    string? CapacityRegion,
    string? CapacityAssignmentProgress);

public sealed record FabricCapacity(
    string Id,
    string DisplayName,
    string Sku,
    string Region,
    string State);

public sealed record FabricItem(
    string Id,
    string DisplayName,
    string Type,
    string? Description,
    string WorkspaceId);

public sealed record FabricJobInstance(
    string Id,
    string? ItemId,
    string? JobType,
    string Status,
    DateTimeOffset? StartTimeUtc,
    DateTimeOffset? EndTimeUtc);

public interface IMicrosoftFabricApiClient
{
    Task<FabricWorkspace> GetWorkspaceAsync(CancellationToken cancellationToken = default);
    Task<FabricCapacity> GetCapacityAsync(CancellationToken cancellationToken = default);
    Task<IReadOnlyList<FabricItem>> ListItemsAsync(string? type = null, CancellationToken cancellationToken = default);
    Task<FabricItem> GetItemAsync(string itemId, CancellationToken cancellationToken = default);
    Task<IReadOnlyList<FabricJobInstance>> ListJobInstancesAsync(string itemId, CancellationToken cancellationToken = default);
}

public sealed class MicrosoftFabricApiClient : IMicrosoftFabricApiClient
{
    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web);
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly TokenCredential _credential;
    private readonly MicrosoftFabricOptions _options;

    public MicrosoftFabricApiClient(
        IHttpClientFactory httpClientFactory,
        TokenCredential credential,
        IOptions<MicrosoftFabricOptions> options)
    {
        _httpClientFactory = httpClientFactory;
        _credential = credential;
        _options = options.Value;
    }

    public Task<FabricWorkspace> GetWorkspaceAsync(CancellationToken cancellationToken = default) =>
        GetAsync<FabricWorkspace>($"workspaces/{Encode(_options.WorkspaceId)}", cancellationToken);

    public async Task<FabricCapacity> GetCapacityAsync(CancellationToken cancellationToken = default)
    {
        var capacities = await ListAsync<FabricCapacity>("capacities", cancellationToken);
        return capacities.SingleOrDefault(capacity => capacity.Id == _options.CapacityId)
            ?? throw new InvalidOperationException("Configured Microsoft Fabric capacity is not visible to this identity");
    }

    public async Task<IReadOnlyList<FabricItem>> ListItemsAsync(
        string? type = null,
        CancellationToken cancellationToken = default)
    {
        var path = $"workspaces/{Encode(_options.WorkspaceId)}/items";
        if (!string.IsNullOrWhiteSpace(type))
        {
            path += $"?type={Encode(type)}";
        }
        return await ListAsync<FabricItem>(path, cancellationToken);
    }

    public Task<FabricItem> GetItemAsync(string itemId, CancellationToken cancellationToken = default) =>
        GetAsync<FabricItem>(
            $"workspaces/{Encode(_options.WorkspaceId)}/items/{Encode(RequireId(itemId, nameof(itemId)))}",
            cancellationToken);

    public Task<IReadOnlyList<FabricJobInstance>> ListJobInstancesAsync(
        string itemId,
        CancellationToken cancellationToken = default) =>
        ListAsync<FabricJobInstance>(
            $"workspaces/{Encode(_options.WorkspaceId)}/items/{Encode(RequireId(itemId, nameof(itemId)))}/jobs/instances",
            cancellationToken);

    private async Task<T> GetAsync<T>(string path, CancellationToken cancellationToken)
    {
        using var response = await SendAsync(path, cancellationToken);
        return await DeserializeAsync<T>(response, cancellationToken);
    }

    private async Task<IReadOnlyList<T>> ListAsync<T>(string path, CancellationToken cancellationToken)
    {
        var values = new List<T>();
        string? nextPath = path;
        for (var page = 0; page < 100 && nextPath is not null; page++)
        {
            using var response = await SendAsync(nextPath, cancellationToken);
            var envelope = await DeserializeAsync<FabricListEnvelope<T>>(response, cancellationToken);
            values.AddRange(envelope.Value ?? []);
            nextPath = NormalizeContinuation(envelope.ContinuationUri);
        }
        if (nextPath is not null)
        {
            throw new InvalidOperationException("Microsoft Fabric pagination exceeded 100 pages");
        }
        return values;
    }

    private async Task<HttpResponseMessage> SendAsync(string path, CancellationToken cancellationToken)
    {
        var token = await _credential.GetTokenAsync(
            new TokenRequestContext([_options.Scope]),
            cancellationToken);
        if (string.IsNullOrWhiteSpace(token.Token))
        {
            throw new InvalidOperationException("Microsoft Fabric token acquisition returned an empty token");
        }

        var client = _httpClientFactory.CreateClient("MicrosoftFabric");
        using var request = new HttpRequestMessage(HttpMethod.Get, path);
        request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token.Token);
        request.Headers.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));
        var response = await client.SendAsync(request, HttpCompletionOption.ResponseHeadersRead, cancellationToken);
        if (!response.IsSuccessStatusCode)
        {
            var body = await response.Content.ReadAsStringAsync(cancellationToken);
            response.Dispose();
            throw new HttpRequestException(
                $"Microsoft Fabric returned HTTP {(int)response.StatusCode} for {path}: {body[..Math.Min(body.Length, 300)]}");
        }
        return response;
    }

    private static async Task<T> DeserializeAsync<T>(HttpResponseMessage response, CancellationToken cancellationToken)
    {
        await using var stream = await response.Content.ReadAsStreamAsync(cancellationToken);
        return await JsonSerializer.DeserializeAsync<T>(stream, JsonOptions, cancellationToken)
            ?? throw new InvalidOperationException("Microsoft Fabric returned an empty JSON response");
    }

    private string? NormalizeContinuation(string? continuationUri)
    {
        if (string.IsNullOrWhiteSpace(continuationUri)) return null;
        var baseUri = new Uri(_options.ApiBaseUrl, UriKind.Absolute);
        var nextUri = new Uri(continuationUri, UriKind.Absolute);
        if (nextUri.Scheme != Uri.UriSchemeHttps || nextUri.Host != baseUri.Host)
        {
            throw new InvalidOperationException("Microsoft Fabric returned an untrusted continuation URI");
        }
        return nextUri.PathAndQuery.TrimStart('/').Replace("v1/", string.Empty, StringComparison.OrdinalIgnoreCase);
    }

    private static string Encode(string value) => Uri.EscapeDataString(value);

    private static string RequireId(string value, string parameterName)
    {
        if (!Guid.TryParse(value, out _)) throw new ArgumentException("A valid GUID is required", parameterName);
        return value;
    }

    private sealed record FabricListEnvelope<T>(IReadOnlyList<T>? Value, string? ContinuationUri);
}
