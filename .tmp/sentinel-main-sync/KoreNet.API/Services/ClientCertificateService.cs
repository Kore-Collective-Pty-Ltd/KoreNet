using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Caching.Distributed;
using System.Security.Cryptography;
using System.Security.Cryptography.X509Certificates;
using System.Text;
using System.Text.Json;
using QuestPDF.Fluent;
using QuestPDF.Helpers;
using QuestPDF.Infrastructure;
using Common.Fabric.Services;

namespace KoreNet.API.Services
{
    public interface IClientCertificateService
    {
        Task<UserCertificate> CreateUserWithCertificateAsync(string email, string password);
        Task<UserCertificate?> GetUserCertificateAsync(string email);
        Task<byte[]> GenerateCertificatePdfAsync(string email);
        Task<UserCertificate> CreateEliteUserWithCertificateAsync(string email, string password);
        Task<byte[]> GenerateEliteCertificatePdfAsync(string email);
    }

    public class ClientCertificateService : IClientCertificateService
    {
        private readonly ILogger<ClientCertificateService> _logger;
        private readonly IEliteKycProfileService _eliteProfile;
        private readonly IDistributedCache _cache;

        private static readonly DistributedCacheEntryOptions CertTtlOptions =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromDays(365 * 5) };

        private static readonly JsonSerializerOptions _jsonOpts =
            new() { PropertyNameCaseInsensitive = true };

        public ClientCertificateService(
            ILogger<ClientCertificateService> logger,
            IEliteKycProfileService eliteProfile,
            IDistributedCache cache)
        {
            _logger = logger;
            _eliteProfile = eliteProfile;
            _cache = cache;
        }

        public async Task<UserCertificate> CreateUserWithCertificateAsync(string email, string password)
        {
            // PRODUCTION: Real client certificate operation via service

            try
            {
                using var rsa = RSA.Create(2048);
                
                var isElite = email.Contains("elite", StringComparison.OrdinalIgnoreCase);
                var org = isElite ? _eliteProfile.CertificateOrganization : "Kore Collective (Pty) Ltd";
                var country = isElite ? _eliteProfile.CompanyCountryCode : "ZA";
                var distinguishedName = new X500DistinguishedName($"CN={email}, O={org}, C={country}");
                var request = new CertificateRequest(distinguishedName, rsa, HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1);

                request.CertificateExtensions.Add(
                    new X509KeyUsageExtension(
                        X509KeyUsageFlags.DigitalSignature | X509KeyUsageFlags.KeyEncipherment,
                        critical: true));

                request.CertificateExtensions.Add(
                    new X509EnhancedKeyUsageExtension(
                        new OidCollection { new Oid("1.3.6.1.5.5.7.3.2") }, // Client Authentication
                        critical: true));

                request.CertificateExtensions.Add(
                    new X509SubjectKeyIdentifierExtension(request.PublicKey, critical: false));

                var certificate = request.CreateSelfSigned(
                    DateTimeOffset.UtcNow.AddDays(-1),
                    DateTimeOffset.UtcNow.AddYears(5));

                var certPem = new StringBuilder();
                certPem.AppendLine("-----BEGIN CERTIFICATE-----");
                certPem.AppendLine(Convert.ToBase64String(certificate.Export(X509ContentType.Cert), Base64FormattingOptions.InsertLineBreaks));
                certPem.AppendLine("-----END CERTIFICATE-----");

                var privateKeyPem = new StringBuilder();
                privateKeyPem.AppendLine("-----BEGIN RSA PRIVATE KEY-----");
                privateKeyPem.AppendLine(Convert.ToBase64String(rsa.ExportRSAPrivateKey(), Base64FormattingOptions.InsertLineBreaks));
                privateKeyPem.AppendLine("-----END RSA PRIVATE KEY-----");

                var userCertificate = new UserCertificate
                {
                    Email = email,
                    CertificateThumbprint = certificate.Thumbprint,
                    CertificatePem = certPem.ToString(),
                    PrivateKeyPem = privateKeyPem.ToString(), // returned once to caller; not retained server-side
                    IssuedAt = DateTime.UtcNow,
                    ExpiresAt = DateTime.UtcNow.AddYears(5),
                    Subject = certificate.Subject,
                    Issuer = certificate.Issuer,
                    SerialNumber = certificate.SerialNumber
                };

                // Cache only the public cert data — no private key retained server-side
                var publicRecord = new UserCertificate
                {
                    Email = email,
                    CertificateThumbprint = certificate.Thumbprint,
                    CertificatePem = certPem.ToString(),
                    PrivateKeyPem = null,
                    IssuedAt = userCertificate.IssuedAt,
                    ExpiresAt = userCertificate.ExpiresAt,
                    Subject = certificate.Subject,
                    Issuer = certificate.Issuer,
                    SerialNumber = certificate.SerialNumber
                };
                await _cache.SetStringAsync($"cert:public:{email}", JsonSerializer.Serialize(publicRecord), CertTtlOptions);

                _logger.LogInformation("Created client certificate for {Email} with thumbprint {Thumbprint}", 
                    email, certificate.Thumbprint);

                return userCertificate;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to create certificate for {Email}", email);
                throw;
            }
        }

