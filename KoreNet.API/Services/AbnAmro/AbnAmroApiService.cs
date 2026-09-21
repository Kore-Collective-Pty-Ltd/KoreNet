using System.Collections.Concurrent;
using System.IO.Compression;
using System.Net;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using System.Xml;
using System.Xml.Linq;
using KoreNet.API.Messaging;

namespace KoreNet.API.Services.AbnAmro;

public sealed class AbnAmroIso20022InitiationRequest
{
    public string RequestId { get; set; } = string.Empty;
    public string FileName { get; set; } = string.Empty;
    public string Pain001Xml { get; set; } = string.Empty;
    public string MessageType { get; set; } = "pain.001.001.09";
    public string? CorrelationId { get; set; }
    public string Rail { get; set; } = "sandbox";
    public string RunbookId { get; set; } = string.Empty;
    public string ConfirmationPhrase { get; set; } = string.Empty;
}

public sealed class AbnAmroIso20022InitiationResult
{
    public bool Success { get; init; }
    public bool Transmitted { get; init; }
    public string RequestId { get; init; } = string.Empty;
    public string Rail { get; init; } = string.Empty;
    public string? BankPaymentId { get; init; }
    public string? AccountNumber { get; init; }
    public string? Status { get; init; }
    public string? Error { get; init; }
    public string CorrelationId { get; init; } = string.Empty;
}

public sealed class AbnAmroIso20022StatusResult
{
    public bool Success { get; init; }
    public string PaymentId { get; init; } = string.Empty;
    public string Rail { get; init; } = string.Empty;
    public string? Status { get; init; }
    public string? Reason { get; init; }
    public string? Error { get; init; }
}

public interface IAbnAmroApiService
{
    Task<AbnAmroIso20022InitiationResult> InitiateAsync(
        AbnAmroIso20022InitiationRequest request,
        CancellationToken cancellationToken = default);

    Task<AbnAmroIso20022StatusResult> GetStatusAsync(
        string paymentId,
        AbnAmroRail rail,
        CancellationToken cancellationToken = default);
}

