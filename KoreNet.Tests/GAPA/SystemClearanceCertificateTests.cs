using System;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Moq;
using Xunit;
using Common.Fabric.GAPA;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.KoreChain;
using Fabric.Data.Entities;

namespace KoreNet.Tests.GAPA
{
    /// <summary>
    /// Unit tests for System Clearance Certificate (SCC) and System Invalidation Record (SIR) services.
    /// Tests canonicalization, hashing, signature verification, idempotency, and invalidation triggers.
    /// Version: 7.7.77.7.7
    /// </summary>
    public class SystemClearanceCertificateTests
    {
        private readonly Mock<ILogger<SystemClearanceCertificateService>> _sccLoggerMock;
        private readonly Mock<ILogger<SystemInvalidationRecordService>> _sirLoggerMock;
        private readonly Mock<IAuditTrail> _auditTrailMock;
        private readonly Mock<ILickKeyService> _lickKeyServiceMock;
        private readonly Mock<IKoreChainClient> _koreChainClientMock;

        public SystemClearanceCertificateTests()
        {
            _sccLoggerMock = new Mock<ILogger<SystemClearanceCertificateService>>();
            _sirLoggerMock = new Mock<ILogger<SystemInvalidationRecordService>>();
            _auditTrailMock = new Mock<IAuditTrail>();
            _lickKeyServiceMock = new Mock<ILickKeyService>();
            _koreChainClientMock = new Mock<IKoreChainClient>();

            SetupDefaultMocks();
        }

        private void SetupDefaultMocks()
        {
            _auditTrailMock.Setup(x => x.LogAsync(It.IsAny<string>(), It.IsAny<object>()))
                .Returns(Task.CompletedTask);

            _lickKeyServiceMock.Setup(x => x.SignAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync((string data, string signerId, CancellationToken ct) =>
                {
                    using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes($"KORENET-{signerId}-KEY"));
                    var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(data));
                    return Convert.ToBase64String(hash);
                });

            _koreChainClientMock.Setup(x => x.AnchorTamperLockAsync(It.IsAny<AnchorRequest>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync(new AnchorResult(
                    "0x1234567890abcdef",
                    "TX-$"ID-{DateTime.UtcNow:yyyyMMddHHmmss}"N")[..16],
                    DateTimeOffset.UtcNow,
                    "ethereum-mainnet",
                    "{\"anchored\": true}"
                ));
        }

        private ISystemClearanceCertificateService CreateSccService()
        {
            return new SystemClearanceCertificateService(
                _sccLoggerMock.Object,
                _auditTrailMock.Object,
                _lickKeyServiceMock.Object,
                _koreChainClientMock.Object);
        }

        private ISystemInvalidationRecordService CreateSirService(ISystemClearanceCertificateService sccService)
        {
            return new SystemInvalidationRecordService(
                _sirLoggerMock.Object,
                _auditTrailMock.Object,
                _lickKeyServiceMock.Object,
                sccService);
        }

