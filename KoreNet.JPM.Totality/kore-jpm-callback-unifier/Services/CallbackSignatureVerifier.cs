using System;
using System.Security.Cryptography;
using System.Text;

namespace KoreNet.JPM.CallbackUnifier.Services
{
    public enum SignatureVerdict
    {
        /// <summary>The verifying secret is not configured — the service cannot authenticate anything and must fail closed.</summary>
        SecretUnavailable,
        Missing,
        Malformed,
        Mismatch,
        Verified
    }

    public interface ICallbackSignatureVerifier
    {
        /// <summary>False when no verifying secret is configured. Callers must fail closed (503), never accept-and-drop.</summary>
        bool IsConfigured { get; }

        string Algorithm { get; }

        SignatureVerdict Verify(ReadOnlySpan<byte> rawBody, string? presentedSignature);
    }

    /// <summary>
    /// HMAC-SHA256 over the verbatim request body. The shared secret comes from Key Vault via
    /// configuration; there is no default and no fallback — an unconfigured secret makes every
    /// callback unverifiable, which is a 503, not an acceptance.
    /// </summary>
    public sealed class HmacCallbackSignatureVerifier : ICallbackSignatureVerifier
    {
        public const int MinimumSecretBytes = 32;

        private readonly byte[]? _secret;

        public HmacCallbackSignatureVerifier(string? secret)
        {
            if (string.IsNullOrWhiteSpace(secret))
            {
                _secret = null;
                return;
            }

            var bytes = Encoding.UTF8.GetBytes(secret);
            if (bytes.Length < MinimumSecretBytes)
            {
                // A short secret verifies signatures just as happily as a strong one; reject it
                // here rather than at the first forged callback.
                throw new InvalidOperationException(
                    $"Callbacks:SigningSecret must be at least {MinimumSecretBytes} bytes for HMAC-SHA256 verification.");
            }

            _secret = bytes;
        }

        public bool IsConfigured => _secret is not null;

        public string Algorithm => "HMAC-SHA256";

        public SignatureVerdict Verify(ReadOnlySpan<byte> rawBody, string? presentedSignature)
        {
            if (_secret is null)
            {
                return SignatureVerdict.SecretUnavailable;
            }

            if (string.IsNullOrWhiteSpace(presentedSignature))
            {
                return SignatureVerdict.Missing;
            }

            var candidate = presentedSignature.Trim();
            var prefix = candidate.IndexOf('=');
            if (prefix >= 0 && candidate.StartsWith("sha256=", StringComparison.OrdinalIgnoreCase))
            {
                candidate = candidate[(prefix + 1)..];
            }

            byte[] presented;
            try
            {
                presented = Convert.FromHexString(candidate);
            }
            catch (FormatException)
            {
                return SignatureVerdict.Malformed;
            }

            Span<byte> expected = stackalloc byte[HMACSHA256.HashSizeInBytes];
            HMACSHA256.HashData(_secret, rawBody, expected);

            return CryptographicOperations.FixedTimeEquals(expected, presented)
                ? SignatureVerdict.Verified
                : SignatureVerdict.Mismatch;
        }
    }
}
