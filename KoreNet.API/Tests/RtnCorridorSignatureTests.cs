using System;
using System.Security.Cryptography;
using System.Security.Cryptography.X509Certificates;
using System.Text;
using KoreNet.API.Services.Rtn;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Options;
using PaymentFinality.Module.Services;
using Xunit;

namespace KoreNet.API.Tests
{
    internal static class CorridorTestPki
    {
        public static X509Certificate2 CreateCa(string cn)
        {
            using var key = ECDsa.Create(ECCurve.NamedCurves.nistP256);
            var req = new CertificateRequest($"CN={cn}", key, HashAlgorithmName.SHA256);
            req.CertificateExtensions.Add(new X509BasicConstraintsExtension(true, false, 0, true));
            req.CertificateExtensions.Add(new X509KeyUsageExtension(
                X509KeyUsageFlags.KeyCertSign | X509KeyUsageFlags.CrlSign, true));
            req.CertificateExtensions.Add(new X509SubjectKeyIdentifierExtension(req.PublicKey, false));
            return req.CreateSelfSigned(DateTimeOffset.UtcNow.AddDays(-1), DateTimeOffset.UtcNow.AddYears(1));
        }

        public static X509Certificate2 CreateLeaf(X509Certificate2 ca, string? dnsName, bool clientAuth = true)
        {
            var key = ECDsa.Create(ECCurve.NamedCurves.nistP256);
            var req = new CertificateRequest("CN=rtn-corridor", key, HashAlgorithmName.SHA256);
            req.CertificateExtensions.Add(new X509BasicConstraintsExtension(false, false, 0, false));
            req.CertificateExtensions.Add(new X509EnhancedKeyUsageExtension(new OidCollection
            {
                new Oid(clientAuth ? "1.3.6.1.5.5.7.3.2" : "1.3.6.1.5.5.7.3.1")
            }, false));
            if (dnsName != null)
            {
                var san = new SubjectAlternativeNameBuilder();
                san.AddDnsName(dnsName);
                req.CertificateExtensions.Add(san.Build());
            }
            req.CertificateExtensions.Add(X509AuthorityKeyIdentifierExtension.CreateFromCertificate(ca, true, false));
            using var pub = req.Create(ca, DateTimeOffset.UtcNow.AddHours(-1), DateTimeOffset.UtcNow.AddDays(30),
                RandomNumberGenerator.GetBytes(16));
            return pub.CopyWithPrivateKey(key);
        }

        public static RtnCorridorSignatureVerifier Verifier(X509Certificate2? ca) =>
            new(Options.Create(new RtnCorridorTrustOptions { CaCertificatePem = ca?.ExportCertificatePem() }));

        public static void Sign(IHeaderDictionary headers, X509Certificate2 leaf, byte[] body, long? unixSeconds = null)
        {
            var ts = unixSeconds ?? DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            headers[RtnCorridorSignature.CertificateHeader] = Convert.ToBase64String(leaf.Export(X509ContentType.Cert));
            headers[RtnCorridorSignature.TimestampHeader] = ts.ToString();
            headers[RtnCorridorSignature.SignatureHeader] = RtnCorridorSignature.Sign(leaf, ts, body);
        }
    }

    /// <summary>
    /// RTN corridor message signatures: evidence is attested only when signed over
    /// the exact body by a corridor certificate chained to the KoreNet CA.
    /// </summary>
    public class RtnCorridorSignatureTests
    {
        private static readonly byte[] Body = Encoding.UTF8.GetBytes(
            "{\"rtnClass\":\"CREDIT_EVIDENCE\",\"bankCode\":\"SGBDBHB2\",\"amount\":10000000.00,\"currency\":\"USD\"}");

        private static readonly X509Certificate2 Ca = CorridorTestPki.CreateCa("KoreNet mTLS CA G3 (test)");

        [Fact]
        public void SignedByCorridorCertificate_IsVerified_AndAuthenticatesCreditForThatBic()
        {
            using var leaf = CorridorTestPki.CreateLeaf(Ca, "sgbdbhb2.rtn-corridor.korenet.cloud");
            var headers = new HeaderDictionary();
            CorridorTestPki.Sign(headers, leaf, Body);

            var result = CorridorTestPki.Verifier(Ca).Verify(headers, Body, DateTimeOffset.UtcNow);

            Assert.Equal(RtnCorridorVerdict.Verified, result.Verdict);
            Assert.Equal("SGBDBHB2", result.Attestation!.AttestedInstitution);
            Assert.Equal(RtnInstitutionalAuthMethod.InstitutionMessageSignature, result.Attestation.Method);

            var credit = RtnEvidenceAuthority.AssessCredit(new RtnFinalityProjectionInput
            {
                KoreId = "K-1", RtnClass = "CREDIT_EVIDENCE", BankCode = "SGBDBHB2",
                UpstreamDigest = "sha256:abc", Amount = 10_000_000.00m, Currency = "USD",
                Attestation = result.Attestation
            }, 10_000_000m, "USD");
            Assert.True(credit.Authenticated);
        }

