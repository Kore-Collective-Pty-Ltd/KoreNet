using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using KoreNet.API.Models;

namespace KoreNet.API.Services;

public class StandardBankApiService : IStandardBankApiService
{
    private readonly HttpClient _httpClient;
    private readonly IConfiguration _configuration;
    private readonly ILogger<StandardBankApiService> _logger;

    public StandardBankApiService(
        HttpClient httpClient,
        IConfiguration configuration,
        ILogger<StandardBankApiService> logger)
    {
        _httpClient = httpClient;
        _configuration = configuration;
        _logger = logger;
        _httpClient.BaseAddress = new Uri(StandardBankApiCredentialResolver.ResolveBaseUrl(_configuration));
    }

    public async Task<StandardBankIso20022InitiationResult> SubmitH2HPain001Async(
        StandardBankIso20022InitiationRequest request,
        StandardBankRail rail = StandardBankRail.H2H,
        CancellationToken ct = default)
    {
        try
        {
            // Transmit path: rail must be BOTH credential-captured AND armed.
            StandardBankApiCredentialResolver.EnsureRailTransmitReady(_configuration, rail);
            var scope = ResolveScope(rail);
            var accessToken = await GetAccessTokenAsync(scope, rail, ct);
            var idempotencyKey = request.IdempotencyKey ?? request.Uetr;
            var initiatePath = _configuration[$"StandardBankApi:{rail}:Iso20022InitiatePath"]
                ?? _configuration["StandardBankApi:Iso20022InitiatePath"]
                ?? "/host-to-host/iso20022/pain001";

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

            var response = await SendJsonAsync(HttpMethod.Post, initiatePath, payload, accessToken, idempotencyKey, rail, ct);
            var responseContent = await response.Content.ReadAsStringAsync(ct);

            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError(
                    "Standard Bank {Rail} ISO20022 initiate failed {Status}: {Body}",
                    rail,
                    response.StatusCode,
                    responseContent);
                return new StandardBankIso20022InitiationResult
                {
                    Success = false,
                    Uetr = request.Uetr,
                    Error = $"Standard Bank {rail} error ({response.StatusCode}): {responseContent}"
                };
            }

            var result = JsonSerializer.Deserialize<JsonElement>(responseContent);
            var paymentId = result.TryGetProperty("paymentId", out var pid) ? pid.GetString()
                : result.TryGetProperty("payment_id", out var pid2) ? pid2.GetString()
                : $"SB-PAY-{idempotencyKey}";

            return new StandardBankIso20022InitiationResult
            {
                Success = true,
                StandardBankPaymentId = paymentId,
                Uetr = request.Uetr,
                KoreId = request.KoreId,
                Status = result.TryGetProperty("status", out var st) ? st.GetString() : "SUBMITTED",
                Channel = $"STANDARD_BANK_{rail.ToString().ToUpperInvariant()}"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Standard Bank {Rail} pain.001 submission failed for UETR {Uetr}", rail, request.Uetr);
            return new StandardBankIso20022InitiationResult
            {
                Success = false,
                Uetr = request.Uetr,
                Error = ex.Message
            };
        }
    }

