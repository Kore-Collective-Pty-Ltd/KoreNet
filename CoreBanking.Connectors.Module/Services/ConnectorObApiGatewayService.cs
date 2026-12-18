using System.Net;
using System.Text.Json;
using CoreBanking.Connectors.Module.Abstractions;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace CoreBanking.Connectors.Module.Services;

public interface IConnectorObApiGatewayService
{
    Task<(HttpStatusCode StatusCode, string Body, string ContentType)> ProxyGetAsync(
        string connectorId, string relativePathAndQuery, CancellationToken ct = default);

    Task<(HttpStatusCode StatusCode, string Body, string ContentType)> ProxyPostAsync(
        string connectorId, string relativePath, string? jsonBody, CancellationToken ct = default);
}

public sealed class ConnectorObApiGatewayService : IConnectorObApiGatewayService
{
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNameCaseInsensitive = true,
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase
    };

    private static readonly Dictionary<string, string> ConnectorConfigKeys =
        new(StringComparer.OrdinalIgnoreCase)
        {
            ["FLEXCUBE"] = "Flexcube",
            ["HOGAN"] = "Hogan",
            ["FINACLE"] = "Finacle",
            ["TEMENOS_T24"] = "Temenos",
            ["SAP_BANKING"] = "SAPBanking",
            ["MAMBU"] = "Mambu",
            ["FIS_MODERN"] = "FIS",
            ["FISERV"] = "Fiserv"
        };

    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;
    private readonly ILogger<ConnectorObApiGatewayService> _logger;
    private readonly IConnectorInstitutionalCatalog? _institutionalCatalog;

    public ConnectorObApiGatewayService(
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration,
        ILogger<ConnectorObApiGatewayService> logger,
        IConnectorInstitutionalCatalog? institutionalCatalog = null)
    {
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;
        _logger = logger;
        _institutionalCatalog = institutionalCatalog;
    }

    public async Task<(HttpStatusCode StatusCode, string Body, string ContentType)> ProxyGetAsync(
        string connectorId, string relativePathAndQuery, CancellationToken ct = default)
    {
        ct.ThrowIfCancellationRequested();
        if (!CoreBankingReadPayloadValidator.IsApprovedRoute(relativePathAndQuery))
            return EvidenceUnavailable(connectorId);
        var upstream = ResolveUpstreamBaseUrl(connectorId);
        if (!string.IsNullOrWhiteSpace(upstream))
        {
            if (!TryCreateGetUri(upstream, relativePathAndQuery, out var destination))
                return EvidenceUnavailable(connectorId);
            var proxied = await TryProxyGetAsync(destination!, relativePathAndQuery, ct);
            ct.ThrowIfCancellationRequested();
            if (proxied != null)
                return proxied.Value;
        }

        ct.ThrowIfCancellationRequested();
        var fallback = await BuildInstitutionalGetAsync(connectorId, relativePathAndQuery, ct).WaitAsync(ct);
        ct.ThrowIfCancellationRequested();
        return fallback;
    }

    public async Task<(HttpStatusCode StatusCode, string Body, string ContentType)> ProxyPostAsync(
        string connectorId, string relativePath, string? jsonBody, CancellationToken ct = default)
    {
        var upstream = ResolveUpstreamBaseUrl(connectorId);
        if (!string.IsNullOrWhiteSpace(upstream))
        {
            var proxied = await TryProxyPostAsync(upstream, relativePath, jsonBody, ct);
            if (proxied != null)
                return proxied.Value;
        }

        if (_institutionalCatalog != null
            && relativePath.Equals("api/v1/postings/execute", StringComparison.OrdinalIgnoreCase))
        {
            var institutional = await TryInstitutionalPostingExecuteAsync(connectorId, jsonBody, ct);
            if (institutional != null)
                return institutional.Value;
        }

        _logger.LogWarning(
            "No upstream or institutional handler for POST {Path} on connector {ConnectorId}",
            relativePath, connectorId);
        return (HttpStatusCode.BadGateway, "{\"error\":\"upstream_unavailable\"}", "application/json");
    }

    private string? ResolveUpstreamBaseUrl(string connectorId)
    {
        if (!ConnectorConfigKeys.TryGetValue(connectorId, out var configKey))
            return _configuration[$"CoreBanking:{connectorId}:UpstreamGatewayUrl"]
                ?? _configuration[$"CoreBanking__{connectorId}__UpstreamGatewayUrl"];

        return _configuration[$"CoreBanking:{configKey}:UpstreamGatewayUrl"]
            ?? _configuration[$"CoreBanking:{configKey}:GatewayUrl"]
            ?? Environment.GetEnvironmentVariable($"{connectorId}_UPSTREAM_GATEWAY_URL");
    }

    private async Task<(HttpStatusCode StatusCode, string Body, string ContentType)?> TryProxyGetAsync(
        Uri destination, string relativePathAndQuery, CancellationToken ct)
    {
        if (IsSelfGatewayLoop(destination.AbsoluteUri))
            return null;

        try
        {
            var client = _httpClientFactory.CreateClient(nameof(ConnectorObApiGatewayService));
            using var response = await client.GetAsync(destination, HttpCompletionOption.ResponseHeadersRead, ct).WaitAsync(ct);
            ct.ThrowIfCancellationRequested();
            if (!response.IsSuccessStatusCode
                || (response.RequestMessage?.RequestUri is { } finalUri && finalUri != destination))
            {
                _logger.LogWarning("Provider GET rejected; status {Status}", (int)response.StatusCode);
                return null;
            }
            var body = await ReadBoundedBodyAsync(response.Content, ct);
            ct.ThrowIfCancellationRequested();
            var contentType = response.Content.Headers.ContentType?.MediaType ?? "application/json";
            if (CoreBankingReadPayloadValidator.IsValid(relativePathAndQuery, body))
            {
                ct.ThrowIfCancellationRequested();
                return (response.StatusCode, body, contentType);
            }

            _logger.LogWarning("Provider GET payload rejected; falling back to institutional catalog");
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw;
        }
        catch (Exception ex)
        {
            ct.ThrowIfCancellationRequested();
            _logger.LogWarning("Provider GET failed with {ErrorType}; using institutional catalog", ex.GetType().Name);
        }

        return null;
    }

    private static bool TryCreateGetUri(string upstreamBase, string relativePathAndQuery, out Uri? destination)
    {
        destination = null;
        if (upstreamBase.Any(character => char.IsWhiteSpace(character) || char.IsControl(character)
                || character is '\\' or '%' or '?' or '#')
            || !Uri.TryCreate(upstreamBase, UriKind.Absolute, out var baseUri)
            || baseUri.Scheme != Uri.UriSchemeHttps || string.IsNullOrEmpty(baseUri.Host)
            || !string.IsNullOrEmpty(baseUri.UserInfo)
            || upstreamBase.Split('/').Any(segment => segment is "." or ".."))
            return false;

        var directoryUri = new Uri(baseUri.AbsoluteUri.TrimEnd('/') + "/");
        return CoreBankingReadPayloadValidator.IsApprovedRoute(relativePathAndQuery)
            && Uri.TryCreate(directoryUri, relativePathAndQuery, out destination)
            && destination.Scheme == baseUri.Scheme && destination.Host == baseUri.Host
            && destination.Port == baseUri.Port
            && destination.AbsolutePath.StartsWith(directoryUri.AbsolutePath, StringComparison.Ordinal);
    }

    private static async Task<string> ReadBoundedBodyAsync(HttpContent content, CancellationToken ct)
    {
        if (content.Headers.ContentLength > CoreBankingReadPayloadValidator.MaximumBodyBytes)
            throw new InvalidDataException("Provider body limit exceeded");
        using var stream = await content.ReadAsStreamAsync(ct).WaitAsync(ct);
        ct.ThrowIfCancellationRequested();
        using var buffer = new MemoryStream();
        var chunk = new byte[8192];
        while (true)
        {
            var remaining = CoreBankingReadPayloadValidator.MaximumBodyBytes - (int)buffer.Length;
            var count = await stream.ReadAsync(chunk.AsMemory(0, Math.Min(chunk.Length, remaining + 1)), ct)
                .AsTask().WaitAsync(ct);
            ct.ThrowIfCancellationRequested();
            if (count == 0) break;
            if (count > remaining)
                throw new InvalidDataException("Provider body limit exceeded");
            buffer.Write(chunk, 0, count);
        }
        return new System.Text.UTF8Encoding(false, true).GetString(buffer.GetBuffer(), 0, (int)buffer.Length);
    }

    private async Task<(HttpStatusCode StatusCode, string Body, string ContentType)?> TryProxyPostAsync(
        string upstreamBase, string relativePath, string? jsonBody, CancellationToken ct)
    {
        if (IsSelfGatewayLoop(upstreamBase))
            return null;

        var client = _httpClientFactory.CreateClient(nameof(ConnectorObApiGatewayService));
        var url = $"{upstreamBase.TrimEnd('/')}/{relativePath.TrimStart('/')}";
        try
        {
            using var content = new StringContent(jsonBody ?? "{}", System.Text.Encoding.UTF8, "application/json");
            using var response = await client.PostAsync(url, content, ct);
            var body = await response.Content.ReadAsStringAsync(ct);
            var contentType = response.Content.Headers.ContentType?.MediaType ?? "application/json";
            if (response.IsSuccessStatusCode)
                return (response.StatusCode, body, contentType);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Upstream POST failed for {Url}", url);
        }

        return null;
    }

    private async Task<(HttpStatusCode StatusCode, string Body, string ContentType)> BuildInstitutionalGetAsync(
        string connectorId, string relativePathAndQuery, CancellationToken ct)
    {
        var path = relativePathAndQuery.Split('?', 2)[0];

        if (_institutionalCatalog == null)
            return EvidenceUnavailable(connectorId);

        var query = relativePathAndQuery.Contains('?')
            ? relativePathAndQuery[(relativePathAndQuery.IndexOf('?') + 1)..]
            : string.Empty;

        if (path.Equals("api/v1/accounts/discover", StringComparison.OrdinalIgnoreCase))
        {
            var request = ParseDiscoveryQuery(query);
            var accounts = await _institutionalCatalog.DiscoverAccountsAsync(request, connectorId, ct);
            return (HttpStatusCode.OK, JsonSerializer.Serialize(accounts, JsonOptions), "application/json");
        }

        if (path.StartsWith("api/v1/accounts/", StringComparison.OrdinalIgnoreCase)
            && path.EndsWith("/balance", StringComparison.OrdinalIgnoreCase))
        {
            var accountId = path["api/v1/accounts/".Length..^"/balance".Length];
            var asOf = ParseAsOfDate(query);
            var state = await _institutionalCatalog.GetLedgerStateAsync(connectorId, accountId, asOf, ct);
            if (state == null)
                return (HttpStatusCode.NotFound, "{}", "application/json");
            return (HttpStatusCode.OK, JsonSerializer.Serialize(state, JsonOptions), "application/json");
        }

        if (path.StartsWith("api/v1/accounts/", StringComparison.OrdinalIgnoreCase)
            && path.EndsWith("/transactions", StringComparison.OrdinalIgnoreCase))
        {
            var accountId = path["api/v1/accounts/".Length..^"/transactions".Length];
            var (fromDate, toDate) = ParseDateRange(query);
            var txns = await _institutionalCatalog.GetTransactionsAsync(connectorId, accountId, fromDate, toDate, ct);
            return (HttpStatusCode.OK, JsonSerializer.Serialize(txns, JsonOptions), "application/json");
        }

        if (path.Equals("health", StringComparison.OrdinalIgnoreCase))
        {
            var healthy = await _institutionalCatalog.CheckHealthAsync(connectorId, ct);
            if (!healthy)
                return EvidenceUnavailable(connectorId);
            return (HttpStatusCode.OK, JsonSerializer.Serialize(new
            {
                status = "HEALTHY",
                connectorId,
                source = "institutional-catalog"
            }, JsonOptions), "application/json");
        }

        if (path.StartsWith("api/v1/transactions/", StringComparison.OrdinalIgnoreCase))
        {
            var remainder = path["api/v1/transactions/".Length..];
            if (remainder.EndsWith("/status", StringComparison.OrdinalIgnoreCase))
            {
                var transactionId = Uri.UnescapeDataString(
                    remainder[..^"/status".Length]);
                var status = await _institutionalCatalog.GetPostingStatusAsync(connectorId, transactionId, ct);
                if (status == null)
                    return EvidenceUnavailable(connectorId);
                return (HttpStatusCode.OK, JsonSerializer.Serialize(status, JsonOptions), "application/json");
            }
            if (remainder.EndsWith("/artifacts", StringComparison.OrdinalIgnoreCase))
            {
                var transactionId = Uri.UnescapeDataString(
                    remainder[..^"/artifacts".Length]);
                var artifacts = await _institutionalCatalog.GetArtifactsAsync(connectorId, transactionId, ct);
                if (artifacts == null)
                    return EvidenceUnavailable(connectorId);
                return (HttpStatusCode.OK, JsonSerializer.Serialize(artifacts, JsonOptions), "application/json");
            }
        }

        if (path.StartsWith("api/v1/nostro/", StringComparison.OrdinalIgnoreCase))
        {
            var nostroAccountId = Uri.UnescapeDataString(path["api/v1/nostro/".Length..]);
            var asOf = ParseAsOfDate(query);
            var nostro = await _institutionalCatalog.GetNostroAsync(connectorId, nostroAccountId, asOf, ct);
            if (nostro == null)
                return EvidenceUnavailable(connectorId);
            return (HttpStatusCode.OK, JsonSerializer.Serialize(nostro, JsonOptions), "application/json");
        }

        return (HttpStatusCode.NotFound, "[]", "application/json");
    }

    private async Task<(HttpStatusCode StatusCode, string Body, string ContentType)?> TryInstitutionalPostingExecuteAsync(
        string connectorId, string? jsonBody, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(jsonBody))
            return null;
        PostingExecutionRequest? request;
        try
        {
            request = JsonSerializer.Deserialize<PostingExecutionRequest>(jsonBody, JsonOptions);
        }
        catch (JsonException)
        {
            return null;
        }
        if (request == null)
            return null;

        var result = await _institutionalCatalog!.ExecutePostingAsync(connectorId, request, ct);
        if (result == null)
            return null;
        var status = result.Success ? HttpStatusCode.OK : HttpStatusCode.BadGateway;
        return (status, JsonSerializer.Serialize(result, JsonOptions), "application/json");
    }

    private (HttpStatusCode StatusCode, string Body, string ContentType) EvidenceUnavailable(string connectorId)
    {
        var correlationId = System.Diagnostics.Activity.Current?.TraceId.ToString() ?? Guid.NewGuid().ToString();
        var payload = JsonSerializer.Serialize(new
        {
            success = false,
            status = "BLOCKED",
            code = "COREBANKING-EVIDENCE-UNAVAILABLE",
            message = "Provider evidence is unavailable. No funding, posting, balance, or health confirmation can be made.",
            correlationId,
            causationId = correlationId,
            timestampUtc = DateTime.UtcNow,
            source = nameof(ConnectorObApiGatewayService),
            severity = "HIGH",
            connectorId,
            topic = "korenet-infrastructure-errors"
        }, JsonOptions);
        _logger.LogError("{ErrorEvent}", payload);
        return (HttpStatusCode.ServiceUnavailable, payload, "application/json");
    }

    private static AccountDiscoveryRequest ParseDiscoveryQuery(string query)
    {
        var values = ParseQuery(query);
        values.TryGetValue("institutionId", out var institutionId);
        values.TryGetValue("branchCode", out var branchCode);
        values.TryGetValue("accountType", out var accountType);
        values.TryGetValue("currency", out var currency);
        var maxResults = values.TryGetValue("maxResults", out var maxRaw) && int.TryParse(maxRaw, out var max)
            ? max
            : 1000;
        return new AccountDiscoveryRequest(institutionId ?? "ALL", branchCode, accountType, currency, maxResults);
    }

    private static DateTime? ParseAsOfDate(string query)
    {
        var values = ParseQuery(query);
        if (values.TryGetValue("asOfDate", out var raw) && DateTime.TryParse(raw, out var asOf))
            return asOf;
        return null;
    }

    private static (DateTime From, DateTime To) ParseDateRange(string query)
    {
        var values = ParseQuery(query);
        var from = values.TryGetValue("fromDate", out var fromRaw) && DateTime.TryParse(fromRaw, out var f)
            ? f
            : DateTime.UtcNow.AddYears(-1);
        var to = values.TryGetValue("toDate", out var toRaw) && DateTime.TryParse(toRaw, out var t)
            ? t
            : DateTime.UtcNow;
        return (from, to);
    }

    private static Dictionary<string, string> ParseQuery(string query)
    {
        var result = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        if (string.IsNullOrWhiteSpace(query))
            return result;

        foreach (var part in query.Split('&', StringSplitOptions.RemoveEmptyEntries))
        {
            var kv = part.Split('=', 2);
            if (kv.Length == 2)
                result[Uri.UnescapeDataString(kv[0])] = Uri.UnescapeDataString(kv[1]);
        }

        return result;
    }

    private static bool IsSelfGatewayLoop(string upstreamBase) =>
        upstreamBase.Contains("/api/v1/gateway/core-banking/", StringComparison.OrdinalIgnoreCase);
}
