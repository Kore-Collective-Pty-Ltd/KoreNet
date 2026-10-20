using System.Security.Cryptography;
using System.Text;

namespace KoreNetMobileApp.Services.Api;

/// <summary>
/// Supplies the per-device LICK HMAC key. The key is provisioned at device
/// enrolment into platform secure storage (Android Keystore-backed
/// SecureStorage / iOS Keychain). It is never embedded in the binary and never
/// read from process environment variables — those do not exist on-device and
/// resolving them to empty strings produced unsigned "signed" requests.
/// </summary>
public interface ILickKeyProvider
{
    Task<string?> GetKeyAsync(CancellationToken cancellationToken = default);
}

public sealed class LickSigner
{
    public const string SignatureHeader = "X-Kore-LICK-Signature";
    public const string TimestampHeader = "X-Kore-LICK-Timestamp";
    public const string NonceHeader = "X-Kore-LICK-Nonce";

    private readonly ILickKeyProvider _keyProvider;

    public LickSigner(ILickKeyProvider keyProvider)
    {
        _keyProvider = keyProvider;
    }

    /// <summary>Whether a signing key is provisioned on this device.</summary>
    public async Task<bool> IsConfiguredAsync(CancellationToken cancellationToken = default) =>
        !string.IsNullOrEmpty(await _keyProvider.GetKeyAsync(cancellationToken));

    /// <summary>HMAC-SHA256 (Base64) of the payload under the device key.</summary>
    public async Task<string> SignAsync(string payload, CancellationToken cancellationToken = default)
    {
        var key = await _keyProvider.GetKeyAsync(cancellationToken);
        if (string.IsNullOrEmpty(key))
            throw new InvalidOperationException(
                "LICK signing key is not provisioned on this device. Re-enrol the device.");

        return SignWithKey(payload, key);
    }

    /// <summary>Pure signing under an explicit key — used by tests.</summary>
    public static string SignWithKey(string payload, string key)
    {
        using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(key));
        return Convert.ToBase64String(hmac.ComputeHash(Encoding.UTF8.GetBytes(payload)));
    }

    /// <summary>
    /// Stamps signature, timestamp and nonce headers on a request.
    /// Returns false (without sending anything) if the key is absent — callers
    /// in environments requiring signatures must treat that as fail-closed.
    /// </summary>
    public async Task<bool> StampAsync(HttpRequestMessage request, string signPayload,
        CancellationToken cancellationToken = default)
    {
        var key = await _keyProvider.GetKeyAsync(cancellationToken);
        if (string.IsNullOrEmpty(key)) return false;

        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
        var nonce = Convert.ToHexString(RandomNumberGenerator.GetBytes(8));
        var signature = SignWithKey($"{signPayload}:{timestamp}:{nonce}", key);

        request.Headers.Remove(SignatureHeader);
        request.Headers.Remove(TimestampHeader);
        request.Headers.Remove(NonceHeader);
        request.Headers.TryAddWithoutValidation(SignatureHeader, signature);
        request.Headers.TryAddWithoutValidation(TimestampHeader, timestamp);
        request.Headers.TryAddWithoutValidation(NonceHeader, nonce);
        return true;
    }
}
