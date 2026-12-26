using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using Common.Fabric.Messaging;

namespace Common.Fabric.Security
{
    public class LickKeyService : ILickKeyService
    {
        private readonly SecretClient _secretClient;
        private readonly IKoreEventHubPublisher? _eventHub;
        private readonly Func<string, string?>? _agentSecretNameResolver;
        private readonly System.Collections.Concurrent.ConcurrentDictionary<string, (byte[] Key, DateTimeOffset ExpiresAt)> _agentKeyCache = new();

        public LickKeyService(IKoreEventHubPublisher? eventHub = null, Func<string, string?>? agentSecretNameResolver = null)
        {
            _eventHub = eventHub;
            // Per-agent validation repair (2026-12-22): agents sign with their own
            // fleet-{slug}-lick-hmac-key vault secrets, but the resolver must map
            // signerId (botId GUID) to the secret name. The API layer knows the
            // registry; it injects the mapping here so Common.Fabric stays
            // registry-agnostic. Null resolver = universal-key-only behaviour.
            _agentSecretNameResolver = agentSecretNameResolver;
            var keyVaultUrl = Environment.GetEnvironmentVariable("AZURE_KEYVAULT_URL") ?? "https://koreconfigsa.vault.azure.net/";
            _secretClient = new SecretClient(new Uri(keyVaultUrl), global::Common.Fabric.Security.AzureCredentialFactory.Create());
        }

        public async Task<string> GetLickKeyAsync(string signerId, CancellationToken ct = default)
        {
            // Check LICK__HmacKey first (set by Helm from UNIVERSAL_LICK_HMAC_KEY secret)
            var lickHmacKey = Environment.GetEnvironmentVariable("LICK__HmacKey");
            if (!string.IsNullOrEmpty(lickHmacKey))
            {
                return lickHmacKey;
            }

            foreach (var envName in new[] { "UNIVERSAL_LICK_HMAC_KEY", "KORE_LICK_HMAC_KEY", "LICK_HMAC_KEY" })
            {
                var envKey = Environment.GetEnvironmentVariable(envName);
                if (!string.IsNullOrEmpty(envKey))
                {
                    return envKey;
                }
            }

            try
            {
                var secretName = $"LICK-KEY-{signerId}".Replace("_", "-").ToUpper();
                var secret = await _secretClient.GetSecretAsync(secretName, cancellationToken: ct);
                return secret.Value.Value;
            }
            catch (Exception primaryEx)
            {
                try
                {
                    var defaultSecret = await _secretClient.GetSecretAsync("KORE-LICK-HMAC-KEY", cancellationToken: ct);
                    return defaultSecret.Value.Value;
                }
                catch (Exception fallbackEx)
                {
                    await EmitLickAuthErrorAsync("LICK_KEY_FETCH_FAILED",
                        $"signerId={signerId} primary={primaryEx.Message} fallback={fallbackEx.Message}");
                    throw;
                }
            }
        }

        public async Task<bool> ValidateLickSignatureAsync(string payload, string signature, string signerId, CancellationToken ct = default)
        {
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
            return await ValidateLickSignatureAsync(payload, signature, timestamp, signerId, ct);
        }

        public async Task<bool> ValidateLickSignatureAsync(string payload, string signature, string timestamp, string signerId, CancellationToken ct = default)
        {
            var candidateKeys = await ResolveCandidateKeyBytesAsync(signerId, ct);
            if (candidateKeys.Count == 0)
            {
                await EmitLickAuthErrorAsync("LICK_KEY_UNAVAILABLE", $"signerId={signerId}");
                return false;
            }

            var canonical = LickHmac.Canonicalize(payload);
            var valid = false;
            foreach (var keyBytes in candidateKeys)
            {
                var expectedSignature = LickHmac.ComputeHexHmac(canonical, timestamp, keyBytes);
                valid |= LickHmac.EqualsSig(expectedSignature, signature);
            }
            if (!valid)
                await EmitLickAuthErrorAsync("LICK_SIGNATURE_INVALID", $"signerId={signerId}");
            return valid;
        }

