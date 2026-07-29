using System.Collections.Concurrent;
using System.Net;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;

namespace KoreNet.API.Services.AbnAmro;

public sealed class AbnAmroIso20022InitiationRequest
{
    public string Uetr { get; set; } = string.Empty;
    public string MessageId { get; set; } = string.Empty;
    public string Iso20022Xml { get; set; } = string.Empty;
    public string MessageType { get; set; } = "pacs.008.001.08";
    public string? IdempotencyKey { get; set; }
    public string? CorrelationId { get; set; }
    public string Rail { get; set; } = "production";
}

public sealed class AbnAmroIso20022InitiationResult
{
    public bool Success { get; init; }
    public bool Transmitted { get; init; }
    public string Uetr { get; init; } = string.Empty;
    public string Rail { get; init; } = string.Empty;
    public string? BankPaymentId { get; init; }
    public string? Status { get; init; }
    public string? Error { get; init; }
    public string CorrelationId { get; init; } = string.Empty;
}

public sealed class AbnAmroIso20022StatusResult
{
    public bool Success { get; init; }
    public string Uetr { get; init; } = string.Empty;
    public string Rail { get; init; } = string.Empty;
    public string? BankPaymentId { get; init; }
    public string? Status { get; init; }
    public string? Reason { get; init; }
    public string? Iso20022Xml { get; init; }
    public string? Error { get; init; }
}

public interface IAbnAmroApiService
{
    Task<AbnAmroIso20022InitiationResult> InitiateAsync(
        AbnAmroIso20022InitiationRequest request,
        CancellationToken cancellationToken = default);

    Task<AbnAmroIso20022StatusResult> GetStatusAsync(
        string uetr,
        string? bankPaymentId,
        AbnAmroRail rail,
        CancellationToken cancellationToken = default);
}