    public async Task<IReadOnlyList<StandardBankIso20022InboundAckRequest>> PollH2HStatusesAsync(
        string uetr,
        string? standardBankPaymentId,
        StandardBankRail rail = StandardBankRail.H2H,
        CancellationToken ct = default)
    {
        var acks = new List<StandardBankIso20022InboundAckRequest>();
        try
        {
            // Read-only: credentials are required, but a disarmed rail must still
            // be pollable so in-flight payments can be reconciled after disarm.
            StandardBankApiCredentialResolver.EnsureOAuthConfigured(_configuration, rail);
            var scope = ResolveScope(rail);
            var accessToken = await GetAccessTokenAsync(scope, rail, ct);
            var statusPathTemplate = _configuration[$"StandardBankApi:{rail}:Iso20022StatusPath"]
                ?? _configuration["StandardBankApi:Iso20022StatusPath"]
                ?? "/host-to-host/iso20022/status/{uetr}";
            var statusPath = statusPathTemplate.Replace("{uetr}", Uri.EscapeDataString(uetr), StringComparison.Ordinal);

            var response = await SendJsonAsync(HttpMethod.Get, statusPath, null, accessToken, uetr, rail, ct);
            if (!response.IsSuccessStatusCode)
            {
                return acks;
            }

            var body = await response.Content.ReadAsStringAsync(ct);
            var doc = JsonSerializer.Deserialize<JsonElement>(body);

            if (doc.TryGetProperty("pain002", out var pain002) && pain002.ValueKind == JsonValueKind.Object)
            {
                acks.Add(MapStatusPayload(pain002, uetr, "pain.002.001.10", "STANDARD_BANK_API_POLL"));
            }
            if (doc.TryGetProperty("pacs002", out var pacs002) && pacs002.ValueKind == JsonValueKind.Object)
            {
                acks.Add(MapStatusPayload(pacs002, uetr, "pacs.002.001.10", "STANDARD_BANK_API_POLL"));
            }
            if (acks.Count == 0 && doc.TryGetProperty("groupStatus", out _))
            {
                acks.Add(new StandardBankIso20022InboundAckRequest
                {
                    Uetr = uetr,
                    MessageType = doc.TryGetProperty("messageType", out var mt) ? mt.GetString() ?? "pain.002.001.10" : "pain.002.001.10",
                    GroupStatus = doc.TryGetProperty("groupStatus", out var gs) ? gs.GetString() : null,
                    TransactionStatus = doc.TryGetProperty("transactionStatus", out var ts) ? ts.GetString() : null,
                    StatusReason = doc.TryGetProperty("statusReason", out var sr) ? sr.GetString() : null,
                    Iso20022Xml = doc.TryGetProperty("iso20022Xml", out var xml) ? xml.GetString() : null,
                    Source = "STANDARD_BANK_API_POLL"
                });
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Standard Bank {Rail} status poll failed for UETR {Uetr}", rail, uetr);
        }

        return acks;
    }

    private string ResolveScope(StandardBankRail rail) =>
        _configuration[$"StandardBankApi:{rail}:Iso20022Scope"]
        ?? _configuration["StandardBankApi:Iso20022Scope"]
        ?? "payments accounts host_to_host";

    private Uri BuildRailUri(StandardBankRail rail, string path)
    {
        var baseUrl = StandardBankApiCredentialResolver.ResolveBaseUrl(_configuration, rail);
        return new Uri(new Uri(baseUrl.TrimEnd('/') + "/"), path.TrimStart('/'));
    }

    private async Task<string> GetAccessTokenAsync(string scope, StandardBankRail rail, CancellationToken ct)
    {
        var authUrl = StandardBankApiCredentialResolver.ResolveAuthUrl(_configuration, rail);
        var clientId = StandardBankApiCredentialResolver.ResolveClientId(_configuration, rail)!;
        var clientSecret = StandardBankApiCredentialResolver.ResolveClientSecret(_configuration, rail)!;
        var apiKey = StandardBankApiCredentialResolver.ResolveApiKey(_configuration, rail);

        using var request = new HttpRequestMessage(HttpMethod.Post, authUrl);
        if (!string.IsNullOrWhiteSpace(apiKey))
        {
            request.Headers.Add("x-api-key", apiKey);
        }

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
            throw new InvalidOperationException($"Standard Bank {rail} auth failed ({response.StatusCode}): {body}");
        }

        var doc = JsonSerializer.Deserialize<JsonElement>(body);
        var token = doc.TryGetProperty("access_token", out var at) ? at.GetString()
            : doc.TryGetProperty("token", out var t) ? t.GetString()
            : null;
        if (string.IsNullOrWhiteSpace(token))
        {
            throw new InvalidOperationException("Standard Bank auth response missing access_token");
        }

        return token;
    }

    private async Task<HttpResponseMessage> SendJsonAsync(
        HttpMethod method,
        string path,
        object? payload,
        string accessToken,
        string requestId,
        StandardBankRail rail,
        CancellationToken ct)
    {
        var apiKey = StandardBankApiCredentialResolver.ResolveApiKey(_configuration, rail);
        using var request = new HttpRequestMessage(method, BuildRailUri(rail, path));
        request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", accessToken);
        request.Headers.Add("X-Request-Id", requestId);
        request.Headers.Add("X-Idempotency-Key", requestId);
        request.Headers.Add("x-fapi-financial-id", "korenet-treasury");
        request.Headers.Add("X-Sovereign-Version", "7.7.7");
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

    private static StandardBankIso20022InboundAckRequest MapStatusPayload(
        JsonElement node,
        string uetr,
        string defaultMessageType,
        string source)
    {
        return new StandardBankIso20022InboundAckRequest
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
