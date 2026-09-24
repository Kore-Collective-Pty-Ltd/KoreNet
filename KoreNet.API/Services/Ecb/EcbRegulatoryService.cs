using System.Collections.Concurrent;
using System.Net;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services.Ecb;

public interface IEcbRegulatoryService
{
    Task<EcbCredentialStatus> GetCredentialStatusAsync(CancellationToken cancellationToken = default);
    Task<EcbCredentialStoreResult> StoreCredentialsAsync(EcbCredentialStoreRequest request, string? operatorEmail, CancellationToken cancellationToken = default);
    Task<EcbRegulatorySubmissionResult> SubmitAsync(EcbRegulatorySubmissionRequest request, CancellationToken cancellationToken = default);
    Task<EcbRegulatoryStatusResult> GetSubmissionStatusAsync(string submissionId, EcbEnvironment environment, CancellationToken cancellationToken = default);
}

public sealed class EcbRegulatoryService : IEcbRegulatoryService
{
    public const string ConfirmationPhrase = "CONFIRM ECB REGULATORY CREDENTIALS";
    private static readonly TimeSpan TokenSkew = TimeSpan.FromMinutes(1);
    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web);

    private readonly HttpClient _httpClient;
    private readonly IConfiguration _configuration;
    private readonly IEcbCredentialProvider _credentials;
    private readonly IAuditTrail _auditTrail;
    private readonly ILogger<EcbRegulatoryService> _logger;
    private readonly ConcurrentDictionary<EcbEnvironment, TokenEntry> _tokens = new();
    private readonly ConcurrentDictionary<EcbEnvironment, SemaphoreSlim> _tokenLocks = new();

    public EcbRegulatoryService(
        HttpClient httpClient,
        IConfiguration configuration,
        IEcbCredentialProvider credentials,
        IAuditTrail auditTrail,
        ILogger<EcbRegulatoryService> logger)
    {
        _httpClient = httpClient;
        _configuration = configuration;
        _credentials = credentials;
        _auditTrail = auditTrail;
        _logger = logger;
        _httpClient.Timeout = TimeSpan.FromSeconds(60);
    }

    public async Task<EcbCredentialStatus> GetCredentialStatusAsync(CancellationToken cancellationToken = default)
    {
        var production = await _credentials.GetAsync(EcbEnvironment.Production, cancellationToken);
        var sandbox = await _credentials.GetAsync(EcbEnvironment.Sandbox, cancellationToken);
        return new EcbCredentialStatus
        {
            ProductionConfigured = production.IsConfigured,
            SandboxConfigured = sandbox.IsConfigured,
            FoundingPartnerClaimActive = false,
            RelationshipStatus = "PROPOSED_COLLABORATION_COUNTERPARTY",
        };
    }

    public async Task<EcbCredentialStoreResult> StoreCredentialsAsync(
        EcbCredentialStoreRequest request,
        string? operatorEmail,
        CancellationToken cancellationToken = default)
    {
        var correlationId = string.IsNullOrWhiteSpace(request.CorrelationId)
            ? Guid.NewGuid().ToString()
            : request.CorrelationId.Trim();
        var environment = EcbCredentialNames.Parse(request.Environment);

        if (!string.Equals(request.ConfirmationPhrase?.Trim(), ConfirmationPhrase, StringComparison.Ordinal))
        {
            return StoreFailure(correlationId, environment,
                $"Confirmation phrase must be exactly: {ConfirmationPhrase}");
        }

        if (new[] { request.ClientId, request.ClientSecret, request.ApiKey, request.ApiBaseUrl, request.AuthUrl, request.Scope }
            .Any(string.IsNullOrWhiteSpace))
        {
            return StoreFailure(correlationId, environment,
                "clientId, clientSecret, apiKey, apiBaseUrl, authUrl and scope are required.");
        }

        if (!IsHttps(request.ApiBaseUrl) || !IsHttps(request.AuthUrl))
        {
            return StoreFailure(correlationId, environment,
                "apiBaseUrl and authUrl must be absolute HTTPS URLs.");
        }

        try
        {
            var stored = await _credentials.StoreAsync(environment, request, cancellationToken);
            _tokens.TryRemove(environment, out _);
            await _auditTrail.LogAsync("ECB_REGULATORY_CREDENTIALS_STORED", new
            {
                correlationId,
                environment = EcbCredentialNames.Name(environment),
                storedSecretNames = stored,
                operatorEmail = operatorEmail ?? "regulator-portal-upload",
                timestampUtc = DateTime.UtcNow,
            });

            return new EcbCredentialStoreResult
            {
                Success = true,
                CorrelationId = correlationId,
                Environment = EcbCredentialNames.Name(environment),
                StoredSecretNames = stored,
                Message = "ECB regulatory credentials stored in Key Vault. No execution authority was enabled.",
                Status = await GetCredentialStatusAsync(cancellationToken),
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "ECB credential storage failed. CorrelationId={CorrelationId}", correlationId);
            return StoreFailure(correlationId, environment, "Failed to store ECB credentials in Key Vault.");
        }
    }

    public async Task<EcbRegulatorySubmissionResult> SubmitAsync(
        EcbRegulatorySubmissionRequest request,
        CancellationToken cancellationToken = default)
    {
        var environment = EcbCredentialNames.Parse(request.Environment);
        var correlationId = string.IsNullOrWhiteSpace(request.CorrelationId)
            ? Guid.NewGuid().ToString()
            : request.CorrelationId.Trim();

        var validationError = ValidateSubmission(request);
        if (validationError is not null)
        {
            return SubmissionFailure(correlationId, environment, validationError);
        }

        if (!IsSubmissionEnabled(environment))
        {
            return SubmissionFailure(correlationId, environment,
                $"ECB {EcbCredentialNames.Name(environment)} regulatory submission is disabled.");
        }

        var credentials = await _credentials.GetAsync(environment, cancellationToken);
        if (!credentials.IsConfigured)
        {
            return SubmissionFailure(correlationId, environment,
                $"ECB {EcbCredentialNames.Name(environment)} credentials are not configured.");
        }

        try
        {
            var token = await GetAccessTokenAsync(environment, credentials, cancellationToken);
            var idempotencyKey = request.IdempotencyKey ?? request.EvidenceSha256;
            var path = GetSetting(environment, "SubmissionPath") ?? "/v1/regulatory/submissions";
            var payload = new
            {
                reportType = request.ReportType,
                periodStartUtc = request.PeriodStartUtc,
                periodEndUtc = request.PeriodEndUtc,
                evidenceSha256 = request.EvidenceSha256.ToLowerInvariant(),
                evidenceUri = request.EvidenceUri,
                payload = JsonSerializer.Deserialize<JsonElement>(request.PayloadJson),
                relationshipProposal = new
                {
                    requestedDiscussion = "POTENTIAL_COLLABORATION",
                    status = "PROPOSED_COLLABORATION_COUNTERPARTY",
                    claimActive = false,
                },
            };

            using var response = await SendWithRetryAsync(
                credentials, token, HttpMethod.Post, path, payload, idempotencyKey,
                correlationId, cancellationToken);
            var body = await response.Content.ReadAsStringAsync(cancellationToken);
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError(
                    "ECB submission failed. Status={Status} CorrelationId={CorrelationId}",
                    response.StatusCode,
                    correlationId);
                return SubmissionFailure(correlationId, environment,
                    $"ECB returned HTTP {(int)response.StatusCode}.", transmitted: true);
            }

            var document = ParseJson(body);
            var submissionId = ReadString(document, "submissionId", "submission_id", "id");
            var status = ReadString(document, "status") ?? "SUBMITTED";
            await _auditTrail.LogAsync("ECB_REGULATORY_EVIDENCE_SUBMITTED", new
            {
                correlationId,
                environment = EcbCredentialNames.Name(environment),
                request.ReportType,
                request.EvidenceSha256,
                ecbSubmissionId = submissionId,
                status,
                timestampUtc = DateTime.UtcNow,
            });

            return new EcbRegulatorySubmissionResult
            {
                Success = true,
                Transmitted = true,
                CorrelationId = correlationId,
                Environment = EcbCredentialNames.Name(environment),
                EcbSubmissionId = submissionId,
                Status = status,
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "ECB submission failed. CorrelationId={CorrelationId}", correlationId);
            return SubmissionFailure(correlationId, environment, ex.Message);
        }
    }

    public async Task<EcbRegulatoryStatusResult> GetSubmissionStatusAsync(
        string submissionId,
        EcbEnvironment environment,
        CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrWhiteSpace(submissionId))
        {
            return StatusFailure(submissionId, environment, "submissionId is required.");
        }

        var credentials = await _credentials.GetAsync(environment, cancellationToken);
        if (!credentials.IsConfigured)
        {
            return StatusFailure(submissionId, environment, "ECB credentials are not configured.");
        }

        try
        {
            var token = await GetAccessTokenAsync(environment, credentials, cancellationToken);
            var template = GetSetting(environment, "StatusPath") ?? "/v1/regulatory/submissions/{submissionId}";
            var path = template.Replace("{submissionId}", Uri.EscapeDataString(submissionId), StringComparison.Ordinal);
            using var response = await SendWithRetryAsync(
                credentials, token, HttpMethod.Get, path, null, submissionId, submissionId, cancellationToken);
            var body = await response.Content.ReadAsStringAsync(cancellationToken);
            if (!response.IsSuccessStatusCode)
            {
                return StatusFailure(submissionId, environment, $"ECB returned HTTP {(int)response.StatusCode}.");
            }

            var document = ParseJson(body);
            return new EcbRegulatoryStatusResult
            {
                Success = true,
                SubmissionId = submissionId,
                Environment = EcbCredentialNames.Name(environment),
                Status = ReadString(document, "status", "submissionStatus"),
                Reason = ReadString(document, "reason", "statusReason"),
            };
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "ECB status poll failed for SubmissionId={SubmissionId}", submissionId);
            return StatusFailure(submissionId, environment, ex.Message);
        }
    }

    private async Task<string> GetAccessTokenAsync(
        EcbEnvironment environment,
        EcbCredentialSnapshot credentials,
        CancellationToken cancellationToken)
    {
        if (_tokens.TryGetValue(environment, out var cached)
            && cached.ExpiresAt - TokenSkew > DateTimeOffset.UtcNow)
        {
            return cached.Token;
        }

        var gate = _tokenLocks.GetOrAdd(environment, _ => new SemaphoreSlim(1, 1));
        await gate.WaitAsync(cancellationToken);
        try
        {
            if (_tokens.TryGetValue(environment, out cached)
                && cached.ExpiresAt - TokenSkew > DateTimeOffset.UtcNow)
            {
                return cached.Token;
            }

            using var message = new HttpRequestMessage(HttpMethod.Post, credentials.AuthUrl);
            message.Headers.TryAddWithoutValidation("x-api-key", credentials.ApiKey);
            message.Content = new FormUrlEncodedContent(new Dictionary<string, string>
            {
                ["grant_type"] = "client_credentials",
                ["client_id"] = credentials.ClientId!,
                ["client_secret"] = credentials.ClientSecret!,
                ["scope"] = credentials.Scope!,
            });
            using var response = await _httpClient.SendAsync(message, cancellationToken);
            var body = await response.Content.ReadAsStringAsync(cancellationToken);
            if (!response.IsSuccessStatusCode)
            {
                throw new InvalidOperationException($"ECB authentication failed with HTTP {(int)response.StatusCode}.");
            }

            var document = ParseJson(body);
            var token = ReadString(document, "access_token", "token")
                ?? throw new InvalidOperationException("ECB authentication response omitted access_token.");
            var expiresIn = ReadInt(document, "expires_in") ?? 300;
            _tokens[environment] = new TokenEntry(token, DateTimeOffset.UtcNow.AddSeconds(expiresIn));
            return token;
        }
        finally
        {
            gate.Release();
        }
    }

    private async Task<HttpResponseMessage> SendWithRetryAsync(
        EcbCredentialSnapshot credentials,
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
            using var message = new HttpRequestMessage(
                method,
                new Uri(new Uri(credentials.ApiBaseUrl!.TrimEnd('/') + "/"), path.TrimStart('/')));
            message.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token);
            message.Headers.TryAddWithoutValidation("x-api-key", credentials.ApiKey);
            message.Headers.TryAddWithoutValidation("X-Request-Id", requestId);
            message.Headers.TryAddWithoutValidation("X-Idempotency-Key", requestId);
            message.Headers.TryAddWithoutValidation("X-Correlation-Id", correlationId);
            if (payload is not null)
            {
                message.Content = new StringContent(JsonSerializer.Serialize(payload, JsonOptions), Encoding.UTF8, "application/json");
            }

            var response = await _httpClient.SendAsync(message, cancellationToken);
            if (!IsTransient(response.StatusCode) || attempt == 3)
            {
                return response;
            }

            response.Dispose();
            await Task.Delay(TimeSpan.FromMilliseconds(250 * Math.Pow(2, attempt - 1)), cancellationToken);
        }

        throw new InvalidOperationException("ECB retry loop ended unexpectedly.");
    }

    private string? GetSetting(EcbEnvironment environment, string key) =>
        _configuration[$"EcbApi:{EcbCredentialNames.Name(environment)}:{key}"]
        ?? _configuration[$"EcbApi:{key}"];

    private bool IsSubmissionEnabled(EcbEnvironment environment)
    {
        var value = GetSetting(environment, "SubmissionEnabled")
            ?? Environment.GetEnvironmentVariable(
                environment == EcbEnvironment.Sandbox ? "ECB_SANDBOX_SUBMISSION_ENABLED" : "ECB_SUBMISSION_ENABLED");
        return value is "1" or "true" or "TRUE" or "yes" or "on";
    }

    private static string? ValidateSubmission(EcbRegulatorySubmissionRequest request)
    {
        if (string.IsNullOrWhiteSpace(request.ReportType)) return "reportType is required.";
        if (request.PeriodStartUtc == default || request.PeriodEndUtc == default || request.PeriodEndUtc < request.PeriodStartUtc)
            return "A valid reporting period is required.";
        if (request.EvidenceSha256.Length != 64 || !request.EvidenceSha256.All(Uri.IsHexDigit))
            return "evidenceSha256 must be a 64-character SHA-256 hex digest.";
        if (!Uri.TryCreate(request.EvidenceUri, UriKind.Absolute, out var evidenceUri) || evidenceUri.Scheme != Uri.UriSchemeHttps)
            return "evidenceUri must be an absolute HTTPS URL.";
        try { JsonDocument.Parse(request.PayloadJson); }
        catch (JsonException) { return "payloadJson must be valid JSON."; }
        return null;
    }

    private static bool IsHttps(string value) =>
        Uri.TryCreate(value, UriKind.Absolute, out var uri) && uri.Scheme == Uri.UriSchemeHttps;

    private static bool IsTransient(HttpStatusCode statusCode) =>
        statusCode == HttpStatusCode.RequestTimeout
        || statusCode == HttpStatusCode.TooManyRequests
        || (int)statusCode >= 500;

    private static JsonElement ParseJson(string body)
    {
        using var document = JsonDocument.Parse(string.IsNullOrWhiteSpace(body) ? "{}" : body);
        return document.RootElement.Clone();
    }

    private static string? ReadString(JsonElement node, params string[] names)
    {
        foreach (var name in names)
        {
            if (node.ValueKind == JsonValueKind.Object && node.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.String)
                return value.GetString();
        }
        return null;
    }

    private static int? ReadInt(JsonElement node, string name) =>
        node.ValueKind == JsonValueKind.Object && node.TryGetProperty(name, out var value) && value.TryGetInt32(out var result)
            ? result
            : null;

    private static EcbCredentialStoreResult StoreFailure(string correlationId, EcbEnvironment environment, string message) => new()
    {
        Success = false,
        CorrelationId = correlationId,
        Environment = EcbCredentialNames.Name(environment),
        Message = message,
    };

    private static EcbRegulatorySubmissionResult SubmissionFailure(
        string correlationId, EcbEnvironment environment, string error, bool transmitted = false) => new()
    {
        Success = false,
        Transmitted = transmitted,
        CorrelationId = correlationId,
        Environment = EcbCredentialNames.Name(environment),
        Error = error,
    };

    private static EcbRegulatoryStatusResult StatusFailure(string id, EcbEnvironment environment, string error) => new()
    {
        Success = false,
        SubmissionId = id,
        Environment = EcbCredentialNames.Name(environment),
        Error = error,
    };

    private sealed record TokenEntry(string Token, DateTimeOffset ExpiresAt);
}