        public async Task<bool> ValidateUniversalLickSignatureAsync(string payload, string signature, string timestamp, string nonce, string signerId, CancellationToken ct = default)
        {
            var candidateKeys = await ResolveCandidateKeyBytesAsync(signerId, ct);
            if (candidateKeys.Count == 0)
            {
                await EmitLickAuthErrorAsync("LICK_KEY_UNAVAILABLE", $"signerId={signerId}");
                return false;
            }

            var canonical = LickHmac.Canonicalize(payload);
            var legacyPayload = $"{payload}|{timestamp}|{nonce}|{signerId}";
            var universalValid = false;
            foreach (var keyBytes in candidateKeys)
            {
                var expectedCanonicalHex = LickHmac.ComputeHexHmac(canonical, timestamp, keyBytes);
                universalValid |= LickHmac.EqualsSig(expectedCanonicalHex, signature);

                using var hmac = new System.Security.Cryptography.HMACSHA256(keyBytes);
                var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(legacyPayload));
                var expectedLegacySignature = Convert.ToBase64String(hash);
                if (!string.IsNullOrEmpty(signature))
                {
                    // Constant-time compare — a plain string.Equals leaks timing.
                    universalValid |= System.Security.Cryptography.CryptographicOperations.FixedTimeEquals(
                        System.Text.Encoding.ASCII.GetBytes(expectedLegacySignature),
                        System.Text.Encoding.UTF8.GetBytes(signature.Trim()));
                }
            }
            if (!universalValid)
                await EmitLickAuthErrorAsync("LICK_UNIVERSAL_SIGNATURE_INVALID", $"signerId={signerId}");
            return universalValid;
        }

        private async Task<IReadOnlyList<byte[]>> ResolveCandidateKeyBytesAsync(string signerId, CancellationToken ct)
        {
            var candidates = new List<byte[]>();
            var seen = new HashSet<string>(StringComparer.Ordinal);
            if (string.Equals(signerId, "vector-zulu", StringComparison.OrdinalIgnoreCase))
            {
                AddCandidate("VECTOR_ZULU_LICK_KEY");
                if (candidates.Count > 0)
                    return candidates;
            }

            foreach (var envName in new[]
            {
                "LICK__HmacKey",
                "UNIVERSAL_LICK_HMAC_KEY",
                "KORE_LICK_HMAC_KEY",
                "LICK_HMAC_KEY",
                // Rotation window (2026-12-22): the outgoing universal key, wired
                // from UNIVERSAL_LICK_HMAC_KEY_PREVIOUS — accepted for validation
                // only, never signing. Remove the env var to close the window.
                "LICK__HmacKeyPrevious",
            })
            {
                AddCandidate(envName);
            }

            // Per-agent validation repair (2026-12-22): resolve the signer's own
            // vault key IN ADDITION to the universal env candidates. Previously
            // the env short-circuit meant per-agent signatures could never
            // validate over HTTP regardless of correctness.
            if (_agentSecretNameResolver is not null)
            {
                try
                {
                    var secretName = _agentSecretNameResolver(signerId);
                    if (!string.IsNullOrWhiteSpace(secretName))
                    {
                        var agentKey = await ResolveAgentKeyBytesAsync(secretName, ct);
                        if (agentKey is not null)
                        {
                            var marker = Convert.ToBase64String(agentKey);
                            if (seen.Add(marker))
                                candidates.Add(agentKey);
                        }
                    }
                }
                catch
                {
                    // fail-closed is preserved: an unresolvable agent key simply
                    // contributes no candidate — validation still requires a match.
                }
            }

            if (candidates.Count > 0)
                return candidates;

            try
            {
                var key = await GetLickKeyAsync(signerId, ct);
                if (!string.IsNullOrWhiteSpace(key))
                    candidates.Add(DecodeKey(key));
            }
            catch
            {
                return candidates;
            }

            return candidates;

            void AddCandidate(string envName)
            {
                var configured = Environment.GetEnvironmentVariable(envName);
                if (!string.IsNullOrWhiteSpace(configured) && seen.Add(configured))
                    candidates.Add(DecodeKey(configured));
            }
        }

