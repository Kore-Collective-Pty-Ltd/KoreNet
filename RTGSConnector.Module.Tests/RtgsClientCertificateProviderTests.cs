using System.Security.Cryptography;
using System.Security.Cryptography.X509Certificates;
using Microsoft.Extensions.Configuration;
using RTGSConnector.Module.Services;
using Xunit;

namespace RTGSConnector.Module.Tests;

public sealed class RtgsClientCertificateProviderTests : IDisposable
{
    private const string Password = "unit-test-password";
    private readonly string _temporaryDirectory = Path.Combine(
        Path.GetTempPath(),
        $"rtgs-mtls-{Guid.NewGuid():N}");

    public RtgsClientCertificateProviderTests()
    {
        Directory.CreateDirectory(_temporaryDirectory);
    }

    [Fact]
    public void LoadCertificate_WithValidClientAuthenticationCertificate_Succeeds()
    {
        var provider = CreateProvider(includeClientAuthenticationEku: true);

        using var certificate = provider.LoadCertificate();

        Assert.True(certificate.HasPrivateKey);
        Assert.Contains(
            certificate.Extensions
                .OfType<X509EnhancedKeyUsageExtension>()
                .SelectMany(extension => extension.EnhancedKeyUsages.Cast<Oid>()),
            oid => oid.Value == "1.3.6.1.5.5.7.3.2");
    }

    [Fact]
    public void LoadCertificate_WhenMaterialIsMissing_FailsClosed()
    {
        var configuration = BuildConfiguration(
            Path.Combine(_temporaryDirectory, "missing.pfx"),
            Path.Combine(_temporaryDirectory, "missing-password"));
        var provider = new RtgsClientCertificateProvider(configuration);

        var exception = Assert.Throws<InvalidOperationException>(provider.LoadCertificate);

        Assert.Equal("RTGS outbound mTLS certificate material is not mounted.", exception.Message);
    }

    [Fact]
    public void LoadCertificate_WithoutClientAuthenticationEku_FailsClosed()
    {
        var provider = CreateProvider(includeClientAuthenticationEku: false);

        var exception = Assert.Throws<InvalidOperationException>(provider.LoadCertificate);

        Assert.Equal(
            "RTGS outbound mTLS certificate is missing the Client Authentication EKU.",
            exception.Message);
    }

    public void Dispose()
    {
        Directory.Delete(_temporaryDirectory, recursive: true);
    }

    private RtgsClientCertificateProvider CreateProvider(bool includeClientAuthenticationEku)
    {
        var certificatePath = Path.Combine(_temporaryDirectory, $"{Guid.NewGuid():N}.pfx");
        var passwordPath = Path.Combine(_temporaryDirectory, $"{Guid.NewGuid():N}.password");
        var certificateBytes = CreatePkcs12(includeClientAuthenticationEku);
        File.WriteAllText(certificatePath, Convert.ToBase64String(certificateBytes));
        File.WriteAllText(passwordPath, Password);

        return new RtgsClientCertificateProvider(
            BuildConfiguration(certificatePath, passwordPath));
    }

    private static IConfiguration BuildConfiguration(string certificatePath, string passwordPath)
    {
        return new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["RTGS_MTLS_CERTIFICATE_PATH"] = certificatePath,
                ["RTGS_MTLS_CERTIFICATE_PASSWORD_PATH"] = passwordPath,
            })
            .Build();
    }

    private static byte[] CreatePkcs12(bool includeClientAuthenticationEku)
    {
        using var privateKey = RSA.Create(2048);
        var request = new CertificateRequest(
            "CN=rtgs-client-test",
            privateKey,
            HashAlgorithmName.SHA256,
            RSASignaturePadding.Pkcs1);
        request.CertificateExtensions.Add(new X509BasicConstraintsExtension(false, false, 0, true));
        request.CertificateExtensions.Add(new X509KeyUsageExtension(
            X509KeyUsageFlags.DigitalSignature | X509KeyUsageFlags.KeyEncipherment,
            true));
        request.CertificateExtensions.Add(new X509EnhancedKeyUsageExtension(
            new OidCollection
            {
                new(includeClientAuthenticationEku
                    ? "1.3.6.1.5.5.7.3.2"
                    : "1.3.6.1.5.5.7.3.1"),
            },
            false));

        using var certificate = request.CreateSelfSigned(
            DateTimeOffset.UtcNow.AddMinutes(-1),
            DateTimeOffset.UtcNow.AddDays(1));
        return certificate.Export(X509ContentType.Pkcs12, Password);
    }
}