        [Fact]
        public void NoSignatureHeaders_IsAbsent()
        {
            var result = CorridorTestPki.Verifier(Ca).Verify(new HeaderDictionary(), Body, DateTimeOffset.UtcNow);
            Assert.Equal(RtnCorridorVerdict.Absent, result.Verdict);
            Assert.Null(result.Attestation);
        }

        [Fact]
        public void TamperedBody_IsRejected()
        {
            using var leaf = CorridorTestPki.CreateLeaf(Ca, "sgbdbhb2.rtn-corridor.korenet.cloud");
            var headers = new HeaderDictionary();
            CorridorTestPki.Sign(headers, leaf, Body);
            var tampered = Encoding.UTF8.GetBytes(Encoding.UTF8.GetString(Body).Replace("10000000.00", "90000000.00"));

            var result = CorridorTestPki.Verifier(Ca).Verify(headers, tampered, DateTimeOffset.UtcNow);

            Assert.Equal(RtnCorridorVerdict.Rejected, result.Verdict);
            Assert.Equal("SIGNATURE_INVALID", result.Code);
        }

        [Fact]
        public void CertificateFromAnotherCa_IsRejected()
        {
            using var rogueCa = CorridorTestPki.CreateCa("Rogue CA");
            using var leaf = CorridorTestPki.CreateLeaf(rogueCa, "sgbdbhb2.rtn-corridor.korenet.cloud");
            var headers = new HeaderDictionary();
            CorridorTestPki.Sign(headers, leaf, Body);

            var result = CorridorTestPki.Verifier(Ca).Verify(headers, Body, DateTimeOffset.UtcNow);

            Assert.Equal("CHAIN_UNTRUSTED", result.Code);
        }

        [Fact]
        public void ReplayOutsideClockWindow_IsRejected()
        {
            using var leaf = CorridorTestPki.CreateLeaf(Ca, "sgbdbhb2.rtn-corridor.korenet.cloud");
            var headers = new HeaderDictionary();
            CorridorTestPki.Sign(headers, leaf, Body, DateTimeOffset.UtcNow.AddMinutes(-30).ToUnixTimeSeconds());

            var result = CorridorTestPki.Verifier(Ca).Verify(headers, Body, DateTimeOffset.UtcNow);

            Assert.Equal("TIMESTAMP_OUT_OF_WINDOW", result.Code);
        }

        [Theory]
        [InlineData(null, true, "CORRIDOR_IDENTITY_MISSING")]
        [InlineData("api.korenet.cloud", true, "CORRIDOR_IDENTITY_MISSING")]
        [InlineData("sgbdbhb2.rtn-corridor.korenet.cloud", false, "CERTIFICATE_USAGE_INVALID")]
        public void CertificateWithoutCorridorIdentityOrClientAuth_IsRejected(string? dns, bool clientAuth, string code)
        {
            using var leaf = CorridorTestPki.CreateLeaf(Ca, dns, clientAuth);
            var headers = new HeaderDictionary();
            CorridorTestPki.Sign(headers, leaf, Body);

            Assert.Equal(code, CorridorTestPki.Verifier(Ca).Verify(headers, Body, DateTimeOffset.UtcNow).Code);
        }

        [Fact]
        public void PartialHeaders_AreRejected_AndMissingTrust_IsUnverifiable()
        {
            var partial = new HeaderDictionary { [RtnCorridorSignature.SignatureHeader] = "AAAA" };
            Assert.Equal("INCOMPLETE_SIGNATURE_HEADERS",
                CorridorTestPki.Verifier(Ca).Verify(partial, Body, DateTimeOffset.UtcNow).Code);

            using var leaf = CorridorTestPki.CreateLeaf(Ca, "sgbdbhb2.rtn-corridor.korenet.cloud");
            var headers = new HeaderDictionary();
            CorridorTestPki.Sign(headers, leaf, Body);
            Assert.Equal(RtnCorridorVerdict.Unverifiable,
                CorridorTestPki.Verifier(null).Verify(headers, Body, DateTimeOffset.UtcNow).Verdict);
        }
    }
}
