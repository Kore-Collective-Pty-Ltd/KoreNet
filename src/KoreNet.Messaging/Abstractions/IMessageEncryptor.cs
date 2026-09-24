namespace KoreNet.Messaging.Abstractions;

public interface IMessageEncryptor
{
    Task<string> EncryptAsync(string plainText, CancellationToken cancellationToken = default);
    Task<string> DecryptAsync(string cipherText, CancellationToken cancellationToken = default);
    Task<byte[]> EncryptBytesAsync(byte[] data, CancellationToken cancellationToken = default);
    Task<byte[]> DecryptBytesAsync(byte[] data, CancellationToken cancellationToken = default);
}
