using PaymentFinality.Module.Services;
using Xunit;

namespace KoreNet.API.Tests
{
    /// <summary>
    /// Policy tests for RTN credit-evidence authentication: an internal bank agent
    /// or KoreNet anchor is not institutional authentication, evidence fields are
    /// never inferred, and contradictions advance nothing.
    /// </summary>
    public class RtnEvidenceAuthorityTests
    {
        private static RtnInstitutionalAttestation Attested(string bic = "FIRNZAJJ") => new()
        {
            AttestedInstitution = bic,
            Method = RtnInstitutionalAuthMethod.PinnedMutualTls,
            CredentialFingerprint = "SHA256:AB12"
        };

        private static RtnFinalityProjectionInput Credit(RtnInstitutionalAttestation? attestation = null) => new()
        {
            KoreId = "KORE-1",
            RtnClass = "CREDIT_EVIDENCE",
            BankCode = "FIRNZAJJ",
            UpstreamDigest = "sha256:abc",
            Amount = 1000.00m,
            Currency = "ZAR",
            Attestation = attestation
        };

        [Fact]
        public void AgentRelayedCredit_WithoutAttestation_IsNotAuthenticated()
        {
            var a = RtnEvidenceAuthority.AssessCredit(Credit(), 1000m, "ZAR");
            Assert.Equal(RtnCreditDisposition.Insufficient, a.Disposition);
            Assert.Equal("CREDIT_EVIDENCE_NOT_INSTITUTIONALLY_AUTHENTICATED", a.Code);
        }

        [Fact]
        public void AttestationMethodNone_IsNotAuthenticated()
        {
            var att = new RtnInstitutionalAttestation { AttestedInstitution = "FIRNZAJJ", CredentialFingerprint = "x" };
            Assert.False(RtnEvidenceAuthority.AssessCredit(Credit(att), 1000m, "ZAR").Authenticated);
        }

        [Fact]
        public void InstitutionBoundCredit_MatchingRecord_IsAuthenticated_WithRealIssuerAndDigest()
        {
            var a = RtnEvidenceAuthority.AssessCredit(Credit(Attested()), 1000m, "zar");
            Assert.True(a.Authenticated);
            Assert.Equal("RTN:FIRNZAJJ", a.Issuer);
            Assert.Equal("sha256:abc", a.PayloadHash);
        }

        [Fact]
        public void AttestationForDifferentInstitution_IsContradicted()
        {
            var a = RtnEvidenceAuthority.AssessCredit(Credit(Attested("SBZAZAJJ")), 1000m, "ZAR");
            Assert.Equal(RtnCreditDisposition.Contradicted, a.Disposition);
            Assert.Equal("ISSUER_ATTESTATION_MISMATCH", a.Code);
        }

        [Theory]
        [InlineData(999.99, "ZAR", "CREDIT_AMOUNT_MISMATCH")]
        [InlineData(1000.00, "USD", "CREDIT_CURRENCY_MISMATCH")]
        public void EvidenceDisagreeingWithRecord_IsContradicted_EvenWhenUnauthenticated(
            double amount, string currency, string code)
        {
            var input = Credit();
            input.Amount = (decimal)amount;
            input.Currency = currency;
            var a = RtnEvidenceAuthority.AssessCredit(input, 1000m, "ZAR");
            Assert.Equal(RtnCreditDisposition.Contradicted, a.Disposition);
            Assert.Equal(code, a.Code);
        }

        [Fact]
        public void MissingDigestOrAmount_IsNeverInferred()
        {
            var noDigest = Credit(Attested());
            noDigest.UpstreamDigest = null;
            Assert.Equal("EVIDENCE_PAYLOAD_HASH_MISSING", RtnEvidenceAuthority.AssessCredit(noDigest, 1000m, "ZAR").Code);

            var noAmount = Credit(Attested());
            noAmount.Amount = null;
            Assert.Equal("EVIDENCE_AMOUNT_MISSING", RtnEvidenceAuthority.AssessCredit(noAmount, 1000m, "ZAR").Code);
        }

        [Fact]
        public void Mint_RefusesDefaultedAmountOrCurrency()
        {
            Assert.NotNull(RtnEvidenceAuthority.MintRefusal(new RtnFinalityProjectionInput { KoreId = "K", Currency = "ZAR" }));
            Assert.NotNull(RtnEvidenceAuthority.MintRefusal(new RtnFinalityProjectionInput { KoreId = "K", Amount = 0m, Currency = "ZAR" }));
            Assert.NotNull(RtnEvidenceAuthority.MintRefusal(new RtnFinalityProjectionInput { KoreId = "K", Amount = 5m }));
            Assert.Null(RtnEvidenceAuthority.MintRefusal(new RtnFinalityProjectionInput { KoreId = "K", Amount = 5m, Currency = "ZAR" }));
        }

        [Fact]
        public void ObservationIssuer_IsNullRatherThanUnknown()
        {
            Assert.Null(RtnEvidenceAuthority.ObservationIssuer(new RtnFinalityProjectionInput()));
            Assert.Equal("RTN:node-7", RtnEvidenceAuthority.ObservationIssuer(new RtnFinalityProjectionInput { NodeId = "node-7" }));
        }
    }
}
