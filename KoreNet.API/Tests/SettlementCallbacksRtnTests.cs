using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using System.Security.Cryptography;
using System.Security.Cryptography.X509Certificates;
using KoreNet.API.Services.Rtn;
using Moq;
using CertificateRequest = System.Security.Cryptography.X509Certificates.CertificateRequest;
using Common.Fabric.Audit;
using Common.Fabric.Models;
using Common.Fabric.Services;
using TransferStatus = Fabric.Data.Data.Models.TransferStatus;
using TreasuryTransfer = Fabric.Data.Data.Models.TreasuryTransfer;
using KoreNet.API.Controllers;
using KoreNet.API.Hubs;
using KoreNet.API.Models;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.SignalR;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging.Abstractions;
using PaymentFinality.Module.Services;
using Xunit;
using RtnCorridorVerdict = KoreNet.API.Services.Rtn.RtnCorridorVerdict;
namespace KoreNet.API.Tests
{
    /// <summary>
    /// Unit tests for the Rail Termination Node evidence endpoint
    /// (POST api/settlement/callback/rtn). Hand-wired stubs per repo
    /// convention — the point under test is the correlation/mutation
    /// contract: bank evidence finalises a matched transfer, but an
    /// unknown transfer is never marked delivered.
    /// </summary>
    public class SettlementCallbacksRtnTests
    {
        private static SettlementCallbacksController Build(
            StubTreasuryTransfers transfers,
            RecordingAudit audit,
            out RecordingClientProxy clientProxy,
            out StubEscrowSettlement escrow,
            StubLedgerPostings? ledgerPostings = null,
            string? corridorBank = "FNB",
            StubCorridorVerifier? signatureVerifier = null,
            global::Common.Fabric.Messaging.IMessageBus? messageBus = null)
        {
            var proxy = new RecordingClientProxy();
            clientProxy = proxy;
            var escrowStub = new StubEscrowSettlement();
            escrow = escrowStub;
            var sut = new SettlementCallbacksController(
                NullLogger<SettlementCallbacksController>.Instance,
                audit,
                transfers,
                new StubHubContext(proxy),
                new StubLick(),
                new StubVisibility(),
                escrowStub,
                new StubRtnFinalityProjection(),
                ledgerPostings ?? new StubLedgerPostings(), messageBus: messageBus);
            // Corridor-attested evidence: terminal RTN evidence only mutates when a
            // verified corridor signature attests the issuing bank. The stub returns
            // Verified with AttestedInstitution = corridorBank so evidence naming a
            // different bank is still refused; null matches requests with no bank.
            var corridor = signatureVerifier ?? new StubCorridorVerifier { Institution = corridorBank };
            var services = new ServiceCollection()
                .AddSingleton<global::KoreNet.API.Services.Rtn.IRtnCorridorSignatureVerifier>(corridor)
                .BuildServiceProvider();
            sut.ControllerContext = new ControllerContext
            {
                HttpContext = new Microsoft.AspNetCore.Http.DefaultHttpContext
                {
                    RequestServices = services
                }
            };
            return sut;
        }
        private static TreasuryTransfer Transfer(string id, string status = TransferStatus.Dispatched)
            => new() { TransferId = id, Status = status, FromVaultId = "vault-a", ToRecipientCode = "fnb", Amount = 100m, Currency = "USD" };
        private sealed class SyntheticRtnEvidence : RtnEvidenceCallbackRequest
        {
            public SyntheticRtnEvidence()
            {
                BankCode = "FNB";
                Amount = 100m;
                Currency = "USD";
                UpstreamDigest = "synthetic:bank-receipt";
                ProviderReference = "SYNTHETIC-BANK-RECEIPT";
            }
        }
        private static void AssertNoRtnMutation(StubTreasuryTransfers transfers, StubLedgerPostings postings,
            RecordingClientProxy proxy, StubEscrowSettlement escrow)
        {
            Assert.Null(transfers.LastStatus);
            Assert.Null(transfers.BeneficiaryCreditRecordedFor);
            Assert.Null(transfers.PostingAcceptanceRecordedFor);
            Assert.Null(postings.SettledFor);
            Assert.Null(postings.ReversedFor);
            Assert.Null(postings.AcceptedFor);
            Assert.Empty(proxy.Sent);
            Assert.Empty(escrow.ReleaseAttempts);
        }

        [Theory]
        [InlineData("CREDIT_EVIDENCE", RtnCorridorVerdict.Absent, 401)]
        [InlineData("CREDIT_EVIDENCE", RtnCorridorVerdict.Rejected, 401)]
        [InlineData("CREDIT_EVIDENCE", RtnCorridorVerdict.Unverifiable, 503)]
        [InlineData("REJECTION", RtnCorridorVerdict.Absent, 401)]
        [InlineData("REJECTION", RtnCorridorVerdict.Rejected, 401)]
        [InlineData("REJECTION", RtnCorridorVerdict.Unverifiable, 503)]
        [InlineData("POSTING_ACCEPTED", RtnCorridorVerdict.Absent, 401)]
        [InlineData("POSTING_ACCEPTED", RtnCorridorVerdict.Rejected, 401)]
        [InlineData("POSTING_ACCEPTED", RtnCorridorVerdict.Unverifiable, 503)]
        [InlineData("EARLY_ACK", RtnCorridorVerdict.Absent, 401)]
        [InlineData("EARLY_ACK", RtnCorridorVerdict.Rejected, 401)]
        [InlineData("EARLY_ACK", RtnCorridorVerdict.Unverifiable, 503)]
        public async Task UnverifiedEvidence_DoesNotMutateOrPost(
            string rtnClass, RtnCorridorVerdict verdict, int status)
        {
            var transfers = new StubTreasuryTransfers(Transfer("INS-UNVERIFIED"));
            var postings = new StubLedgerPostings();
            var audit = new RecordingAudit();
            var sut = Build(transfers, audit, out var proxy, out var escrow, postings,
                signatureVerifier: new StubCorridorVerifier { Verdict = verdict });

            var result = Assert.IsType<ObjectResult>(await sut.RtnEvidence(new SyntheticRtnEvidence
            {
                RtnClass = rtnClass, InstructionId = "INS-UNVERIFIED", Uetr = "SYNTHETIC-UETR"
            }));

            Assert.Equal(status, result.StatusCode);
            AssertNoRtnMutation(transfers, postings, proxy, escrow);
            Assert.Contains("SettlementCallback_RtnEvidence_Rejected", audit.Actions);
        }

        [Theory]
        [InlineData("amount")]
        [InlineData("currency")]
        [InlineData("digest")]
        [InlineData("issuer")]
        [InlineData("attestation")]
        public async Task IncompleteCreditEvidence_DoesNotBorrowInstructionFields(string missing)
        {
            var transfers = new StubTreasuryTransfers(Transfer("INS-INCOMPLETE"));
            var postings = new StubLedgerPostings();
            var verifier = new StubCorridorVerifier { IncludeAttestation = missing != "attestation" };
            var sut = Build(transfers, new RecordingAudit(), out var proxy, out var escrow, postings,
                signatureVerifier: verifier);
            var request = new SyntheticRtnEvidence { RtnClass = "CREDIT_EVIDENCE", InstructionId = "INS-INCOMPLETE" };
            if (missing == "amount") request.Amount = null;
            if (missing == "currency") request.Currency = null;
            if (missing == "digest") request.UpstreamDigest = null;
            if (missing == "issuer") request.BankCode = null;

            var result = Assert.IsType<ObjectResult>(await sut.RtnEvidence(request));

            Assert.True(result.StatusCode is 400 or 401 or 409);
            AssertNoRtnMutation(transfers, postings, proxy, escrow);
        }

