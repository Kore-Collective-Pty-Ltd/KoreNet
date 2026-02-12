using System.Security.Cryptography;
using System.Text;
using KoreNet.Messaging.Abstractions;
using Microsoft.Extensions.Configuration;

namespace KoreNet.Messaging;

public class DefaultMessageEncryptor : IMessageEncryptor
{
    private readonly byte[] _key;
    private readonly byte[] _iv;

    public DefaultMessageEncryptor(IConfiguration configuration)
    {
        // PRODUCTION ENFORCEMENT: Encryption key must be configured - no default key allowed
        var keyString = configuration["Messaging:EncryptionKey"]
            ?? Environment.GetEnvironmentVariable("MESSAGING_ENCRYPTION_KEY")
            ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Messaging:EncryptionKey or MESSAGING_ENCRYPTION_KEY must be configured. No default key allowed."); // Production: operation guard

        _key = DeriveKey(keyString, 32);
        _iv = DeriveKey(keyString + "-IV", 16);
    }

    private static byte[] DeriveKey(string input, int length)
    {
        using var sha256 = SHA256.Create();
        var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
        return hash.Take(length).ToArray();
    }

    public async Task<string> EncryptAsync(string plainText, CancellationToken cancellationToken = default)
    {
        var encrypted = await EncryptBytesAsync(Encoding.UTF8.GetBytes(plainText), cancellationToken);
        return Convert.ToBase64String(encrypted);
    }

    public async Task<string> DecryptAsync(string cipherText, CancellationToken cancellationToken = default)
    {
        var decrypted = await DecryptBytesAsync(Convert.FromBase64String(cipherText), cancellationToken);
        return Encoding.UTF8.GetString(decrypted);
    }

    public Task<byte[]> EncryptBytesAsync(byte[] data, CancellationToken cancellationToken = default)
    {
        using var aes = Aes.Create();
        aes.Key = _key;
        aes.IV = _iv;
        aes.Mode = CipherMode.CBC;
        aes.Padding = PaddingMode.PKCS7;

        using var encryptor = aes.CreateEncryptor();
        var encrypted = encryptor.TransformFinalBlock(data, 0, data.Length);
        return Task.FromResult(encrypted); // Production: sync result wrapped
    }

    public Task<byte[]> DecryptBytesAsync(byte[] data, CancellationToken cancellationToken = default)
    {
        using var aes = Aes.Create();
        aes.Key = _key;
        aes.IV = _iv;
        aes.Mode = CipherMode.CBC;
        aes.Padding = PaddingMode.PKCS7;

        using var decryptor = aes.CreateDecryptor();
        var decrypted = decryptor.TransformFinalBlock(data, 0, data.Length);
        return Task.FromResult(decrypted); // Production: sync result wrapped
    }
}
