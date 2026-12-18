using System.Security.Cryptography;

namespace KoreOps.Module.Services;

public static class KoreOpsEncryptionConfiguration
{
    public static void Validate(IConfiguration configuration)
    {
        byte[] key;
        try { key = Convert.FromBase64String(configuration["Encryption:Key"] ?? string.Empty); }
        catch (FormatException)
        {
            throw new InvalidOperationException("KoreOps requires a Key Vault-backed base64 AES-256 encryption key.");
        }
        try
        {
            if (key.Length != 32)
                throw new InvalidOperationException("KoreOps requires a Key Vault-backed base64 AES-256 encryption key.");
        }
        finally { CryptographicOperations.ZeroMemory(key); }
    }
}