        [Theory]
        [InlineData("amount")]
        [InlineData("currency")]
        [InlineData("uetr")]
        [InlineData("credentialIssuer")]
        [InlineData("instructionInstitution")]
        public async Task ContradictoryEvidence_DoesNotMutateOrPost(string mismatch)
        {
            var transfer = Transfer("INS-MISMATCH");
            transfer.Uetr = "EXPECTED-UETR";
            var transfers = new StubTreasuryTransfers(transfer);
            var postings = new StubLedgerPostings();
            var verifier = new StubCorridorVerifier { Institution = mismatch == "credentialIssuer" ? "OTHER" : "FNB" };
            var sut = Build(transfers, new RecordingAudit(), out var proxy, out var escrow, postings,
                signatureVerifier: verifier);
            var request = new SyntheticRtnEvidence
            {
                RtnClass = "CREDIT_EVIDENCE", InstructionId = transfer.TransferId, Uetr = transfer.Uetr
            };
            if (mismatch == "amount") request.Amount = 101m;
            if (mismatch == "currency") request.Currency = "ZAR";
            if (mismatch == "uetr") request.Uetr = "OTHER-UETR";
            if (mismatch == "instructionInstitution") transfer.ToRecipientCode = "OTHER";

            var result = Assert.IsType<ObjectResult>(await sut.RtnEvidence(request));

            Assert.True(result.StatusCode is 403 or 409);
            AssertNoRtnMutation(transfers, postings, proxy, escrow);
        }

        [Fact]
        public async Task SignatureVerification_UsesExactBufferedBody_AndRestoresPosition()
        {
            var verifier = new StubCorridorVerifier();
            var sut = Build(new StubTreasuryTransfers(Transfer("INS-RAW")), new RecordingAudit(),
                out _, out _, signatureVerifier: verifier);
            var bytes = System.Text.Encoding.UTF8.GetBytes("{ \"synthetic\": true }\n");
            using var body = new System.IO.MemoryStream(bytes);
            body.Position = body.Length;
            sut.Request.Body = body;

            var result = await sut.RtnEvidence(new SyntheticRtnEvidence
            {
                RtnClass = "CREDIT_EVIDENCE", InstructionId = "INS-RAW"
            });

            Assert.IsType<OkObjectResult>(result);
            Assert.Equal(bytes, verifier.LastBody);
            Assert.Equal(body.Length, body.Position);
        }

        [Theory]
        [InlineData(TransferStatus.Completed, "REJECTION")]
        [InlineData(TransferStatus.Failed, "CREDIT_EVIDENCE")]
        public async Task ConflictingTerminalEvidence_DoesNotOverwriteFinalState(string status, string rtnClass)
        {
            var transfers = new StubTreasuryTransfers(Transfer("INS-TERMINAL", status));
            var postings = new StubLedgerPostings();
            var sut = Build(transfers, new RecordingAudit(), out var proxy, out var escrow, postings);

            var result = Assert.IsType<ObjectResult>(await sut.RtnEvidence(new SyntheticRtnEvidence
            {
                RtnClass = rtnClass, InstructionId = "INS-TERMINAL"
            }));

            Assert.Equal(409, result.StatusCode);
            AssertNoRtnMutation(transfers, postings, proxy, escrow);
        }

        [Fact]
        public async Task MissingVerifierConfiguration_DoesNotMutateOrPost()
        {
            var transfers = new StubTreasuryTransfers(Transfer("INS-NOCONFIG"));
            var postings = new StubLedgerPostings();
            var sut = Build(transfers, new RecordingAudit(), out var proxy, out var escrow, postings);
            sut.HttpContext.RequestServices = new ServiceCollection().BuildServiceProvider();

            var result = Assert.IsType<ObjectResult>(await sut.RtnEvidence(new SyntheticRtnEvidence
            {
                RtnClass = "CREDIT_EVIDENCE", InstructionId = "INS-NOCONFIG"
            }));

            Assert.Equal(503, result.StatusCode);
            AssertNoRtnMutation(transfers, postings, proxy, escrow);
        }

        [Theory]
        [InlineData(TransferStatus.Completed)]
        [InlineData(TransferStatus.Failed)]
        public async Task DelayedEarlyAck_DoesNotReleaseTerminalTransfer(string status)
        {
            var transfer = Transfer("INS-LATE-ACK", status);
            var transfers = new StubTreasuryTransfers(transfer);
            var sut = Build(transfers, new RecordingAudit(), out _, out var escrow);

            var result = await sut.RtnEvidence(new SyntheticRtnEvidence
            {
                RtnClass = "EARLY_ACK", InstructionId = transfer.TransferId, Uetr = "SYNTHETIC-UETR"
            });

            Assert.IsType<OkObjectResult>(result);
            Assert.Empty(escrow.ReleaseAttempts);
            Assert.Null(transfers.LastStatus);
            Assert.Equal(status, transfer.Status);
        }

        [Fact]
        public async Task CreditRetry_RecoversLedgerPosting_WithoutDuplicateBankAnchor()
        {
            var transfers = new StubTreasuryTransfers(Transfer("INS-RECOVERY"));
            var postings = new StubLedgerPostings { ThrowOnSettle = true };
            var sut = Build(transfers, new RecordingAudit(), out _, out _, postings);
            var request = new SyntheticRtnEvidence { RtnClass = "CREDIT_EVIDENCE", InstructionId = "INS-RECOVERY" };

            var first = Assert.IsType<OkObjectResult>(await sut.RtnEvidence(request));
            Assert.Contains("LEDGER_POSTING_FAILED", System.Text.Json.JsonSerializer.Serialize(first.Value));
            postings.ThrowOnSettle = false;
            var retry = Assert.IsType<OkObjectResult>(await sut.RtnEvidence(request));

            Assert.Equal("INS-RECOVERY", postings.SettledFor);
            Assert.Equal(1, transfers.BeneficiaryCreditRecords);
            Assert.DoesNotContain("LEDGER_POSTING_FAILED", System.Text.Json.JsonSerializer.Serialize(retry.Value));
        }

        [Theory]
        [InlineData(true)]
        [InlineData(false)]
        public async Task PostingError_RoutesToSettlementErrorBus_AndReportsSkippedDelivery(bool accepted)
        {
            var bus = new Moq.Mock<global::Common.Fabric.Messaging.IMessageBus>(Moq.MockBehavior.Strict);
            bus.Setup(b => b.TryPublishAsync<object>("korenet-settlement-errors",
                Moq.It.IsAny<object>(), Moq.It.IsAny<string?>())).ReturnsAsync(accepted);
            var audit = new RecordingAudit();
            var sut = Build(new StubTreasuryTransfers(Transfer("INS-ERROR-BUS")), audit,
                out _, out _, new StubLedgerPostings { ThrowOnSettle = true }, messageBus: bus.Object);

            var result = Assert.IsType<OkObjectResult>(await sut.RtnEvidence(new SyntheticRtnEvidence
            {
                RtnClass = "CREDIT_EVIDENCE", InstructionId = "INS-ERROR-BUS", CorrelationId = "test-error-routing"
            }));

            Assert.Contains("LEDGER_POSTING_FAILED", System.Text.Json.JsonSerializer.Serialize(result.Value));
            bus.Verify(b => b.TryPublishAsync<object>("korenet-settlement-errors",
                Moq.It.IsAny<object>(), Moq.It.IsAny<string?>()), Moq.Times.Once);
            Assert.Equal(!accepted, audit.Actions.Contains("SettlementCallback_ErrorRoutingUnavailable"));
        }

