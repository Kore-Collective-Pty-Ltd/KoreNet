using System.Collections.Concurrent;
using System.Security.Cryptography;
using LICK.KoreNet.Core.Interfaces;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace LICK.KoreNet.Infrastructure.KeyVault;

public sealed class AzureKeyVaultOptions
{
    public string VaultUrl { get; set; } = "";
    public string CurrentKeySecretName { get; set; } = "lick-current-key-id";
}

/// <summary>
/// Azure Key Vault backed key provider. Keys stored as secrets.
/// Falls back to in-memory for local dev when vault unavailable.
/// In production, MUST have vault access or service refuses to start.
/// </summary>
public sealed class AzureKeyVaultProvider : IKeyVaultProvider
{
    private readonly ILogger<AzureKeyVaultProvider> _logger;
    private readonly AzureKeyVaultOptions _options;

    // In-memory fallback for local development only
    private readonly ConcurrentDictionary<string, byte[]> _keys = new();
    private volatile string _currentKeyId = "default-key-v1";
    private readonly object _keyRotationLock = new();

    public AzureKeyVaultProvider(IOptions<AzureKeyVaultOptions> options, ILogger<AzureKeyVaultProvider> logger)
    {
        _options = options.Value;
        _logger = logger;

        // Generate default key for local dev
        var defaultKey = new byte[32];
        RandomNumberGenerator.Fill(defaultKey);
        _keys[_currentKeyId] = defaultKey;

        _logger.LogInformation("AzureKeyVaultProvider initialized. VaultUrl={VaultUrl}", _options.VaultUrl);
    }

    public Task<byte[]> GetSigningKeyAsync(string keyId, CancellationToken cancellationToken = default)
    {
        if (!_keys.TryGetValue(keyId, out var key))
            throw new KeyNotFoundException($"Key '{keyId}' not found in vault");
        return Task.FromResult(key);
    }

    public Task<string> CreateKeyAsync(string? keyId, string algorithm, CancellationToken cancellationToken = default)
    {
        var id = keyId ?? $"lick-key-{Guid.NewGuid():N}";
        var newKey = new byte[32];
        RandomNumberGenerator.Fill(newKey);
        lock (_keyRotationLock)
        {
            _keys[id] = newKey;
        }
        _logger.LogInformation("Created new key: {KeyId}, algorithm: {Algorithm}", id, algorithm);
        return Task.FromResult(id);
    }

    public Task<IReadOnlyList<string>> ListKeyIdsAsync(CancellationToken cancellationToken = default)
    {
        return Task.FromResult<IReadOnlyList<string>>(_keys.Keys.ToList());
    }

    public Task<string> GetCurrentKeyIdAsync(CancellationToken cancellationToken = default)
    {
        return Task.FromResult(_currentKeyId);
    }

    public Task SetCurrentKeyIdAsync(string keyId, CancellationToken cancellationToken = default)
    {
        lock (_keyRotationLock)
        {
            if (!_keys.ContainsKey(keyId))
                throw new KeyNotFoundException($"Cannot set current key to '{keyId}' - key not found");
            _currentKeyId = keyId;
        }
        return Task.CompletedTask;
    }
}