        public async Task<UserCertificate?> GetUserCertificateAsync(string email)
        {
            var json = await _cache.GetStringAsync($"cert:public:{email}");
            if (json == null) return null;
            return JsonSerializer.Deserialize<UserCertificate>(json, _jsonOpts);
        }

        public async Task<UserCertificate> CreateEliteUserWithCertificateAsync(string email, string password)
        {
            return await CreateUserWithCertificateAsync(email, password);
        }

        public async Task<byte[]> GenerateEliteCertificatePdfAsync(string email)
        {
            var certificate = await GetUserCertificateAsync(email);
            if (certificate == null)
            {
                throw new InvalidOperationException($"Certificate not found for {email}");
            }

            return GenerateCertificatePdfWithBranding(
                certificate,
                _eliteProfile.CompanyName.ToUpperInvariant(),
                $"Registration: {_eliteProfile.CompanyRegistration}",
                _eliteProfile.CompanyName.ToUpperInvariant(),
                $"Generated by {_eliteProfile.CompanyName} Certificate Authority",
                $"This certificate is valid for authentication to {_eliteProfile.CompanyName} systems");
        }

        public async Task<byte[]> GenerateCertificatePdfAsync(string email)
        {
            var certificate = await GetUserCertificateAsync(email);
            if (certificate == null)
            {
                throw new InvalidOperationException($"Certificate not found for {email}");
            }

            var isElite = email.Contains("elite", StringComparison.OrdinalIgnoreCase);
            if (isElite)
            {
                return await GenerateEliteCertificatePdfAsync(email);
            }

            return GenerateCertificatePdfWithBranding(
                certificate,
                "KORE COLLECTIVE (PTY) LTD",
                "Registration: 2020/118214/07",
                "KORE COLLECTIVE",
                $"Generated by Kore Collective Certificate Authority",
                "This certificate is valid for authentication to Kore Collective bond management systems");
        }

