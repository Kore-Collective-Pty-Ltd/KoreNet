<<<<<<< origin/main
using System.Net;
using System.Globalization;
using System.Text.Json;
using System.Text.Json.Serialization;
using Microsoft.AspNetCore.WebUtilities;
using MessagingRail.Adapters.Module.Abstractions;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace MessagingRail.Adapters.Module.Services;

public interface IMessagingRailObApiGatewayService
{
    Task<(HttpStatusCode StatusCode, string Body, string ContentType)> ProxyGetAsync(
        string railKey, string relativePathAndQuery, CancellationToken ct = default);

    Task<(HttpStatusCode StatusCode, string Body, string ContentType)> ProxyPostAsync(
        string railKey, string relativePath, string? jsonBody, CancellationToken ct = default);
}

public sealed class MessagingRailObApiGatewayService : IMessagingRailObApiGatewayService
{
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNameCaseInsensitive = true,
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase
    };

    private static readonly Dictionary<string, string> RailConfigKeys =
        new(StringComparer.OrdinalIgnoreCase)
        {
            ["PASA"] = "PASA",
            ["PASA_SETTLEMENT"] = "PASA",
            ["PASA_EFT"] = "PASA",
            ["PASA_EFT_SAMEDAY"] = "PASA",
            ["RTGS"] = "RTGS",
            ["SARB_RTGS"] = "RTGS",
            ["SAMOS_RTGS"] = "RTGS",
            ["RTC"] = "RTC",
            ["DEBICHECK"] = "DEBICHECK",
            ["PAYSHAP"] = "PayShap",
            ["ACH"] = "ACH",
            ["FEDWIRE"] = "Fedwire",
            ["FEDNOW"] = "FEDNOW",
            ["CHIPS"] = "CHIPS",
            ["CHAPS"] = "CHAPS",
            ["BACS"] = "BACS",
            ["FPS"] = "FPS",
            ["LYNX"] = "LYNX",
            ["ACSS"] = "ACSS",
            ["INTERAC"] = "INTERAC",
            ["SEPA"] = "SEPA",
            ["SEPA_SCT"] = "SEPA",
            ["SEPA_INST"] = "SEPA_INST",
            ["TARGET2"] = "TARGET2",
            ["UAEFTS"] = "UAEFTS",
            ["IPP"] = "IPP",
            ["SWIFT"] = "SWIFT",
            ["SWIFT_GPI"] = "SWIFT",
            ["SWIFT_MT103"] = "SWIFT",
            ["SWIFT_PACS008"] = "SWIFT",
            ["AKOPAY"] = "AKOPAY",
            ["OMNIBRIDGE"] = "OMNIBRIDGE",
            ["OPEN_BANKING_SA"] = "OPEN_BANKING_SA",
            ["OPEN_BANKING_PSD2"] = "OPEN_BANKING_PSD2",
            ["FIX"] = "FIX",
            ["FPML"] = "FpML",
            ["CARD_SETTLEMENT"] = "CardSettlement",
            ["BTC_ONCHAIN"] = "BTC_ONCHAIN",
            ["ETH_ONCHAIN"] = "ETH_ONCHAIN",
            ["USDT_TRC20"] = "USDT_TRC20",
            ["USDT_ERC20"] = "USDT_ERC20",
            ["USDC_ERC20"] = "USDC_ERC20",
            ["BNB_BSC"] = "BNB_BSC",
            ["SOL_ONCHAIN"] = "SOL_ONCHAIN",
            ["DLT"] = "BTC_ONCHAIN"
        };

    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;
    private readonly ILogger<MessagingRailObApiGatewayService> _logger;

    public MessagingRailObApiGatewayService(
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration,
        ILogger<MessagingRailObApiGatewayService> logger)
    {
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<(HttpStatusCode StatusCode, string Body, string ContentType)> ProxyGetAsync(
        string railKey, string relativePathAndQuery, CancellationToken ct = default)
    {
        if (relativePathAndQuery.Split('?', 2)[0].Trim('/').Equals("health", StringComparison.OrdinalIgnoreCase))
            return await QueryHealthAsync(railKey, ct);

        var upstream = ResolveUpstreamBaseUrl(railKey);
        if (!string.IsNullOrWhiteSpace(upstream) && !IsSelfGatewayLoop(upstream))
        {
            var client = _httpClientFactory.CreateClient(nameof(MessagingRailObApiGatewayService));
            var url = $"{upstream.TrimEnd('/')}/{relativePathAndQuery.TrimStart('/')}";
            try
            {
                using var response = await client.GetAsync(url, ct);
                var body = await response.Content.ReadAsStringAsync(ct);
                if (response.IsSuccessStatusCode && LooksLikeRailPayload(relativePathAndQuery, body))
                {
                    return (response.StatusCode, body,
                        response.Content.Headers.ContentType?.MediaType ?? "application/json");
                }

                _logger.LogWarning(
                    "Rail upstream GET {Url} returned {Status}; using RTGS connector fallback",
                    url, (int)response.StatusCode);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Rail upstream GET failed for {RailKey}", railKey);
            }
        }

        return await BuildInstitutionalGetAsync(railKey, relativePathAndQuery, ct);
    }

    public async Task<(HttpStatusCode StatusCode, string Body, string ContentType)> ProxyPostAsync(
        string railKey, string relativePath, string? jsonBody, CancellationToken ct = default)
    {
        var upstream = ResolveUpstreamBaseUrl(railKey);
        if (!string.IsNullOrWhiteSpace(upstream) && !IsSelfGatewayLoop(upstream))
        {
            var client = _httpClientFactory.CreateClient(nameof(MessagingRailObApiGatewayService));
            var url = $"{upstream.TrimEnd('/')}/{relativePath.TrimStart('/')}";
            try
            {
                using var content = new StringContent(jsonBody ?? "{}", System.Text.Encoding.UTF8, "application/json");
                using var response = await client.PostAsync(url, content, ct);
                var body = await response.Content.ReadAsStringAsync(ct);
                if (response.IsSuccessStatusCode)
                {
                    return (response.StatusCode, body,
                        response.Content.Headers.ContentType?.MediaType ?? "application/json");
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Rail upstream POST failed for {Url}", url);
            }
        }

        return (HttpStatusCode.BadGateway, "{\"success\":false,\"error\":\"upstream_unavailable\"}", "application/json");
    }

    private string? ResolveUpstreamBaseUrl(string railKey)
    {
        if (RailConfigKeys.TryGetValue(railKey, out var configKey))
        {
            return _configuration[$"MessagingRails:{configKey}:UpstreamGatewayUrl"]
                ?? _configuration[$"MessagingRails:{configKey}:GatewayUrl"]
                ?? Environment.GetEnvironmentVariable($"{configKey.ToUpperInvariant()}_GATEWAY_URL");
        }

        return _configuration[$"MessagingRails:{railKey}:UpstreamGatewayUrl"]
            ?? Environment.GetEnvironmentVariable($"{railKey}_GATEWAY_URL");
    }

    private async Task<(HttpStatusCode StatusCode, string Body, string ContentType)> BuildInstitutionalGetAsync(
        string railKey, string relativePathAndQuery, CancellationToken ct)
    {
        var path = relativePathAndQuery.Split('?', 2)[0];

        if (path.Equals("api/v1/messages", StringComparison.OrdinalIgnoreCase))
        {
            var queryText = relativePathAndQuery.Contains('?') ? relativePathAndQuery[(relativePathAndQuery.IndexOf('?') + 1)..] : "";
            if (!TryParseLedgerQuery(queryText, out var query))
                return (HttpStatusCode.BadRequest, "{\"success\":false,\"error\":\"invalid_message_query\"}", "application/json");
            return await QueryInstitutionalMessagesAsync(railKey, query.Uetr, false, ct, query);
        }

        if (path.StartsWith("api/v1/messages/", StringComparison.OrdinalIgnoreCase))
            return await QueryInstitutionalMessagesAsync(railKey, path["api/v1/messages/".Length..], false, ct);

        if (path.StartsWith("api/v1/correlation/uetr/", StringComparison.OrdinalIgnoreCase))
        {
            var uetr = path["api/v1/correlation/uetr/".Length..];
            return await QueryInstitutionalMessagesAsync(railKey, uetr, true, ct);
        }

        return (HttpStatusCode.NotFound, "[]", "application/json");
    }

    private async Task<(HttpStatusCode StatusCode, string Body, string ContentType)> QueryHealthAsync(string railKey, CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        var correlationId = Guid.NewGuid().ToString();
        var institutional = RailConfigKeys.TryGetValue(railKey, out var configKey) && configKey is "PASA" or "RTGS";
        var upstream = institutional
            ? _configuration["MessagingRails:InstitutionalRouting:RtgsConnectorBaseUrl"]
                ?? _configuration[$"MessagingRails:{configKey}:UpstreamGatewayUrl"]
                ?? "http://rtgs-connector.default.svc.cluster.local:8080"
            : ResolveUpstreamBaseUrl(railKey);
        var ready = false;
        var reason = "backend_not_configured";
        int? upstreamStatus = null;
        if (Uri.TryCreate(upstream, UriKind.Absolute, out var baseUri) &&
            baseUri.Scheme is "http" or "https" && string.IsNullOrEmpty(baseUri.UserInfo) &&
            string.IsNullOrEmpty(baseUri.Query) && string.IsNullOrEmpty(baseUri.Fragment) && !IsSelfGatewayLoop(upstream!))
        {
            using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
            deadline.CancelAfter(TimeSpan.FromSeconds(8));
            var client = _httpClientFactory.CreateClient(nameof(MessagingRailObApiGatewayService));
            var url = $"{upstream!.TrimEnd('/')}/{(institutional ? "health/ready" : "health")}";
            using var request = new HttpRequestMessage(HttpMethod.Get, url);
            request.Headers.TryAddWithoutValidation("X-Correlation-ID", correlationId);
            try
            {
                using var response = await client.SendAsync(request, HttpCompletionOption.ResponseHeadersRead, deadline.Token);
                upstreamStatus = (int)response.StatusCode;
                reason = "backend_unavailable";
                if (response.IsSuccessStatusCode)
                {
                    await response.Content.LoadIntoBufferAsync(65536, deadline.Token);
                    using var document = JsonDocument.Parse(await response.Content.ReadAsStringAsync(deadline.Token));
                    var root = document.RootElement;
                    if (root.ValueKind == JsonValueKind.Object && root.TryGetProperty("status", out var status) && status.ValueKind == JsonValueKind.String)
                    {
                        var state = status.GetString();
                        ready = institutional
                            ? string.Equals(state, "ready", StringComparison.OrdinalIgnoreCase) &&
                                root.TryGetProperty("ledger", out var ledger) && ledger.ValueKind == JsonValueKind.True &&
                                root.TryGetProperty("signer", out var signer) && signer.ValueKind == JsonValueKind.True
                            : string.Equals(state, "healthy", StringComparison.OrdinalIgnoreCase) || string.Equals(state, "ready", StringComparison.OrdinalIgnoreCase);
                        if ((root.TryGetProperty("success", out var success) && success.ValueKind == JsonValueKind.False) ||
                            (root.TryGetProperty("ok", out var ok) && ok.ValueKind == JsonValueKind.False)) ready = false;
                    }
                    reason = ready ? "backend_readiness_passed" : "invalid_readiness_response";
                }
            }
            catch (OperationCanceledException) when (!ct.IsCancellationRequested)
            {
                reason = "backend_timeout";
            }
            catch (HttpRequestException)
            {
                reason = "backend_transport_failure";
            }
            catch (JsonException)
            {
                reason = "invalid_readiness_response";
            }
        }
        if (!ready)
            _logger.LogWarning("Rail health check failed: {RailKey} {Reason} {UpstreamStatus} {CorrelationId}", railKey, reason, upstreamStatus, correlationId);
        var payload = new
        {
            status = ready ? "healthy" : "unavailable", connectorReady = ready,
            verificationScope = institutional ? "rtgs_connector_ledger_and_signer" : "configured_backend_health",
            bankConnectivityVerified = false, railKey, reason, upstreamStatus, correlationId,
            timestampUtc = DateTime.UtcNow
        };
        return (ready ? HttpStatusCode.OK : HttpStatusCode.ServiceUnavailable, JsonSerializer.Serialize(payload, JsonOptions), "application/json");
    }

    private sealed record LedgerReadRecord(
        [property: JsonRequired] string Uetr,
        [property: JsonRequired] string Rail,
        [property: JsonRequired] decimal Amount,
        [property: JsonRequired] string Currency,
        [property: JsonRequired] string State,
        string? RailReference,
        [property: JsonRequired] DateTime CreatedAt);

    private sealed record LedgerQuery(string? Uetr, string? Reference, string? MessageType,
        DateTimeOffset? FromDate, DateTimeOffset? ToDate, bool EndExclusive, int MaxResults)
    {
        public bool HasFilters => Reference is not null || MessageType is not null || FromDate is not null || ToDate is not null;
    }

    private static bool TryParseLedgerQuery(string text, out LedgerQuery query)
    {
        query = new(null, null, null, null, null, false, 500);
        var values = QueryHelpers.ParseQuery(text);
        var allowed = new HashSet<string>(StringComparer.OrdinalIgnoreCase) { "uetr", "reference", "messageType", "fromDate", "toDate", "maxResults" };
        if (values.Any(entry => !allowed.Contains(entry.Key) || entry.Value.Count != 1 || string.IsNullOrWhiteSpace(entry.Value.ToString()))) return false;
        string? Value(string key) => values.TryGetValue(key, out var value) && !string.IsNullOrWhiteSpace(value.ToString()) ? value.ToString().Trim() : null;
        var uetr = Value("uetr");
        if (uetr is not null && !Guid.TryParseExact(uetr, "D", out _)) return false;
        var limit = 500;
        if (Value("maxResults") is { } requestedLimit &&
            (!int.TryParse(requestedLimit, NumberStyles.None, CultureInfo.InvariantCulture, out limit) || limit < 1 || limit > 1000)) return false;
        bool ParseDate(string? value, out DateTimeOffset? parsed, out bool dateOnly)
        {
            parsed = null;
            dateOnly = false;
            if (value is null) return true;
            if (DateOnly.TryParseExact(value, "yyyy-MM-dd", CultureInfo.InvariantCulture, DateTimeStyles.None, out var date))
            {
                parsed = new DateTimeOffset(date.ToDateTime(TimeOnly.MinValue, DateTimeKind.Utc));
                dateOnly = true;
                return true;
            }
            if (!value.Contains('T') || !(value.EndsWith('Z') || (value.Length >= 6 && value[^3] == ':' && value[^6] is '+' or '-'))) return false;
            if (!DateTimeOffset.TryParse(value, CultureInfo.InvariantCulture, DateTimeStyles.None, out var timestamp)) return false;
            parsed = timestamp;
            return true;
        }
        if (!ParseDate(Value("fromDate"), out var from, out _) || !ParseDate(Value("toDate"), out var to, out var endExclusive)) return false;
        if (endExclusive && to.HasValue)
        {
            if (to.Value.Date == DateTime.MaxValue.Date) return false;
            to = to.Value.AddDays(1);
        }
        if (from.HasValue && to.HasValue && (endExclusive ? from >= to : from > to)) return false;
        query = new(uetr, Value("reference"), Value("messageType"), from, to, endExclusive, limit);
        return true;
    }

    private async Task<(HttpStatusCode StatusCode, string Body, string ContentType)> QueryInstitutionalMessagesAsync(
        string railKey, string? uetr, bool correlate, CancellationToken ct, LedgerQuery? query = null)
    {
        ct.ThrowIfCancellationRequested();
        var correlationId = Guid.NewGuid().ToString();
        (HttpStatusCode, string, string) Failure(HttpStatusCode status, string reason) =>
            (status, JsonSerializer.Serialize(new { success = false, error = reason, correlationId }, JsonOptions), "application/json");
        if (!RailConfigKeys.TryGetValue(railKey, out var configKey) || configKey is not ("PASA" or "RTGS"))
            return Failure(HttpStatusCode.ServiceUnavailable, "rail_backend_not_configured");
        if (uetr is not null && !Guid.TryParse(uetr, out _))
            return Failure(HttpStatusCode.BadRequest, "invalid_uetr");
        var rtgsBase = _configuration["MessagingRails:InstitutionalRouting:RtgsConnectorBaseUrl"]
            ?? "http://rtgs-connector.default.svc.cluster.local:8080";
        if (!Uri.TryCreate(rtgsBase, UriKind.Absolute, out var baseUri) || baseUri.Scheme is not ("http" or "https") ||
            !string.IsNullOrEmpty(baseUri.UserInfo) || !string.IsNullOrEmpty(baseUri.Query) || !string.IsNullOrEmpty(baseUri.Fragment) || IsSelfGatewayLoop(rtgsBase))
            return Failure(HttpStatusCode.ServiceUnavailable, "invalid_connector_configuration");
        var prefix = configKey == "PASA" ? "/api/pasa" : "/api/sarb/rtgs";
        var expectedRail = configKey == "PASA" ? "PASA_UNIVERSAL" : "SARB_RTGS_SAMOS";
        var suffix = uetr is null ? "?limit=500" : $"/{Uri.EscapeDataString(uetr)}";
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(TimeSpan.FromSeconds(8));
        var client = _httpClientFactory.CreateClient(nameof(MessagingRailObApiGatewayService));
        using var request = new HttpRequestMessage(HttpMethod.Get, $"{rtgsBase.TrimEnd('/')}{prefix}{suffix}");
        request.Headers.TryAddWithoutValidation("X-Correlation-ID", correlationId);
        try
        {
            using var response = await client.SendAsync(request, HttpCompletionOption.ResponseHeadersRead, deadline.Token);
            if (uetr is not null && response.StatusCode == HttpStatusCode.NotFound)
                return query is not null ? (HttpStatusCode.OK, "[]", "application/json") : correlate
                    ? (HttpStatusCode.OK, JsonSerializer.Serialize(new UetrCorrelationResult(false, uetr, []), JsonOptions), "application/json")
                    : Failure(HttpStatusCode.NotFound, "message_not_found");
            if (!response.IsSuccessStatusCode) throw new HttpRequestException("Connector query failed");
            await response.Content.LoadIntoBufferAsync(4 * 1024 * 1024, deadline.Token);
            using var document = JsonDocument.Parse(await response.Content.ReadAsStringAsync(deadline.Token));
            var root = document.RootElement;
            if (uetr is null ? root.ValueKind != JsonValueKind.Array : root.ValueKind != JsonValueKind.Object)
                throw new JsonException("Unexpected ledger response");
            var items = uetr is null ? root.EnumerateArray().ToArray() : [root];
            var messages = new List<RailMessage>();
            var correlated = new List<CorrelatedMessage>();
            foreach (var item in items)
            {
                var record = item.Deserialize<LedgerReadRecord>(JsonOptions) ?? throw new JsonException("Missing record");
                if (!Guid.TryParse(record.Uetr, out var recordId) || string.IsNullOrWhiteSpace(record.Currency) ||
                    string.IsNullOrWhiteSpace(record.State) || record.CreatedAt == default)
                    throw new JsonException("Incomplete ledger record");
                if (uetr is not null && recordId != Guid.Parse(uetr)) throw new JsonException("Mismatched UETR");
                if (record.CreatedAt.Kind == DateTimeKind.Unspecified && query is not null && (query.FromDate.HasValue || query.ToDate.HasValue))
                    throw new JsonException("Ledger timestamp timezone is required for date filters");
                if (!string.Equals(record.Rail, expectedRail, StringComparison.Ordinal))
                {
                    if (uetr is null) throw new JsonException("Wrong rail in ledger list");
                    if (query is not null) return (HttpStatusCode.OK, "[]", "application/json");
                    return Failure(HttpStatusCode.NotFound, "message_not_found_on_rail");
                }
                messages.Add(new RailMessage(record.Uetr, railKey, "SETTLEMENT", "UNKNOWN", record.Uetr,
                    null, null, record.Amount, record.Currency, null, record.RailReference, null, null,
                    item.GetRawText(), record.CreatedAt,
                    new Dictionary<string, object> { ["source"] = "rtgs_connector_ledger", ["timestampSource"] = "createdAt", ["dateFilterSource"] = "createdAt", ["state"] = record.State }));
                correlated.Add(new CorrelatedMessage(record.Uetr, "SETTLEMENT", railKey, record.CreatedAt, record.State));
            }
            if (query is not null)
            {
                if (uetr is null && items.Length >= 500 && (query.HasFilters || query.MaxResults > 500))
                    return Failure(HttpStatusCode.BadGateway, "ledger_query_coverage_incomplete");
                messages = messages.Where(message =>
                    (query.Reference is null || string.Equals(message.Reference, query.Reference, StringComparison.Ordinal)) &&
                    (query.MessageType is null || string.Equals(message.MessageType, query.MessageType, StringComparison.OrdinalIgnoreCase)) &&
                    (!query.FromDate.HasValue || new DateTimeOffset(message.ReceivedAt.ToUniversalTime()) >= query.FromDate.Value) &&
                    (!query.ToDate.HasValue || (query.EndExclusive
                        ? new DateTimeOffset(message.ReceivedAt.ToUniversalTime()) < query.ToDate.Value
                        : new DateTimeOffset(message.ReceivedAt.ToUniversalTime()) <= query.ToDate.Value)))
                    .Take(query.MaxResults).ToList();
            }
            object payload = correlate ? new UetrCorrelationResult(true, uetr!, correlated) : query is not null || uetr is null ? messages : messages.Single();
            return (HttpStatusCode.OK, JsonSerializer.Serialize(payload, JsonOptions), "application/json");
        }
        catch (OperationCanceledException) when (!ct.IsCancellationRequested)
        {
            _logger.LogWarning("Ledger query timed out: {RailKey} {CorrelationId}", railKey, correlationId);
            return Failure(HttpStatusCode.GatewayTimeout, "ledger_query_timeout");
        }
        catch (Exception error) when (error is HttpRequestException or JsonException)
        {
            _logger.LogWarning("Ledger query failed: {RailKey} {FailureType} {CorrelationId}", railKey, error.GetType().Name, correlationId);
            return Failure(HttpStatusCode.BadGateway, "ledger_query_failed");
        }
    }

    private static bool IsSelfGatewayLoop(string upstreamBase) =>
        upstreamBase.Contains("/api/v1/gateway/messaging-rail/", StringComparison.OrdinalIgnoreCase);

    private static bool LooksLikeRailPayload(string relativePathAndQuery, string body)
    {
        if (!relativePathAndQuery.StartsWith("api/v1/messages", StringComparison.OrdinalIgnoreCase))
            return true;

        if (string.IsNullOrWhiteSpace(body))
            return false;

        try
        {
            using var doc = JsonDocument.Parse(body);
            return doc.RootElement.ValueKind == JsonValueKind.Array
                || (doc.RootElement.ValueKind == JsonValueKind.Object && doc.RootElement.TryGetProperty("messageId", out _));
        }
        catch (JsonException)
        {
            return false;
        }
    }
}
=======
using System.Net;
using System.Globalization;
using System.Text.Json;
using System.Text.Json.Serialization;
using Microsoft.AspNetCore.WebUtilities;
using MessagingRail.Adapters.Module.Abstractions;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace MessagingRail.Adapters.Module.Services;

public interface IMessagingRailObApiGatewayService
{
    Task<(HttpStatusCode StatusCode, string Body, string ContentType)> ProxyGetAsync(
        string railKey, string relativePathAndQuery, CancellationToken ct = default);

    Task<(HttpStatusCode StatusCode, string Body, string ContentType)> ProxyPostAsync(
        string railKey, string relativePath, string? jsonBody, CancellationToken ct = default);
}

public sealed class MessagingRailObApiGatewayService : IMessagingRailObApiGatewayService
{
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNameCaseInsensitive = true,
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase
    };

    private static readonly Dictionary<string, string> RailConfigKeys =
        new(StringComparer.OrdinalIgnoreCase)
        {
            ["PASA"] = "PASA",
            ["PASA_SETTLEMENT"] = "PASA",
            ["PASA_EFT"] = "PASA",
            ["PASA_EFT_SAMEDAY"] = "PASA",
            ["RTGS"] = "RTGS",
            ["SARB_RTGS"] = "RTGS",
            ["SAMOS_RTGS"] = "RTGS",
            ["RTC"] = "RTC",
            ["DEBICHECK"] = "DEBICHECK",
            ["PAYSHAP"] = "PayShap",
            ["ACH"] = "ACH",
            ["FEDWIRE"] = "Fedwire",
            ["FEDNOW"] = "FEDNOW",
            ["CHIPS"] = "CHIPS",
            ["CHAPS"] = "CHAPS",
            ["BACS"] = "BACS",
            ["FPS"] = "FPS",
            ["LYNX"] = "LYNX",
            ["ACSS"] = "ACSS",
            ["INTERAC"] = "INTERAC",
            ["SEPA"] = "SEPA",
            ["SEPA_SCT"] = "SEPA",
            ["SEPA_INST"] = "SEPA_INST",
            ["TARGET2"] = "TARGET2",
            ["UAEFTS"] = "UAEFTS",
            ["IPP"] = "IPP",
            ["SWIFT"] = "SWIFT",
            ["SWIFT_GPI"] = "SWIFT",
            ["SWIFT_MT103"] = "SWIFT",
            ["SWIFT_PACS008"] = "SWIFT",
            ["AKOPAY"] = "AKOPAY",
            ["OMNIBRIDGE"] = "OMNIBRIDGE",
            ["OPEN_BANKING_SA"] = "OPEN_BANKING_SA",
            ["OPEN_BANKING_PSD2"] = "OPEN_BANKING_PSD2",
            ["FIX"] = "FIX",
            ["FPML"] = "FpML",
            ["CARD_SETTLEMENT"] = "CardSettlement",
            ["BTC_ONCHAIN"] = "BTC_ONCHAIN",
            ["ETH_ONCHAIN"] = "ETH_ONCHAIN",
            ["USDT_TRC20"] = "USDT_TRC20",
            ["USDT_ERC20"] = "USDT_ERC20",
            ["USDC_ERC20"] = "USDC_ERC20",
            ["BNB_BSC"] = "BNB_BSC",
            ["SOL_ONCHAIN"] = "SOL_ONCHAIN",
            ["DLT"] = "BTC_ONCHAIN"
        };

    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;
    private readonly ILogger<MessagingRailObApiGatewayService> _logger;

    public MessagingRailObApiGatewayService(
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration,
        ILogger<MessagingRailObApiGatewayService> logger)
    {
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<(HttpStatusCode StatusCode, string Body, string ContentType)> ProxyGetAsync(
        string railKey, string relativePathAndQuery, CancellationToken ct = default)
    {
        if (relativePathAndQuery.Split('?', 2)[0].Trim('/').Equals("health", StringComparison.OrdinalIgnoreCase))
            return await QueryHealthAsync(railKey, ct);

        var upstream = ResolveUpstreamBaseUrl(railKey);
        if (!string.IsNullOrWhiteSpace(upstream) && !IsSelfGatewayLoop(upstream))
        {
            var client = _httpClientFactory.CreateClient(nameof(MessagingRailObApiGatewayService));
            var url = $"{upstream.TrimEnd('/')}/{relativePathAndQuery.TrimStart('/')}";
            try
            {
                using var response = await client.GetAsync(url, ct);
                var body = await response.Content.ReadAsStringAsync(ct);
                if (response.IsSuccessStatusCode && LooksLikeRailPayload(relativePathAndQuery, body))
                {
                    return (response.StatusCode, body,
                        response.Content.Headers.ContentType?.MediaType ?? "application/json");
                }

                _logger.LogWarning(
                    "Rail upstream GET {Url} returned {Status}; using RTGS connector fallback",
                    url, (int)response.StatusCode);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Rail upstream GET failed for {RailKey}", railKey);
            }
        }

        return await BuildInstitutionalGetAsync(railKey, relativePathAndQuery, ct);
    }

    public async Task<(HttpStatusCode StatusCode, string Body, string ContentType)> ProxyPostAsync(
        string railKey, string relativePath, string? jsonBody, CancellationToken ct = default)
    {
        var upstream = ResolveUpstreamBaseUrl(railKey);
        if (!string.IsNullOrWhiteSpace(upstream) && !IsSelfGatewayLoop(upstream))
        {
            var client = _httpClientFactory.CreateClient(nameof(MessagingRailObApiGatewayService));
            var url = $"{upstream.TrimEnd('/')}/{relativePath.TrimStart('/')}";
            try
            {
                using var content = new StringContent(jsonBody ?? "{}", System.Text.Encoding.UTF8, "application/json");
                using var response = await client.PostAsync(url, content, ct);
                var body = await response.Content.ReadAsStringAsync(ct);
                if (response.IsSuccessStatusCode)
                {
                    return (response.StatusCode, body,
                        response.Content.Headers.ContentType?.MediaType ?? "application/json");
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Rail upstream POST failed for {Url}", url);
            }
        }

        return (HttpStatusCode.BadGateway, "{\"success\":false,\"error\":\"upstream_unavailable\"}", "application/json");
    }

    private string? ResolveUpstreamBaseUrl(string railKey)
    {
        if (RailConfigKeys.TryGetValue(railKey, out var configKey))
        {
            return _configuration[$"MessagingRails:{configKey}:UpstreamGatewayUrl"]
                ?? _configuration[$"MessagingRails:{configKey}:GatewayUrl"]
                ?? Environment.GetEnvironmentVariable($"{configKey.ToUpperInvariant()}_GATEWAY_URL");
        }

        return _configuration[$"MessagingRails:{railKey}:UpstreamGatewayUrl"]
            ?? Environment.GetEnvironmentVariable($"{railKey}_GATEWAY_URL");
    }

    private async Task<(HttpStatusCode StatusCode, string Body, string ContentType)> BuildInstitutionalGetAsync(
        string railKey, string relativePathAndQuery, CancellationToken ct)
    {
        var path = relativePathAndQuery.Split('?', 2)[0];

        if (path.Equals("api/v1/messages", StringComparison.OrdinalIgnoreCase))
        {
            var queryText = relativePathAndQuery.Contains('?') ? relativePathAndQuery[(relativePathAndQuery.IndexOf('?') + 1)..] : "";
            if (!TryParseLedgerQuery(queryText, out var query))
                return (HttpStatusCode.BadRequest, "{\"success\":false,\"error\":\"invalid_message_query\"}", "application/json");
            return await QueryInstitutionalMessagesAsync(railKey, query.Uetr, false, ct, query);
        }

        if (path.StartsWith("api/v1/messages/", StringComparison.OrdinalIgnoreCase))
            return await QueryInstitutionalMessagesAsync(railKey, path["api/v1/messages/".Length..], false, ct);

        if (path.StartsWith("api/v1/correlation/uetr/", StringComparison.OrdinalIgnoreCase))
        {
            var uetr = path["api/v1/correlation/uetr/".Length..];
            return await QueryInstitutionalMessagesAsync(railKey, uetr, true, ct);
        }

        return (HttpStatusCode.NotFound, "[]", "application/json");
    }

    private async Task<(HttpStatusCode StatusCode, string Body, string ContentType)> QueryHealthAsync(string railKey, CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        var correlationId = Guid.NewGuid().ToString();
        var institutional = RailConfigKeys.TryGetValue(railKey, out var configKey) && configKey is "PASA" or "RTGS";
        var upstream = institutional
            ? _configuration["MessagingRails:InstitutionalRouting:RtgsConnectorBaseUrl"]
                ?? _configuration[$"MessagingRails:{configKey}:UpstreamGatewayUrl"]
                ?? "http://rtgs-connector.default.svc.cluster.local:8080"
            : ResolveUpstreamBaseUrl(railKey);
        var ready = false;
        var reason = "backend_not_configured";
        int? upstreamStatus = null;
        if (Uri.TryCreate(upstream, UriKind.Absolute, out var baseUri) &&
            baseUri.Scheme is "http" or "https" && string.IsNullOrEmpty(baseUri.UserInfo) &&
            string.IsNullOrEmpty(baseUri.Query) && string.IsNullOrEmpty(baseUri.Fragment) && !IsSelfGatewayLoop(upstream!))
        {
            using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
            deadline.CancelAfter(TimeSpan.FromSeconds(8));
            var client = _httpClientFactory.CreateClient(nameof(MessagingRailObApiGatewayService));
            var url = $"{upstream!.TrimEnd('/')}/{(institutional ? "health/ready" : "health")}";
            using var request = new HttpRequestMessage(HttpMethod.Get, url);
            request.Headers.TryAddWithoutValidation("X-Correlation-ID", correlationId);
            try
            {
                using var response = await client.SendAsync(request, HttpCompletionOption.ResponseHeadersRead, deadline.Token);
                upstreamStatus = (int)response.StatusCode;
                reason = "backend_unavailable";
                if (response.IsSuccessStatusCode)
                {
                    await response.Content.LoadIntoBufferAsync(65536, deadline.Token);
                    using var document = JsonDocument.Parse(await response.Content.ReadAsStringAsync(deadline.Token));
                    var root = document.RootElement;
                    if (root.ValueKind == JsonValueKind.Object && root.TryGetProperty("status", out var status) && status.ValueKind == JsonValueKind.String)
                    {
                        var state = status.GetString();
                        ready = institutional
                            ? string.Equals(state, "ready", StringComparison.OrdinalIgnoreCase) &&
                                root.TryGetProperty("ledger", out var ledger) && ledger.ValueKind == JsonValueKind.True &&
                                root.TryGetProperty("signer", out var signer) && signer.ValueKind == JsonValueKind.True
                            : string.Equals(state, "healthy", StringComparison.OrdinalIgnoreCase) || string.Equals(state, "ready", StringComparison.OrdinalIgnoreCase);
                        if ((root.TryGetProperty("success", out var success) && success.ValueKind == JsonValueKind.False) ||
                            (root.TryGetProperty("ok", out var ok) && ok.ValueKind == JsonValueKind.False)) ready = false;
                    }
                    reason = ready ? "backend_readiness_passed" : "invalid_readiness_response";
                }
            }
            catch (OperationCanceledException) when (!ct.IsCancellationRequested)
            {
                reason = "backend_timeout";
            }
            catch (HttpRequestException)
            {
                reason = "backend_transport_failure";
            }
            catch (JsonException)
            {
                reason = "invalid_readiness_response";
            }
        }
        if (!ready)
            _logger.LogWarning("Rail health check failed: {RailKey} {Reason} {UpstreamStatus} {CorrelationId}", railKey, reason, upstreamStatus, correlationId);
        var payload = new
        {
            status = ready ? "healthy" : "unavailable", connectorReady = ready,
            verificationScope = institutional ? "rtgs_connector_ledger_and_signer" : "configured_backend_health",
            bankConnectivityVerified = false, railKey, reason, upstreamStatus, correlationId,
            timestampUtc = DateTime.UtcNow
        };
        return (ready ? HttpStatusCode.OK : HttpStatusCode.ServiceUnavailable, JsonSerializer.Serialize(payload, JsonOptions), "application/json");
    }

    private sealed record LedgerReadRecord(
        [property: JsonRequired] string Uetr,
        [property: JsonRequired] string Rail,
        [property: JsonRequired] decimal Amount,
        [property: JsonRequired] string Currency,
        [property: JsonRequired] string State,
        string? RailReference,
        [property: JsonRequired] DateTime CreatedAt);

    private sealed record LedgerQuery(string? Uetr, string? Reference, string? MessageType,
        DateTimeOffset? FromDate, DateTimeOffset? ToDate, bool EndExclusive, int MaxResults)
    {
        public bool HasFilters => Reference is not null || MessageType is not null || FromDate is not null || ToDate is not null;
    }

    private static bool TryParseLedgerQuery(string text, out LedgerQuery query)
    {
        query = new(null, null, null, null, null, false, 500);
        var values = QueryHelpers.ParseQuery(text);
        var allowed = new HashSet<string>(StringComparer.OrdinalIgnoreCase) { "uetr", "reference", "messageType", "fromDate", "toDate", "maxResults" };
        if (values.Any(entry => !allowed.Contains(entry.Key) || entry.Value.Count != 1 || string.IsNullOrWhiteSpace(entry.Value.ToString()))) return false;
        string? Value(string key) => values.TryGetValue(key, out var value) && !string.IsNullOrWhiteSpace(value.ToString()) ? value.ToString().Trim() : null;
        var uetr = Value("uetr");
        if (uetr is not null && !Guid.TryParseExact(uetr, "D", out _)) return false;
        var limit = 500;
        if (Value("maxResults") is { } requestedLimit &&
            (!int.TryParse(requestedLimit, NumberStyles.None, CultureInfo.InvariantCulture, out limit) || limit < 1 || limit > 1000)) return false;
        bool ParseDate(string? value, out DateTimeOffset? parsed, out bool dateOnly)
        {
            parsed = null;
            dateOnly = false;
            if (value is null) return true;
            if (DateOnly.TryParseExact(value, "yyyy-MM-dd", CultureInfo.InvariantCulture, DateTimeStyles.None, out var date))
            {
                parsed = new DateTimeOffset(date.ToDateTime(TimeOnly.MinValue, DateTimeKind.Utc));
                dateOnly = true;
                return true;
            }
            if (!value.Contains('T') || !(value.EndsWith('Z') || (value.Length >= 6 && value[^3] == ':' && value[^6] is '+' or '-'))) return false;
            if (!DateTimeOffset.TryParse(value, CultureInfo.InvariantCulture, DateTimeStyles.None, out var timestamp)) return false;
            parsed = timestamp;
            return true;
        }
        if (!ParseDate(Value("fromDate"), out var from, out _) || !ParseDate(Value("toDate"), out var to, out var endExclusive)) return false;
        if (endExclusive && to.HasValue)
        {
            if (to.Value.Date == DateTime.MaxValue.Date) return false;
            to = to.Value.AddDays(1);
        }
        if (from.HasValue && to.HasValue && (endExclusive ? from >= to : from > to)) return false;
        query = new(uetr, Value("reference"), Value("messageType"), from, to, endExclusive, limit);
        return true;
    }

    private async Task<(HttpStatusCode StatusCode, string Body, string ContentType)> QueryInstitutionalMessagesAsync(
        string railKey, string? uetr, bool correlate, CancellationToken ct, LedgerQuery? query = null)
    {
        ct.ThrowIfCancellationRequested();
        var correlationId = Guid.NewGuid().ToString();
        (HttpStatusCode, string, string) Failure(HttpStatusCode status, string reason) =>
            (status, JsonSerializer.Serialize(new { success = false, error = reason, correlationId }, JsonOptions), "application/json");
        if (!RailConfigKeys.TryGetValue(railKey, out var configKey) || configKey is not ("PASA" or "RTGS"))
            return Failure(HttpStatusCode.ServiceUnavailable, "rail_backend_not_configured");
        if (uetr is not null && !Guid.TryParse(uetr, out _))
            return Failure(HttpStatusCode.BadRequest, "invalid_uetr");
        var rtgsBase = _configuration["MessagingRails:InstitutionalRouting:RtgsConnectorBaseUrl"]
            ?? "http://rtgs-connector.default.svc.cluster.local:8080";
        if (!Uri.TryCreate(rtgsBase, UriKind.Absolute, out var baseUri) || baseUri.Scheme is not ("http" or "https") ||
            !string.IsNullOrEmpty(baseUri.UserInfo) || !string.IsNullOrEmpty(baseUri.Query) || !string.IsNullOrEmpty(baseUri.Fragment) || IsSelfGatewayLoop(rtgsBase))
            return Failure(HttpStatusCode.ServiceUnavailable, "invalid_connector_configuration");
        var prefix = configKey == "PASA" ? "/api/pasa" : "/api/sarb/rtgs";
        var expectedRail = configKey == "PASA" ? "PASA_UNIVERSAL" : "SARB_RTGS_SAMOS";
        var suffix = uetr is null ? "?limit=500" : $"/{Uri.EscapeDataString(uetr)}";
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(TimeSpan.FromSeconds(8));
        var client = _httpClientFactory.CreateClient(nameof(MessagingRailObApiGatewayService));
        using var request = new HttpRequestMessage(HttpMethod.Get, $"{rtgsBase.TrimEnd('/')}{prefix}{suffix}");
        request.Headers.TryAddWithoutValidation("X-Correlation-ID", correlationId);
        try
        {
            using var response = await client.SendAsync(request, HttpCompletionOption.ResponseHeadersRead, deadline.Token);
            if (uetr is not null && response.StatusCode == HttpStatusCode.NotFound)
                return query is not null ? (HttpStatusCode.OK, "[]", "application/json") : correlate
                    ? (HttpStatusCode.OK, JsonSerializer.Serialize(new UetrCorrelationResult(false, uetr, []), JsonOptions), "application/json")
                    : Failure(HttpStatusCode.NotFound, "message_not_found");
            if (!response.IsSuccessStatusCode) throw new HttpRequestException("Connector query failed");
            await response.Content.LoadIntoBufferAsync(4 * 1024 * 1024, deadline.Token);
            using var document = JsonDocument.Parse(await response.Content.ReadAsStringAsync(deadline.Token));
            var root = document.RootElement;
            if (uetr is null ? root.ValueKind != JsonValueKind.Array : root.ValueKind != JsonValueKind.Object)
                throw new JsonException("Unexpected ledger response");
            var items = uetr is null ? root.EnumerateArray().ToArray() : [root];
            var messages = new List<RailMessage>();
            var correlated = new List<CorrelatedMessage>();
            foreach (var item in items)
            {
                var record = item.Deserialize<LedgerReadRecord>(JsonOptions) ?? throw new JsonException("Missing record");
                if (!Guid.TryParse(record.Uetr, out var recordId) || string.IsNullOrWhiteSpace(record.Currency) ||
                    string.IsNullOrWhiteSpace(record.State) || record.CreatedAt == default)
                    throw new JsonException("Incomplete ledger record");
                if (uetr is not null && recordId != Guid.Parse(uetr)) throw new JsonException("Mismatched UETR");
                if (record.CreatedAt.Kind == DateTimeKind.Unspecified && query is not null && (query.FromDate.HasValue || query.ToDate.HasValue))
                    throw new JsonException("Ledger timestamp timezone is required for date filters");
                if (!string.Equals(record.Rail, expectedRail, StringComparison.Ordinal))
                {
                    if (uetr is null) throw new JsonException("Wrong rail in ledger list");
                    if (query is not null) return (HttpStatusCode.OK, "[]", "application/json");
                    return Failure(HttpStatusCode.NotFound, "message_not_found_on_rail");
                }
                messages.Add(new RailMessage(record.Uetr, railKey, "SETTLEMENT", "UNKNOWN", record.Uetr,
                    null, null, record.Amount, record.Currency, null, record.RailReference, null, null,
                    item.GetRawText(), record.CreatedAt,
                    new Dictionary<string, object> { ["source"] = "rtgs_connector_ledger", ["timestampSource"] = "createdAt", ["dateFilterSource"] = "createdAt", ["state"] = record.State }));
                correlated.Add(new CorrelatedMessage(record.Uetr, "SETTLEMENT", railKey, record.CreatedAt, record.State));
            }
            if (query is not null)
            {
                if (uetr is null && items.Length >= 500 && (query.HasFilters || query.MaxResults > 500))
                    return Failure(HttpStatusCode.BadGateway, "ledger_query_coverage_incomplete");
                messages = messages.Where(message =>
                    (query.Reference is null || string.Equals(message.Reference, query.Reference, StringComparison.Ordinal)) &&
                    (query.MessageType is null || string.Equals(message.MessageType, query.MessageType, StringComparison.OrdinalIgnoreCase)) &&
                    (!query.FromDate.HasValue || new DateTimeOffset(message.ReceivedAt.ToUniversalTime()) >= query.FromDate.Value) &&
                    (!query.ToDate.HasValue || (query.EndExclusive
                        ? new DateTimeOffset(message.ReceivedAt.ToUniversalTime()) < query.ToDate.Value
                        : new DateTimeOffset(message.ReceivedAt.ToUniversalTime()) <= query.ToDate.Value)))
                    .Take(query.MaxResults).ToList();
            }
            object payload = correlate ? new UetrCorrelationResult(true, uetr!, correlated) : query is not null || uetr is null ? messages : messages.Single();
            return (HttpStatusCode.OK, JsonSerializer.Serialize(payload, JsonOptions), "application/json");
        }
        catch (OperationCanceledException) when (!ct.IsCancellationRequested)
        {
            _logger.LogWarning("Ledger query timed out: {RailKey} {CorrelationId}", railKey, correlationId);
            return Failure(HttpStatusCode.GatewayTimeout, "ledger_query_timeout");
        }
        catch (Exception error) when (error is HttpRequestException or JsonException)
        {
            _logger.LogWarning("Ledger query failed: {RailKey} {FailureType} {CorrelationId}", railKey, error.GetType().Name, correlationId);
            return Failure(HttpStatusCode.BadGateway, "ledger_query_failed");
        }
    }

    private static bool IsSelfGatewayLoop(string upstreamBase) =>
        upstreamBase.Contains("/api/v1/gateway/messaging-rail/", StringComparison.OrdinalIgnoreCase);

    private static bool LooksLikeRailPayload(string relativePathAndQuery, string body)
    {
        if (!relativePathAndQuery.StartsWith("api/v1/messages", StringComparison.OrdinalIgnoreCase))
            return true;

        if (string.IsNullOrWhiteSpace(body))
            return false;

        try
        {
            using var doc = JsonDocument.Parse(body);
            return doc.RootElement.ValueKind == JsonValueKind.Array
                || (doc.RootElement.ValueKind == JsonValueKind.Object && doc.RootElement.TryGetProperty("messageId", out _));
        }
        catch (JsonException)
        {
            return false;
        }
    }
}
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
