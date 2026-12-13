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
            ["RTGS"] = "RTGS",
            ["SARB_RTGS"] = "RTGS",
            ["ACH"] = "ACH",
            ["FIX"] = "FIX",
            ["FPML"] = "FpML",
            ["CARD_SETTLEMENT"] = "CardSettlement"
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

                var translated = await TryInstitutionalIngestTranslationAsync(railKey, relativePath, jsonBody, ct);
        if (translated is not null) return translated.Value;

        return (HttpStatusCode.BadGateway, "{\"success\":false,\"error\":\"upstream_unavailable\"}", "application/json");
    }

    /// <summary>
    /// Vendor-neutral ingest -> rail-native translation for the institutional rails.
    /// The RTGS connector upstream speaks rail-native settlement contracts
    /// (/api/pasa/universal/settle, /api/sarb/rtgs/settle), not the vendor-neutral
    /// ingest surface. This seam performs the translation with evidence fidelity:
    ///   - missing/invalid instruction fields  -> determinate REJECTED, nothing was submitted
    ///   - connector responses carrying a real APO state are mapped honestly, even when the
    ///     connector returns 5xx for a business-level FAILED settlement (evidence preserved)
    ///   - unparseable/absent evidence          -> null (caller falls through to 502 unknown)
    /// </summary>
    private async Task<(HttpStatusCode StatusCode, string Body, string ContentType)?> TryInstitutionalIngestTranslationAsync(
        string railKey, string relativePath, string? jsonBody, CancellationToken ct)
    {
        if (!RailConfigKeys.TryGetValue(railKey, out var configKey) || configKey is not ("PASA" or "RTGS"))
            return null;
        if (!relativePath.Trim('/').Equals("api/v1/messages/ingest", StringComparison.OrdinalIgnoreCase))
            return null;
        if (string.IsNullOrWhiteSpace(jsonBody))
            return null;

        static string Reject(string rail, string reason) => JsonSerializer.Serialize(new
        {
            success = false, ingestionState = "REJECTED", errorMessage = reason, rail,
            evidence = "gateway_translation_validation", timestampUtc = DateTime.UtcNow
        }, JsonOptions);

        JsonElement root;
        try { root = JsonSerializer.Deserialize<JsonElement>(jsonBody, JsonOptions); }
        catch (JsonException) { return (HttpStatusCode.OK, Reject(railKey, "unparseable ingest payload"), "application/json"); }

        static string? Str(JsonElement el, string name) =>
            el.ValueKind == JsonValueKind.Object && el.TryGetProperty(name, out var v) && v.ValueKind == JsonValueKind.String
                ? v.GetString() : null;

        var messageId = Str(root, "messageId");
        var uetr = Str(root, "uetr");
        var senderBic = Str(root, "senderBic");
        var receiverBic = Str(root, "receiverBic");
        var reference = Str(root, "reference");
        decimal? amount = root.ValueKind == JsonValueKind.Object && root.TryGetProperty("amount", out var a) && a.ValueKind == JsonValueKind.Number
            ? a.GetDecimal() : null;
        var currency = Str(root, "currency");

        string? beneficiary = null, destination = null, debtorAccount = null, branchCode = null;
        if (Str(root, "rawContent") is { } raw && !string.IsNullOrWhiteSpace(raw))
        {
            try
            {
                var inner = JsonSerializer.Deserialize<JsonElement>(raw, JsonOptions);
                beneficiary = Str(inner, "beneficiary");
                destination = Str(inner, "destination");
                if (inner.ValueKind == JsonValueKind.Object && inner.TryGetProperty("routing", out var routing) && routing.ValueKind == JsonValueKind.Object)
                {
                    string? Rt(params string[] keys)
                    {
                        foreach (var key in keys)
                            if (routing.TryGetProperty(key, out var v) && v.ValueKind == JsonValueKind.String && !string.IsNullOrWhiteSpace(v.GetString()))
                                return v.GetString();
                        return null;
                    }
                    debtorAccount = Rt("debtorAccount", "senderAccount", "fundingAccount", "debtorAccountNumber");
                    branchCode = Rt("branchCode", "branch", "universalBranchCode");
                    destination ??= Rt("accountNumber", "creditorAccount", "beneficiaryAccount");
                }
            }
            catch (JsonException) { /* rawContent not JSON — fields stay absent, validation below rejects honestly */ }
        }

        var missing = new List<string>();
        if (!Guid.TryParse(uetr, out _)) missing.Add("uetr (valid UUID)");
        if (string.IsNullOrWhiteSpace(senderBic)) missing.Add("senderBic");
        if (string.IsNullOrWhiteSpace(receiverBic)) missing.Add("receiverBic");
        if (string.IsNullOrWhiteSpace(beneficiary)) missing.Add("beneficiary (rawContent)");
        if (string.IsNullOrWhiteSpace(destination)) missing.Add("destination/accountNumber");
        if (string.IsNullOrWhiteSpace(debtorAccount)) missing.Add("routing.debtorAccount");
        if (string.IsNullOrWhiteSpace(branchCode)) missing.Add("routing.branchCode");
        if (amount is null or <= 0) missing.Add("amount");
        if (string.IsNullOrWhiteSpace(currency)) missing.Add("currency");
        if (missing.Count > 0)
        {
            _logger.LogWarning("Ingest translation validation failed for {RailKey}: {Missing}", railKey, string.Join(", ", missing));
            return (HttpStatusCode.OK, Reject(railKey, $"instruction untranslatable, missing: {string.Join(", ", missing)}"), "application/json");
        }

        var rtgsBase = _configuration["MessagingRails:InstitutionalRouting:RtgsConnectorBaseUrl"]
            ?? "http://rtgs-connector.default.svc.cluster.local:8080";
        if (!Uri.TryCreate(rtgsBase, UriKind.Absolute, out var baseUri) || baseUri.Scheme is not ("http" or "https") ||
            !string.IsNullOrEmpty(baseUri.UserInfo) || IsSelfGatewayLoop(rtgsBase))
            return null;

        var isPasa = configKey == "PASA";
        object nativeRequest;
        if (isPasa)
        {
            var nodeDeskId = _configuration["MessagingRails:PASA:NodeDeskId"]
                ?? Environment.GetEnvironmentVariable("PASA_NODE_DESK_ID") ?? "USETTL-NODEDESK";
            nativeRequest = new
            {
                uetr, debtorName = senderBic, debtorBic = senderBic, debtorAccount,
                creditorName = beneficiary, creditorBic = receiverBic, creditorAccount = destination,
                branchCode, amount = amount!.Value, currency, nodeDeskId,
                remittanceInformation = reference ?? messageId, requestingIdentity = "stp-module"
            };
        }
        else
        {
            nativeRequest = new
            {
                uetr, debtorName = senderBic, debtorBic = senderBic, debtorAccount,
                creditorName = beneficiary, creditorBic = receiverBic, creditorAccount = destination,
                branchCode, amount = amount!.Value, currency, purpose = "TREA",
                remittanceInformation = reference ?? messageId, requestingIdentity = "stp-module"
            };
        }

        var url = $"{rtgsBase.TrimEnd('/')}/{(isPasa ? "api/pasa/universal/settle" : "api/sarb/rtgs/settle")}";
        var correlationId = Guid.NewGuid().ToString();
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(TimeSpan.FromSeconds(30));
        try
        {
            var client = _httpClientFactory.CreateClient(nameof(MessagingRailObApiGatewayService));
            using var request = new HttpRequestMessage(HttpMethod.Post, url)
            { Content = new StringContent(JsonSerializer.Serialize(nativeRequest, JsonOptions), System.Text.Encoding.UTF8, "application/json") };
            request.Headers.TryAddWithoutValidation("X-Correlation-ID", correlationId);
            using var response = await client.SendAsync(request, deadline.Token);
            var nativeBody = await response.Content.ReadAsStringAsync(deadline.Token);

            // The connector returns 502 even for business-level FAILED settlements — the APO
            // state in the body is the evidence, not the HTTP status. Parse regardless.
            JsonElement native;
            try { native = JsonSerializer.Deserialize<JsonElement>(nativeBody, JsonOptions); }
            catch (JsonException)
            {
                _logger.LogWarning("Connector returned unparseable body ({Status}) for {RailKey} {CorrelationId}", (int)response.StatusCode, railKey, correlationId);
                return null;
            }
            var state = Str(native, "state");
            if (state is null)
                return null; // No APO evidence at all — true unknown, fall through to 502.

            var railRef = Str(native, "pasaReference") ?? Str(native, "samosReference");
            var rejectReason = Str(native, "rejectReason");
            if (state is "VISIBLE" or "DEPENDABLE" or "AVAILABLE" or "SPENDABLE")
            {
                var accepted = JsonSerializer.Serialize(new
                {
                    success = true, ingestionState = "ACCEPTED", messageId, correlatedUetr = uetr,
                    railReference = railRef, apoState = state, rail = railKey,
                    evidence = "rtgs_connector_apo", correlationId, timestampUtc = DateTime.UtcNow
                }, JsonOptions);
                return (HttpStatusCode.OK, accepted, "application/json");
            }
            if (state == "FAILED")
            {
                var failed = JsonSerializer.Serialize(new
                {
                    success = false, ingestionState = "FAILED", messageId, correlatedUetr = uetr,
                    errorMessage = rejectReason ?? "rail settlement failed", railReference = railRef,
                    rail = railKey, evidence = "rtgs_connector_apo", correlationId, timestampUtc = DateTime.UtcNow
                }, JsonOptions);
                return (HttpStatusCode.OK, failed, "application/json");
            }
            return null; // UNKNOWN or unrecognised — true unknown, fall through to 502.
        }
        catch (OperationCanceledException) when (!ct.IsCancellationRequested)
        {
            _logger.LogWarning("Connector translation timed out for {RailKey} {CorrelationId}", railKey, correlationId);
            return null;
        }
        catch (HttpRequestException ex)
        {
            _logger.LogWarning(ex, "Connector translation transport failure for {RailKey} {CorrelationId}", railKey, correlationId);
            return null;
        }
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
