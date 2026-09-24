using System.Security.Cryptography;
using LICK.KoreNet.Core.Canonicalization;
using LICK.KoreNet.Core.Interfaces;
using LICK.KoreNet.Core.Models;
using Microsoft.Extensions.Logging;

namespace LICK.KoreNet.Core.Services;

public sealed class LickSigningService : ILickSigningService
{
    private readonly IKeyVaultProvider _keyVault;
    private readonly ILogger<LickSigningService> _logger;
    private readonly SemaphoreSlim _rotationLock = new(1, 1);

    public LickSigningService(IKeyVaultProvider keyVault, ILogger<LickSigningService> logger)
    {
        _keyVault = keyVault ?? throw new ArgumentNullException(nameof(keyVault));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public async Task<SignResponse> SignAsync(SignRequest request, CancellationToken cancellationToken = default)
    {
        var canonicalHash = LickCanonicalizer.CanonicalHash(request.Payload);
        var keyId = request.KeyId ?? await _keyVault.GetCurrentKeyIdAsync(cancellationToken);
        var keyBytes = await _keyVault.GetSigningKeyAsync(keyId, cancellationToken);

        using var hmac = new HMACSHA256(keyBytes);
        var signatureBytes = hmac.ComputeHash(canonicalHash);
        var signature = Convert.ToBase64String(signatureBytes);

        _logger.LogInformation("LICK Sign: keyId={KeyId}, hashLen={HashLen}", keyId, canonicalHash.Length);

        return new SignResponse
        {
            Signature = signature,
            KeyId = keyId,
            Timestamp = DateTimeOffset.UtcNow,
            Algorithm = "HMAC-SHA256",
            CanonicalHash = Convert.ToHexStringLower(canonicalHash)
        };
    }

    public async Task<VerifyResponse> VerifyAsync(VerifyRequest request, CancellationToken cancellationToken = default)
    {
        var canonicalHash = LickCanonicalizer.CanonicalHash(request.Payload);
        var keyBytes = await _keyVault.GetSigningKeyAsync(request.KeyId, cancellationToken);

        using var hmac = new HMACSHA256(keyBytes);
        var expectedBytes = hmac.ComputeHash(canonicalHash);
        var expectedSig = Convert.ToBase64String(expectedBytes);

        var isValid = CryptographicOperations.FixedTimeEquals(
            Convert.FromBase64String(request.Signature),
            Convert.FromBase64String(expectedSig));

        _logger.LogInformation("LICK Verify: keyId={KeyId}, valid={IsValid}", request.KeyId, isValid);

        return new VerifyResponse
        {
            IsValid = isValid,
            Status = isValid ? "VALID" : "INVALID",
            ReasonCode = isValid ? null : "SIGNATURE_MISMATCH",
            CanonicalHash = Convert.ToHexStringLower(canonicalHash)
        };
    }

    public async Task<KeyRotateResponse> RotateKeyAsync(KeyRotateRequest request, CancellationToken cancellationToken = default)
    {
        await _rotationLock.WaitAsync(cancellationToken);
        try
        {
            var previousKeyId = await _keyVault.GetCurrentKeyIdAsync(cancellationToken);
            var algorithm = request.Algorithm ?? "HMAC-SHA256";
            var newKeyId = await _keyVault.CreateKeyAsync(request.NewKeyId, algorithm, cancellationToken);
            await _keyVault.SetCurrentKeyIdAsync(newKeyId, cancellationToken);

            _logger.LogWarning("LICK Key Rotation: {PreviousKeyId} -> {NewKeyId}", previousKeyId, newKeyId);

            return new KeyRotateResponse
            {
                NewKeyId = newKeyId,
                Algorithm = algorithm,
                RotatedAt = DateTimeOffset.UtcNow,
                PreviousKeyId = previousKeyId
            };
        }
        finally
        {
            _rotationLock.Release();
        }
    }
}
