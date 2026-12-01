using System.Security.Cryptography;
using System.Text;
using Microsoft.AspNetCore.Http;

namespace KoreNet.API.Helpers
{
    /// <summary>
    /// Shared-secret HMAC-SHA256 verification for webhook/callback receivers
    /// that have no provider-documented signature scheme (see
    /// docs/SERVICE-AUTH-CONTRACT-PROPOSAL-2026-11-25.md).
    ///
    /// Contract:
    ///   Headers:  X-Webhook-Signature  (hex or base64 HMAC-SHA256, optional "sha256=" prefix)
    ///             X-Webhook-Timestamp  (unix seconds or milliseconds)
    ///   Message:  "{timestamp}.{rawBody}"  — the timestamp string exactly as
    ///             received, a literal '.', then the raw request body bytes
    ///             (UTF-8). Signing the raw body — never a re-serialised model —
    ///             is what makes the verification meaningful.
    ///   Tolerance: ±5 minutes (configurable) to bound replay.
    ///
    /// The caller is responsible for enabling body buffering BEFORE model
    /// binding (e.g. the [EnableRequestBodyBuffering] resource filter) when the
    /// action also binds [FromBody]; <see cref="ReadRawBodyAsync"/> rewinds the
    /// stream afterwards so downstream readers are unaffected.
    /// </summary>
    public static class WebhookSignatureVerifier
    {
        public const string SignatureHeader = "X-Webhook-Signature";
        public const string TimestampHeader = "X-Webhook-Timestamp";

        public enum VerifyOutcome
        {
            Valid,
            /// <summary>No secret configured — caller decides whether to fail open (dev) with TODO+warning.</summary>
            SecretNotConfigured,
            MissingSignature,
            MissingTimestamp,
            BadTimestamp,
            StaleTimestamp,
            SignatureMismatch
        }

        /// <summary>
        /// Reads the raw request body (buffering + rewinding so model binding
        /// and later readers still work).
        /// </summary>
        public static async Task<string> ReadRawBodyAsync(
            HttpRequest request, CancellationToken ct = default)
        {
            request.EnableBuffering();
            if (request.Body.CanSeek) request.Body.Position = 0;
            using var reader = new StreamReader(request.Body, Encoding.UTF8, leaveOpen: true);
            var body = await reader.ReadToEndAsync(ct).ConfigureAwait(false);
            if (request.Body.CanSeek) request.Body.Position = 0;
            return body;
        }

        /// <summary>
        /// Verifies the shared-secret timestamped HMAC scheme described above.
        /// Returns the raw body alongside the outcome so callers that need it
        /// (e.g. downstream re-processing) do not read the stream twice.
        /// </summary>
        public static async Task<(VerifyOutcome Outcome, string? RawBody)> VerifyAsync(
            HttpRequest request,
            string? secret,
            int toleranceSeconds = 300,
            CancellationToken ct = default)
        {
            var rawBody = await ReadRawBodyAsync(request, ct).ConfigureAwait(false);

            if (string.IsNullOrWhiteSpace(secret))
                return (VerifyOutcome.SecretNotConfigured, rawBody);

            var signature = request.Headers[SignatureHeader].FirstOrDefault()
                         ?? request.Headers["X-Signature-Hmac-Sha256"].FirstOrDefault();
            var timestamp = request.Headers[TimestampHeader].FirstOrDefault();

            if (string.IsNullOrWhiteSpace(signature))
                return (VerifyOutcome.MissingSignature, rawBody);
            if (string.IsNullOrWhiteSpace(timestamp))
                return (VerifyOutcome.MissingTimestamp, rawBody);
            if (!long.TryParse(timestamp.Trim(), out var ts))
                return (VerifyOutcome.BadTimestamp, rawBody);

            // Accept unix seconds or milliseconds (10 vs 13 digits heuristic,
            // same convention as BounceBackController.ValidateAuth).
            var nowMs = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            var tsMs = ts < 100_000_000_000L ? ts * 1000 : ts;
            if (Math.Abs(nowMs - tsMs) > (long)toleranceSeconds * 1000L)
                return (VerifyOutcome.StaleTimestamp, rawBody);

            // Canonical message: "{timestamp}.{rawBody}" — timestamp verbatim.
            var prefix = Encoding.UTF8.GetBytes(timestamp.Trim() + ".");
            var bodyBytes = Encoding.UTF8.GetBytes(rawBody);
            var msg = new byte[prefix.Length + bodyBytes.Length];
            Buffer.BlockCopy(prefix, 0, msg, 0, prefix.Length);
            Buffer.BlockCopy(bodyBytes, 0, msg, prefix.Length, bodyBytes.Length);

            byte[] hash;
            using (var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(secret)))
                hash = hmac.ComputeHash(msg);

            var expectedHex = Convert.ToHexString(hash).ToLowerInvariant();
            var expectedBase64 = Convert.ToBase64String(hash);

            var provided = signature.Trim();
            if (provided.StartsWith("sha256=", StringComparison.OrdinalIgnoreCase))
                provided = provided["sha256=".Length..];

            var providedBytes = Encoding.UTF8.GetBytes(provided);
            var hexMatch = providedBytes.Length == expectedHex.Length &&
                CryptographicOperations.FixedTimeEquals(
                    Encoding.ASCII.GetBytes(provided.ToLowerInvariant()),
                    Encoding.ASCII.GetBytes(expectedHex));
            var base64Match = providedBytes.Length == expectedBase64.Length &&
                CryptographicOperations.FixedTimeEquals(providedBytes, Encoding.ASCII.GetBytes(expectedBase64));

            return (hexMatch || base64Match
                ? VerifyOutcome.Valid
                : VerifyOutcome.SignatureMismatch, rawBody);
        }
    }
}
