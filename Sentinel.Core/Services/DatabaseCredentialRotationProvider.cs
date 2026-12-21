using System.Net;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text.Json;
using Azure.Core;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace Sentinel.Core.Services;

public interface IDatabaseCredentialRotationProvider
{
    Task<DatabaseCredentialRotationReceipt> RotateAsync(
        string secretName,
        Guid correlationId,
        DateTimeOffset requestedAt,
        CancellationToken cancellationToken = default);
}

public sealed record DatabaseCredentialRotationReceipt(
    bool Success,
    string? OperationId,
    string? Status,
    string? ErrorCode);

public sealed class ManagedIdentityDatabaseCredentialRotationProvider : IDatabaseCredentialRotationProvider
{
    private const int MaxAttempts = 3;
    private const int MaxResponseBytes = 64 * 1024;
    private readonly HttpClient _httpClient;
    private readonly TokenCredential _credential;
    private readonly ILogger<ManagedIdentityDatabaseCredentialRotationProvider> _logger;
    private readonly Uri _endpoint;
    private readonly string _scope;

    public ManagedIdentityDatabaseCredentialRotationProvider(
        HttpClient httpClient,
        TokenCredential credential,
        IConfiguration configuration,
        ILogger<ManagedIdentityDatabaseCredentialRotationProvider> logger)
    {
        _httpClient = httpClient;
        _credential = credential;
        _logger = logger;

        var endpoint = configuration["DatabaseRotation:Endpoint"];
        if (!Uri.TryCreate(endpoint, UriKind.Absolute, out var endpointUri) ||
            endpointUri.Scheme != Uri.UriSchemeHttps ||
            !string.IsNullOrEmpty(endpointUri.UserInfo) ||
            !string.IsNullOrEmpty(endpointUri.Query) ||
            !string.IsNullOrEmpty(endpointUri.Fragment))
        {
            throw new InvalidOperationException(
                "DatabaseRotation:Endpoint must be an absolute HTTPS URI without credentials, query parameters, or fragments.");
        }

        var audience = configuration["DatabaseRotation:Audience"]?.Trim();
        if (string.IsNullOrWhiteSpace(audience))
        {
            throw new InvalidOperationException("DatabaseRotation:Audience is required.");
        }

        _endpoint = endpointUri;
        _scope = audience.EndsWith("/.default", StringComparison.Ordinal)
            ? audience
            : $"{audience.TrimEnd('/')}/.default";

        var timeout = configuration.GetValue<TimeSpan?>("DatabaseRotation:Timeout");
        var timeoutSeconds = configuration.GetValue<int?>("DatabaseRotation:TimeoutSeconds");
        timeout ??= timeoutSeconds.HasValue
            ? TimeSpan.FromSeconds(timeoutSeconds.Value)
            : TimeSpan.FromSeconds(30);
        if (timeout <= TimeSpan.Zero)
        {
            throw new InvalidOperationException(
                "The configured database rotation timeout must be greater than zero.");
        }

        _httpClient.Timeout = timeout.Value;
    }

    public async Task<DatabaseCredentialRotationReceipt> RotateAsync(
        string secretName,
        Guid correlationId,
        DateTimeOffset requestedAt,
        CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrWhiteSpace(secretName))
        {
            throw new ArgumentException("A secret name is required.", nameof(secretName));
        }
        if (secretName.Length > 127 || secretName.Any(character => !char.IsAsciiLetterOrDigit(character) && character != '-'))
        {
            throw new ArgumentException(
                "The secret name must contain only ASCII letters, digits, and hyphens and cannot exceed 127 characters.",
                nameof(secretName));
        }
        if (correlationId == Guid.Empty)
        {
            throw new ArgumentException("A non-empty correlation id is required.", nameof(correlationId));
        }

        var accessToken = await _credential.GetTokenAsync(
            new TokenRequestContext([_scope]),
            cancellationToken);

        for (var attempt = 1; attempt <= MaxAttempts; attempt++)
        {
            using var request = new HttpRequestMessage(HttpMethod.Post, _endpoint)
            {
                Content = JsonContent.Create(new
                {
                    secretName,
                    correlationId,
                    requestedAt
                })
            };
            request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", accessToken.Token);

            using var response = await _httpClient.SendAsync(
                request,
                HttpCompletionOption.ResponseHeadersRead,
                cancellationToken);

            if (IsTransient(response.StatusCode) && attempt < MaxAttempts)
            {
                _logger.LogWarning(
                    "Database rotation endpoint returned transient status {StatusCode}; retrying attempt {NextAttempt} of {MaxAttempts}. CorrelationId: {CorrelationId}",
                    (int)response.StatusCode,
                    attempt + 1,
                    MaxAttempts,
                    correlationId);
                await Task.Delay(TimeSpan.FromMilliseconds(100 * attempt), cancellationToken);
                continue;
            }

            DatabaseCredentialRotationReceipt receipt;
            try
            {
                receipt = await ReadReceiptAsync(response.Content, cancellationToken);
            }
            catch (JsonException) when (!response.IsSuccessStatusCode)
            {
                return HttpFailureReceipt(response.StatusCode);
            }
            catch (InvalidOperationException exception) when (
                !response.IsSuccessStatusCode &&
                exception.Message.Contains("empty receipt", StringComparison.Ordinal))
            {
                return HttpFailureReceipt(response.StatusCode);
            }
            if (!response.IsSuccessStatusCode && receipt.Success)
            {
                return receipt with { Success = false };
            }

            return receipt;
        }

        throw new InvalidOperationException("Database rotation retry limit was exhausted.");
    }

    private static bool IsTransient(HttpStatusCode statusCode) =>
        statusCode == HttpStatusCode.RequestTimeout ||
        (int)statusCode == 429 ||
        (int)statusCode >= 500;

    private static DatabaseCredentialRotationReceipt HttpFailureReceipt(HttpStatusCode statusCode) =>
        new(false, null, $"HTTP_{(int)statusCode}", "ROTATION_ENDPOINT_HTTP_ERROR");

    private static async Task<DatabaseCredentialRotationReceipt> ReadReceiptAsync(
        HttpContent content,
        CancellationToken cancellationToken)
    {
        await using var responseStream = await content.ReadAsStreamAsync(cancellationToken);
        using var limitedStream = new MemoryStream();
        var buffer = new byte[8192];
        var totalBytes = 0;

        while (true)
        {
            var bytesRead = await responseStream.ReadAsync(buffer, cancellationToken);
            if (bytesRead == 0)
            {
                break;
            }

            totalBytes += bytesRead;
            if (totalBytes > MaxResponseBytes)
            {
                throw new InvalidOperationException("Database rotation receipt exceeded the size limit.");
            }

            await limitedStream.WriteAsync(buffer.AsMemory(0, bytesRead), cancellationToken);
        }

        limitedStream.Position = 0;
        return await JsonSerializer.DeserializeAsync<DatabaseCredentialRotationReceipt>(
                   limitedStream,
                   new JsonSerializerOptions(JsonSerializerDefaults.Web),
                   cancellationToken)
               ?? throw new InvalidOperationException("Database rotation endpoint returned an empty receipt.");
    }
}