public sealed class AbnAmroApiService : IAbnAmroApiService
{
    public const string SandboxRunbookId = "RB-ABNAMRO-SANDBOX-TEST-001";

    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web);
    private static readonly Regex FileNamePattern = new("^[A-Za-z0-9._-]{10,18}$", RegexOptions.CultureInvariant);
    private static readonly TimeSpan TokenSkew = TimeSpan.FromMinutes(1);

    private readonly IConfiguration _configuration;
    private readonly IAbnAmroCredentialProvider _credentials;
    private readonly IAbnAmroMtlsTransport _transport;
    private readonly IEventPublisher _events;
    private readonly ILogger<AbnAmroApiService> _logger;
    private readonly ConcurrentDictionary<AbnAmroRail, TokenEntry> _tokens = new();
    private readonly ConcurrentDictionary<AbnAmroRail, SemaphoreSlim> _tokenLocks = new();

    public AbnAmroApiService(
        IConfiguration configuration,
        IAbnAmroCredentialProvider credentials,
        IAbnAmroMtlsTransport transport,
        IEventPublisher events,
        ILogger<AbnAmroApiService> logger)
    {
        _configuration = configuration;
        _credentials = credentials;
        _transport = transport;
        _events = events;
        _logger = logger;
    }

    public async Task<AbnAmroIso20022InitiationResult> InitiateAsync(
        AbnAmroIso20022InitiationRequest request,
        CancellationToken cancellationToken = default)
    {
        var rail = AbnAmroApiCredentialResolver.ParseRail(request.Rail);
        var correlationId = string.IsNullOrWhiteSpace(request.CorrelationId)
            ? Guid.NewGuid().ToString()
            : request.CorrelationId.Trim();

        if (rail == AbnAmroRail.Production)
        {
            const string error = "Direct ABN AMRO production dispatch is prohibited; use an approved runbook executor.";
            await PublishErrorAsync(
                "korenet-compliance-errors",
                "ABNAMRO_DIRECT_PRODUCTION_DISPATCH_BLOCKED",
                error,
                rail,
                correlationId);
            return Failure(request, rail, correlationId, error);
        }

        if (!IsLiveEnabled(rail))
        {
            return Failure(request, rail, correlationId,
                $"ABN AMRO {AbnAmroApiCredentialResolver.RailName(rail)} dispatch is disabled.");
        }

        var expectedConfirmation = $"CONFIRM RUNBOOK EXECUTION: {SandboxRunbookId}";
        if (!string.Equals(request.RunbookId, SandboxRunbookId, StringComparison.Ordinal)
            || !string.Equals(request.ConfirmationPhrase, expectedConfirmation, StringComparison.Ordinal))
        {
            const string error = "An exact sandbox runbook confirmation phrase is required.";
            await PublishErrorAsync(
                "korenet-compliance-errors",
                "ABNAMRO_SANDBOX_RUNBOOK_GATE_REJECTED",
                error,
                rail,
                correlationId);
            return Failure(request, rail, correlationId, error);
        }

        if (!Guid.TryParse(request.RequestId, out _)
            || !FileNamePattern.IsMatch(request.FileName)
            || string.IsNullOrWhiteSpace(request.Pain001Xml))
        {
            return Failure(request, rail, correlationId,
                "requestId must be a UUID; fileName must be 10-18 safe characters; pain001Xml is required.");
        }

        if (!string.Equals(request.MessageType, "pain.001.001.03", StringComparison.Ordinal)
            && !string.Equals(request.MessageType, "pain.001.001.09", StringComparison.Ordinal))
        {
            return Failure(request, rail, correlationId,
                "Business Account Payment supports pain.001.001.03 or pain.001.001.09 credit transfers.");
        }

        var xmlError = ValidatePain001(request.Pain001Xml, request.MessageType);
        if (xmlError is not null)
        {
            return Failure(request, rail, correlationId, xmlError);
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
            var path = GetRailSetting(rail, "InitiatePath") ?? "/v1/customer-api/payments";
            var payload = new
            {
                fileName = request.FileName,
                fileData = EncodePaymentFile(request.Pain001Xml),
            };

            using var outbound = CreateApiRequest(
                credentials,
                token,
                HttpMethod.Post,
                path,
                payload,
                request.RequestId);
            using var response = await _transport.SendAsync(
                rail,
                credentials,
                outbound,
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
                var error = $"ABN AMRO returned HTTP {(int)response.StatusCode}.";
                await PublishErrorAsync(
                    "korenet-payment-errors",
                    "ABNAMRO_SANDBOX_INITIATION_REJECTED",
                    error,
                    rail,
                    correlationId);
                return Failure(request, rail, correlationId, error, transmitted: true);
            }

            var document = ParseJson(body);
            var paymentId = ReadString(document, "paymentId");
            if (string.IsNullOrWhiteSpace(paymentId))
            {
                const string error = "ABN AMRO response omitted paymentId.";
                await PublishErrorAsync(
                    "korenet-payment-errors",
                    "ABNAMRO_SANDBOX_RESPONSE_INVALID",
                    error,
                    rail,
                    correlationId);
                return Failure(request, rail, correlationId, error, transmitted: true);
            }

            return new AbnAmroIso20022InitiationResult
            {
                Success = true,
                Transmitted = true,
                RequestId = request.RequestId,
                Rail = AbnAmroApiCredentialResolver.RailName(rail),
                CorrelationId = correlationId,
                BankPaymentId = paymentId,
                AccountNumber = ReadString(document, "accountNumber"),
                Status = "REGISTERED_FOR_AUTHORIZATION",
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(
                ex,
                "ABN AMRO {Rail} initiation failed for RequestId={RequestId} CorrelationId={CorrelationId}",
                rail,
                request.RequestId,
                correlationId);
            await PublishErrorAsync(
                "korenet-payment-errors",
                "ABNAMRO_SANDBOX_INITIATION_FAILED",
                ex.Message,
                rail,
                correlationId);
            return Failure(request, rail, correlationId, ex.Message);
        }
    }

    public async Task<AbnAmroIso20022StatusResult> GetStatusAsync(
        string paymentId,
        AbnAmroRail rail,
        CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrWhiteSpace(paymentId))
        {
            return StatusFailure(paymentId, rail, "paymentId is required.");
        }

        var credentials = await _credentials.GetAsync(rail, cancellationToken);
        if (!credentials.IsConfigured)
        {
            return StatusFailure(paymentId, rail,
                $"ABN AMRO {AbnAmroApiCredentialResolver.RailName(rail)} rail is not configured.");
        }

        try
        {
            var token = await GetAccessTokenAsync(rail, credentials, cancellationToken);
            var template = GetRailSetting(rail, "StatusPath")
                ?? "/v1/customer-api/payments/{paymentId}/status";
            var path = template
                .Replace("{paymentId}", Uri.EscapeDataString(paymentId), StringComparison.Ordinal);

            using var outbound = CreateApiRequest(
                credentials,
                token,
                HttpMethod.Get,
                path,
                payload: null,
                requestId: Guid.NewGuid().ToString());
            using var response = await _transport.SendAsync(
                rail,
                credentials,
                outbound,
                cancellationToken);
            var body = await response.Content.ReadAsStringAsync(cancellationToken);
            if (!response.IsSuccessStatusCode)
            {
                return StatusFailure(paymentId, rail,
                    $"ABN AMRO returned HTTP {(int)response.StatusCode}.");
            }

            var document = ParseJson(body);
            return new AbnAmroIso20022StatusResult
            {
                Success = true,
                PaymentId = paymentId,
                Rail = AbnAmroApiCredentialResolver.RailName(rail),
                Status = ReadString(document, "status"),
                Reason = ReadString(document, "reason", "statusReason"),
            };
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "ABN AMRO {Rail} status poll failed for PaymentId={PaymentId}", rail, paymentId);
            await PublishErrorAsync(
                "korenet-infrastructure-errors",
                "ABNAMRO_STATUS_POLL_FAILED",
                ex.Message,
                rail,
                paymentId);
            return StatusFailure(paymentId, rail, ex.Message);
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

            var authUrl = credentials.AuthUrl ?? AbnAmroApiCredentialResolver.ResolveAuthUrl(_configuration, rail);
            using var request = new HttpRequestMessage(HttpMethod.Post, authUrl);
            request.Content = new FormUrlEncodedContent(new Dictionary<string, string>
            {
                ["grant_type"] = "client_credentials",
                ["client_id"] = credentials.ClientId!,
                ["scope"] = credentials.Scope ?? AbnAmroApiCredentialResolver.DefaultScope,
            });

            using var response = await _transport.SendAsync(rail, credentials, request, cancellationToken);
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

    private static HttpRequestMessage CreateApiRequest(
        AbnAmroCredentialSnapshot credentials,
        string token,
        HttpMethod method,
        string path,
        object? payload,
        string requestId)
    {
        var request = new HttpRequestMessage(
            method,
            new Uri(new Uri(credentials.BaseUrl.TrimEnd('/') + "/"), path.TrimStart('/')));
        request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token);
        request.Headers.TryAddWithoutValidation("API-Key", credentials.ApiKey);
        request.Headers.TryAddWithoutValidation("X-Request-Id", requestId);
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

    private static string EncodePaymentFile(string xml)
    {
        using var output = new MemoryStream();
        using (var gzip = new GZipStream(output, CompressionLevel.SmallestSize, leaveOpen: true))
        {
            var bytes = Encoding.UTF8.GetBytes(xml);
            gzip.Write(bytes, 0, bytes.Length);
        }

        return Convert.ToBase64String(output.ToArray());
    }

    private static string? ValidatePain001(string xml, string messageType)
    {
        try
        {
            var document = XDocument.Parse(xml, LoadOptions.PreserveWhitespace);
            var root = document.Root;
            if (root?.Name.LocalName != "Document"
                || !root.Name.NamespaceName.EndsWith(messageType, StringComparison.Ordinal))
            {
                return $"pain001Xml must be an ISO 20022 {messageType} Document.";
            }

            return null;
        }
        catch (XmlException)
        {
            return "pain001Xml must be well-formed XML.";
        }
    }

    private async Task PublishErrorAsync(
        string topic,
        string errorCode,
        string message,
        AbnAmroRail rail,
        string correlationId)
    {
        try
        {
            await _events.PublishAsync(topic, new
            {
                correlationId,
                causationId = Guid.NewGuid().ToString(),
                timestampUtc = DateTimeOffset.UtcNow,
                eventType = errorCode,
                severity = "HIGH",
                component = "KoreNet.API.AbnAmroBusinessAccountPayment",
                errorCode,
                error = new { message },
                context = new { rail = AbnAmroApiCredentialResolver.RailName(rail) },
            }, CancellationToken.None);
        }
        catch (Exception publishException)
        {
            _logger.LogError(
                publishException,
                "ABN AMRO error publication failed. Topic={Topic} ErrorCode={ErrorCode} CorrelationId={CorrelationId}",
                topic,
                errorCode,
                correlationId);
        }
    }

    private static AbnAmroIso20022InitiationResult Failure(
        AbnAmroIso20022InitiationRequest request,
        AbnAmroRail rail,
        string correlationId,
        string error,
        bool transmitted = false) => new()
        {
            Success = false,
            Transmitted = transmitted,
            RequestId = request.RequestId,
            Rail = AbnAmroApiCredentialResolver.RailName(rail),
            CorrelationId = correlationId,
            Error = error,
        };

    private static AbnAmroIso20022StatusResult StatusFailure(
        string paymentId,
        AbnAmroRail rail,
        string error) => new()
        {
            Success = false,
            PaymentId = paymentId,
            Rail = AbnAmroApiCredentialResolver.RailName(rail),
            Error = error,
        };

    private sealed record TokenEntry(string AccessToken, DateTimeOffset ExpiresAt);
}