        private byte[] GenerateCertificatePdfWithBranding(
            UserCertificate certificate,
            string headerTitle,
            string registrationText,
            string sealText,
            string footerGenerated,
            string footerValid)
        {
            try
            {
                var document = Document.Create(container =>
                {
                    container.Page(page =>
                    {
                        page.Size(PageSizes.A4);
                        page.Margin(40);

                        page.Header().Row(row =>
                        {
                            row.RelativeItem().Column(col =>
                            {
                                col.Item().Text(headerTitle).FontSize(24).Bold().FontColor(Colors.Blue.Darken2);
                                col.Item().Text("Client Certificate Authority").FontSize(14).FontColor(Colors.Grey.Darken1);
                                col.Item().Text(registrationText).FontSize(10).FontColor(Colors.Grey.Medium);
                            });

                            row.ConstantItem(120).Column(col =>
                            {
                                col.Item().Border(2).BorderColor(Colors.Blue.Medium)
                                   .Padding(10).Background(Colors.Blue.Lighten4).Column(sealCol =>
                                   {
                                       sealCol.Item().Text("CERTIFIED").FontSize(12).Bold()
                                              .FontColor(Colors.Blue.Darken2).AlignCenter();
                                       sealCol.Item().Text("✓").FontSize(24).AlignCenter()
                                              .FontColor(Colors.Green.Darken1);
                                   });
                            });
                        });

                        page.Content().PaddingVertical(20).Column(col =>
                        {
                            col.Item().Text("CLIENT CERTIFICATE")
                               .FontSize(22).Bold().AlignCenter().FontColor(Colors.Blue.Darken3);

                            col.Item().PaddingTop(5).Text("Bond Management Portal Access")
                               .FontSize(14).AlignCenter().FontColor(Colors.Grey.Darken1);

                            col.Item().PaddingVertical(15).LineHorizontal(2).LineColor(Colors.Blue.Medium);

                            col.Item().PaddingTop(20).Text("CERTIFICATE DETAILS").FontSize(16).Bold().FontColor(Colors.Blue.Darken2);
                            col.Item().PaddingTop(15).Column(detailsCol =>
                            {
                                detailsCol.Item().Row(row =>
                                {
                                    row.ConstantItem(150).Text("Email:").FontSize(11).Bold();
                                    row.RelativeItem().Text(certificate.Email).FontSize(11);
                                });
                                detailsCol.Item().PaddingTop(5).Row(row =>
                                {
                                    row.ConstantItem(150).Text("Subject:").FontSize(11).Bold();
                                    row.RelativeItem().Text(certificate.Subject).FontSize(11);
                                });
                                detailsCol.Item().PaddingTop(5).Row(row =>
                                {
                                    row.ConstantItem(150).Text("Issuer:").FontSize(11).Bold();
                                    row.RelativeItem().Text(certificate.Issuer).FontSize(11);
                                });
                                detailsCol.Item().PaddingTop(5).Row(row =>
                                {
                                    row.ConstantItem(150).Text("Serial Number:").FontSize(11).Bold();
                                    row.RelativeItem().Text(certificate.SerialNumber).FontSize(11);
                                });
                                detailsCol.Item().PaddingTop(5).Row(row =>
                                {
                                    row.ConstantItem(150).Text("Thumbprint:").FontSize(11).Bold();
                                    row.RelativeItem().Text(certificate.CertificateThumbprint).FontSize(9);
                                });
                                detailsCol.Item().PaddingTop(5).Row(row =>
                                {
                                    row.ConstantItem(150).Text("Issued:").FontSize(11).Bold();
                                    row.RelativeItem().Text($"{certificate.IssuedAt:yyyy-MM-dd HH:mm:ss} UTC").FontSize(11);
                                });
                                detailsCol.Item().PaddingTop(5).Row(row =>
                                {
                                    row.ConstantItem(150).Text("Expires:").FontSize(11).Bold();
                                    row.RelativeItem().Text($"{certificate.ExpiresAt:yyyy-MM-dd HH:mm:ss} UTC").FontSize(11);
                                });
                            });

                            col.Item().PaddingTop(30).Text("AUTHORIZED ACCESS").FontSize(16).Bold().FontColor(Colors.Blue.Darken2);
                            col.Item().PaddingTop(15).Border(2).BorderColor(Colors.Blue.Lighten2).Padding(15)
                               .Background(Colors.Blue.Lighten5).Column(accessCol =>
                               {
                                   accessCol.Item().Text("This certificate grants the bearer access to:")
                                            .FontSize(11).Bold();

                                   accessCol.Item().PaddingTop(10).Text("✓ Bond Management Portal").FontSize(11);
                                   accessCol.Item().Text("✓ Search and view bonds").FontSize(11);
                                   accessCol.Item().Text("✓ Cede bonds to other parties").FontSize(11);
                                   accessCol.Item().Text("✓ Drawdown on bonds").FontSize(11);
                                   accessCol.Item().Text("✓ Call bonds (full or partial)").FontSize(11);
                                   accessCol.Item().Text("✓ Submit insurance claims (up to 200%)").FontSize(11);
                                   accessCol.Item().Text("✓ Return or cancel bonds").FontSize(11);
                                   accessCol.Item().Text("✓ Verify bond authenticity").FontSize(11);
                                   accessCol.Item().Text("✓ Tokenize bonds").FontSize(11);
                                   accessCol.Item().Text("✓ Trade and cashout tokens").FontSize(11);
                                   accessCol.Item().Text("✓ Print bond documentation").FontSize(11);
                               });

                            col.Item().PaddingTop(30).Text("CERTIFICATE (PEM FORMAT)").FontSize(16).Bold().FontColor(Colors.Blue.Darken2);
                            col.Item().PaddingTop(10).Border(1).BorderColor(Colors.Grey.Medium).Padding(10)
                               .Background(Colors.Grey.Lighten4).Text(certificate.CertificatePem)
                               .FontSize(7).FontFamily("Courier New");

                            col.Item().PaddingTop(30).Row(row =>
                            {
                                row.RelativeItem().Column(leftCol =>
                                {
                                    leftCol.Item().Border(2).BorderColor(Colors.Green.Medium).Padding(15)
                                          .Background(Colors.Green.Lighten4).Column(sealCol =>
                                          {
                                              sealCol.Item().Text(sealText).FontSize(12).Bold().AlignCenter();
                                              sealCol.Item().Text("CERTIFICATE AUTHORITY").FontSize(10).AlignCenter();
                                              sealCol.Item().Text("⚡").FontSize(24).AlignCenter();
                                              sealCol.Item().Text("VALID & AUTHENTIC").FontSize(8).AlignCenter();
                                          });
                                });

                                row.RelativeItem().Column(rightCol =>
                                {
                                    rightCol.Item().Text("DIGITAL VERIFICATION").FontSize(12).Bold().FontColor(Colors.Blue.Darken2);
                                    rightCol.Item().PaddingTop(5).Text($"Thumbprint: {certificate.CertificateThumbprint}").FontSize(8);
                                    rightCol.Item().Text($"Issued: {certificate.IssuedAt:yyyy-MM-dd}").FontSize(8);
                                    rightCol.Item().Text($"Valid Until: {certificate.ExpiresAt:yyyy-MM-dd}").FontSize(8);
                                    rightCol.Item().Text("Status: ACTIVE").FontSize(8).FontColor(Colors.Green.Darken1);
                                });
                            });
                        });

                        page.Footer().AlignCenter().Column(col =>
                        {
                            col.Item().LineHorizontal(1).LineColor(Colors.Grey.Medium);
                            col.Item().PaddingTop(10).Text($"{footerGenerated} • {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC")
                               .FontSize(8).FontColor(Colors.Grey.Medium);
                            col.Item().Text(footerValid)
                               .FontSize(8).FontColor(Colors.Grey.Medium);
                        });
                    });
                });

                return document.GeneratePdf();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate certificate PDF for {Email}", certificate.Email);
                throw;
            }
        }
    }

    public class UserCertificate
    {
        public string Email { get; set; } = string.Empty;
        public string CertificateThumbprint { get; set; } = string.Empty;
        public string CertificatePem { get; set; } = string.Empty;
        public string PrivateKeyPem { get; set; } = string.Empty;
        public DateTime IssuedAt { get; set; }
        public DateTime ExpiresAt { get; set; }
        public string Subject { get; set; } = string.Empty;
        public string Issuer { get; set; } = string.Empty;
        public string SerialNumber { get; set; } = string.Empty;
    }
}
