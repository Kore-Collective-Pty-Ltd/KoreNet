using System.Collections.Generic;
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
            // Hex is case-insensitive on both sides — normalize before the
            // constant-time compare or an uppercase expected signature fails.
            var expected = expectedHex?.Trim().ToLowerInvariant();
            if (!string.IsNullOrEmpty(expected) && !string.IsNullOrEmpty(provided))
            {
                // Constant-time compare — a plain string.Equals leaks timing.
                if (CryptographicOperations.FixedTimeEquals(
                        Encoding.ASCII.GetBytes(expected),
                        Encoding.ASCII.GetBytes(provided.Trim().ToLowerInvariant())))
                {
                    return true;
                }
                try
                {
                    var b64 = Convert.FromBase64String(provided);
                    var asHex = Convert.ToHexString(b64).ToLowerInvariant();
                    return CryptographicOperations.FixedTimeEquals(
                        Encoding.ASCII.GetBytes(expected),
                        Encoding.ASCII.GetBytes(asHex));
                }
                catch { }
            }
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

            // A hex string is a strict subset of the base64 alphabet, so Convert.FromBase64String
            // would silently mis-decode a hex signature into the wrong bytes. Try each plausible
            // decoding and accept if ANY verifies (hex first when the string is clean hex).
            foreach (var sig in DecodeSignatureCandidates(providedSignature))
            {
                try
                {
                    if (publicKey.VerifyData(data, sig, HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1))
                        return true;
                }
                catch (CryptographicException)
                {
                    // Wrong-length/garbage candidate: try the next encoding.
                }
            }
            return false;
        }

        private static IEnumerable<byte[]> DecodeSignatureCandidates(string s)
        {
            bool looksHex = s.Length % 2 == 0;
            if (looksHex)
            {
                foreach (var c in s)
                {
                    if (!Uri.IsHexDigit(c)) { looksHex = false; break; }
                }
            }

            byte[]? hex = null;
            byte[]? b64 = null;
            if (looksHex)
            {
                try { hex = Convert.FromHexString(s); } catch { }
            }
            try { b64 = Convert.FromBase64String(s); } catch { }

            if (hex is not null) yield return hex;
            if (b64 is not null) yield return b64;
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