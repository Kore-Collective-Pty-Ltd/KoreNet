using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace Common.Fabric.Security
{
    /// <summary>One signer's RS256 approval of a single action on a single escrow.</summary>
    public sealed class EscrowSignerApproval
    {
        public string SignerId { get; init; } = string.Empty;
        public string KeyId { get; init; } = string.Empty;
        public string Action { get; init; } = string.Empty;
        public string Nonce { get; init; } = string.Empty;
        public long IssuedAtUnix { get; init; }
        public long ExpiresAtUnix { get; init; }
        public string Signature { get; init; } = string.Empty;
    }

    public sealed record EscrowApprovalDecision(
        bool Authorized,
        IReadOnlyList<string> VerifiedSigners,
        IReadOnlyList<string> Rejections);

    public interface IEscrowApprovalVerifier
    {
        EscrowApprovalDecision Verify(string escrowId, string action, IReadOnlyCollection<EscrowSignerApproval>? approvals);
    }

    public sealed record EscrowSignerKey(string SignerId, string KeyId, RSA PublicKey);

    /// <summary>
    /// Pinned public keys of the people allowed to approve escrow actions. Loaded from the JSON
    /// file named by <see cref="PathEnvVar"/>; any malformed entry rejects the whole registry.
    /// </summary>
    public sealed class EscrowSignerRegistry
    {
        public const string PathEnvVar = "KORE_ESCROW_SIGNER_REGISTRY_PATH";
        private const int MinimumRsaBits = 3072;

        private readonly Dictionary<string, EscrowSignerKey> _signers;

        private EscrowSignerRegistry(Dictionary<string, EscrowSignerKey> signers) => _signers = signers;

        public int Count => _signers.Count;

        public bool TryGet(string signerId, out EscrowSignerKey key) => _signers.TryGetValue(signerId, out key!);

        public static EscrowSignerRegistry Parse(string json)
        {
            using var document = JsonDocument.Parse(json);
            var root = document.RootElement;
            if (!root.TryGetProperty("version", out var version) || version.GetInt32() != 1)
                throw new InvalidDataException("Escrow signer registry version must be 1.");
            if (!root.TryGetProperty("signers", out var entries) || entries.ValueKind != JsonValueKind.Array)
                throw new InvalidDataException("Escrow signer registry must contain a signers array.");

            var signers = new Dictionary<string, EscrowSignerKey>(StringComparer.Ordinal);
            foreach (var entry in entries.EnumerateArray())
            {
                var signerId = RequiredString(entry, "signerId");
                var keyId = RequiredString(entry, "keyId");
                var pem = RequiredString(entry, "publicKeyPem");
                var expectedSpki = RequiredString(entry, "spkiSha256");
                if (signerId != signerId.Trim().ToLowerInvariant())
                    throw new InvalidDataException($"Signer id '{signerId}' must be lowercase and trimmed.");

                var rsa = RSA.Create();
                rsa.ImportFromPem(pem);
                if (rsa.KeySize < MinimumRsaBits)
                    throw new InvalidDataException($"Signer '{signerId}' key is {rsa.KeySize} bits; {MinimumRsaBits} required.");
                var spki = Convert.ToHexString(SHA256.HashData(rsa.ExportSubjectPublicKeyInfo())).ToLowerInvariant();
                if (!string.Equals(spki, expectedSpki, StringComparison.OrdinalIgnoreCase))
                    throw new InvalidDataException($"Signer '{signerId}' public key does not match its pinned spkiSha256.");
                if (!signers.TryAdd(signerId, new EscrowSignerKey(signerId, keyId, rsa)))
                    throw new InvalidDataException($"Signer '{signerId}' appears more than once.");
            }

            return new EscrowSignerRegistry(signers);
        }

        private static string RequiredString(JsonElement entry, string name)
        {
            if (!entry.TryGetProperty(name, out var value) || value.ValueKind != JsonValueKind.String ||
                string.IsNullOrWhiteSpace(value.GetString()))
                throw new InvalidDataException($"Escrow signer registry entry is missing '{name}'.");
            return value.GetString()!;
        }
    }

    public interface IEscrowApprovalNonceStore
    {
        /// <summary>Atomically records every nonce, or none if any was already used.</summary>
        bool TryConsumeAll(IReadOnlyCollection<(string Nonce, long ExpiresAtUnix)> nonces, long nowUnix);
    }

    /// <summary>Replay protection within one process; replicas do not share it.</summary>
    public sealed class InMemoryEscrowApprovalNonceStore : IEscrowApprovalNonceStore
    {
        private readonly ConcurrentDictionary<string, long> _used = new(StringComparer.Ordinal);
        private readonly object _gate = new();

        public bool TryConsumeAll(IReadOnlyCollection<(string Nonce, long ExpiresAtUnix)> nonces, long nowUnix)
        {
            lock (_gate)
            {
                foreach (var stale in _used.Where(pair => pair.Value < nowUnix).Select(pair => pair.Key).ToList())
                    _used.TryRemove(stale, out _);
                if (nonces.Any(n => _used.ContainsKey(n.Nonce)))
                    return false;
                foreach (var (nonce, expires) in nonces)
                    _used[nonce] = expires;
                return true;
            }
        }
    }

    public sealed class EscrowApprovalVerifier : IEscrowApprovalVerifier
    {
        public const int MinimumDistinctSigners = 2;
        public const long MaxLifetimeSeconds = 300;
        public const long AllowedClockSkewSeconds = 30;
        public const string CanonicalHeader = "korenet-escrow-approval/v1";

        private static readonly Regex NoncePattern = new("^[A-Za-z0-9_-]{16,128}$", RegexOptions.CultureInvariant);
        private static readonly Regex ActionPattern = new("^[a-z][a-z0-9.-]{0,63}$", RegexOptions.CultureInvariant);

        private readonly Func<EscrowSignerRegistry?> _registry;
        private readonly IEscrowApprovalNonceStore _nonces;
        private readonly TimeProvider _time;

        public EscrowApprovalVerifier(Func<EscrowSignerRegistry?> registry, IEscrowApprovalNonceStore nonces, TimeProvider time)
        {
            _registry = registry;
            _nonces = nonces;
            _time = time;
        }

        /// <summary>Reads the registry file on each call; an unset, missing or invalid file authorises nobody.</summary>
        public static EscrowApprovalVerifier FromEnvironment(IEscrowApprovalNonceStore nonces, TimeProvider time) =>
            new(LoadRegistryFromEnvironment, nonces, time);

        private static EscrowSignerRegistry? LoadRegistryFromEnvironment()
        {
            var path = Environment.GetEnvironmentVariable(EscrowSignerRegistry.PathEnvVar);
            if (string.IsNullOrWhiteSpace(path) || !File.Exists(path))
                return null;
            return EscrowSignerRegistry.Parse(File.ReadAllText(path));
        }

        public static string BuildCanonicalPayload(string escrowId, EscrowSignerApproval approval) =>
            string.Join('\n',
                CanonicalHeader,
                $"escrowId={escrowId}",
                $"action={approval.Action}",
                $"signer={approval.SignerId}",
                $"keyId={approval.KeyId}",
                $"nonce={approval.Nonce}",
                $"issuedAt={approval.IssuedAtUnix}",
                $"expiresAt={approval.ExpiresAtUnix}");

        public EscrowApprovalDecision Verify(string escrowId, string action, IReadOnlyCollection<EscrowSignerApproval>? approvals)
        {
            var rejections = new List<string>();
            if (!IsCanonicalField(escrowId) || escrowId.Length > 200)
                return Deny("escrow id is missing or malformed");
            if (!ActionPattern.IsMatch(action))
                return Deny("action is malformed");
            if (approvals is null || approvals.Count == 0)
                return Deny("no signed approvals were presented");

            EscrowSignerRegistry? registry;
            try
            {
                registry = _registry();
            }
            catch (Exception ex) when (ex is InvalidDataException or JsonException or CryptographicException or ArgumentException or IOException)
            {
                return Deny($"escrow signer registry is invalid: {ex.Message}");
            }
            if (registry is null || registry.Count == 0)
                return Deny("no escrow signer registry is configured");

            var now = _time.GetUtcNow().ToUnixTimeSeconds();
            var verified = new Dictionary<string, EscrowSignerApproval>(StringComparer.Ordinal);
            foreach (var approval in approvals)
            {
                var reason = Check(escrowId, action, approval, registry, now);
                if (reason is not null)
                    rejections.Add($"{approval?.SignerId}: {reason}");
                else if (!verified.TryAdd(approval!.SignerId, approval))
                    rejections.Add($"{approval.SignerId}: duplicate approval from the same signer");
            }

            if (verified.Count < MinimumDistinctSigners)
            {
                rejections.Add($"{verified.Count} distinct verified signer(s); {MinimumDistinctSigners} required");
                return new EscrowApprovalDecision(false, verified.Keys.ToList(), rejections);
            }

            var nonces = verified.Values.Select(a => (a.Nonce, a.ExpiresAtUnix)).ToList();
            if (nonces.Select(n => n.Nonce).Distinct(StringComparer.Ordinal).Count() != nonces.Count ||
                !_nonces.TryConsumeAll(nonces, now))
            {
                rejections.Add("an approval nonce was already used");
                return new EscrowApprovalDecision(false, verified.Keys.ToList(), rejections);
            }

            return new EscrowApprovalDecision(true, verified.Keys.ToList(), rejections);

            EscrowApprovalDecision Deny(string why) => new(false, Array.Empty<string>(), new[] { why });
        }

        private static string? Check(string escrowId, string action, EscrowSignerApproval? approval, EscrowSignerRegistry registry, long now)
        {
            if (approval is null)
                return "approval is empty";
            if (!IsCanonicalField(approval.SignerId) || !IsCanonicalField(approval.KeyId))
                return "signer or key id is malformed";
            if (!registry.TryGet(approval.SignerId, out var key))
                return "signer is not in the escrow signer registry";
            if (!string.Equals(key.KeyId, approval.KeyId, StringComparison.Ordinal))
                return "key id does not match the registered key";
            if (!string.Equals(approval.Action, action, StringComparison.Ordinal))
                return "approval was signed for a different action";
            if (!NoncePattern.IsMatch(approval.Nonce))
                return "nonce is malformed";
            if (approval.ExpiresAtUnix <= approval.IssuedAtUnix ||
                approval.ExpiresAtUnix - approval.IssuedAtUnix > MaxLifetimeSeconds)
                return $"lifetime must be positive and at most {MaxLifetimeSeconds}s";
            if (approval.IssuedAtUnix > now + AllowedClockSkewSeconds)
                return "approval is issued in the future";
            if (approval.ExpiresAtUnix <= now)
                return "approval has expired";

            byte[] signature;
            try
            {
                signature = DecodeSignature(approval.Signature);
            }
            catch (FormatException)
            {
                return "signature is not base64";
            }

            var payload = Encoding.UTF8.GetBytes(BuildCanonicalPayload(escrowId, approval));
            return key.PublicKey.VerifyData(payload, signature, HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1)
                ? null
                : "signature does not verify against the registered key";
        }

        private static bool IsCanonicalField(string? value) =>
            !string.IsNullOrEmpty(value) && value == value.Trim() && value.All(c => !char.IsControl(c));

        private static byte[] DecodeSignature(string value)
        {
            var normalized = value.Replace('-', '+').Replace('_', '/');
            return Convert.FromBase64String(normalized.PadRight(normalized.Length + (4 - normalized.Length % 4) % 4, '='));
        }
    }
}
