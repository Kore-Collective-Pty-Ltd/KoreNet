using System.Security.Cryptography;
using System.Text;

namespace KoreNet.Api.Client.Internal;

internal static class KoreNetJwtTokenFactory
{
    internal static byte[] GetKeyBytes(string secret)
    {
        const string base64Prefix = "base64:";
        if (secret.StartsWith(base64Prefix, StringComparison.Ordinal))
            return Convert.FromBase64String(secret[base64Prefix.Length..]);

        return Encoding.UTF8.GetBytes(secret);
    }

    internal static string DeriveKeyId(byte[] keyBytes)
    {
        var hash = SHA256.HashData(keyBytes);
        return Convert.ToBase64String(hash, 0, 8)
            .Replace('+', '-').Replace('/', '_').TrimEnd('=');
    }
}
