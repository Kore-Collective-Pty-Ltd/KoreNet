using System.Security.Cryptography;
using System.Security.Cryptography.X509Certificates;
using System.Text;
using System.Text.RegularExpressions;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Options;
using PaymentFinality.Module.Services;

namespace KoreNet.API.Services.Rtn;

/// <summary>
/// Trust configuration for RTN corridor signatures. Only the public certificate
/// of the issuing KoreNet CA is configured — never key material.
/// </summary>
public sealed class RtnCorridorTrustOptions
{
    public const string SectionName = "Rtn:CorridorTrust";

    /// <summary>PEM of the KoreNet mTLS CA G3 that issues corridor workload certificates.</summary>
    public string? CaCertificatePem { get; set; }

    public int MaxClockSkewSeconds { get; set; } = 300;
}

public enum RtnCorridorVerdict
{
    /// <summary>No corridor signature was presented.</summary>
    Absent,
    /// <summary>Signature verified against a corridor certificate chained to the KoreNet CA.</summary>
    Verified,
    /// <summary>A signature was presented and is invalid — the request must be refused.</summary>
    Rejected,
    /// <summary>A signature was presented but corridor trust is not configured on this host.</summary>
    Unverifiable
}

public sealed record RtnCorridorVerification(
    RtnCorridorVerdict Verdict,
    string Code,
    string Detail,
    RtnInstitutionalAttestation? Attestation = null);

public interface IRtnCorridorSignatureVerifier
{
    RtnCorridorVerification Verify(IHeaderDictionary headers, byte[] body, DateTimeOffset now);
}

/// <summary>
/// RTN corridor message-signature protocol. The bank corridor workload holds a
/// KoreNet-CA-issued certificate whose DNS SAN is <c>{bic}.rtn-corridor.korenet.cloud</c>.
/// It signs <c>"{unixSeconds}\n{sha256hex(body)}"</c> over the exact request body
/// and sends the signature, timestamp and its certificate (base64 DER) as headers.
/// Verifying the signature proves possession of the corridor private key, so the
/// result does not depend on any proxy forwarding a client certificate.
/// </summary>
public static class RtnCorridorSignature
{
    public const string CertificateHeader = "X-Rtn-Corridor-Certificate";
    public const string TimestampHeader = "X-Rtn-Timestamp";
    public const string SignatureHeader = "X-Rtn-Signature";
    public const string CorridorDnsSuffix = ".rtn-corridor.korenet.cloud";

    private const string ClientAuthOid = "1.3.6.1.5.5.7.3.2";
    private static readonly Regex Bic = new("^[A-Z0-9]{8}([A-Z0-9]{3})?$", RegexOptions.Compiled);

    public static byte[] SigningInput(long unixSeconds, ReadOnlySpan<byte> body) =>
        Encoding.UTF8.GetBytes($"{unixSeconds}\n{Convert.ToHexString(SHA256.HashData(body)).ToLowerInvariant()}");

    /// <summary>Producer-side helper; the certificate must carry its private key.</summary>
    public static string Sign(X509Certificate2 corridorCertificate, long unixSeconds, byte[] body)
    {
        var input = SigningInput(unixSeconds, body);
        using var ecdsa = corridorCertificate.GetECDsaPrivateKey();
        if (ecdsa is not null)
            return Convert.ToBase64String(ecdsa.SignData(input, HashAlgorithmName.SHA256));
        using var rsa = corridorCertificate.GetRSAPrivateKey()
            ?? throw new InvalidOperationException("corridor certificate has no ECDSA or RSA private key");
        return Convert.ToBase64String(rsa.SignData(input, HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1));
    }

    /// <summary>Returns the BIC named by exactly one corridor DNS SAN, or null.</summary>
    public static string? CorridorBic(X509Certificate2 certificate)
    {
        var ext = certificate.Extensions.OfType<X509SubjectAlternativeNameExtension>().FirstOrDefault();
        if (ext is null) return null;
        var bics = ext.EnumerateDnsNames()
            .Where(n => n.EndsWith(CorridorDnsSuffix, StringComparison.OrdinalIgnoreCase))
            .Select(n => n[..^CorridorDnsSuffix.Length].ToUpperInvariant())
            .Distinct(StringComparer.Ordinal)
            .ToList();
        return bics.Count == 1 && Bic.IsMatch(bics[0]) ? bics[0] : null;
    }

    internal static bool HasClientAuth(X509Certificate2 certificate) =>
        certificate.Extensions.OfType<X509EnhancedKeyUsageExtension>()
            .SelectMany(e => e.EnhancedKeyUsages.Cast<Oid>())
            .Any(o => o.Value == ClientAuthOid);
}

public sealed class RtnCorridorSignatureVerifier : IRtnCorridorSignatureVerifier
{
    private readonly X509Certificate2? _ca;
    private readonly int _maxSkewSeconds;

    public RtnCorridorSignatureVerifier(IOptions<RtnCorridorTrustOptions> options)
    {
        var o = options.Value;
        _maxSkewSeconds = o.MaxClockSkewSeconds > 0 ? o.MaxClockSkewSeconds : 300;
        if (!string.IsNullOrWhiteSpace(o.CaCertificatePem))
            _ca = X509Certificate2.CreateFromPem(o.CaCertificatePem);
    }