        [Fact]
        public async Task UnbufferedBody_DoesNotMutateOrPost()
        {
            var transfers = new StubTreasuryTransfers(Transfer("INS-UNBUFFERED"));
            var postings = new StubLedgerPostings();
            var sut = Build(transfers, new RecordingAudit(), out var proxy, out var escrow, postings);
            sut.Request.Body = new Moq.Mock<System.IO.Stream>().Object;

            var result = Assert.IsType<ObjectResult>(await sut.RtnEvidence(new SyntheticRtnEvidence
            {
                RtnClass = "CREDIT_EVIDENCE", InstructionId = "INS-UNBUFFERED"
            }));

            Assert.Equal(503, result.StatusCode);
            AssertNoRtnMutation(transfers, postings, proxy, escrow);
        }

        [Theory]
        [InlineData(false)]
        [InlineData(true)]
        public async Task RealCorridorVerifier_AcceptsSignedSyntheticEvidence_RejectsChangedRawBody(bool changeBody)
        {
            var now = DateTimeOffset.UtcNow;
            using var caKey = RSA.Create(2048);
            var caRequest = new CertificateRequest("CN=synthetic-rtn-ca", caKey,
                HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1);
            caRequest.CertificateExtensions.Add(new X509BasicConstraintsExtension(true, false, 0, true));
            caRequest.CertificateExtensions.Add(new X509KeyUsageExtension(X509KeyUsageFlags.KeyCertSign, true));
            using var ca = caRequest.CreateSelfSigned(now.AddDays(-1), now.AddDays(2));
            using var leafKey = RSA.Create(2048);
            var leafRequest = new CertificateRequest("CN=synthetic-rtn-corridor", leafKey,
                HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1);
            leafRequest.CertificateExtensions.Add(new X509BasicConstraintsExtension(false, false, 0, true));
            leafRequest.CertificateExtensions.Add(new X509KeyUsageExtension(X509KeyUsageFlags.DigitalSignature, true));
            leafRequest.CertificateExtensions.Add(new X509EnhancedKeyUsageExtension(
                new OidCollection { new Oid("1.3.6.1.5.5.7.3.2") }, true));
            var san = new SubjectAlternativeNameBuilder();
            san.AddDnsName("FIRNZAJJ" + RtnCorridorSignature.CorridorDnsSuffix);
            leafRequest.CertificateExtensions.Add(san.Build());
            using var issued = leafRequest.Create(ca, now.AddHours(-1), now.AddDays(1), RandomNumberGenerator.GetBytes(16));
            using var leaf = issued.CopyWithPrivateKey(leafKey);
            var verifier = new RtnCorridorSignatureVerifier(Microsoft.Extensions.Options.Options.Create(
                new RtnCorridorTrustOptions { CaCertificatePem = ca.ExportCertificatePem() }));
            var transfer = Transfer("INS-SIGNED-SYNTHETIC");
            transfer.ToRecipientCode = "FIRNZAJJ";
            var transfers = new StubTreasuryTransfers(transfer);
            var postings = new StubLedgerPostings();
            var sut = Build(transfers, new RecordingAudit(), out var proxy, out var escrow, postings);
            sut.HttpContext.RequestServices = new ServiceCollection()
                .AddSingleton<IRtnCorridorSignatureVerifier>(verifier).BuildServiceProvider();
            var request = new SyntheticRtnEvidence
            {
                RtnClass = "CREDIT_EVIDENCE", InstructionId = transfer.TransferId,
                BankCode = "FIRNZAJJ", CorrelationId = "synthetic-signed-evidence"
            };
            var bytes = System.Text.Json.JsonSerializer.SerializeToUtf8Bytes(request);
            var ts = now.ToUnixTimeSeconds();
            sut.Request.Headers[RtnCorridorSignature.CertificateHeader] = Convert.ToBase64String(leaf.Export(X509ContentType.Cert));
            sut.Request.Headers[RtnCorridorSignature.TimestampHeader] = ts.ToString(System.Globalization.CultureInfo.InvariantCulture);
            sut.Request.Headers[RtnCorridorSignature.SignatureHeader] = RtnCorridorSignature.Sign(leaf, ts, bytes);
            using var body = new System.IO.MemoryStream(changeBody ? bytes.Concat(new byte[] { 32 }).ToArray() : bytes);
            body.Position = body.Length;
            sut.Request.Body = body;

            var result = await sut.RtnEvidence(request);

            if (changeBody)
            {
                Assert.Equal(401, Assert.IsType<ObjectResult>(result).StatusCode);
                AssertNoRtnMutation(transfers, postings, proxy, escrow);
            }
            else
            {
                Assert.IsType<OkObjectResult>(result);
                Assert.Equal(TransferStatus.Completed, transfers.LastStatus);
                Assert.Equal(transfer.TransferId, postings.SettledFor);
            }
        }

        [Theory]
        [InlineData("CREDIT_EVIDENCE", true)]
        [InlineData("CREDIT_EVIDENCE", false)]
        [InlineData("POSTING_ACCEPTED", true)]
        [InlineData("POSTING_ACCEPTED", false)]
        [InlineData("REJECTION", true)]
        [InlineData("REJECTION", false)]
        public async Task RtnRegistration_BindsIssuerToInstructionBankRole(string rtnClass, bool correctInstitution)
        {
            var transfer = Transfer("INS-BANK-ROLE");
            transfer.Method = "RTN";
            var expectedBank = correctInstitution ? "FNB" : "OTHER";
            transfer.Provider = rtnClass == "CREDIT_EVIDENCE" ? "ORIGIN-BANK" : expectedBank;
            transfer.ToRecipientCode = rtnClass == "CREDIT_EVIDENCE" ? expectedBank : "BENEFICIARY-BANK";
            var transfers = new StubTreasuryTransfers(transfer);
            var postings = new StubLedgerPostings();
            var sut = Build(transfers, new RecordingAudit(), out var proxy, out var escrow, postings);

            var result = await sut.RtnEvidence(new SyntheticRtnEvidence
            {
                RtnClass = rtnClass, InstructionId = transfer.TransferId, BankId = "member-node-identifier"
            });

            if (correctInstitution)
                Assert.IsType<OkObjectResult>(result);
            else
            {
                Assert.Equal(409, Assert.IsType<ObjectResult>(result).StatusCode);
                AssertNoRtnMutation(transfers, postings, proxy, escrow);
            }
        }

        [Fact]
        public async Task StorageFailure_IsReportedAsServerFailure_NotUnknownTransfer()
        {
            var transfers = new StubTreasuryTransfers { FailLookup = true };
            var postings = new StubLedgerPostings();
            var audit = new RecordingAudit();
            var sut = Build(transfers, audit, out var proxy, out var escrow, postings);

            var result = Assert.IsType<ObjectResult>(await sut.RtnEvidence(new SyntheticRtnEvidence
            {
                RtnClass = "CREDIT_EVIDENCE", InstructionId = "INS-STORAGE-OUTAGE"
            }));

            Assert.Equal(500, result.StatusCode);
            Assert.Contains("SettlementCallback_RtnProcessingFailed", audit.Actions);
            AssertNoRtnMutation(transfers, postings, proxy, escrow);
        }

