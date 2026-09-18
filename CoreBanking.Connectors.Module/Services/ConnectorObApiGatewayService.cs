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
        var upstream = ResolveUpstreamBaseUrl(connectorId);
        if (!string.IsNullOrWhiteSpace(upstream))
        {
            var proxied = await TryProxyGetAsync(upstream, relativePathAndQuery, ct);
            if (proxied != null)
                return proxied.Value;
        }

        ct.ThrowIfCancellationRequested();
        return await BuildInstitutionalGetAsync(connectorId, relativePathAndQuery, ct);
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
        string upstreamBase, string relativePathAndQuery, CancellationToken ct)
    {
        if (IsSelfGatewayLoop(upstreamBase))
            return null;

        var client = _httpClientFactory.CreateClient(nameof(ConnectorObApiGatewayService));
        var url = $"{upstreamBase.TrimEnd('/')}/{relativePathAndQuery.TrimStart('/')}";
        try
        {
            using var response = await client.GetAsync(url, ct);
            var body = await response.Content.ReadAsStringAsync(ct);
            var contentType = response.Content.Headers.ContentType?.MediaType ?? "application/json";
            if (response.IsSuccessStatusCode && LooksLikeObApiPayload(relativePathAndQuery, body))
                return (response.StatusCode, body, contentType);

            _logger.LogWarning(
                "Upstream GET {Url} returned {Status}; falling back to institutional catalog",
                url, (int)response.StatusCode);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Upstream GET failed for {UpstreamBase}; using institutional catalog", upstreamBase);
        }

        return null;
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
        if (path.Equals("health", StringComparison.OrdinalIgnoreCase)
            || path.StartsWith("api/v1/transactions/", StringComparison.OrdinalIgnoreCase)
            || path.StartsWith("api/v1/nostro/", StringComparison.OrdinalIgnoreCase))
            return EvidenceUnavailable(connectorId);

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
            var state = await _institutionalCatalog.GetLedgerStateAsync(accountId, asOf, ct);
            if (state == null)
                return (HttpStatusCode.NotFound, "{}", "application/json");
            return (HttpStatusCode.OK, JsonSerializer.Serialize(state, JsonOptions), "application/json");
        }

        if (path.StartsWith("api/v1/accounts/", StringComparison.OrdinalIgnoreCase)
            && path.EndsWith("/transactions", StringComparison.OrdinalIgnoreCase))
        {
            var accountId = path["api/v1/accounts/".Length..^"/transactions".Length];
            var (fromDate, toDate) = ParseDateRange(query);
            var txns = await _institutionalCatalog.GetTransactionsAsync(accountId, fromDate, toDate, ct);
            return (HttpStatusCode.OK, JsonSerializer.Serialize(txns, JsonOptions), "application/json");
        }

        return (HttpStatusCode.NotFound, "[]", "application/json");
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

    private static bool LooksLikeObApiPayload(string relativePathAndQuery, string body)
    {
        try
        {
            using var document = JsonDocument.Parse(body);
            var root = document.RootElement;
            var path = relativePathAndQuery.Split('?', 2)[0];
            var segments = path.Split('/');
            if (path.Equals("health", StringComparison.OrdinalIgnoreCase))
                return Text(root, "status")?.Equals("healthy", StringComparison.OrdinalIgnoreCase) == true
                    && Field(root, "success").ValueKind is JsonValueKind.Undefined or JsonValueKind.True;

            if (path.Equals("api/v1/accounts/discover", StringComparison.OrdinalIgnoreCase))
                return ArrayMatches(root, account => account.Deserialize<DiscoveredAccount>(JsonOptions) != null
                    && Text(account, "accountId") != null
                    && Text(account, "accountNumber") != null && Text(account, "accountType") != null
                    && Currency(account) && Text(account, "status") != null);

            if (segments.Length < 4)
                return false;
            var requestedId = Uri.UnescapeDataString(segments[3]);
            if (segments.Length == 5 && segments[2].Equals("transactions", StringComparison.OrdinalIgnoreCase))
            {
                if (segments[4].Equals("artifacts", StringComparison.OrdinalIgnoreCase))
                    return ArrayMatches(root, artifact => artifact.Deserialize<BankingArtifact>(JsonOptions) != null
                        && Text(artifact, "transactionId") == requestedId
                        && Text(artifact, "artifactId") != null && Text(artifact, "artifactType") != null
                        && Date(artifact, "retrievedAt")
                        && (Text(artifact, "content") != null || Text(artifact, "contentUrl") != null));
                if (segments[4].Equals("status", StringComparison.OrdinalIgnoreCase))
                    return Boolean(root, "success") && root.Deserialize<PostingStatusResult>(JsonOptions) != null
                        && Text(root, "transactionId") == requestedId
                        && Text(root, "postingState") is PostingStates.PENDING or PostingStates.POSTED
                            or PostingStates.REJECTED or PostingStates.REVERSED or PostingStates.HELD
                            or PostingStates.SUSPENSE or PostingStates.UNKNOWN;
            }
            if (segments.Length == 5 && segments[2].Equals("accounts", StringComparison.OrdinalIgnoreCase))
            {
                if (segments[4].Equals("balance", StringComparison.OrdinalIgnoreCase))
                    return Boolean(root, "success") && root.Deserialize<LedgerStateResult>(JsonOptions) != null
                        && Text(root, "accountId") == requestedId
                        && Number(root, "bookBalance") && Number(root, "availableBalance")
                        && Currency(root) && Date(root, "asOfDate") && Date(root, "lastUpdated");
                if (segments[4].Equals("transactions", StringComparison.OrdinalIgnoreCase))
                    return ArrayMatches(root, transaction => transaction.Deserialize<CoreBankingTransaction>(JsonOptions) != null
                        && Text(transaction, "accountId") == requestedId
                        && Text(transaction, "transactionId") != null && Text(transaction, "transactionType") != null
                        && Number(transaction, "amount") && Currency(transaction)
                        && Date(transaction, "valueDate") && Date(transaction, "bookingDate")
                        && Text(transaction, "postingStatus") != null);
            }
            if (segments.Length == 4 && segments[2].Equals("nostro", StringComparison.OrdinalIgnoreCase))
                return Boolean(root, "success") && root.Deserialize<NostroQueryResult>(JsonOptions) != null
                    && Text(root, "nostroAccountId") == requestedId
                    && Number(root, "openingBalance") && Number(root, "closingBalance")
                    && Currency(root) && Date(root, "asOfDate");
            return false;
        }
        catch (JsonException)
        {
            return false;
        }
    }

    private static JsonElement Field(JsonElement value, string name)
    {
        if (value.ValueKind != JsonValueKind.Object)
            return default;
        var matches = value.EnumerateObject().Where(property => property.Name.Equals(name, StringComparison.OrdinalIgnoreCase)).ToArray();
        if (matches.Length > 1)
            throw new JsonException("Ambiguous provider response field");
        return matches.Length == 1 ? matches[0].Value : default;
    }

    private static string? Text(JsonElement value, string name) =>
        Field(value, name) is var field && field.ValueKind == JsonValueKind.String
            && !string.IsNullOrWhiteSpace(field.GetString()) ? field.GetString() : null;

    private static bool Boolean(JsonElement value, string name) =>
        Field(value, name).ValueKind is JsonValueKind.True or JsonValueKind.False;

    private static bool Number(JsonElement value, string name) =>
        Field(value, name) is var field && field.ValueKind == JsonValueKind.Number && field.TryGetDecimal(out _);

    private static bool Date(JsonElement value, string name) =>
        Field(value, name) is var field && field.ValueKind == JsonValueKind.String && field.TryGetDateTime(out _);

    private static bool Currency(JsonElement value) =>
        Text(value, "currency") is { Length: 3 } currency && currency.All(character => character is >= 'A' and <= 'Z');

    private static bool ArrayMatches(JsonElement value, Func<JsonElement, bool> predicate) =>
        value.ValueKind == JsonValueKind.Array && value.EnumerateArray().All(predicate);
}