    public RtnCorridorVerification Verify(IHeaderDictionary headers, byte[] body, DateTimeOffset now)
    {
        var certHeader = headers[RtnCorridorSignature.CertificateHeader].ToString();
        var tsHeader = headers[RtnCorridorSignature.TimestampHeader].ToString();
        var sigHeader = headers[RtnCorridorSignature.SignatureHeader].ToString();
        var present = new[] { certHeader, tsHeader, sigHeader }.Count(h => !string.IsNullOrWhiteSpace(h));
        if (present == 0)
            return new(RtnCorridorVerdict.Absent, "NO_CORRIDOR_SIGNATURE", "request carries no corridor signature");
        if (present < 3)
            return Reject("INCOMPLETE_SIGNATURE_HEADERS", "corridor certificate, timestamp and signature must all be present");
        if (_ca is null)
            return new(RtnCorridorVerdict.Unverifiable, "CORRIDOR_TRUST_NOT_CONFIGURED",
                $"{RtnCorridorTrustOptions.SectionName}:CaCertificatePem is not configured");

        if (!long.TryParse(tsHeader, out var ts))
            return Reject("TIMESTAMP_MALFORMED", "timestamp must be unix seconds");
        if (Math.Abs(now.ToUnixTimeSeconds() - ts) > _maxSkewSeconds)
            return Reject("TIMESTAMP_OUT_OF_WINDOW", $"timestamp is outside the ±{_maxSkewSeconds}s window");

        byte[] signature;
        X509Certificate2 leaf;
        try
        {
            signature = Convert.FromBase64String(sigHeader);
            leaf = X509CertificateLoader.LoadCertificate(Convert.FromBase64String(certHeader));
        }
        catch (FormatException)
        {
            return Reject("HEADER_ENCODING_INVALID", "certificate and signature must be base64");
        }
        catch (CryptographicException)
        {
            return Reject("CERTIFICATE_MALFORMED", "corridor certificate could not be parsed");
        }

        using (leaf)
        {
            if (now.UtcDateTime < leaf.NotBefore.ToUniversalTime() || now.UtcDateTime > leaf.NotAfter.ToUniversalTime())
                return Reject("CERTIFICATE_NOT_VALID_NOW", "corridor certificate is expired or not yet valid");
            if (!RtnCorridorSignature.HasClientAuth(leaf))
                return Reject("CERTIFICATE_USAGE_INVALID", "corridor certificate lacks the clientAuth usage");
            if (!ChainsToCa(leaf, now))
                return Reject("CHAIN_UNTRUSTED", "corridor certificate does not chain to the configured KoreNet CA");

            var bic = RtnCorridorSignature.CorridorBic(leaf);
            if (bic is null)
                return Reject("CORRIDOR_IDENTITY_MISSING",
                    $"certificate must carry exactly one *{RtnCorridorSignature.CorridorDnsSuffix} DNS name naming a BIC");

            if (!SignatureValid(leaf, RtnCorridorSignature.SigningInput(ts, body), signature))
                return Reject("SIGNATURE_INVALID", "signature does not verify over the request body");

            var fingerprint = $"SHA256:{Convert.ToHexString(leaf.GetCertHash(HashAlgorithmName.SHA256))}";
            return new(RtnCorridorVerdict.Verified, "CORRIDOR_SIGNATURE_VERIFIED",
                $"signed by corridor {bic} ({fingerprint})",
                new RtnInstitutionalAttestation
                {
                    AttestedInstitution = bic,
                    Method = RtnInstitutionalAuthMethod.InstitutionMessageSignature,
                    CredentialFingerprint = fingerprint,
                    VerifiedAt = now
                });
        }
    }

    private bool ChainsToCa(X509Certificate2 leaf, DateTimeOffset now)
    {
        using var chain = new X509Chain();
        chain.ChainPolicy.TrustMode = X509ChainTrustMode.CustomRootTrust;
        chain.ChainPolicy.CustomTrustStore.Add(_ca!);
        // The corridor CA publishes no CRL; validity and pinning to the CA bound trust instead.
        chain.ChainPolicy.RevocationMode = X509RevocationMode.NoCheck;
        chain.ChainPolicy.VerificationTime = now.UtcDateTime;
        if (!chain.Build(leaf)) return false;
        var root = chain.ChainElements[^1].Certificate;
        return string.Equals(root.Thumbprint, _ca!.Thumbprint, StringComparison.OrdinalIgnoreCase);
    }

    private static bool SignatureValid(X509Certificate2 leaf, byte[] input, byte[] signature)
    {
        using var ecdsa = leaf.GetECDsaPublicKey();
        if (ecdsa is not null)
            return ecdsa.VerifyData(input, signature, HashAlgorithmName.SHA256);
        using var rsa = leaf.GetRSAPublicKey();
        return rsa is not null && rsa.VerifyData(input, signature, HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1);
    }

    private static RtnCorridorVerification Reject(string code, string detail) =>
        new(RtnCorridorVerdict.Rejected, code, detail);
}

/// <summary>
/// Enables request-body buffering before model binding so the action can verify a
/// signature over the exact bytes received.
/// </summary>
[AttributeUsage(AttributeTargets.Method)]
public sealed class BufferRequestBodyAttribute : Attribute, Microsoft.AspNetCore.Mvc.Filters.IResourceFilter
{
    public void OnResourceExecuting(Microsoft.AspNetCore.Mvc.Filters.ResourceExecutingContext context) =>
        context.HttpContext.Request.EnableBuffering();

    public void OnResourceExecuted(Microsoft.AspNetCore.Mvc.Filters.ResourceExecutedContext context) { }
}