        private async Task<byte[]?> ResolveAgentKeyBytesAsync(string secretName, CancellationToken ct)
        {
            var now = DateTimeOffset.UtcNow;
            if (_agentKeyCache.TryGetValue(secretName, out var cached) && now < cached.ExpiresAt)
                return cached.Key;
            try
            {
                var secret = await _secretClient.GetSecretAsync(secretName, cancellationToken: ct);
                // Decode must match the emitter contract exactly (see
                // FleetHeartbeatReporterService.DecodeLickKey): a 64-char hex
                // string is raw hex key material, NOT base64 — decoding it as
                // base64 yields different bytes and validation never matches.
                var bytes = DecodeAgentKey(secret.Value.Value.Trim());
                _agentKeyCache[secretName] = (bytes, now.AddMinutes(30));
                return bytes;
            }
            catch
            {
                return null;
            }
        }

        private static byte[] DecodeAgentKey(string value)
        {
            if (value.StartsWith("0x", StringComparison.OrdinalIgnoreCase))
            {
                try { return Convert.FromHexString(value[2..]); }
                catch { }
            }
            if (value.Length == 64 && value.All(Uri.IsHexDigit))
                return Convert.FromHexString(value);
            try
            {
                var decoded = Convert.FromBase64String(value);
                if (decoded.Length > 0)
                    return decoded;
            }
            catch { }
            return System.Text.Encoding.UTF8.GetBytes(value);
        }

        private static byte[] DecodeKey(string key)
        {
            try
            {
                return Convert.FromBase64String(key);
            }
            catch
            {
                return System.Text.Encoding.UTF8.GetBytes(key);
            }
        }

        private async Task EmitLickAuthErrorAsync(string errorType, string detail)
        {
            if (_eventHub is null || !_eventHub.IsEnabled) return;
            try
            {
                var payload = System.Text.Json.JsonSerializer.Serialize(new
                {
                    event_type = errorType,
                    severity = "CRITICAL",
                    detail,
                    source = "LickKeyService",
                    timestamp = DateTimeOffset.UtcNow.ToString("O"),
                });
                await _eventHub.SendAsync("security-events", errorType, payload);
            }
            catch
            {
                // fail-open: never let EH publish block the auth code path
            }
        }

        public async Task<string> GetCurrentKeyIdAsync(string keyName, CancellationToken ct = default)
        {
            try
            {
                var secret = await _secretClient.GetSecretAsync(keyName, cancellationToken: ct);
                return secret.Value.Properties.Version;
            }
            catch
            {
                return string.Empty;
            }
        }

        public async Task StoreLickKeyAsync(string keyId, string key, CancellationToken ct = default)
        {
            await _secretClient.SetSecretAsync(keyId, key, ct);
        }

        public async Task SetActiveKeyAsync(string keyName, string keyId, CancellationToken ct = default)
        {
            var pointerSecretName = $"ACTIVE-KEY-{keyName}".Replace("_", "-").ToUpper();
            await _secretClient.SetSecretAsync(pointerSecretName, keyId, ct);
        }

        public async Task<string> GenerateKeyAsync(int keySize = 256, CancellationToken ct = default)
        {
            var keyBytes = new byte[keySize / 8];
            using var rng = System.Security.Cryptography.RandomNumberGenerator.Create();
            rng.GetBytes(keyBytes);
            return await Task.FromResult(Convert.ToBase64String(keyBytes));
        }

        public async Task<string> SignAsync(string data, string signerId, CancellationToken ct = default)
        {
            var key = await GetLickKeyAsync(signerId, ct);

            byte[] keyBytes;
            try
            {
                keyBytes = Convert.FromBase64String(key);
            }
            catch
            {
                keyBytes = System.Text.Encoding.UTF8.GetBytes(key);
            }

            var dataBytes = System.Text.Encoding.UTF8.GetBytes(data);

            using var hmac = new System.Security.Cryptography.HMACSHA256(keyBytes);
            var signatureBytes = hmac.ComputeHash(dataBytes);
            return Convert.ToBase64String(signatureBytes);
        }

        public async Task<string> RotateKeyAsync(string keyDomain, CancellationToken ct = default)
        {
            var newKey = await GenerateKeyAsync(256, ct);
            var secretName = $"LICK-KEY-{keyDomain}".Replace("_", "-").ToUpper();
            await _secretClient.SetSecretAsync(secretName, newKey, ct);
            return newKey;
        }
    }
}
