using System;
using System.Security.Cryptography;
using System.Text;
using Microsoft.Extensions.Configuration;

namespace Common.Fabric.Security
{
    public class LickSigner : ILickSigner
    {
        readonly byte[] _key;
        readonly int _skewSecs;

        public LickSigner(IConfiguration cfg)
        {
            // LICK__HmacKey env var maps to cfg["LICK:HmacKey"] via .NET config normalisation
            var secret = cfg["LICK:HmacKey"] ?? cfg["KORE_LICK_HMAC_KEY"] ?? cfg["Lick:HmacKey"] ?? string.Empty;
            try
            {
                // Key is stored as a base64-encoded string — decode to raw bytes
                _key = Convert.FromBase64String(secret);
            }
            catch
            {
                _key = Encoding.UTF8.GetBytes(secret);
            }
            var skew = cfg["LICK_TIMESTAMP_SKEW_SECS"] ?? cfg["LICK:TimestampSkewSeconds"];
            _skewSecs = int.TryParse(skew, out var v) ? v : 120;
        }

        public string Sign(string body, long ts)
        {
            using var hmac = new HMACSHA256(_key);
            // Canonicalise before signing so the HMAC matches the "any" variant
            // used by Python callers and by LickHmac.ComputeHexHmac in the middleware
            var canonical = LickHmac.Canonicalize(body);
            var msg = $"{canonical}\n{ts}";
            var sig = hmac.ComputeHash(Encoding.UTF8.GetBytes(msg));
            return Convert.ToHexString(sig).ToLowerInvariant();
        }

        public bool Verify(string body, long ts, string hexSignature)
        {
            var now = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            if (Math.Abs(now - ts) > _skewSecs) return false;
            var expected = Sign(body, ts);
            return CryptographicOperations.FixedTimeEquals(Encoding.UTF8.GetBytes(expected), Encoding.UTF8.GetBytes(hexSignature ?? ""));
        }
    }
}