        [Fact]
        public async Task CreditEvidence_PayrollWithoutEscrowPosting_IsNotCompleted()
        {
            var transfers = new StubTreasuryTransfers(Transfer("INS-PAY1"));
            var audit = new RecordingAudit();
            var sut = Build(transfers, audit, out _, out var escrow);
            escrow.ConfirmResult = false;
            var result = await sut.RtnEvidence(new SyntheticRtnEvidence
            {
                RtnClass = "RTN_CREDIT_EVIDENCE",
                InstructionId = "INS-PAY1",
                KoreId = "KORE-PAYROLL-2026-12-EMP-001",
                Uetr = "UETR-PAY1"
            });
            var conflict = Assert.IsType<ConflictObjectResult>(result);
            Assert.Null(transfers.LastUpdatedId);
            var payload = System.Text.Json.JsonSerializer.Serialize(conflict.Value);
            Assert.Contains("ESCROW_POSTING_REQUIRED", payload);
        }

        [Fact]
        public async Task CreditEvidence_PayrollWithEscrowPosting_Completes()
        {
            var transfers = new StubTreasuryTransfers(Transfer("INS-PAY2"));
            var audit = new RecordingAudit();
            var sut = Build(transfers, audit, out _, out var escrow);
            var result = await sut.RtnEvidence(new SyntheticRtnEvidence
            {
                RtnClass = "RTN_CREDIT_EVIDENCE",
                InstructionId = "INS-PAY2",
                KoreId = "KORE-PAYROLL-2026-12-EMP-002",
                Uetr = "UETR-PAY2"
            });
            Assert.IsType<OkObjectResult>(result);
            Assert.Equal(TransferStatus.Completed, transfers.LastStatus);
            Assert.Single(escrow.ConfirmedUetrs);
        }

