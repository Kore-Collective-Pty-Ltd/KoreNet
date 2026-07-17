using System.Security.Cryptography;
using System.Text;

namespace KoreNet.Data.Migrator.Services;

public static class HashHelper
{
    public static string Sha256(string input)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
        return Convert.ToHexStringLower(bytes);
    }

    public static string Sha256(byte[] input)
    {
        var bytes = SHA256.HashData(input);
        return Convert.ToHexStringLower(bytes);
    }

    public static IncrementalHash CreateIncrementalSha256()
    {
        return IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
    }

    public static string FinalizeHash(IncrementalHash hash)
    {
        var bytes = hash.GetHashAndReset();
        return Convert.ToHexStringLower(bytes);
    }
}
