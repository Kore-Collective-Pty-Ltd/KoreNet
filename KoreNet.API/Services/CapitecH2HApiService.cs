using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using KoreNet.API.Models;

namespace KoreNet.API.Services;

public class CapitecH2HApiService : ICapitecH2HApiService
{
    private readonly HttpClient _httpClient;
    private readonly IConfiguration _configuration;
    private readonly ILogger<CapitecH2HApiService> _logger;

    public CapitecH2HApiService(
        HttpClient httpClient,
        IConfiguration configuration,
        ILogger<CapitecH2HApiService> logger)
    {
        _httpClient = httpClient;
        _configuration = configuration;
        _logger = logger;
        // No BaseAddress here: every request below builds an absolute URI from the per-rail
        // base URL resolved at call time, and the rail base URL is deliberately fail-closed
        // (unset until Capitec issues it) so it must not be dereferenced in a constructor.
    }

    public async Task<CapitecIso20022InitiationResult> SubmitH2HPain001Async(
        CapitecIso20022InitiationRequest request,
        CapitecRail rail = CapitecRail.H2H,
        CancellationToken ct = default)
    {
        var posted = false;
        try
        {
            CapitecApiCredentialResolver.EnsureRailTransmitReady(_configuration, rail);
            CapitecApiCredentialResolver.EnsureTransportSecurityConfigured(_configuration, rail);
            var scope = ResolveRailSetting(rail, "Iso20022Scope") ?? "payments accounts host_to_host";
            var accessToken = await GetAccessTokenAsync(scope, rail, ct);
            var idempotencyKey = request.IdempotencyKey ?? request.Uetr;
            // The exact pain.001 path is config-driven: CapitecApi:H2H:Pain001Path (or the
            // SB-convention Iso20022InitiatePath alias) wins over the SB-template default.
            var initiatePath = _configuration["CapitecApi:H2H:Pain001Path"]
                ?? ResolveRailSetting(rail, "Iso20022InitiatePath")
                ?? "/host-to-host/iso20022/pain001";
            var initiateUrl = new Uri(
                new Uri(CapitecApiCredentialResolver.EnsureBaseUrlConfigured(_configuration, rail)),
                initiatePath).ToString();

            var payload = new
            {
                uetr = request.Uetr,
                kore_id = request.KoreId,
                runbook_id = request.RunbookId,
                transaction_id = request.TransactionId,
                ordering_account_id = request.OrderingAccountId,
                beneficiary_bic = request.BeneficiaryBic,
                amount = request.Amount,
                currency = request.Currency,
                message_type = "pain.001.001.09",
                iso20022_xml = request.Pain001Xml,
                idempotency_key = idempotencyKey,
                channel = request.Channel,
                payment_type = request.PaymentType,
            };

            posted = true;
            var response = await SendJsonAsync(HttpMethod.Post, initiatePath, payload, accessToken, idempotencyKey, rail, ct);
            var responseContent = await response.Content.ReadAsStringAsync(ct);

            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError(
                    "Capitec H2H ISO20022 initiate failed {Status}: {Body}",
                    response.StatusCode,
                    responseContent);
                return new CapitecIso20022InitiationResult
                {
                    Success = false,
                    Transmitted = true,
                    Uetr = request.Uetr,
                    Error = $"Capitec H2H error ({response.StatusCode}): {responseContent}"
                };
            }

            var result = JsonSerializer.Deserialize<JsonElement>(responseContent);
            var paymentId = result.TryGetProperty("paymentId", out var pid) ? pid.GetString()
                : result.TryGetProperty("payment_id", out var pid2) ? pid2.GetString()
                : null;
            if (string.IsNullOrWhiteSpace(paymentId))
            {
                _logger.LogError(
                    "Capitec H2H ISO20022 initiate returned 2xx without a bank payment id for UETR {Uetr}",
                    request.Uetr);
                return new CapitecIso20022InitiationResult
                {
                    Success = false,
                    Transmitted = true,
                    Uetr = request.Uetr,
                    Error = "Capitec H2H response missing paymentId; submission outcome is UNKNOWN"
                };
            }

            return new CapitecIso20022InitiationResult
            {
                Success = true,
                Transmitted = true,
                CapitecPaymentId = paymentId,
                Uetr = request.Uetr,
                KoreId = request.KoreId,
                Status = result.TryGetProperty("status", out var st) ? st.GetString() : "SUBMITTED",
                Channel = $"CAPITEC_{rail.ToString().ToUpperInvariant()}"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Capitec H2H pain.001 submission failed for UETR {Uetr}", request.Uetr);
            return new CapitecIso20022InitiationResult
            {
                Success = false,
                // A throw before the POST means nothing reached the bank; after it, the outcome is unknown.
                Transmitted = posted ? null : false,
                Uetr = request.Uetr,
                Error = ex.Message
            };
        }
    }

