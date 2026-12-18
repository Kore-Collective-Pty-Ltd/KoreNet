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

    /// <summary>KoreNet vault the payment amount is reserved from before dispatch.</summary>
    public string? SourceVaultId { get; set; }

    /// <summary>Amount to reserve; must match the pain.001 instructed amount.</summary>
    public decimal? Amount { get; set; }

    /// <summary>ISO currency of <see cref="Amount"/>; defaults to EUR when reserving.</summary>
    public string? Currency { get; set; }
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

    /// <summary>Vault reservation held for this payment until the bank status resolves it.</summary>
    public string? ReservationId { get; init; }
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

    private const string ReservationPurpose = "ABNAMRO_ISO20022_PAYMENT";

    private readonly IConfiguration _configuration;
    private readonly IAbnAmroCredentialProvider _credentials;
    private readonly IAbnAmroMtlsTransport _transport;
    private readonly IEventPublisher _events;
    private readonly ITreasuryReservationService _reservations;
    private readonly ILogger<AbnAmroApiService> _logger;
    private readonly ConcurrentDictionary<AbnAmroRail, TokenEntry> _tokens = new();
    private readonly ConcurrentDictionary<AbnAmroRail, SemaphoreSlim> _tokenLocks = new();
    private readonly ConcurrentDictionary<string, string> _reservationByPayment = new(StringComparer.OrdinalIgnoreCase);

    public AbnAmroApiService(
        IConfiguration configuration,
        IAbnAmroCredentialProvider credentials,
        IAbnAmroMtlsTransport transport,
        IEventPublisher events,
        ITreasuryReservationService reservations,
        ILogger<AbnAmroApiService> logger)
    {
        _configuration = configuration;
        _credentials = credentials;
        _transport = transport;
        _events = events;
        _reservations = reservations;
        _logger = logger;
    }

    private bool ReservationRequired =>
        !string.Equals(
            Environment.GetEnvironmentVariable("ABN_AMRO_RESERVATION_REQUIRED")
                ?? _configuration["AbnAmroApi:RequireReservation"],
            "false",
            StringComparison.OrdinalIgnoreCase);

    /// <summary>
    /// The reservation service default is 15 minutes, which would expire while a bank
    /// acknowledgement is still outstanding and silently return the funds to available.
    /// </summary>
    private TimeSpan ReservationTtl
    {
        get
        {
            var raw = Environment.GetEnvironmentVariable("ABN_AMRO_RESERVATION_TTL_HOURS")
                ?? _configuration["AbnAmroApi:ReservationTtlHours"];
            return double.TryParse(raw, out var hours) && hours > 0
                ? TimeSpan.FromHours(hours)
                : TimeSpan.FromHours(72);
        }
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

        // Reserve before any network call: a dispatched instruction must never
        // commit funds that were not held against the source vault first.
        var (reserved, reservationId, reservationError) = await ReserveAsync(
            request, rail, correlationId, cancellationToken);
        if (!reserved)
        {
            return Failure(request, rail, correlationId,
                reservationError ?? "Funds could not be reserved before dispatch.");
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
                await ReleaseAsync(reservationId, correlationId, cancellationToken);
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
                await ReleaseAsync(reservationId, correlationId, cancellationToken);
                return Failure(request, rail, correlationId, error, transmitted: true);
            }

            if (!string.IsNullOrWhiteSpace(reservationId)
                && !string.IsNullOrWhiteSpace(paymentId))
            {
                _reservationByPayment[ReservationKey(rail, paymentId)] = reservationId;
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
                ReservationId = reservationId,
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
            await ReleaseAsync(reservationId, correlationId, cancellationToken);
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
            var status = ReadString(document, "status");
            var reason = ReadString(document, "reason", "statusReason");

            await ResolveReservationAsync(rail, paymentId, status, reason, cancellationToken);

            return new AbnAmroIso20022StatusResult
            {
                Success = true,
                PaymentId = paymentId,
                Rail = AbnAmroApiCredentialResolver.RailName(rail),
                Status = status,
                Reason = reason,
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

    private static string ReservationKey(AbnAmroRail rail, string paymentId) =>
        $"{AbnAmroApiCredentialResolver.RailName(rail)}:{paymentId}";

    private async Task<(bool Reserved, string? ReservationId, string? Error)> ReserveAsync(
        AbnAmroIso20022InitiationRequest request,
        AbnAmroRail rail,
        string correlationId,
        CancellationToken cancellationToken)
    {
        var vaultId = request.SourceVaultId?.Trim();
        var amount = request.Amount.GetValueOrDefault();

        if (string.IsNullOrWhiteSpace(vaultId) || amount <= 0m)
        {
            if (!ReservationRequired)
            {
                _logger.LogWarning(
                    "ABN AMRO {Rail} dispatch for RequestId {RequestId} is not reserving funds: "
                    + "sourceVaultId or amount absent",
                    rail, request.RequestId);
                return (true, null, null);
            }

            _logger.LogError(
                "HIGH ABN AMRO {Rail} dispatch rejected for RequestId {RequestId}: sourceVaultId and "
                + "amount are required to reserve funds before transmission errorTopic={ErrorTopic}",
                rail, request.RequestId, "korenet-settlement-errors");
            return (false, null,
                "sourceVaultId and a positive amount are required to reserve funds before dispatch");
        }

        try
        {
            var prepared = await _reservations.PrepareReservationAsync(
                new PrepareReservationCommand(
                    VaultId: vaultId!,
                    Currency: string.IsNullOrWhiteSpace(request.Currency) ? "EUR" : request.Currency.Trim(),
                    Amount: amount,
                    IdempotencyKey: $"abnamro-iso20022:{AbnAmroApiCredentialResolver.RailName(rail)}:{request.RequestId}",
                    Ttl: ReservationTtl,
                    CorrelationId: correlationId,
                    Purpose: ReservationPurpose,
                    InitiatedBy: request.RunbookId),
                cancellationToken);

            return (true, prepared.Reservation.ReservationId, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(
                ex,
                "HIGH ABN AMRO {Rail} dispatch rejected for RequestId {RequestId}: could not reserve "
                + "{Amount} from vault errorTopic={ErrorTopic}",
                rail, request.RequestId, amount, "korenet-settlement-errors");
            return (false, null, $"Funds could not be reserved: {ex.Message}");
        }
    }

    private async Task ReleaseAsync(string? reservationId, string correlationId, CancellationToken cancellationToken)
    {
        if (string.IsNullOrWhiteSpace(reservationId)) return;

        try
        {
            await _reservations.ReleaseReservationAsync(reservationId, correlationId, cancellationToken);
        }
        catch (Exception ex)
        {
            _logger.LogError(
                ex,
                "HIGH ABN AMRO reservation {ReservationId} not released after failed dispatch "
                + "errorTopic={ErrorTopic}",
                reservationId, "korenet-settlement-errors");
        }
    }

    /// <summary>
    /// Resolves the reservation held for a dispatched payment once the bank reports a
    /// terminal status: commit on acceptance/settlement, release on rejection. Anything
    /// else stays RESERVED — the TTL sweep is the backstop, and an ambiguous status must
    /// never return funds that may still move.
    /// </summary>
    private async Task ResolveReservationAsync(
        AbnAmroRail rail,
        string paymentId,
        string? status,
        string? reason,
        CancellationToken cancellationToken)
    {
        if (string.IsNullOrWhiteSpace(paymentId)
            || !_reservationByPayment.TryGetValue(ReservationKey(rail, paymentId), out var reservationId)
            || string.IsNullOrWhiteSpace(reservationId))
        {
            return;
        }

        var rejected = ContainsAny(status, reason, "RJCT", "REJECT", "DECLIN", "FAIL", "CANCEL", "RETURN", "EXPIRE", "REFUS");
        var accepted = !rejected
            && ContainsAny(status, reason, "ACCC", "SETTLED", "EXECUTED", "COMPLETED", "POSTED", "PAID");

        if (!rejected && !accepted)
        {
            return;
        }

        try
        {
            if (rejected)
            {
                await _reservations.ReleaseReservationAsync(reservationId, paymentId, cancellationToken);
            }
            else
            {
                await _reservations.CommitReservationAsync(reservationId, paymentId, cancellationToken);
            }

            _reservationByPayment.TryRemove(ReservationKey(rail, paymentId), out _);
        }
        catch (Exception ex)
        {
            // Never fail the status path; the TTL sweep is the backstop.
            _logger.LogError(
                ex,
                "HIGH ABN AMRO reservation {ReservationId} unresolved for payment {PaymentId} "
                + "errorTopic={ErrorTopic}",
                reservationId, paymentId, "korenet-settlement-errors");
        }
    }

    private static bool ContainsAny(string? status, string? reason, params string[] tokens)
    {
        var haystack = $"{status} {reason}";
        foreach (var token in tokens)
        {
            if (haystack.Contains(token, StringComparison.OrdinalIgnoreCase))
            {
                return true;
            }
        }

        return false;
    }

    private sealed record TokenEntry(string AccessToken, DateTimeOffset ExpiresAt);
}
