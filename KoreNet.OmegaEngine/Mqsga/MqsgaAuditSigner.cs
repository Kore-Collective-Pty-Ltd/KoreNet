using System.Security.Cryptography;
using System.Text;
using KoreNet.OmegaEngine.Harmonic;

namespace KoreNet.OmegaEngine.Mqsga;

/// <summary>
/// Real cryptographic auditor signing for MQSGA reports. The auditor's
/// <see cref="ISealSigner"/> signs the SHA-256 commitment of the audit seal —
/// the signature binds auditor identity to report content. A report whose
/// signature does not verify under the named auditor's key is invalid —
/// verification is the only proof, the AuditorIdentity field is a claim.
/// </summary>
public sealed class MqsgaAuditSigner
{
    private readonly Func<string, ISealSigner?> _signerFor;

    /// <param name="signerFor">Resolves the auditor's signer by identity.
    /// Null = identity has no registered signing key.</param>
    public MqsgaAuditSigner(Func<string, ISealSigner?> signerFor)
    {
        _signerFor = signerFor;
    }

    public sealed record SignedAuditReport(
        MqsgaAuditReport Report,
        string AuditorSignature,
        string Algorithm);

    /// <summary>Sign an audit report's seal commitment. Refuses when the
    /// auditor identity has no registered signing key — fail closed.</summary>
    public SignedAuditReport Sign(MqsgaAuditReport report)
    {
        var signer = _signerFor(report.AuditorIdentity)
            ?? throw new InvalidOperationException(
                $"no registered signing key for auditor '{report.AuditorIdentity}' — cannot sign");
        var commitment = Convert.FromHexString(report.AuditSeal.Commitment);
        return new SignedAuditReport(report,
            signer.Sign(commitment), signer.Algorithm);
    }

    /// <summary>Verify a signed report. Any failure is a negative verdict —
    /// unverifiable signatures are never accepted.</summary>
    public bool Verify(SignedAuditReport signed)
    {
        var signer = _signerFor(signed.Report.AuditorIdentity);
        if (signer is null) return false;
        try
        {
            var commitment = Convert.FromHexString(signed.Report.AuditSeal.Commitment);
            return signer.Verify(commitment, signed.AuditorSignature);
        }
        catch (FormatException) { return false; }
        catch (CryptographicException) { return false; }
    }

    /// <summary>Report-content binding check: recomputes the seal commitment —
    /// a signed report whose seal was altered after signing is detected here
    /// even before signature verification.</summary>
    public bool ContentIntact(SignedAuditReport signed)
    {
        var seals = new HarmonicSealService();
        return seals.Verify(signed.Report.AuditSeal);
    }
}
