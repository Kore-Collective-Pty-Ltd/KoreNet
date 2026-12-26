using System;
using System.Security.Cryptography;
using System.Text;

namespace Common.Fabric.Security
{
    /// <summary>
    /// Shared HMAC-SHA256 webhook signature helper — the canonical counterpart
    /// to HmacWebhookSignatureValidator. Every KoreNet caller that POSTs to a
    /// webhook endpoint (Logic Apps via the signing function, Azure
    /// Functions, in-cluster services) uses the same wire format:
    ///   X-Webhook-Signature: sha256=&lt;hex(hmac-sha256(secret, raw-body))&gt;
    /// </summary>
    public static class WebhookSignature
    {
        public const string HeaderName = "X-Webhook-Signature";
        public const string SchemePrefix = "sha256=";

        /// <summary>
        /// Compute the X-Webhook-Signature header value for a raw body.
        /// An empty body (e.g. a GET request) is a valid input — the HMAC then
        /// binds to the empty byte sequence.
        /// </summary>
        public static string Compute(string payload, string secret)
        {
            if (payload is null) throw new ArgumentNullException(nameof(payload));
            if (string.IsNullOrEmpty(secret)) throw new ArgumentNullException(nameof(secret));

            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(secret));
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
            return $"{SchemePrefix}{Convert.ToHexString(hash).ToLowerInvariant()}";
        }

        /// <summary>Verify a signature the same way HmacWebhookSignatureValidator does.</summary>
        public static bool Verify(string payload, string signature, string secret)
        {
            if (payload is null || string.IsNullOrEmpty(signature) || string.IsNullOrEmpty(secret))
            {
                return false;
            }
            var expected = Compute(payload, secret)[SchemePrefix.Length..];
            var provided = signature.StartsWith(SchemePrefix, StringComparison.OrdinalIgnoreCase)
                ? signature[SchemePrefix.Length..]
                : signature;
            // Constant-time compare — a plain string.Equals leaks timing.
            return CryptographicOperations.FixedTimeEquals(
                Encoding.ASCII.GetBytes(expected),
                Encoding.ASCII.GetBytes(provided.ToLowerInvariant()));
        }
    }
}