        [Fact]
        public async Task CreditEvidence_CompletesMatchedTransfer()
        {
            var transfers = new StubTreasuryTransfers(Transfer("INS-1"));
            var audit = new RecordingAudit();
            var sut = Build(transfers, audit, out var proxy, out _, corridorBank: "FNB");
            var result = await sut.RtnEvidence(new SyntheticRtnEvidence
            {
                RtnClass = "RTN_CREDIT_EVIDENCE",
                InstructionId = "INS-1",
                BankCode = "FNB",
                Uetr = "UETR-1",
                UpstreamDigest = "sha256:abc",
                CorrelationId = "cid-1"
            });
            var ok = Assert.IsType<OkObjectResult>(result);
            Assert.Equal("INS-1", transfers.LastUpdatedId);
            Assert.Equal(TransferStatus.Completed, transfers.LastStatus);
            Assert.Contains(audit.Actions, a => a == "SettlementCallback_RtnEvidence");
            Assert.Single(proxy.Sent);
        }
        [Fact]
        public async Task Rejection_FailsMatchedTransfer()
        {
            var transfers = new StubTreasuryTransfers(Transfer("INS-2"));
            var audit = new RecordingAudit();
            var sut = Build(transfers, audit, out _, out _);
            var result = await sut.RtnEvidence(new SyntheticRtnEvidence
            {
                RtnClass = "REJECTION",
                InstructionId = "INS-2",
                ErrorMessage = "pacs.002 RJCT"
            });
            Assert.IsType<OkObjectResult>(result);
            Assert.Equal(TransferStatus.Failed, transfers.LastStatus);
            Assert.Equal("pacs.002 RJCT", transfers.LastError);
        }
        [Fact]
        public async Task CreditEvidence_UnknownTransfer_IsNotFound_NotCompleted()
        {
            var transfers = new StubTreasuryTransfers(); // empty — nothing to match
            var audit = new RecordingAudit();
            var sut = Build(transfers, audit, out _, out _);
            var result = await sut.RtnEvidence(new SyntheticRtnEvidence
            {
                RtnClass = "CREDIT_EVIDENCE",
                InstructionId = "GHOST-1"
            });
            Assert.IsType<NotFoundObjectResult>(result);
            Assert.Null(transfers.LastUpdatedId); // never fabricated
            Assert.Contains(audit.Actions, a => a == "SettlementCallback_RtnEvidence_Unmatched");
        }
        [Fact]
        public async Task NonTerminal_UnknownTransfer_RecordedNotRejected()
        {
            var transfers = new StubTreasuryTransfers();
            var audit = new RecordingAudit();
            var sut = Build(transfers, audit, out _, out _);
            var result = await sut.RtnEvidence(new SyntheticRtnEvidence
            {
                RtnClass = "STATUS_UPDATE",
                Uetr = "UETR-GHOST"
            });
            Assert.IsType<AcceptedResult>(result);
            Assert.Contains(audit.Actions, a => a == "SettlementCallback_RtnEvidence_Unmatched");
        }
        [Fact]
        public async Task UnknownClass_IsRejected()
        {
            var transfers = new StubTreasuryTransfers(Transfer("INS-3"));
            var audit = new RecordingAudit();
            var sut = Build(transfers, audit, out _, out _);
            var result = await sut.RtnEvidence(new SyntheticRtnEvidence
            {
                RtnClass = "FABRICATED_DELIVERY",
                InstructionId = "INS-3"
            });
            Assert.IsType<BadRequestObjectResult>(result);
            Assert.Null(transfers.LastUpdatedId);
        }
        [Fact]
        public async Task PostingAccepted_MatchedTransfer_RecordsAck_DoesNotMutateStatus()
        {
            var transfers = new StubTreasuryTransfers(Transfer("INS-PA"));
            var audit = new RecordingAudit();
            var sut = Build(transfers, audit, out _, out _);
            var result = await sut.RtnEvidence(new SyntheticRtnEvidence
            {
                RtnClass = "POSTING_ACCEPTED",
                InstructionId = "INS-PA",
                NodeId = "node-sz-01",
                ProviderReference = "ACC-REF-1",
                Uetr = "UETR-PA"
            });
            Assert.IsType<OkObjectResult>(result);
            // Early authority evidence: anchored + audited, but never terminal.
            Assert.Equal("INS-PA", transfers.PostingAcceptanceRecordedFor);
            Assert.Null(transfers.LastStatus); // no status mutation
            Assert.Contains(audit.Actions, a => a == "SettlementCallback_RtnEvidence");
        }
        [Fact]
        public async Task PostingAccepted_UnknownTransfer_RecordedNotRejected()
        {
            var transfers = new StubTreasuryTransfers();
            var audit = new RecordingAudit();
            var sut = Build(transfers, audit, out _, out _);
            var result = await sut.RtnEvidence(new SyntheticRtnEvidence
            {
                RtnClass = "POSTING_ACCEPTED",
                Uetr = "UETR-GHOST"
            });
            Assert.IsType<AcceptedResult>(result);
            Assert.Null(transfers.PostingAcceptanceRecordedFor);
            Assert.Contains(audit.Actions, a => a == "SettlementCallback_RtnEvidence_Unmatched");
        }
        [Fact]
        public async Task EarlyAck_MatchedTransfer_RecordsAck_DoesNotMutateStatus_CarriesBankId()
        {
            var transfers = new StubTreasuryTransfers(Transfer("INS-EA"));
            var audit = new RecordingAudit();
            var sut = Build(transfers, audit, out _, out _, corridorBank: "FNB");
            var result = await sut.RtnEvidence(new SyntheticRtnEvidence
            {
                RtnClass = "EARLY_ACK",
                InstructionId = "INS-EA",
                BankId = "FNB",
                BankCode = "FNB",
                NodeId = "agent-fnb",
                Uetr = "UETR-EA",
                UpstreamDigest = "sha256:def",
                CorrelationId = "cid-ea"
            });
            Assert.IsType<OkObjectResult>(result);
            Assert.Equal("INS-EA", transfers.PostingAcceptanceRecordedFor);
            Assert.Equal("FNB", transfers.LastBankId);
            Assert.Null(transfers.LastStatus); // never terminal — not finality
            Assert.Contains(audit.Actions, a => a == "SettlementCallback_RtnEvidence");
        }
        [Fact]
        public async Task EarlyAck_TriggersAutoRelease_AgainstUetr()
        {
            var transfers = new StubTreasuryTransfers(Transfer("INS-EA2"));
            var audit = new RecordingAudit();
            var sut = Build(transfers, audit, out _, out var escrow, corridorBank: "FNB");
            escrow.ReleaseResult = true;
            var result = await sut.RtnEvidence(new SyntheticRtnEvidence
            {
                RtnClass = "RTN_EARLY_ACK",
                InstructionId = "INS-EA2",
                BankId = "FNB",
                NodeId = "agent-fnb",
                Uetr = "UETR-EA2",
                UpstreamDigest = "sha256:abc"
            });
            var ok = Assert.IsType<OkObjectResult>(result);
            Assert.Single(escrow.ReleaseAttempts);
            Assert.Equal("UETR-EA2", escrow.ReleaseAttempts[0]);
            // The response surfaces the release outcome — released, never
            // silently assumed.
            var payload = System.Text.Json.JsonSerializer.Serialize(ok.Value);
            Assert.Contains("\"released\":true", payload);
        }
        [Fact]
        public async Task EarlyAck_ReleaseRefused_StillRecordsAck_AndReportsRefusal()
        {
            var transfers = new StubTreasuryTransfers(Transfer("INS-EA3"));
            var audit = new RecordingAudit();
            var sut = Build(transfers, audit, out _, out var escrow);
            escrow.ReleaseResult = false;
            var result = await sut.RtnEvidence(new SyntheticRtnEvidence
            {
                RtnClass = "EARLY_ACK",
                InstructionId = "INS-EA3",
                Uetr = "UETR-EA3"
            });
            var ok = Assert.IsType<OkObjectResult>(result);
            Assert.Equal("INS-EA3", transfers.PostingAcceptanceRecordedFor);
            Assert.Single(escrow.ReleaseAttempts);
            var payload = System.Text.Json.JsonSerializer.Serialize(ok.Value);
            Assert.Contains("\"released\":false", payload);
        }
        [Fact]
        public async Task CreditEvidence_DoesNotTriggerAutoRelease()
        {
            var transfers = new StubTreasuryTransfers(Transfer("INS-NR"));
            var audit = new RecordingAudit();
            var sut = Build(transfers, audit, out _, out var escrow);
            await sut.RtnEvidence(new SyntheticRtnEvidence
            {
                RtnClass = "CREDIT_EVIDENCE",
                InstructionId = "INS-NR",
                Uetr = "UETR-NR"
            });
            Assert.Empty(escrow.ReleaseAttempts);
        }
        [Fact]
        public async Task EarlyAck_UnknownTransfer_RecordedNotRejected()
        {
            var transfers = new StubTreasuryTransfers();
            var audit = new RecordingAudit();
            var sut = Build(transfers, audit, out _, out _);
            var result = await sut.RtnEvidence(new SyntheticRtnEvidence
            {
                RtnClass = "RTN_EARLY_ACK",
                Uetr = "UETR-GHOST"
            });
            Assert.IsType<AcceptedResult>(result);
            Assert.Null(transfers.PostingAcceptanceRecordedFor);
            Assert.Contains(audit.Actions, a => a == "SettlementCallback_RtnEvidence_Unmatched");
        }
        [Fact]
        public async Task CreditEvidence_AnchorsBeneficiaryCredit_SeparatelyFromAcceptance()
        {
            var transfers = new StubTreasuryTransfers(Transfer("INS-BC"));
            var audit = new RecordingAudit();
            var sut = Build(transfers, audit, out _, out _);
            var result = await sut.RtnEvidence(new SyntheticRtnEvidence
            {
                RtnClass = "CREDIT_EVIDENCE",
                InstructionId = "INS-BC",
                ProviderReference = "MT910-REF",
                Uetr = "UETR-BC"
            });
            Assert.IsType<OkObjectResult>(result);
            Assert.Equal(TransferStatus.Completed, transfers.LastStatus);
            Assert.Equal("INS-BC", transfers.BeneficiaryCreditRecordedFor);
        }
        [Fact]
        public async Task NonTerminal_MatchedTransfer_DoesNotMutateStatus()
        {
            var transfers = new StubTreasuryTransfers(Transfer("INS-4"));
            var audit = new RecordingAudit();
            var sut = Build(transfers, audit, out _, out _);
            var result = await sut.RtnEvidence(new SyntheticRtnEvidence
            {
                RtnClass = "DEBIT_ADVICE",
                InstructionId = "INS-4"
            });
            Assert.IsType<OkObjectResult>(result);
            Assert.Null(transfers.LastUpdatedId); // audited + broadcast only
        }
        [Fact]
        public async Task CorrelationId_EchoedInResponseHeader()
        {
            var transfers = new StubTreasuryTransfers(Transfer("INS-5"));
            var audit = new RecordingAudit();
            var sut = Build(transfers, audit, out _, out _);
            var httpContext = new Microsoft.AspNetCore.Http.DefaultHttpContext();
            sut.ControllerContext = new ControllerContext { HttpContext = httpContext };
            await sut.RtnEvidence(new SyntheticRtnEvidence
            {
                RtnClass = "CREDIT_EVIDENCE",
                InstructionId = "INS-5",
                CorrelationId = "corr-xyz"
            });
            Assert.Equal("corr-xyz", httpContext.Response.Headers["X-Correlation-ID"].ToString());
        }
        [Fact]
        public async Task FallbackLookup_UsesKoreIdThenUetr()
        {
            var transfers = new StubTreasuryTransfers(Transfer("KORE-77"));
            var audit = new RecordingAudit();
            var sut = Build(transfers, audit, out _, out _);
            var result = await sut.RtnEvidence(new SyntheticRtnEvidence
            {
                RtnClass = "CREDIT_EVIDENCE",
                KoreId = "KORE-77"
            });
            Assert.IsType<OkObjectResult>(result);
            Assert.Equal("KORE-77", transfers.LastUpdatedId);
        }
        // ---- DEFECT-20261027: settlement ledger posting lifecycle -------------------
        [Fact]
        public async Task CreditEvidence_PostsSettlementLegs()
        {
            var transfers = new StubTreasuryTransfers(Transfer("INS-L1"));
            var audit = new RecordingAudit();
            var postings = new StubLedgerPostings();
            var sut = Build(transfers, audit, out _, out _, postings);
            var result = await sut.RtnEvidence(new SyntheticRtnEvidence
            {
                RtnClass = "CREDIT_EVIDENCE",
                InstructionId = "INS-L1",
                Uetr = "UETR-L1",
                KoreId = "KORE-L1",
                ProviderReference = "MT910-REF",
                UpstreamDigest = "sha256:settle"
            });
            Assert.IsType<OkObjectResult>(result);
            Assert.Equal("INS-L1", postings.SettledFor);
            Assert.Null(postings.ReversedFor);
        }
        [Fact]
        public async Task Rejection_PostsReversalLegs()
        {
            var transfers = new StubTreasuryTransfers(Transfer("INS-L2"));
            var audit = new RecordingAudit();
            var postings = new StubLedgerPostings();
            var sut = Build(transfers, audit, out _, out _, postings);
            var result = await sut.RtnEvidence(new SyntheticRtnEvidence
            {
                RtnClass = "REJECTION",
                InstructionId = "INS-L2",
                ErrorMessage = "pacs.002 RJCT"
            });
            Assert.IsType<OkObjectResult>(result);
            Assert.Equal("INS-L2", postings.ReversedFor);
            Assert.True(postings.LastRejected);
            Assert.Null(postings.SettledFor);
        }
        [Fact]
        public async Task PostingAccepted_TransitionsLedgerFinalityAcknowledged()
        {
            var transfers = new StubTreasuryTransfers(Transfer("INS-L3"));
            var audit = new RecordingAudit();
            var postings = new StubLedgerPostings();
            var sut = Build(transfers, audit, out _, out _, postings, corridorBank: "FNB");
            var result = await sut.RtnEvidence(new SyntheticRtnEvidence
            {
                RtnClass = "POSTING_ACCEPTED",
                InstructionId = "INS-L3",
                KoreId = "KORE-L3",
                NodeId = "node-1",
                BankId = "FNB"
            });
            Assert.IsType<OkObjectResult>(result);
            Assert.Equal("INS-L3", postings.AcceptedFor);
        }
        [Fact]
        public async Task CreditEvidence_PostingFailure_IsFailSoft_AndSurfaced()
        {
            var transfers = new StubTreasuryTransfers(Transfer("INS-L4"));
            var audit = new RecordingAudit();
            var postings = new StubLedgerPostings { ThrowOnSettle = true };
            var sut = Build(transfers, audit, out _, out _, postings);
            var result = await sut.RtnEvidence(new SyntheticRtnEvidence
            {
                RtnClass = "CREDIT_EVIDENCE",
                InstructionId = "INS-L4"
            });
            // Evidence is bank truth — the anchor + completion stand even when the
            // ledger posting throws; the failure is surfaced, never swallowed.
            var ok = Assert.IsType<OkObjectResult>(result);
            Assert.Equal(TransferStatus.Completed, transfers.LastStatus);
            var payload = System.Text.Json.JsonSerializer.Serialize(ok.Value);
            Assert.Contains("\"ledgerPostingError\":\"LEDGER_POSTING_FAILED\"", payload);
            Assert.Contains("SettlementCallback_RtnLedgerPostingFailed", audit.Actions);
        }
        [Fact]
        public async Task RegisterRtnTransfer_CreatesAndReplaysIdempotently()
        {
            var transfers = new StubTreasuryTransfers();
            var audit = new RecordingAudit();
            var sut = Build(transfers, audit, out _, out _);
            var request = new RtnTransferRegistrationRequest
            {
                InstructionId = "NCD-ABSA-SB-BWMAIDEN-ZAR10001-001",
                Uetr = "xng-mx02dmh8-727900bc",
                BankCode = "ABSAZAJJ",
                CounterpartyBankCode = "SBZAZAJJ",
                Amount = 10001m,
                Currency = "ZAR",
                CorrelationId = "cid-reg"
            };
            var first = await sut.RegisterRtnTransfer(request);
            var ok = Assert.IsType<OkObjectResult>(first);
            Assert.Single(transfers.Registered);
            Assert.Equal("RTN_BANK_CROSSING", transfers.Registered[0].TransferType);
            Assert.Equal("DISPATCHED", transfers.Registered[0].MovementStatus);
            var second = await sut.RegisterRtnTransfer(request);
            Assert.IsType<OkObjectResult>(second);
            Assert.Single(transfers.Registered); // replay did not duplicate
            Assert.Contains(audit.Actions, a => a == "SettlementCallback_RtnTransferRegistered");
        }
        [Fact]
        public async Task RegisterRtnTransfer_RejectsMissingInstructionId()
        {
            var transfers = new StubTreasuryTransfers();
            var sut = Build(transfers, new RecordingAudit(), out _, out _);
            var result = await sut.RegisterRtnTransfer(new RtnTransferRegistrationRequest
            {
                Amount = 100m, Currency = "ZAR"
            });
            Assert.IsType<BadRequestObjectResult>(result);
            Assert.Empty(transfers.Registered);
        }
        [Fact]
        public async Task CreditEvidence_ResolvesByUetr_WhenIdsDoNotMatch()
        {
            var known = Transfer("INS-OTHER");
            known.Uetr = "UETR-99";
            var transfers = new StubTreasuryTransfers(known);
            var audit = new RecordingAudit();
            var sut = Build(transfers, audit, out var proxy, out _);
            var result = await sut.RtnEvidence(new SyntheticRtnEvidence
            {
                RtnClass = "CREDIT_EVIDENCE",
                InstructionId = "UNKNOWN-INS",
                KoreId = "UNKNOWN-KORE",
                Uetr = "uetr-99", // case-insensitive UETR fallback
                CorrelationId = "cid-uetr"
            });
            Assert.IsType<OkObjectResult>(result);
            Assert.Equal("INS-OTHER", transfers.LastUpdatedId);
            Assert.Equal(TransferStatus.Completed, transfers.LastStatus);
        }
        // ---- stubs ---------------------------------------------------------------
        private sealed class StubTreasuryTransfers : ITreasuryTransferService
        {
            private readonly Dictionary<string, TreasuryTransfer> _byId;
            public StubTreasuryTransfers(params TreasuryTransfer[] transfers)
                => _byId = transfers.ToDictionary(t => t.TransferId);
            public string? LastUpdatedId { get; private set; }
            public string? LastStatus { get; private set; }
            public string? LastError { get; private set; }
            public bool FailLookup { get; set; }
            public Task<TreasuryTransfer?> GetTransferAsync(string transferId)
                => FailLookup ? throw new InvalidOperationException("synthetic storage outage")
                    : Task.FromResult(_byId.TryGetValue(transferId, out var t) ? t : null);
            public Task<TreasuryTransfer?> GetTransferByUetrAsync(string uetr, CancellationToken ct = default)
                => Task.FromResult(_byId.Values.FirstOrDefault(
                    t => string.Equals(t.Uetr, uetr, StringComparison.OrdinalIgnoreCase)));
            public readonly List<TreasuryTransfer> Registered = new();
            public Task<TreasuryTransfer> RegisterRtnTransferAsync(TreasuryTransfer transfer, CancellationToken ct = default)
            {
                if (_byId.TryGetValue(transfer.TransferId, out var existing))
                    return Task.FromResult(existing);
                _byId[transfer.TransferId] = transfer;
                Registered.Add(transfer);
                return Task.FromResult(transfer);
            }
            public Task<TreasuryTransfer> UpdateTransferStatusAsync(
                string transferId, string status, string? providerReference = null, string? errorMessage = null)
            {
                LastUpdatedId = transferId;
                LastStatus = status;
                LastError = errorMessage;
                var t = _byId[transferId];
                t.Status = status;
                t.ProviderReference = providerReference;
                t.ErrorMessage = errorMessage;
                return Task.FromResult(t);
            }
            public Task<TreasuryTransfer> CreateTransferAsync(TreasuryTransfer transfer) => throw new NotImplementedException();
            public Task<TreasuryTransfer> CreateBankTransferAsync(TreasuryTransfer transfer, string idempotencyKey) => throw new NotImplementedException();
            public Task<IReadOnlyList<TreasuryTransfer>> ClaimPendingTransfersAsync(int batchSize, TimeSpan leaseTimeout, CancellationToken ct = default) => throw new NotImplementedException();
            public Task<TreasuryTransfer> MarkDispatchedAsync(string transferId, string uetr, CancellationToken ct = default) => throw new NotImplementedException();
            public Task<TreasuryTransfer> RecordBankDispatchAsync(string transferId, string uetr, string? providerReference, string provider, string rail, CancellationToken ct = default) => throw new NotImplementedException();
            public Task<TreasuryTransfer> MarkDispatchUnknownAsync(string transferId, CancellationToken ct = default) => throw new NotImplementedException();
            public Task<bool> TryBeginBankDispatchAsync(string transferId, CancellationToken ct = default) => throw new NotImplementedException();
            public Task<TreasuryTransfer> MarkPendingApprovalAsync(string transferId, string approvalReference, CancellationToken ct = default) => throw new NotImplementedException();
            public Task<TreasuryTransfer> RecordDispatchFailureAsync(string transferId, string errorDetail, int maxAttempts, TimeSpan leaseTimeout, CancellationToken ct = default) => throw new NotImplementedException();
            public Task<int> GetPendingBacklogCountAsync(CancellationToken ct = default) => throw new NotImplementedException();
            public Task<DateTime?> GetOldestPendingTransferCreatedAtAsync(CancellationToken ct = default) => throw new NotImplementedException();
            public Task<IReadOnlyList<TreasuryTransfer>> GetDispatchedForReconciliationAsync(int batchSize, TimeSpan olderThan, CancellationToken ct = default) => throw new NotImplementedException();
            public Task<TreasuryTransfer> MarkSettledAsync(string transferId, string? providerStatus, CancellationToken ct = default) => throw new NotImplementedException();
            public Task<TreasuryTransfer> MarkSettlementFailedAsync(string transferId, string reason, CancellationToken ct = default) => throw new NotImplementedException();
            public Task RecordPostingAcceptanceAsync(string transferId, string? koreId, string? uetr, string? nodeId, string? acceptanceReference, string? upstreamDigest, string? bankId = null, CancellationToken ct = default)
            {
                PostingAcceptanceRecordedFor = transferId;
                LastBankId = bankId;
                return Task.CompletedTask;
            }
            public Task RecordBeneficiaryCreditAsync(string transferId, string? koreId, string? uetr, string? bankReference, string? upstreamDigest, CancellationToken ct = default)
            {
                BeneficiaryCreditRecordedFor = transferId;
                BeneficiaryCreditRecords++;
                return Task.CompletedTask;
            }
            public string? PostingAcceptanceRecordedFor { get; private set; }
            public string? LastBankId { get; private set; }
            public string? BeneficiaryCreditRecordedFor { get; private set; }
            public int BeneficiaryCreditRecords { get; private set; }
            public Task<TruthGuardConflictSweep> SweepTruthGuardConflictsAsync(
                Microsoft.Extensions.Configuration.IConfiguration configuration,
                int batchSize = 200, CancellationToken ct = default) => throw new NotImplementedException();
        }
        private sealed class StubEscrowSettlement : IEscrowSettlementService
        {
            public List<string> ConfirmedUetrs { get; } = new();
            public bool ConfirmResult { get; set; } = true;
            public Task<bool> ConfirmBeneficiaryCreditAsync(string uetr, string? bankReference, string? upstreamDigest, CancellationToken ct = default)
            {
                ConfirmedUetrs.Add(uetr);
                return Task.FromResult(ConfirmResult);
            }
            public List<string> ReleaseAttempts { get; } = new();
            public bool ReleaseResult { get; set; }
            public Task<global::KoreNet.API.Models.EarlyAckReleaseResult> ReleaseOnEarlyAckAsync(
                string uetr, global::KoreNet.API.Models.PostingAcceptanceAck ack, CancellationToken ct = default)
            {
                ReleaseAttempts.Add(uetr);
                return Task.FromResult(new global::KoreNet.API.Models.EarlyAckReleaseResult
                {
                    EscrowId = "ESC-" + uetr,
                    Released = ReleaseResult,
                    Reason = ReleaseResult ? "released on verified early ACK" : "gate refused"
                });
            }
            public Task<global::KoreNet.API.Models.EscrowSettlementResult> InitiateEscrowSettlementAsync(global::KoreNet.API.Models.EscrowSettlementRequest request, CancellationToken ct = default) => throw new NotImplementedException();
            public Task<global::KoreNet.API.Models.BankCreditConfirmation> MonitorBankCreditConfirmationAsync(string uetr, int timeoutMinutes = 120, CancellationToken ct = default) => throw new NotImplementedException();
            public Task<global::KoreNet.API.Models.MultisigReleaseRequest> ExecuteMultisigReleaseAsync(string escrowId, global::KoreNet.API.Models.PostingAcceptanceAck postingAcceptance, CancellationToken ct = default) => throw new NotImplementedException();
            public Task<global::KoreNet.API.Models.BankLegDispatchResult> DispatchBankLegAsync(string escrowId, CancellationToken ct = default, bool confirmNotDuplicate = false) => throw new NotImplementedException();
            public Task<global::KoreNet.API.Models.ClientPortalUpdate> UpdateClientPortalAsync(string escrowId, bool fundsVisible, bool spendable, CancellationToken ct = default) => throw new NotImplementedException();
            public Task<global::KoreNet.API.Models.EscrowRollbackResult> ExecuteRollbackAsync(global::KoreNet.API.Models.EscrowRollbackRequest request, CancellationToken ct = default) => throw new NotImplementedException();
            public Task<global::KoreNet.API.Models.SignOffResult> ExecuteSignOffAsync(global::KoreNet.API.Models.SignOffRequest request, CancellationToken ct = default) => throw new NotImplementedException();
            public Task<global::KoreNet.API.Models.OwnerBulkReleaseResult> ExecuteOwnerReleaseAllAsync(DateTime? asOf, string? signerDisplayName, CancellationToken ct = default) => throw new NotImplementedException();
            public Task<global::KoreNet.API.Models.EscrowSettlementResult?> GetSettlementStatusAsync(string escrowId, CancellationToken ct = default) => throw new NotImplementedException();
        }
        private sealed class RecordingAudit : IAuditTrail
        {
            public List<string> Actions { get; } = new();
            public Task LogAsync(string action, object data) { Actions.Add(action); return Task.CompletedTask; }
            public Task LogAsync(AuditEntry entry) => Task.CompletedTask;
            public Task LogSecurityEventAsync(string eventType, string userId, object details) => Task.CompletedTask;
            public Task LogVaultOperationAsync(string vaultId, string operation, object details) => Task.CompletedTask;
            public Task LogComplianceEventAsync(string complianceType, object data) => Task.CompletedTask;
        }
        private sealed class RecordingClientProxy : IClientProxy
        {
            public List<string> Sent { get; } = new();
            public Task SendCoreAsync(string method, object?[] args, CancellationToken cancellationToken = default)
            {
                Sent.Add(method);
                return Task.CompletedTask;
            }
        }
        private sealed class StubHubClients : IHubClients
        {
            private readonly IClientProxy _proxy;
            public StubHubClients(IClientProxy proxy) => _proxy = proxy;
            public IClientProxy All => _proxy;
            public IClientProxy AllExcept(IReadOnlyList<string> excludedConnectionIds) => _proxy;
            public IClientProxy Client(string connectionId) => _proxy;
            public IClientProxy Clients(IReadOnlyList<string> connectionIds) => _proxy;
            public IClientProxy Group(string groupName) => _proxy;
            public IClientProxy GroupExcept(string groupName, IReadOnlyList<string> excludedConnectionIds) => _proxy;
            public IClientProxy Groups(IReadOnlyList<string> groupNames) => _proxy;
            public IClientProxy User(string userId) => _proxy;
            public IClientProxy Users(IReadOnlyList<string> userIds) => _proxy;
        }
        private sealed class StubHubContext : IHubContext<UnifiedChatHub>
        {
            public StubHubContext(IClientProxy proxy)
            {
                Clients = new StubHubClients(proxy);
                Groups = new StubGroupManager();
                UserProvider = null!;
            }
            public IHubClients Clients { get; }
            public IGroupManager Groups { get; }
            public IUserIdProvider UserProvider { get; }
        }
        private sealed class StubGroupManager : IGroupManager
        {
            public Task AddToGroupAsync(string connectionId, string groupName, CancellationToken cancellationToken = default) => Task.CompletedTask;
            public Task RemoveFromGroupAsync(string connectionId, string groupName, CancellationToken cancellationToken = default) => Task.CompletedTask;
        }
        private sealed class StubLick : IUniversalLickService
        {
            public Task<LickSignatureResult> GenerateLickSignatureAsync(string payload, string signerId, CancellationToken ct = default) => throw new NotImplementedException();
            public Task<LickValidationResult> ValidateLickSignatureAsync(string payload, string signature, string signerId, CancellationToken ct = default) => throw new NotImplementedException();
            public Task<LickKeyRotationResult> RotateLickKeysAsync(string keyDomain, CancellationToken ct = default) => throw new NotImplementedException();
            public Task<MultiSigValidationResult> ValidateMultiSignatureAsync(List<LickSignature> signatures, int threshold, CancellationToken ct = default) => throw new NotImplementedException();
            public Task<MultiSigValidationResult> ValidateEscrowReleaseSignaturesAsync(string escrowId, List<LickSignature> signatures, int threshold, CancellationToken ct = default) => throw new NotImplementedException();
            public Task<EscrowSignatureResult> GenerateEscrowSignatureAsync(string escrowId, string operation, string signerId, CancellationToken ct = default) => throw new NotImplementedException();
            public Task<bool> ValidateEscrowAuthenticationAsync(string escrowId, List<string> signerIds, CancellationToken ct = default) => throw new NotImplementedException();
        }
        private sealed class StubCorridorVerifier : global::KoreNet.API.Services.Rtn.IRtnCorridorSignatureVerifier
        {
            public string? Institution { get; set; } = "FNB";
            public global::KoreNet.API.Services.Rtn.RtnCorridorVerdict Verdict { get; set; }
                = global::KoreNet.API.Services.Rtn.RtnCorridorVerdict.Verified;
            public bool IncludeAttestation { get; set; } = true;
            public byte[]? LastBody { get; private set; }
            public global::KoreNet.API.Services.Rtn.RtnCorridorVerification Verify(
                Microsoft.AspNetCore.Http.IHeaderDictionary headers, byte[] body, DateTimeOffset now)
            {
                LastBody = body;
                return new(Verdict, "TEST_CORRIDOR", "stub corridor",
                    IncludeAttestation ? new RtnInstitutionalAttestation
                    {
                        AttestedInstitution = Institution,
                        Method = RtnInstitutionalAuthMethod.InstitutionMessageSignature,
                        CredentialFingerprint = "test:corridor",
                        VerifiedAt = now
                    } : null);
            }
        }
        private sealed class StubRtnFinalityProjection : IRtnFinalityProjectionService
        {
            public Task<RtnFinalityProjectionResult> EnsureTrackedAsync(RtnFinalityProjectionInput input, CancellationToken cancellationToken = default)
                => Task.FromResult(new RtnFinalityProjectionResult { EntityFound = true });
            public Task<RtnFinalityProjectionResult> ProjectInstructionAcceptedAsync(RtnFinalityProjectionInput input, CancellationToken cancellationToken = default)
                => Task.FromResult(new RtnFinalityProjectionResult { EntityFound = true });
            public Task<RtnFinalityProjectionResult> ProjectPostingAcceptanceAsync(RtnFinalityProjectionInput input, CancellationToken cancellationToken = default)
                => Task.FromResult(new RtnFinalityProjectionResult { EntityFound = true });
            public Task<RtnFinalityProjectionResult> ProjectBeneficiaryCreditAsync(RtnFinalityProjectionInput input, CancellationToken cancellationToken = default)
                => Task.FromResult(new RtnFinalityProjectionResult { EntityFound = true });
        }
        private sealed class StubLedgerPostings : ISettlementLedgerPostingService
        {
            public string? AcceptedFor { get; private set; }
            public string? SettledFor { get; private set; }
            public string? ReversedFor { get; private set; }
            public bool LastRejected { get; private set; }
            public bool ThrowOnSettle { get; set; }
            public Task<DispatchFundingResult> EnsureDispatchReservationAsync(
                TreasuryTransfer transfer, CancellationToken ct = default)
                => Task.FromResult(new DispatchFundingResult(true, true, null, "RES-STUB"));
            public Task<DispatchFundingResult> CommitDispatchFundingAsync(
                TreasuryTransfer transfer, string reservationId, bool alreadyCommitted,
                string instructionId, string uetr, string creditorBic, CancellationToken ct = default)
                => Task.FromResult(new DispatchFundingResult(true, true, null, reservationId, alreadyCommitted));
            public Task EnsureLedgerFinalityTransactionAsync(
                TreasuryTransfer transfer, string instructionId, string uetr,
                string creditorBic, string? koreId, CancellationToken ct = default)
                => Task.CompletedTask;
            public Task RecordPostingAcceptanceAsync(
                TreasuryTransfer transfer, string? koreId, string? uetr,
                string? nodeId, string? bankId, CancellationToken ct = default)
            {
                AcceptedFor = transfer.TransferId;
                return Task.CompletedTask;
            }
            public Task PostSettlementLegsAsync(
                TreasuryTransfer transfer, string? koreId, string? uetr,
                string? bankReference, string? upstreamDigest, CancellationToken ct = default)
            {
                if (ThrowOnSettle) throw new InvalidOperationException("posting store down");
                SettledFor = transfer.TransferId;
                return Task.CompletedTask;
            }
            public Task PostReversalLegsAsync(
                TreasuryTransfer transfer, string reason, bool rejected, CancellationToken ct = default)
            {
                ReversedFor = transfer.TransferId;
                LastRejected = rejected;
                return Task.CompletedTask;
            }
        }
        private sealed class StubVisibility : IUniversalVisibilityService
        {
            public Task<VisibilityDashboardData> GetSystemDashboardAsync(CancellationToken ct = default) => throw new NotImplementedException();
            public Task<EscrowVisibilityData> GetEscrowVisibilityAsync(string escrowId, CancellationToken ct = default) => throw new NotImplementedException();
            public Task<SettlementTrackingData> TrackSettlementAsync(string settlementId, CancellationToken ct = default) => throw new NotImplementedException();
            public Task<List<AlertData>> GetActiveAlertsAsync(global::Common.Fabric.Services.AlertSeverity? severity = null, CancellationToken ct = default) => throw new NotImplementedException();
            public Task<ComplianceVisibilityData> GetComplianceVisibilityAsync(CancellationToken ct = default) => throw new NotImplementedException();
            public Task<TransactionFlowData> TraceTransactionFlowAsync(string transactionId, CancellationToken ct = default) => throw new NotImplementedException();
            public Task<SystemHealthData> GetSystemHealthAsync(CancellationToken ct = default) => throw new NotImplementedException();
            public Task BroadcastOperationAsync(string operation, Dictionary<string, object> parameters) => Task.CompletedTask;
            public Task<PasaRailValidationResult> ValidatePasaRailNodeDeskAsync(string transactionId, string apoState, CancellationToken ct = default) => throw new NotImplementedException();
        }
    }
}
