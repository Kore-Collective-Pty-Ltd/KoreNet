using System.Security.Cryptography;
using System.Text;

namespace KoreWorkflow.Fabric.Security;

/// <summary>ECDSA P-256 / SHA-256 verification of signing-gate decisions.</summary>
public static class SignatureVerifier
{
    public static string SigningString(Guid gateId, string payloadDigest) => $"kwf-sign-v1:{gateId:D}:{payloadDigest}";

    public static bool TryImport(string spkiBase64, out string error)
    {
        try
        {
            using var key = ECDsa.Create();
            key.ImportSubjectPublicKeyInfo(Convert.FromBase64String(spkiBase64), out _);
            if (key.KeySize != 256)
            {
                error = "only P-256 keys are accepted";
                return false;
            }
            error = "";
            return true;
        }
        catch (Exception ex) when (ex is CryptographicException or FormatException)
        {
            error = "invalid SubjectPublicKeyInfo";
            return false;
        }
    }

    public static string KeyId(string spkiBase64) =>
        Convert.ToHexStringLower(SHA256.HashData(Convert.FromBase64String(spkiBase64)))[..32];

    public static bool Verify(string spkiBase64, Guid gateId, string payloadDigest, string signatureBase64)
    {
        try
        {
            using var key = ECDsa.Create();
            key.ImportSubjectPublicKeyInfo(Convert.FromBase64String(spkiBase64), out _);
            var data = Encoding.UTF8.GetBytes(SigningString(gateId, payloadDigest));
            var sig = Convert.FromBase64String(signatureBase64);
            return key.VerifyData(data, sig, HashAlgorithmName.SHA256, DSASignatureFormat.IeeeP1363FixedFieldConcatenation)
                || key.VerifyData(data, sig, HashAlgorithmName.SHA256, DSASignatureFormat.Rfc3279DerSequence);
        }
        catch (Exception ex) when (ex is CryptographicException or FormatException)
        {
            return false;
        }
    }
}
