using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace Common.Fabric.Security
{
    public static class LickHmac
    {
        static readonly JsonSerializerOptions Compact = new JsonSerializerOptions
        {
            WriteIndented = false,
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase
        };

        public static string Canonicalize(string bodyJson)
        {
            if (string.IsNullOrWhiteSpace(bodyJson))
                return string.Empty;

            try
            {
                using var doc = JsonDocument.Parse(bodyJson);
                return JsonSerializer.Serialize(doc.RootElement, Compact);
            }
            catch
            {
                return bodyJson.Trim();
            }
        }

        public static string ComputeHexHmac(string canonical, string ts, byte[] key)
        {
            var data = Encoding.UTF8.GetBytes(canonical + "\n" + ts);
            using var hmac = new HMACSHA256(key);
            var sig = hmac.ComputeHash(data);
            return Convert.ToHexString(sig).ToLowerInvariant();
        }

        public static bool EqualsSig(string expectedHex, string provided)
        {
            if (string.Equals(expectedHex, provided, StringComparison.OrdinalIgnoreCase)) return true;
            try
            {
                var b64 = Convert.FromBase64String(provided);
                var asHex = Convert.ToHexString(b64).ToLowerInvariant();
                return asHex == expectedHex;
            }
            catch { }
            return false;
        }

        // ------------------------------------------------------------------
        // RS256 dual-verify (HMAC-SHA256 -> RS256 migration, feature-flagged).
        // The signing input is IDENTICAL to ComputeHexHmac (canonical + "\n" + ts),
        // so a payload signed with RS256 over the same input verifies here. This is
        // additive: no existing caller path changes until a verifier opts in.
        // ------------------------------------------------------------------

        /// <summary>
        /// Verifies an RS256 (RSASSA-PKCS1-v1_5 over SHA-256) LICK signature over the
        /// same canonical||ts input used by <see cref="ComputeHexHmac"/>. The provided
        /// signature may be base64 or hex encoded. Returns false on any malformed input
        /// (fail-closed) rather than throwing.
        /// </summary>
        public static bool VerifyRs256(string canonical, string ts, string providedSignature, RSA publicKey)
        {
            if (publicKey is null || string.IsNullOrEmpty(providedSignature)) return false;
            var data = Encoding.UTF8.GetBytes(canonical + "\n" + ts);
            byte[] sig;
            try
            {
                sig = Convert.FromBase64String(providedSignature);
            }
            catch
            {
                try { sig = Convert.FromHexString(providedSignature); }
                catch { return false; }
            }
            try
            {
                return publicKey.VerifyData(data, sig, HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1);
            }
            catch (CryptographicException)
            {
                return false;
            }
        }

        /// <summary>
        /// Imports an RSA public key from a PEM-encoded SPKI/PKCS#1 block for RS256
        /// verification. The PUBLIC key is not a secret and is intended to be distributed
        /// via configuration (e.g. LICK_RS256_PUBLIC_KEY_PEM). Returns null on empty or
        /// invalid input. Caller owns the returned RSA instance.
        /// </summary>
        public static RSA? LoadRsaPublicKeyFromPem(string? pem)
        {
            if (string.IsNullOrWhiteSpace(pem)) return null;
            try
            {
                var rsa = RSA.Create();
                rsa.ImportFromPem(pem);
                return rsa;
            }
            catch
            {
                return null;
            }
        }
    }
}