    public async Task<IReadOnlyList<CapitecIso20022InboundAckRequest>> PollH2HStatusesAsync(
        string uetr,
        string? capitecPaymentId,
        CapitecRail rail = CapitecRail.H2H,
        CancellationToken ct = default)
    {
        var acks = new List<CapitecIso20022InboundAckRequest>();
        try
        {
            CapitecApiCredentialResolver.EnsureOAuthConfigured(_configuration, rail);
            CapitecApiCredentialResolver.EnsureTransportSecurityConfigured(_configuration, rail);
            var scope = ResolveRailSetting(rail, "Iso20022Scope") ?? "payments accounts host_to_host";
            var accessToken = await GetAccessTokenAsync(scope, rail, ct);
            var statusPathTemplate = ResolveRailSetting(rail, "Iso20022StatusPath")
                ?? "/host-to-host/iso20022/status/{uetr}";
            var statusPath = statusPathTemplate.Replace("{uetr}", Uri.EscapeDataString(uetr), StringComparison.Ordinal);
            var statusUrl = new Uri(
                new Uri(CapitecApiCredentialResolver.EnsureBaseUrlConfigured(_configuration, rail)),
                statusPath).ToString();

            var response = await SendJsonAsync(HttpMethod.Get, statusPath, null, accessToken, uetr, rail, ct);
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogWarning(
                    "Capitec H2H status poll returned {Status} for UETR {Uetr}",
                    response.StatusCode,
                    uetr);
                return acks;
            }

            var body = await response.Content.ReadAsStringAsync(ct);
            var doc = JsonSerializer.Deserialize<JsonElement>(body);

            if (doc.TryGetProperty("pain002", out var pain002) && pain002.ValueKind == JsonValueKind.Object)
            {
                acks.Add(MapStatusPayload(pain002, uetr, "pain.002.001.10", "CAPITEC_API_POLL"));
            }
            if (doc.TryGetProperty("pacs002", out var pacs002) && pacs002.ValueKind == JsonValueKind.Object)
            {
                acks.Add(MapStatusPayload(pacs002, uetr, "pacs.002.001.10", "CAPITEC_API_POLL"));
            }
            if (acks.Count == 0 && doc.TryGetProperty("groupStatus", out _))
            {
                acks.Add(new CapitecIso20022InboundAckRequest
                {
                    Uetr = uetr,
                    MessageType = doc.TryGetProperty("messageType", out var mt) ? mt.GetString() ?? "pain.002.001.10" : "pain.002.001.10",
                    GroupStatus = doc.TryGetProperty("groupStatus", out var gs) ? gs.GetString() : null,
                    TransactionStatus = doc.TryGetProperty("transactionStatus", out var ts) ? ts.GetString() : null,
                    StatusReason = doc.TryGetProperty("statusReason", out var sr) ? sr.GetString() : null,
                    Iso20022Xml = doc.TryGetProperty("iso20022Xml", out var xml) ? xml.GetString() : null,
                    Source = "CAPITEC_API_POLL"
                });
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Capitec H2H status poll failed for UETR {Uetr}", uetr);
        }

        return acks;
    }

    private async Task<string> GetAccessTokenAsync(
        string scope,
        CapitecRail rail,
        CancellationToken ct)
    {
        var authUrl = CapitecApiCredentialResolver.ResolveAuthUrl(_configuration, rail);
        var clientId = CapitecApiCredentialResolver.ResolveClientId(_configuration, rail)!;
        var clientSecret = CapitecApiCredentialResolver.ResolveClientSecret(_configuration, rail)!;
        var apiKey = CapitecApiCredentialResolver.ResolveApiKey(_configuration, rail);

        using var request = new HttpRequestMessage(HttpMethod.Post, authUrl);
        request.Headers.Add("x-api-key", apiKey);
        AddTopologyIdentity(request);
        request.Content = new FormUrlEncodedContent(new Dictionary<string, string>
        {
            ["grant_type"] = "client_credentials",
            ["client_id"] = clientId,
            ["client_secret"] = clientSecret,
            ["scope"] = scope,
        });

        var response = await _httpClient.SendAsync(request, ct);
        var body = await response.Content.ReadAsStringAsync(ct);
        if (!response.IsSuccessStatusCode)
        {
            throw new InvalidOperationException($"Capitec auth failed ({response.StatusCode}): {body}");
        }

        var doc = JsonSerializer.Deserialize<JsonElement>(body);
        var token = doc.TryGetProperty("access_token", out var at) ? at.GetString()
            : doc.TryGetProperty("token", out var t) ? t.GetString()
            : null;
        if (string.IsNullOrWhiteSpace(token))
        {
            throw new InvalidOperationException("Capitec auth response missing access_token");
        }

        return token;
    }

