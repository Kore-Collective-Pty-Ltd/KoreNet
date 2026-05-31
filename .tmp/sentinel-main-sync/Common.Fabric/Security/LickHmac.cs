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
    }
}