public sealed class AbnAmroApiService : IAbnAmroApiService
{
    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web);
    private static readonly TimeSpan TokenSkew = TimeSpan.FromMinutes(1);

    private readonly HttpClient _httpClient;
    private readonly IConfiguration _configuration;
    private readonly IAbnAmroCredentialProvider _credentials;
    private readonly ILogger<AbnAmroApiService> _logger;
    private readonly ConcurrentDictionary<AbnAmroRail, TokenEntry> _tokens = new();
    private readonly ConcurrentDictionary<AbnAmroRail, SemaphoreSlim> _tokenLocks = new();

    public AbnAmroApiService(
        HttpClient httpClient,
        IConfiguration configuration,
        IAbnAmroCredentialProvider credentials,
        ILogger<AbnAmroApiService> logger)
    {
        _httpClient = httpClient;
        _configuration = configuration;
        _credentials = credentials;
        _logger = logger;
        _httpClient.Timeout = TimeSpan.FromSeconds(60);
    }

    public async Task<AbnAmroIso20022InitiationResult> InitiateAsync(
        AbnAmroIso20022InitiationRequest request,
        CancellationToken cancellationToken = default)
    {
        var rail = AbnAmroApiCredentialResolver.ParseRail(request.Rail);
        var correlationId = string.IsNullOrWhiteSpace(request.CorrelationId)
            ? Guid.NewGuid().ToString()
            : request.CorrelationId.Trim();

        if (!IsLiveEnabled(rail))
        {
            return Failure(request, rail, correlationId,
                $"ABN AMRO {AbnAmroApiCredentialResolver.RailName(rail)} dispatch is disabled.");
        }

        if (string.IsNullOrWhiteSpace(request.Uetr)
            || string.IsNullOrWhiteSpace(request.MessageId)
            || string.IsNullOrWhiteSpace(request.Iso20022Xml))
        {
            return Failure(request, rail, correlationId,
                "uetr, messageId and iso20022Xml are required.");
        }

        if (!string.Equals(request.MessageType, "pacs.008.001.08", StringComparison.Ordinal))
        {
            return Failure(request, rail, correlationId,
                "Only pacs.008.001.08 initiation is supported on this endpoint.");
        }

        var credentials = await _credentials.GetAsync(rail, cancellationToken);
        if (!credentials.IsConfigured)
        {
            return Failure(request, rail, correlationId,
                $"ABN AMRO {AbnAmroApiCredentialResolver.RailName(rail)} rail is not configured.");
        }

        try
        {
            var token = await GetAccessTokenAsync(rail, credentials, cancellationToken);
            var idempotencyKey = request.IdempotencyKey ?? request.Uetr;
            var path = GetRailSetting(rail, "InitiatePath") ?? "/v1/payments";
            var payload = new
            {
                uetr = request.Uetr,
                messageId = request.MessageId,
                messageType = request.MessageType,
                iso20022Xml = request.Iso20022Xml,
            };

            using var response = await SendWithRetryAsync(
                rail,
                credentials,
                token,
                HttpMethod.Post,
                path,
                payload,
                idempotencyKey,
                correlationId,
                cancellationToken);
            var body = await response.Content.ReadAsStringAsync(cancellationToken);

            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError(
                    "ABN AMRO {Rail} initiation failed. Status={Status} CorrelationId={CorrelationId} Body={Body}",
                    rail,
                    response.StatusCode,
                    correlationId,
                    Redact(body));
                return Failure(request, rail, correlationId,
                    $"ABN AMRO returned HTTP {(int)response.StatusCode}.", transmitted: true);
            }

            var document = ParseJson(body);
            return new AbnAmroIso20022InitiationResult
            {
                Success = true,
                Transmitted = true,
                Uetr = request.Uetr,
                Rail = AbnAmroApiCredentialResolver.RailName(rail),
                CorrelationId = correlationId,
                BankPaymentId = ReadString(document, "paymentId", "payment_id", "id"),
                Status = ReadString(document, "status", "transactionStatus") ?? "SUBMITTED",
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(
                ex,
                "ABN AMRO {Rail} initiation failed for UETR={Uetr} CorrelationId={CorrelationId}",
                rail,
                request.Uetr,
                correlationId);
            return Failure(request, rail, correlationId, ex.Message);
        }
    }

    public async Task<AbnAmroIso20022StatusResult> GetStatusAsync(
        string uetr,
        string? bankPaymentId,
        AbnAmroRail rail,
        CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrWhiteSpace(uetr))
        {
            return StatusFailure(uetr, rail, bankPaymentId, "uetr is required.");
        }

        var credentials = await _credentials.GetAsync(rail, cancellationToken);
        if (!credentials.IsConfigured)
        {
            return StatusFailure(uetr, rail, bankPaymentId,
                $"ABN AMRO {AbnAmroApiCredentialResolver.RailName(rail)} rail is not configured.");
        }

        try
        {
            var token = await GetAccessTokenAsync(rail, credentials, cancellationToken);
            var template = GetRailSetting(rail, "StatusPath") ?? "/v1/payments/{uetr}";
            var path = template
                .Replace("{uetr}", Uri.EscapeDataString(uetr), StringComparison.Ordinal)
                .Replace("{paymentId}", Uri.EscapeDataString(bankPaymentId ?? string.Empty), StringComparison.Ordinal);

            using var response = await SendWithRetryAsync(
                rail,
                credentials,
                token,
                HttpMethod.Get,
                path,
                payload: null,
                requestId: uetr,
                correlationId: uetr,
                cancellationToken);
            var body = await response.Content.ReadAsStringAsync(cancellationToken);
            if (!response.IsSuccessStatusCode)
            {
                return StatusFailure(uetr, rail, bankPaymentId,
                    $"ABN AMRO returned HTTP {(int)response.StatusCode}.");
            }

            var document = ParseJson(body);
            return new AbnAmroIso20022StatusResult
            {
                Success = true,
                Uetr = uetr,
                Rail = AbnAmroApiCredentialResolver.RailName(rail),
                BankPaymentId = ReadString(document, "paymentId", "payment_id", "id") ?? bankPaymentId,
                Status = ReadString(document, "status", "transactionStatus", "groupStatus"),
                Reason = ReadString(document, "reason", "statusReason"),
                Iso20022Xml = ReadString(document, "iso20022Xml", "pacs002", "camt054"),
            };
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "ABN AMRO {Rail} status poll failed for UETR={Uetr}", rail, uetr);
            return StatusFailure(uetr, rail, bankPaymentId, ex.Message);
        }
    }

    private async Task<string> GetAccessTokenAsync(
        AbnAmroRail rail,
        AbnAmroCredentialSnapshot credentials,
        CancellationToken cancellationToken)
    {
        if (_tokens.TryGetValue(rail, out var cached)
            && cached.ExpiresAt - TokenSkew > DateTimeOffset.UtcNow)
        {
            return cached.AccessToken;
        }

        var gate = _tokenLocks.GetOrAdd(rail, _ => new SemaphoreSlim(1, 1));
        await gate.WaitAsync(cancellationToken);
        try
        {
            if (_tokens.TryGetValue(rail, out cached)
                && cached.ExpiresAt - TokenSkew > DateTimeOffset.UtcNow)
            {
                return cached.AccessToken;
            }

            var authUrl = GetRailSetting(rail, "AuthUrl")
                ?? new Uri(new Uri(credentials.BaseUrl.TrimEnd('/') + "/"), "oauth2/token").ToString();
            using var request = new HttpRequestMessage(HttpMethod.Post, authUrl);
            request.Headers.TryAddWithoutValidation("x-api-key", credentials.ApiKey);
            request.Content = new FormUrlEncodedContent(new Dictionary<string, string>
            {
                ["grant_type"] = "client_credentials",
                ["client_id"] = credentials.ClientId!,
                ["client_secret"] = credentials.ClientSecret!,
                ["scope"] = GetRailSetting(rail, "Scope") ?? "payments",
            });

            using var response = await _httpClient.SendAsync(request, cancellationToken);
            var body = await response.Content.ReadAsStringAsync(cancellationToken);
            if (!response.IsSuccessStatusCode)
            {
                throw new InvalidOperationException(
                    $"ABN AMRO authentication failed with HTTP {(int)response.StatusCode}.");
            }

            var document = ParseJson(body);
            var accessToken = ReadString(document, "access_token", "token");
            if (string.IsNullOrWhiteSpace(accessToken))
            {
                throw new InvalidOperationException("ABN AMRO authentication response omitted access_token.");
            }

            var expiresIn = ReadInt(document, "expires_in") ?? 300;
            _tokens[rail] = new TokenEntry(accessToken, DateTimeOffset.UtcNow.AddSeconds(expiresIn));
            return accessToken;
        }
        finally
        {
            gate.Release();
        }
    }

    private async Task<HttpResponseMessage> SendWithRetryAsync(
        AbnAmroRail rail,
        AbnAmroCredentialSnapshot credentials,
        string token,
        HttpMethod method,
        string path,
        object? payload,
        string requestId,
        string correlationId,
        CancellationToken cancellationToken)
    {
        for (var attempt = 1; attempt <= 3; attempt++)
        {
            using var request = CreateRequest(
                credentials,
                token,
                method,
                path,
                payload,
                requestId,
                correlationId);
            var response = await _httpClient.SendAsync(request, cancellationToken);
            if (!IsTransient(response.StatusCode) || attempt == 3)
            {
                return response;
            }

            response.Dispose();
            var delay = TimeSpan.FromMilliseconds(250 * Math.Pow(2, attempt - 1));
            _logger.LogWarning(
                "ABN AMRO {Rail} transient response. Attempt={Attempt} DelayMs={DelayMs}",
                rail,
                attempt,
                delay.TotalMilliseconds);
            await Task.Delay(delay, cancellationToken);
        }

        throw new InvalidOperationException("ABN AMRO retry loop ended unexpectedly.");
    }

    private HttpRequestMessage CreateRequest(
        AbnAmroCredentialSnapshot credentials,
        string token,
        HttpMethod method,
        string path,
        object? payload,
        string requestId,
        string correlationId)
    {
        var request = new HttpRequestMessage(
            method,
            new Uri(new Uri(credentials.BaseUrl.TrimEnd('/') + "/"), path.TrimStart('/')));
        request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token);
        request.Headers.TryAddWithoutValidation("x-api-key", credentials.ApiKey);
        request.Headers.TryAddWithoutValidation("X-Request-Id", requestId);
        request.Headers.TryAddWithoutValidation("X-Idempotency-Key", requestId);
        request.Headers.TryAddWithoutValidation("X-Correlation-Id", correlationId);
        request.Headers.TryAddWithoutValidation("X-Sovereign-Version", "7.7.7");
        if (payload is not null)
        {
            request.Content = new StringContent(
                JsonSerializer.Serialize(payload, JsonOptions),
                Encoding.UTF8,
                "application/json");
        }

        return request;
    }

    private string? GetRailSetting(AbnAmroRail rail, string key) =>
        _configuration[$"AbnAmroApi:{AbnAmroApiCredentialResolver.RailName(rail)}:{key}"]
        ?? _configuration[$"AbnAmroApi:{key}"];

    private bool IsLiveEnabled(AbnAmroRail rail)
    {
        var value = GetRailSetting(rail, "Live")
            ?? Environment.GetEnvironmentVariable(
                rail == AbnAmroRail.Sandbox
                    ? "ABN_AMRO_SANDBOX_LIVE"
                    : "ABN_AMRO_ISO20022_LIVE");
        return value is "1" or "true" or "TRUE" or "yes" or "on";
    }

    private static bool IsTransient(HttpStatusCode statusCode) =>
        statusCode == HttpStatusCode.RequestTimeout
        || statusCode == HttpStatusCode.TooManyRequests
        || (int)statusCode >= 500;

    private static JsonElement ParseJson(string body)
    {
        if (string.IsNullOrWhiteSpace(body))
        {
            return JsonDocument.Parse("{}").RootElement.Clone();
        }

        using var document = JsonDocument.Parse(body);
        return document.RootElement.Clone();
    }

    private static string? ReadString(JsonElement node, params string[] names)
    {
        foreach (var name in names)
        {
            if (node.ValueKind == JsonValueKind.Object
                && node.TryGetProperty(name, out var value)
                && value.ValueKind == JsonValueKind.String)
            {
                return value.GetString();
            }
        }

        return null;
    }

    private static int? ReadInt(JsonElement node, string name) =>
        node.ValueKind == JsonValueKind.Object
        && node.TryGetProperty(name, out var value)
        && value.TryGetInt32(out var result)
            ? result
            : null;

    private static string Redact(string value) =>
        value.Length <= 256 ? value : value[..256] + "...";

    private static AbnAmroIso20022InitiationResult Failure(
        AbnAmroIso20022InitiationRequest request,
        AbnAmroRail rail,
        string correlationId,
        string error,
        bool transmitted = false) => new()
        {
            Success = false,
            Transmitted = transmitted,
            Uetr = request.Uetr,
            Rail = AbnAmroApiCredentialResolver.RailName(rail),
            CorrelationId = correlationId,
            Error = error,
        };

    private static AbnAmroIso20022StatusResult StatusFailure(
        string uetr,
        AbnAmroRail rail,
        string? bankPaymentId,
        string error) => new()
        {
            Success = false,
            Uetr = uetr,
            Rail = AbnAmroApiCredentialResolver.RailName(rail),
            BankPaymentId = bankPaymentId,
            Error = error,
        };

    private sealed record TokenEntry(string AccessToken, DateTimeOffset ExpiresAt);
}