    private async Task<HttpResponseMessage> SendJsonAsync(
        HttpMethod method,
        string path,
        object? payload,
        string accessToken,
        string requestId,
        CapitecRail rail,
        CancellationToken ct)
    {
        var apiKey = CapitecApiCredentialResolver.ResolveApiKey(_configuration, rail);
        var baseUrl = CapitecApiCredentialResolver.EnsureBaseUrlConfigured(_configuration, rail).TrimEnd('/');
        var requestUri = new Uri($"{baseUrl}/{path.TrimStart('/')}");
        using var request = new HttpRequestMessage(method, requestUri);
        request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", accessToken);
        request.Headers.Add("X-Request-Id", requestId);
        request.Headers.Add("X-Idempotency-Key", requestId);
        request.Headers.Add("x-fapi-financial-id", "korenet-treasury");
        request.Headers.Add("X-Sovereign-Version", "7.7.7");
        AddTopologyIdentity(request);
        if (!string.IsNullOrWhiteSpace(apiKey))
        {
            request.Headers.Add("x-api-key", apiKey);
        }

        if (payload != null)
        {
            var json = JsonSerializer.Serialize(payload);
            request.Content = new StringContent(json, Encoding.UTF8, "application/json");
        }

        return await _httpClient.SendAsync(request, ct);
    }

    /// <summary>
    /// Capitec admits the KoreNet topology by AP number (ASN), so requests must state it.
    /// AP number and ASN are one identifier, emitted under both header names the bank accepts.
    /// </summary>
    private void AddTopologyIdentity(HttpRequestMessage request)
    {
        var apNumber = CapitecApiCredentialResolver.ResolveApNumber(_configuration);
        if (string.IsNullOrWhiteSpace(apNumber))
        {
            return;
        }

        request.Headers.TryAddWithoutValidation("X-KoreNet-AP-Number", apNumber);
        request.Headers.TryAddWithoutValidation("X-KoreNet-ASN", apNumber);

        var trustReference = CapitecApiCredentialResolver.ResolveTrustedTopologyReference(_configuration);
        if (!string.IsNullOrWhiteSpace(trustReference))
        {
            request.Headers.TryAddWithoutValidation("X-KoreNet-Topology-Trust-Ref", trustReference);
        }

        var cfId = CapitecApiCredentialResolver.ResolveCfAccessClientId(_configuration);
        var cfSecret = CapitecApiCredentialResolver.ResolveCfAccessClientSecret(_configuration);
        if (!string.IsNullOrWhiteSpace(cfId))
        {
            request.Headers.TryAddWithoutValidation("CF-Access-Client-Id", cfId);
        }
        if (!string.IsNullOrWhiteSpace(cfSecret))
        {
            request.Headers.TryAddWithoutValidation("CF-Access-Client-Secret", cfSecret);
        }
    }

    private string? ResolveRailSetting(CapitecRail rail, string setting)
    {
        return _configuration[$"CapitecApi:{rail}:{setting}"]
            ?? _configuration[$"CapitecApi:{setting}"];
    }

    private static CapitecIso20022InboundAckRequest MapStatusPayload(
        JsonElement node,
        string uetr,
        string defaultMessageType,
        string source)
    {
        return new CapitecIso20022InboundAckRequest
        {
            Uetr = uetr,
            MessageType = node.TryGetProperty("messageType", out var mt) ? mt.GetString() ?? defaultMessageType : defaultMessageType,
            GroupStatus = node.TryGetProperty("groupStatus", out var gs) ? gs.GetString() : null,
            TransactionStatus = node.TryGetProperty("transactionStatus", out var ts) ? ts.GetString() : null,
            StatusReason = node.TryGetProperty("statusReason", out var sr) ? sr.GetString() : null,
            Iso20022Xml = node.TryGetProperty("iso20022Xml", out var xml) ? xml.GetString() : null,
            Source = source
        };
    }
}
