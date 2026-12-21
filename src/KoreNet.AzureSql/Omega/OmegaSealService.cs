using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using KoreNet.AzureSql.Entities.Omega;

namespace KoreNet.AzureSql.Omega;

/// <summary>
/// Signs and verifies seal payload digests. Implementations resolve their key
/// from Key Vault / HSM; the key material itself never enters this library.
/// </summary>
public interface IOmegaSealSigner
{
    /// <summary>Signer identity recorded on the seal (KoreID / HSM key label).</summary>
    string SignerId { get; }

    /// <summary>RS256, ES256 or HS256.</summary>
    string Algorithm { get; }

    /// <summary>Base64 signature over the lowercase-hex SHA-256 payload digest.</summary>
    string Sign(string payloadSha256);

    /// <summary>Verify a signature produced by <see cref="Sign"/>.</summary>
    bool Verify(string payloadSha256, string signature);
}

/// <summary>
/// Builds and verifies Harmonic Certification Seals (directive §12).
/// </summary>
/// <remarks>
/// The seal commits to the certification package — capability identity, version,
/// scope, gate results, the evidence root, the decision, signer and timestamp —
/// serialised canonically so the same package always yields the same digest.
/// A seal proves the recorded package is unaltered. It does not assert the
/// underlying controls passed; that claim lives in the gate results it commits
/// to. Where the anchor reference names Genesis Block 07, the commitment is
/// recorded against the chain anchor supplied by the caller — this service does
/// not mint anchors.
/// </remarks>
public sealed class OmegaSealService
{
    private readonly IOmegaSealSigner _signer;

    public OmegaSealService(IOmegaSealSigner signer)
    {
        _signer = signer;
    }

    /// <summary>The package the seal commits to.</summary>
    public sealed record SealPackage(
        string CapabilityId,
        string Version,
        string CertificationScope,
        IReadOnlyDictionary<string, string> GateOutcomes,
        string EvidenceRootSha256,
        string Decision,
        string Signer,
        string? AnchorReference,
        DateTimeOffset IssuedAt);

    /// <summary>Build a signed seal for a certified package.</summary>
    public OmegaSeal Issue(
        OmegaCapability capability,
        IReadOnlyDictionary<string, string> gateOutcomes,
        string evidenceRootSha256,
        string decision,
        string? anchorReference,
        DateTimeOffset issuedAt,
        DateTimeOffset? expiresAt,
        string correlationId)
    {
        var package = new SealPackage(
            capability.CapabilityId,
            capability.Version,
            capability.CertificationScope,
            gateOutcomes,
            evidenceRootSha256,
            decision,
            _signer.SignerId,
            anchorReference,
            issuedAt);

        var payload = Canonical(package);
        var digest = Convert.ToHexString(
            SHA256.HashData(Encoding.UTF8.GetBytes(payload))).ToLowerInvariant();

        return new OmegaSeal
        {
            CapabilityPk = capability.CapabilityPk,
            Payload = payload,
            PayloadSha256 = digest,
            Signature = _signer.Sign(digest),
            Algorithm = _signer.Algorithm,
            Signer = _signer.SignerId,
            AnchorReference = anchorReference,
            IssuedAt = issuedAt,
            ExpiresAt = expiresAt,
            CorrelationId = correlationId,
        };
    }

    /// <summary>
    /// Verify a seal: payload digest integrity plus signer verification.
    /// Returns the failing check, never a bare false.
    /// </summary>
    public string? Verify(OmegaSeal seal)
    {
        var recomputed = Convert.ToHexString(
            SHA256.HashData(Encoding.UTF8.GetBytes(seal.Payload))).ToLowerInvariant();
        if (!string.Equals(recomputed, seal.PayloadSha256, StringComparison.Ordinal))
        {
            return "payload digest mismatch — package altered after sealing";
        }

        if (seal.Algorithm != _signer.Algorithm || seal.Signer != _signer.SignerId)
        {
            return $"seal was issued by {seal.Signer} ({seal.Algorithm}), not {_signer.SignerId}";
        }

        return _signer.Verify(seal.PayloadSha256, seal.Signature)
            ? null
            : "signature verification failed";
    }

    /// <summary>Canonical JSON: sorted keys, invariant formatting — the same package
    /// always serialises identically, which is what makes the digest verifiable.</summary>
    private static string Canonical(SealPackage p)
    {
        var doc = new SortedDictionary<string, object?>(StringComparer.Ordinal)
        {
            ["anchor"] = p.AnchorReference,
            ["capability"] = p.CapabilityId,
            ["decision"] = p.Decision,
            ["evidenceRoot"] = p.EvidenceRootSha256,
            ["gates"] = new SortedDictionary<string, string>(
                p.GateOutcomes.ToDictionary(k => k.Key, k => k.Value), StringComparer.Ordinal),
            ["issuedAt"] = p.IssuedAt.ToString("O"),
            ["scope"] = p.CertificationScope,
            ["signer"] = p.Signer,
            ["version"] = p.Version,
        };
        return JsonSerializer.Serialize(doc);
    }
}

/// <summary>
/// Registered when no signing key is configured. Fails closed: a seal cannot be
/// issued — and therefore CERTIFIED cannot be recorded — until a real signer is
/// present. Everything else in the service stays up.
/// </summary>
public sealed class UnavailableOmegaSealSigner : IOmegaSealSigner
{
    public string SignerId => "unconfigured";
    public string Algorithm => "HS256";

    public string Sign(string payloadSha256) =>
        throw new InvalidOperationException(
            "No certification seal signing key is configured. Set " +
            "OMEGA_SEAL_KEY_B64 (base64, >= 32 bytes) and OMEGA_SEAL_SIGNER_ID, or " +
            "register an HSM signer. A certification decision cannot be issued without one.");

    public bool Verify(string payloadSha256, string signature) => false;
}

/// <summary>
/// HMAC-SHA256 signer. For environments where the certification signer key is a
/// shared secret resolved from Key Vault; asymmetric signers (RS256/ES256)
/// implement <see cref="IOmegaSealSigner"/> over HSM or Key Vault keys.
/// </summary>
public sealed class HmacOmegaSealSigner : IOmegaSealSigner
{
    private readonly byte[] _key;

    public HmacOmegaSealSigner(byte[] key, string signerId)
    {
        if (key.Length < 32)
        {
            // Short keys produce short effective security; refuse rather than sign weakly.
            throw new ArgumentException("Seal signing key must be at least 32 bytes", nameof(key));
        }
        _key = key;
        SignerId = signerId;
    }

    public string SignerId { get; }
    public string Algorithm => "HS256";

    public string Sign(string payloadSha256)
    {
        using var hmac = new HMACSHA256(_key);
        return Convert.ToBase64String(
            hmac.ComputeHash(Encoding.ASCII.GetBytes(payloadSha256)));
    }

    public bool Verify(string payloadSha256, string signature)
    {
        using var hmac = new HMACSHA256(_key);
        var expected = hmac.ComputeHash(Encoding.ASCII.GetBytes(payloadSha256));
        byte[] provided;
        try
        {
            provided = Convert.FromBase64String(signature);
        }
        catch (FormatException)
        {
            return false;
        }
        return CryptographicOperations.FixedTimeEquals(expected, provided);
    }
}
