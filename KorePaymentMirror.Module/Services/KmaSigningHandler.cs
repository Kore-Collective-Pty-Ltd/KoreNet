using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using KorePaymentMirror.Module.Config;
using KorePaymentMirror.Module.Models;
using Microsoft.Extensions.Options;

namespace KorePaymentMirror.Module.Services;

/// <summary>
/// DelegatingHandler that signs every outbound KoreNet → KMA HTTP request with the
/// KMA superadmin HMAC-SHA256 scheme. Credentials are sourced from
/// <see cref="IKmaCredentialProvider"/> (Key Vault preferred, env fallback for
/// local-dev only). Fail-closed: if signing fails for any reason the request is
/// aborted with <see cref="KmaResolutionException"/> rather than sent unsigned.
///
/// Canonical string (newline-separated):
///   {unix-seconds-timestamp}\n{nonce-guid}\n{HTTP-METHOD}\n{path-and-query}\n{lowercase-hex-sha256(body)}
///
/// Headers added to the outbound request:
///   X-KMA-API-KEY     — superadmin API key identifier
///   X-KMA-TIMESTAMP   — unix epoch seconds (UTC), validated within the configured clock skew window
///   X-KMA-NONCE       — single-use Guid (uppercase no-dash hex)
///   X-KMA-SIGNATURE   — lowercase hex HMAC-SHA256(secret, canonical)
///
/// The signing scheme is intentionally identical to the KMA superadmin verify-side
/// implementation so integration tests against KMA can replay deterministically
/// from a (key, secret, body, ts, nonce) tuple.
/// </summary>
public sealed class KmaSigningHandler : DelegatingHandler
{
    private readonly ILogger<KmaSigningHandler> _logger;
    private readonly IKmaCredentialProvider _credentials;
    private readonly KmaOptions _options;

    public const string ApiKeyHeader = "X-KMA-API-KEY";
    public const string TimestampHeader = "X-KMA-TIMESTAMP";
    public const string NonceHeader = "X-KMA-NONCE";
    public const string SignatureHeader = "X-KMA-SIGNATURE";

    public KmaSigningHandler(
        ILogger<KmaSigningHandler> logger,
        IKmaCredentialProvider credentials,
        IOptions<KorePaymentMirrorOptions> root)
    {
        _logger = logger;
        _credentials = credentials;
        _options = root.Value.Kma;
    }

    protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
    {
        if (!_options.SigningEnabled)
        {
            return await base.SendAsync(request, cancellationToken);
        }

        KmaCredentials creds;
        try
        {
            creds = await _credentials.GetAsync(cancellationToken);
        }
        catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
        {
            // Only caller-initiated cooperative cancellation propagates. Without the
            // `when` guard, an internal Key-Vault or credential-provider timeout
            // (TaskCanceledException : OperationCanceledException) would bypass the
            // KmaResolutionException wrap below, defeating fail-closed classification
            // upstream (Devin Review #4428 BUG-0002).
            throw;
        }
        catch (KmaResolutionException)
        {
            throw;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KMA credential provider failed; aborting signed request");
            throw new KmaResolutionException("<n/a>", "<n/a>",
                $"KMA credential provider failed: {ex.Message}", ex);
        }

        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString(CultureInfo.InvariantCulture);
        var nonce = Guid.NewGuid().ToString("N").ToUpperInvariant();

        byte[] bodyBytes;
        if (request.Content is null)
        {
            bodyBytes = Array.Empty<byte>();
        }
        else
        {
            bodyBytes = await request.Content.ReadAsByteArrayAsync(cancellationToken);
        }
        var bodyHashHex = Convert.ToHexString(SHA256.HashData(bodyBytes)).ToLowerInvariant();

        var pathAndQuery = request.RequestUri is null
            ? "/"
            : (request.RequestUri.IsAbsoluteUri ? request.RequestUri.PathAndQuery : request.RequestUri.OriginalString);
        var method = request.Method.Method.ToUpperInvariant();

        var canonical = string.Join('\n', new[]
        {
            timestamp,
            nonce,
            method,
            pathAndQuery,
            bodyHashHex
        });

        var signature = ComputeHmacHex(creds.ApiSecret, canonical);

        request.Headers.Remove(ApiKeyHeader);
        request.Headers.Remove(TimestampHeader);
        request.Headers.Remove(NonceHeader);
        request.Headers.Remove(SignatureHeader);
        request.Headers.Add(ApiKeyHeader, creds.ApiKey);
        request.Headers.Add(TimestampHeader, timestamp);
        request.Headers.Add(NonceHeader, nonce);
        request.Headers.Add(SignatureHeader, signature);

        return await base.SendAsync(request, cancellationToken);
    }

    /// <summary>
    /// Public so unit tests and the KMA verify-side service can both compute the
    /// expected signature deterministically from the canonical string.
    /// </summary>
    public static string ComputeHmacHex(string secret, string canonicalString)
    {
        var keyBytes = Encoding.UTF8.GetBytes(secret);
        var dataBytes = Encoding.UTF8.GetBytes(canonicalString);
        var hash = HMACSHA256.HashData(keyBytes, dataBytes);
        return Convert.ToHexString(hash).ToLowerInvariant();
    }
}
