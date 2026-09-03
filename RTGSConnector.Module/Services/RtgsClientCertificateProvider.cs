using System.Security.Cryptography;
using System.Security.Cryptography.X509Certificates;

namespace RTGSConnector.Module.Services;

public interface IRtgsClientCertificateProvider
{
    X509Certificate2 LoadCertificate();
}

public sealed class RtgsClientCertificateProvider : IRtgsClientCertificateProvider
{
    private const string ClientAuthenticationOid = "1.3.6.1.5.5.7.3.2";
    private readonly string _certificatePath;
    private readonly string _passwordPath;

    public RtgsClientCertificateProvider(IConfiguration configuration)
    {
        _certificatePath = configuration["RTGS_MTLS_CERTIFICATE_PATH"]
            ?? Environment.GetEnvironmentVariable("RTGS_MTLS_CERTIFICATE_PATH")
            ?? "/mnt/secrets-store/RTGS-CLIENT-CERT-PFX";
        _passwordPath = configuration["RTGS_MTLS_CERTIFICATE_PASSWORD_PATH"]
            ?? Environment.GetEnvironmentVariable("RTGS_MTLS_CERTIFICATE_PASSWORD_PATH")
            ?? "/mnt/secrets-store/RTGS-CLIENT-CERT-PASSWORD";
    }

    public X509Certificate2 LoadCertificate()
    {
        if (!File.Exists(_certificatePath) || !File.Exists(_passwordPath))
        {
            throw new InvalidOperationException("RTGS outbound mTLS certificate material is not mounted.");
        }

        var certificateBytes = ReadPkcs12Bytes(_certificatePath);
        var password = File.ReadAllText(_passwordPath).Trim();
        X509Certificate2 certificate;
        try
        {
            certificate = X509CertificateLoader.LoadPkcs12(
                certificateBytes,
                password,
                X509KeyStorageFlags.EphemeralKeySet);
        }
        catch (CryptographicException ex)
        {
            throw new InvalidOperationException("RTGS outbound mTLS certificate could not be loaded.", ex);
        }

        if (!certificate.HasPrivateKey)
        {
            certificate.Dispose();
            throw new InvalidOperationException("RTGS outbound mTLS certificate has no private key.");
        }

        var hasClientAuthentication = certificate.Extensions
            .OfType<X509EnhancedKeyUsageExtension>()
            .SelectMany(extension => extension.EnhancedKeyUsages.Cast<Oid>())
            .Any(oid => oid.Value == ClientAuthenticationOid);
        if (!hasClientAuthentication)
        {
            certificate.Dispose();
            throw new InvalidOperationException(
                "RTGS outbound mTLS certificate is missing the Client Authentication EKU.");
        }

        var now = DateTime.UtcNow;
        if (now < certificate.NotBefore.ToUniversalTime() || now > certificate.NotAfter.ToUniversalTime())
        {
            certificate.Dispose();
            throw new InvalidOperationException("RTGS outbound mTLS certificate is not currently valid.");
        }

        return certificate;
    }

    private static byte[] ReadPkcs12Bytes(string path)
    {
        var bytes = File.ReadAllBytes(path);
        try
        {
            var text = System.Text.Encoding.UTF8.GetString(bytes).Trim();
            return Convert.FromBase64String(text);
        }
        catch (FormatException)
        {
            return bytes;
        }
    }
}