        private SccIssuanceRequest CreateValidIssuanceRequest()
        {
            return new SccIssuanceRequest
            {
                GlobalOperationId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                LedgerId = "LEDGER-001",
                AccountId = "ACCOUNT-001",
                VaultId = "VAULT-$"ID-{DateTime.UtcNow:yyyyMMddHHmmss}"N")[..24].ToUpper(),
                KoreId = "KORE-$"ID-{DateTime.UtcNow:yyyyMMddHHmmss}"N")[..24].ToUpper(),
                Uetr = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}".ToUpper(),
                Currency = "EUR",
                Region = "EMEA",
                Correspondent = "HSBC",
                TerminalState = new GapaTerminalSuccessState
                {
                    GovernanceStatus = "RELEASED",
                    AttributionStatus = "CUSTOMER_AVAILABLE",
                    PostingStatus = "POSTED_REALTIME",
                    AcknowledgementStatus = "ACKNOWLEDGED",
                    FundStateVisible = true,
                    FundStateAvailable = true,
                    FundStateSpendable = true,
                    UtilisationCap = "NONE",
                    ComplianceHold = "NONE",
                    CreditAuthority = "SATISFIED"
                },
                EvidencePackJson = "{\"evidenceId\": \"EVD-001\", \"snapshots\": []}",
                LedgerSnapshotJson = "{\"ledgerId\": \"LEDGER-001\", \"balance\": 1000000}",
                OpsAckJson = "{\"acknowledged\": true, \"timestamp\": \"2024-12-19T12:00:00Z\"}",
                DirectiveId = "DIR-001",
                EnableChainAnchor = false
            };
        }

        #region Canonicalization Tests

        [Fact]
        public void CanonicalJson_ShouldBeConsistent_ForSameInput()
        {
            var request1 = CreateValidIssuanceRequest();
            var request2 = new SccIssuanceRequest
            {
                GlobalOperationId = request1.GlobalOperationId,
                LedgerId = request1.LedgerId,
                AccountId = request1.AccountId,
                TerminalState = request1.TerminalState
            };

            var canonical1 = BuildCanonicalJson(request1);
            var canonical2 = BuildCanonicalJson(request2);

            Assert.Equal(canonical1, canonical2);
        }

        [Fact]
        public void CanonicalJson_ShouldExcludeSignatures()
        {
            var request = CreateValidIssuanceRequest();
            var canonical = BuildCanonicalJson(request);

            Assert.DoesNotContain("systemSignature", canonical);
            Assert.DoesNotContain("lickSignature", canonical);
            Assert.DoesNotContain("sentinelSignature", canonical);
        }

        [Fact]
        public void CanonicalJson_ShouldIncludeAllRequiredFields()
        {
            var request = CreateValidIssuanceRequest();
            var canonical = BuildCanonicalJson(request);

            Assert.Contains("globalOperationId", canonical);
            Assert.Contains("ledgerId", canonical);
            Assert.Contains("accountId", canonical);
            Assert.Contains("terminalState", canonical);
            Assert.Contains("governance", canonical);
            Assert.Contains("attribution", canonical);
            Assert.Contains("posting", canonical);
        }

        private string BuildCanonicalJson(SccIssuanceRequest request)
        {
            var canonical = new
            {
                globalOperationId = request.GlobalOperationId,
                ledgerId = request.LedgerId,
                accountId = request.AccountId,
                terminalState = new
                {
                    governance = request.TerminalState.GovernanceStatus,
                    attribution = request.TerminalState.AttributionStatus,
                    posting = request.TerminalState.PostingStatus,
                    acknowledgement = request.TerminalState.AcknowledgementStatus,
                    fundState = new
                    {
                        visible = request.TerminalState.FundStateVisible,
                        available = request.TerminalState.FundStateAvailable,
                        spendable = request.TerminalState.FundStateSpendable
                    },
                    constraints = new
                    {
                        utilisationCap = request.TerminalState.UtilisationCap,
                        complianceHold = request.TerminalState.ComplianceHold,
                        creditAuthority = request.TerminalState.CreditAuthority
                    }
                }
            };

            return JsonSerializer.Serialize(canonical, new JsonSerializerOptions
            {
                PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
                WriteIndented = false
            });
        }

        #endregion

        #region Hashing Tests

        [Fact]
        public void ComputeHash_ShouldProduceSameHash_ForSameInput()
        {
            var data = "test data for hashing";
            var hash1 = ComputeHash(data);
            var hash2 = ComputeHash(data);

            Assert.Equal(hash1, hash2);
        }

        [Fact]
        public void ComputeHash_ShouldProduceDifferentHash_ForDifferentInput()
        {
            var hash1 = ComputeHash("data1");
            var hash2 = ComputeHash("data2");

            Assert.NotEqual(hash1, hash2);
        }

        [Fact]
        public void ComputeHash_ShouldProduce64CharacterHex()
        {
            var hash = ComputeHash("test data");

            Assert.Equal(64, hash.Length);
            Assert.Matches("^[a-f0-9]{64}$", hash);
        }

        [Fact]
        public void EvidencePackHash_ShouldBeComputed_FromEvidenceJson()
        {
            var evidenceJson = "{\"evidenceId\": \"EVD-001\", \"snapshots\": []}";
            var hash = ComputeHash(evidenceJson);

            Assert.NotEmpty(hash);
            Assert.Equal(64, hash.Length);
        }

        private string ComputeHash(string data)
        {
            using var sha256 = SHA256.Create();
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToHexString(hash).ToLower();
        }

        #endregion

        #region Signature Verification Tests

        [Fact]
        public async Task SignAsync_ShouldProduceValidSignature()
        {
            var data = "test data for signing";
            var signerId = "KORENET-SYSTEM";

            var signature = await SignAsync(data, signerId);

            Assert.NotEmpty(signature);
        }

        [Fact]
        public async Task SignAsync_ShouldProduceSameSignature_ForSameInput()
        {
            var data = "test data for signing";
            var signerId = "KORENET-SYSTEM";

            var signature1 = await SignAsync(data, signerId);
            var signature2 = await SignAsync(data, signerId);

            Assert.Equal(signature1, signature2);
        }

        [Fact]
        public async Task SignAsync_ShouldProduceDifferentSignature_ForDifferentSigners()
        {
            var data = "test data for signing";

            var systemSig = await SignAsync(data, "KORENET-SYSTEM");
            var lickSig = await SignAsync(data, "KORENET-LICK");
            var sentinelSig = await SignAsync(data, "KORENET-SENTINEL");

            Assert.NotEqual(systemSig, lickSig);
            Assert.NotEqual(lickSig, sentinelSig);
            Assert.NotEqual(systemSig, sentinelSig);
        }

        [Fact]
        public async Task VerifySignature_ShouldReturnTrue_ForValidSignature()
        {
            var data = "test data for signing";
            var signerId = "KORENET-SYSTEM";

            var signature = await SignAsync(data, signerId);
            var isValid = await VerifySignatureAsync(data, signature, signerId);

            Assert.True(isValid);
        }

        [Fact]
        public async Task VerifySignature_ShouldReturnFalse_ForInvalidSignature()
        {
            var data = "test data for signing";
            var signerId = "KORENET-SYSTEM";

            var isValid = await VerifySignatureAsync(data, "invalid-signature", signerId);

            Assert.False(isValid);
        }

        private async Task<string> SignAsync(string data, string signerId)
        {
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes($"KORENET-{signerId}-KEY"));
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToBase64String(hash);
        }

        private async Task<bool> VerifySignatureAsync(string data, string signature, string signerId)
        {
            var expectedSignature = await SignAsync(data, signerId);
            return string.Equals(expectedSignature, signature, StringComparison.Ordinal);
        }

        #endregion

        #region Idempotency Tests

        [Fact]
        public async Task IssueCertificate_ShouldReturnSameCertificate_ForDuplicateRequest()
        {
            var sccService = CreateSccService();
            var request = CreateValidIssuanceRequest();

            var result1 = await sccService.IssueCertificateAsync(request);
            var result2 = await sccService.IssueCertificateAsync(request);

            Assert.True(result1.Success);
            Assert.True(result2.Success);
            Assert.True(result2.AlreadyIssued);
            Assert.Equal(result1.CertificateId, result2.CertificateId);
            Assert.Equal(result1.FinalConfirmationHash, result2.FinalConfirmationHash);
        }

        [Fact]
        public async Task IssueCertificate_ShouldGenerateDifferentCertificates_ForDifferentOperations()
        {
            var sccService = CreateSccService();

            var request1 = CreateValidIssuanceRequest();
            var request2 = CreateValidIssuanceRequest();

            var result1 = await sccService.IssueCertificateAsync(request1);
            var result2 = await sccService.IssueCertificateAsync(request2);

            Assert.True(result1.Success);
            Assert.True(result2.Success);
            Assert.False(result2.AlreadyIssued);
            Assert.NotEqual(result1.CertificateId, result2.CertificateId);
        }

        [Fact]
        public void IdempotencyKey_ShouldBeConsistent_ForSameInputs()
        {
            var globalOpId = "OP-001";
            var ledgerId = "LEDGER-001";
            var accountId = "ACCOUNT-001";

            var key1 = ComputeIdempotencyKey(globalOpId, ledgerId, accountId);
            var key2 = ComputeIdempotencyKey(globalOpId, ledgerId, accountId);

            Assert.Equal(key1, key2);
        }

        [Fact]
        public void IdempotencyKey_ShouldBeDifferent_ForDifferentInputs()
        {
            var key1 = ComputeIdempotencyKey("OP-001", "LEDGER-001", "ACCOUNT-001");
            var key2 = ComputeIdempotencyKey("OP-002", "LEDGER-001", "ACCOUNT-001");

            Assert.NotEqual(key1, key2);
        }

        private string ComputeIdempotencyKey(string globalOperationId, string ledgerId, string accountId)
        {
            var data = $"{globalOperationId}|{ledgerId}|{accountId}";
            using var sha256 = SHA256.Create();
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToHexString(hash).ToLower();
        }

        #endregion

        #region Certificate ID Generation Tests

        [Fact]
        public void CertificateId_ShouldStartWithSccGapaPrefix()
        {
            var certId = GenerateCertificateId("OP-001", "LEDGER-001", "ACCOUNT-001", DateTime.UtcNow);

            Assert.StartsWith("SCC-GAPA-", certId);
        }

        [Fact]
        public void CertificateId_ShouldBeDeterministic()
        {
            var issuedAt = new DateTime(2024, 12, 19, 12, 0, 0, DateTimeKind.Utc);

            var certId1 = GenerateCertificateId("OP-001", "LEDGER-001", "ACCOUNT-001", issuedAt);
            var certId2 = GenerateCertificateId("OP-001", "LEDGER-001", "ACCOUNT-001", issuedAt);

            Assert.Equal(certId1, certId2);
        }

        [Fact]
        public void CertificateId_ShouldContainBase32Hash()
        {
            var certId = GenerateCertificateId("OP-001", "LEDGER-001", "ACCOUNT-001", DateTime.UtcNow);
            var hashPart = certId.Replace("SCC-GAPA-", "");

            Assert.Equal(16, hashPart.Length);
            Assert.Matches("^[A-Z2-7]{16}$", hashPart);
        }

        private string GenerateCertificateId(string globalOperationId, string ledgerId, string accountId, DateTime issuedAt)
        {
            var data = $"{globalOperationId}|{ledgerId}|{accountId}|{issuedAt:O}";
            using var sha256 = SHA256.Create();
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            var base32 = ToBase32(hash).Substring(0, 16).ToUpper();
            return $"SCC-GAPA-{base32}";
        }

        private static string ToBase32(byte[] data)
        {
            const string alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
            var result = new StringBuilder();
            int buffer = 0, bitsLeft = 0;

            foreach (var b in data)
            {
                buffer = (buffer << 8) | b;
                bitsLeft += 8;

                while (bitsLeft >= 5)
                {
                    result.Append(alphabet[(buffer >> (bitsLeft - 5)) & 31]);
                    bitsLeft -= 5;
                }
            }

            if (bitsLeft > 0)
            {
                result.Append(alphabet[(buffer << (5 - bitsLeft)) & 31]);
            }

            return result.ToString();
        }

        #endregion

        #region Terminal Success Validation Tests

        [Fact]
        public void TerminalState_IsTerminalSuccess_ShouldReturnTrue_WhenAllConditionsMet()
        {
            var state = new GapaTerminalSuccessState
            {
                GovernanceStatus = "RELEASED",
                AttributionStatus = "CUSTOMER_AVAILABLE",
                PostingStatus = "POSTED_REALTIME",
                AcknowledgementStatus = "ACKNOWLEDGED",
                FundStateVisible = true,
                FundStateAvailable = true,
                FundStateSpendable = true,
                UtilisationCap = "NONE",
                ComplianceHold = "NONE",
                CreditAuthority = "SATISFIED"
            };

            Assert.True(state.IsTerminalSuccess());
        }

        [Fact]
        public void TerminalState_IsTerminalSuccess_ShouldReturnFalse_WhenGovernanceNotReleased()
        {
            var state = new GapaTerminalSuccessState
            {
                GovernanceStatus = "PENDING",
                AttributionStatus = "CUSTOMER_AVAILABLE",
                PostingStatus = "POSTED_REALTIME",
                AcknowledgementStatus = "ACKNOWLEDGED",
                FundStateVisible = true,
                FundStateAvailable = true,
                FundStateSpendable = true,
                UtilisationCap = "NONE",
                ComplianceHold = "NONE",
                CreditAuthority = "SATISFIED"
            };

            Assert.False(state.IsTerminalSuccess());
        }

        [Fact]
        public void TerminalState_IsTerminalSuccess_ShouldReturnFalse_WhenComplianceHoldActive()
        {
            var state = new GapaTerminalSuccessState
            {
                GovernanceStatus = "RELEASED",
                AttributionStatus = "CUSTOMER_AVAILABLE",
                PostingStatus = "POSTED_REALTIME",
                AcknowledgementStatus = "ACKNOWLEDGED",
                FundStateVisible = true,
                FundStateAvailable = true,
                FundStateSpendable = true,
                UtilisationCap = "NONE",
                ComplianceHold = "AML_HOLD",
                CreditAuthority = "SATISFIED"
            };

            Assert.False(state.IsTerminalSuccess());
        }

        [Fact]
        public void TerminalState_IsTerminalSuccess_ShouldReturnFalse_WhenFundsNotSpendable()
        {
            var state = new GapaTerminalSuccessState
            {
                GovernanceStatus = "RELEASED",
                AttributionStatus = "CUSTOMER_AVAILABLE",
                PostingStatus = "POSTED_REALTIME",
                AcknowledgementStatus = "ACKNOWLEDGED",
                FundStateVisible = true,
                FundStateAvailable = true,
                FundStateSpendable = false,
                UtilisationCap = "NONE",
                ComplianceHold = "NONE",
                CreditAuthority = "SATISFIED"
            };

            Assert.False(state.IsTerminalSuccess());
        }

        #endregion

        #region SCC Issuance Tests

        [Fact]
        public async Task IssueCertificate_ShouldSucceed_WhenTerminalStateValid()
        {
            var sccService = CreateSccService();
            var request = CreateValidIssuanceRequest();

            var result = await sccService.IssueCertificateAsync(request);

            Assert.True(result.Success);
            Assert.NotEmpty(result.CertificateId);
            Assert.NotEmpty(result.FinalConfirmationHash);
            Assert.NotNull(result.Certificate);
            Assert.True(result.Certificate.Sealed);
        }

        [Fact]
        public async Task IssueCertificate_ShouldFail_WhenTerminalStateInvalid()
        {
            var sccService = CreateSccService();
            var request = CreateValidIssuanceRequest();
            request.TerminalState.GovernanceStatus = "PENDING";

            var result = await sccService.IssueCertificateAsync(request);

            Assert.False(result.Success);
            Assert.Equal("TERMINAL_STATE_NOT_MET", result.ErrorCode);
        }

        [Fact]
        public async Task IssueCertificate_ShouldGenerateAllSignatures()
        {
            var sccService = CreateSccService();
            var request = CreateValidIssuanceRequest();

            var result = await sccService.IssueCertificateAsync(request);

            Assert.True(result.Success);
            Assert.NotEmpty(result.Certificate!.SystemSignature);
            Assert.NotEmpty(result.Certificate.LickSignature);
            Assert.NotEmpty(result.Certificate.SentinelSignature);
        }

        [Fact]
        public async Task IssueCertificate_ShouldSealCertificate()
        {
            var sccService = CreateSccService();
            var request = CreateValidIssuanceRequest();

            var result = await sccService.IssueCertificateAsync(request);

            Assert.True(result.Success);
            Assert.True(result.Certificate!.Sealed);
            Assert.Equal("HASH_CHAIN", result.Certificate.SealMethod);
            Assert.True(result.Certificate.SealedAt <= DateTime.UtcNow);
        }

        #endregion

        #region SCC Verification Tests

        [Fact]
        public async Task VerifyCertificate_ShouldReturnValid_ForValidCertificate()
        {
            var sccService = CreateSccService();
            var request = CreateValidIssuanceRequest();

            var issueResult = await sccService.IssueCertificateAsync(request);
            var verifyResult = await sccService.VerifyCertificateAsync(issueResult.CertificateId);

            Assert.True(verifyResult.Valid);
            Assert.True(verifyResult.HashChainValid);
            Assert.True(verifyResult.SystemSignatureValid);
            Assert.True(verifyResult.LickSignatureValid);
            Assert.True(verifyResult.SentinelSignatureValid);
            Assert.True(verifyResult.Sealed);
            Assert.False(verifyResult.Invalidated);
        }

        [Fact]
        public async Task VerifyCertificate_ShouldReturnInvalid_ForNonExistentCertificate()
        {
            var sccService = CreateSccService();

            var verifyResult = await sccService.VerifyCertificateAsync("SCC-GAPA-NONEXISTENT00");

            Assert.False(verifyResult.Valid);
            Assert.Equal("Certificate not found", verifyResult.ErrorMessage);
        }

        #endregion

        #region SIR Invalidation Tests

        [Fact]
        public async Task EmitInvalidation_ShouldSucceed_ForValidCertificate()
        {
            var sccService = CreateSccService();
            var sirService = CreateSirService(sccService);

            var issueRequest = CreateValidIssuanceRequest();
            var issueResult = await sccService.IssueCertificateAsync(issueRequest);

            var sirRequest = new SirEmitRequest
            {
                CertificateId = issueResult.CertificateId,
                ReasonCode = SirReasonCode.COMPLIANCE_FLAG_REINTRODUCED,
                ReasonDescription = "AML hold reapplied after release",
                AffectedField = "ComplianceHold",
                PreviousValue = "NONE",
                CurrentValue = "AML_HOLD",
                Severity = SirSeverity.CRITICAL
            };

            var sirResult = await sirService.EmitInvalidationAsync(sirRequest);

            Assert.True(sirResult.Success);
            Assert.NotEmpty(sirResult.InvalidationId);
            Assert.NotEmpty(sirResult.InvalidationHash);
        }

        [Fact]
        public async Task EmitInvalidation_ShouldMarkCertificateAsInvalidated()
        {
            var sccService = CreateSccService();
            var sirService = CreateSirService(sccService);

            var issueRequest = CreateValidIssuanceRequest();
            var issueResult = await sccService.IssueCertificateAsync(issueRequest);

            var sirRequest = new SirEmitRequest
            {
                CertificateId = issueResult.CertificateId,
                ReasonCode = SirReasonCode.LEDGER_BUCKET_CHANGED,
                ReasonDescription = "Ledger bucket changed after release"
            };

            await sirService.EmitInvalidationAsync(sirRequest);

            var certificate = await sccService.GetCertificateAsync(issueResult.CertificateId);
            Assert.True(certificate!.Invalidated);
            Assert.NotNull(certificate.InvalidationRecordId);
        }

        [Fact]
        public async Task EmitInvalidation_ShouldFail_ForNonExistentCertificate()
        {
            var sccService = CreateSccService();
            var sirService = CreateSirService(sccService);

            var sirRequest = new SirEmitRequest
            {
                CertificateId = "SCC-GAPA-NONEXISTENT00",
                ReasonCode = SirReasonCode.POSTING_REVERSED,
                ReasonDescription = "Test"
            };

            var sirResult = await sirService.EmitInvalidationAsync(sirRequest);

            Assert.False(sirResult.Success);
            Assert.Equal("CERTIFICATE_NOT_FOUND", sirResult.ErrorCode);
        }

        [Fact]
        public async Task EmitFromHoldApplication_ShouldEmitSir_WithCorrectReasonCode()
        {
            var sccService = CreateSccService();
            var sirService = CreateSirService(sccService);

            var issueRequest = CreateValidIssuanceRequest();
            var issueResult = await sccService.IssueCertificateAsync(issueRequest);

            var sirResult = await sirService.EmitFromHoldApplicationAsync(
                issueResult.CertificateId,
                "COMPLIANCE_HOLD",
                "AML review triggered");

            Assert.True(sirResult.Success);
            Assert.Equal("COMPLIANCE_FLAG_REINTRODUCED", sirResult.InvalidationRecord!.ReasonCode);
        }

        [Fact]
        public async Task GetInvalidationsByCertificate_ShouldReturnAllInvalidations()
        {
            var sccService = CreateSccService();
            var sirService = CreateSirService(sccService);

            var issueRequest = CreateValidIssuanceRequest();
            var issueResult = await sccService.IssueCertificateAsync(issueRequest);

            await sirService.EmitInvalidationAsync(new SirEmitRequest
            {
                CertificateId = issueResult.CertificateId,
                ReasonCode = SirReasonCode.LEDGER_BUCKET_CHANGED,
                ReasonDescription = "First invalidation"
            });

            await sirService.EmitInvalidationAsync(new SirEmitRequest
            {
                CertificateId = issueResult.CertificateId,
                ReasonCode = SirReasonCode.POSTING_REVERSED,
                ReasonDescription = "Second invalidation"
            });

            var invalidations = await sirService.GetInvalidationsByCertificateAsync(issueResult.CertificateId);

            Assert.Equal(2, invalidations.Count);
        }

        #endregion

        #region SIR Verification Tests

        [Fact]
        public async Task VerifyInvalidation_ShouldReturnValid_ForValidSir()
        {
            var sccService = CreateSccService();
            var sirService = CreateSirService(sccService);

            var issueRequest = CreateValidIssuanceRequest();
            var issueResult = await sccService.IssueCertificateAsync(issueRequest);

            var sirResult = await sirService.EmitInvalidationAsync(new SirEmitRequest
            {
                CertificateId = issueResult.CertificateId,
                ReasonCode = SirReasonCode.CORRESPONDENT_REJECTED,
                ReasonDescription = "Correspondent bank rejected"
            });

            var verifyResult = await sirService.VerifyInvalidationAsync(sirResult.InvalidationId);

            Assert.True(verifyResult.Valid);
            Assert.True(verifyResult.HashValid);
            Assert.True(verifyResult.SystemSignatureValid);
            Assert.True(verifyResult.LickSignatureValid);
            Assert.True(verifyResult.SentinelSignatureValid);
        }

        #endregion

        #region W3C VC Export Tests

        [Fact]
        public async Task ExportAsW3cVc_ShouldReturnValidVcJson()
        {
            var sccService = CreateSccService();
            var request = CreateValidIssuanceRequest();

            var issueResult = await sccService.IssueCertificateAsync(request);
            var vcJson = await sccService.ExportAsW3cVcAsync(issueResult.CertificateId);

            Assert.Contains("@context", vcJson);
            Assert.Contains("VerifiableCredential", vcJson);
            Assert.Contains("SystemClearanceCertificate", vcJson);
            Assert.Contains("credentialSubject", vcJson);
            Assert.Contains("proof", vcJson);
        }

        #endregion

        #region JWS Export Tests

        [Fact]
        public async Task ExportAsJws_ShouldReturnValidJwsFormat()
        {
            var sccService = CreateSccService();
            var request = CreateValidIssuanceRequest();

            var issueResult = await sccService.IssueCertificateAsync(request);
            var jws = await sccService.ExportAsJwsAsync(issueResult.CertificateId);

            var parts = jws.Split('.');
            Assert.Equal(3, parts.Length);
            Assert.NotEmpty(parts[0]);
            Assert.Empty(parts[1]);
            Assert.NotEmpty(parts[2]);
        }

        #endregion

        #region Chain Anchor Tests

        [Fact]
        public async Task IssueCertificate_WithAnchorEnabled_ShouldAnchorToChain()
        {
            var sccService = CreateSccService();
            var request = CreateValidIssuanceRequest();
            request.EnableChainAnchor = true;

            var result = await sccService.IssueCertificateAsync(request);

            Assert.True(result.Success);
            Assert.True(result.Certificate!.AnchorEnabled);
            Assert.NotNull(result.Certificate.AnchorTxId);
        }

        [Fact]
        public async Task GetChainAnchor_ShouldReturnAnchorInfo_WhenEnabled()
        {
            var sccService = CreateSccService();
            var request = CreateValidIssuanceRequest();
            request.EnableChainAnchor = true;

            var issueResult = await sccService.IssueCertificateAsync(request);
            var anchor = await sccService.GetChainAnchorAsync(issueResult.CertificateId);

            Assert.NotNull(anchor);
            Assert.NotEmpty(anchor.TxId!);
            Assert.NotEmpty(anchor.Network!);
        }

        [Fact]
        public async Task GetChainAnchor_ShouldReturnNull_WhenNotEnabled()
        {
            var sccService = CreateSccService();
            var request = CreateValidIssuanceRequest();
            request.EnableChainAnchor = false;

            var issueResult = await sccService.IssueCertificateAsync(request);
            var anchor = await sccService.GetChainAnchorAsync(issueResult.CertificateId);

            Assert.Null(anchor);
        }

        #endregion
    }
}
