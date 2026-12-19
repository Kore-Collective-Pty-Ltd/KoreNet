using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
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
            StubRtnFinalityProjection? projection = null,
            IServiceProvider? services = null,
            string? attestAs = null)
        {
            if (attestAs != null)
            {
                services = new ServiceCollection()
                    .AddSingleton<global::KoreNet.API.Services.Rtn.IRtnCorridorSignatureVerifier>(new AttestingVerifier(attestAs))
                    .BuildServiceProvider();
            }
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
                projection ?? new StubRtnFinalityProjection(),
                ledgerPostings ?? new StubLedgerPostings());
            sut.ControllerContext = new ControllerContext
            {
                HttpContext = new Microsoft.AspNetCore.Http.DefaultHttpContext { RequestServices = services! }
            };
            return sut;
        }

        private static (SettlementCallbacksController Sut, StubRtnFinalityProjection Projection) BuildSigned(
            StubTreasuryTransfers transfers, RecordingAudit audit, RtnEvidenceCallbackRequest request,
            System.Security.Cryptography.X509Certificates.X509Certificate2 trustedCa,
            System.Security.Cryptography.X509Certificates.X509Certificate2 signer, bool tamper = false)
        {
            var services = new Microsoft.Extensions.DependencyInjection.ServiceCollection()
                .AddSingleton<global::KoreNet.API.Services.Rtn.IRtnCorridorSignatureVerifier>(CorridorTestPki.Verifier(trustedCa))
                .BuildServiceProvider();
            var projection = new StubRtnFinalityProjection();
            var sut = Build(transfers, audit, out _, out _, projection: projection, services: services);
            var body = System.Text.Encoding.UTF8.GetBytes(System.Text.Json.JsonSerializer.Serialize(request));
            CorridorTestPki.Sign(sut.HttpContext.Request.Headers, signer, body);
            if (tamper) body[^2] ^= 0x01;
            sut.HttpContext.Request.Body = new System.IO.MemoryStream(body);
            return (sut, projection);
        }

        [Fact]
        public async Task RtnEvidence_ForgedCorridorSignature_IsRefusedBeforeAnyMutation()
        {
            using var ca = CorridorTestPki.CreateCa("KoreNet mTLS CA G3 (test)");
            using var signer = CorridorTestPki.CreateLeaf(ca, "sgbdbhb2.rtn-corridor.korenet.cloud");
            var transfers = new StubTreasuryTransfers(Transfer("INS-S1"));
            var audit = new RecordingAudit();
            var request = new RtnEvidenceCallbackRequest
            {
                RtnClass = "CREDIT_EVIDENCE", InstructionId = "INS-S1", BankCode = "SGBDBHB2", UpstreamDigest = "sha256:abc"
            };
            var (sut, projection) = BuildSigned(transfers, audit, request, ca, signer, tamper: true);

            var result = await sut.RtnEvidence(request);

            Assert.IsType<UnauthorizedObjectResult>(result);
            Assert.Null(transfers.LastUpdatedId);
            Assert.Null(transfers.BeneficiaryCreditRecordedFor);
            Assert.Null(projection.LastCredit);
            Assert.Contains("SettlementCallback_RtnSignatureRejected", audit.Actions);
        }

        [Fact]
        public async Task RtnEvidence_ValidCorridorSignature_AttestsCredit_WithEvidenceEconomicsOnly()
        {
            using var ca = CorridorTestPki.CreateCa("KoreNet mTLS CA G3 (test)");
            using var signer = CorridorTestPki.CreateLeaf(ca, "sgbdbhb2.rtn-corridor.korenet.cloud");
            var transfer = Transfer("INS-S2");
            transfer.Amount = 250m;
            transfer.Currency = "USD";
            var transfers = new StubTreasuryTransfers(transfer);
            var request = new RtnEvidenceCallbackRequest
            {
                RtnClass = "CREDIT_EVIDENCE", InstructionId = "INS-S2", BankCode = "SGBDBHB2", UpstreamDigest = "sha256:abc"
            };
            var (sut, projection) = BuildSigned(transfers, new RecordingAudit(), request, ca, signer);

            Assert.IsType<OkObjectResult>(await sut.RtnEvidence(request));

            var credit = Assert.IsType<RtnFinalityProjectionInput>(projection.LastCredit);
            Assert.Equal("SGBDBHB2", credit.Attestation!.AttestedInstitution);
            Assert.Null(credit.Amount);           // never borrowed from the instruction
            Assert.Equal(250m, credit.InstructionAmount);
        }
        private static TreasuryTransfer Transfer(string id, string status = TransferStatus.Dispatched)
            => new() { TransferId = id, Status = status, FromVaultId = "vault-a", ToRecipientCode = "fnb" };
        [Fact]
        public async Task RtnEvidence_ConflictingResolvedReferences_DoNotMutate()
        {
            var first = Transfer("INS-A");
            var second = Transfer("INS-B");
            second.Uetr = "UETR-B";
            var transfers = new StubTreasuryTransfers(first, second);
            var audit = new RecordingAudit();
            var sut = Build(transfers, audit, out _, out var escrow);
            var result = await sut.RtnEvidence(new RtnEvidenceCallbackRequest
            {
                RtnClass = "CREDIT_EVIDENCE", InstructionId = "INS-A", Uetr = "UETR-B"
            });
            Assert.IsType<ConflictObjectResult>(result);
            Assert.Null(transfers.LastUpdatedId);
            Assert.Null(transfers.BeneficiaryCreditRecordedFor);
            Assert.Empty(escrow.ReleaseAttempts);
            Assert.Contains("SettlementCallback_RtnEvidence_Conflict", audit.Actions);
        }

        [Theory]
        [InlineData("amount")]
        [InlineData("currency")]
        [InlineData("uetr")]
        public async Task RtnEvidence_ContradictoryInstructionEconomicsOrUetr_DoNotMutate(string mismatch)
        {
            var transfer = Transfer("INS-C");
            transfer.Amount = 100m;
            transfer.Currency = "ZAR";
            transfer.Uetr = "UETR-C";
            var transfers = new StubTreasuryTransfers(transfer);
            var sut = Build(transfers, new RecordingAudit(), out _, out var escrow);
            var result = await sut.RtnEvidence(new RtnEvidenceCallbackRequest
            {
                RtnClass = "EARLY_ACK", InstructionId = "INS-C",
                Amount = mismatch == "amount" ? 101m : 100m,
                Currency = mismatch == "currency" ? "USD" : "ZAR",
                Uetr = mismatch == "uetr" ? "UETR-WRONG" : "UETR-C"
            });
            Assert.IsType<ConflictObjectResult>(result);
            Assert.Null(transfers.PostingAcceptanceRecordedFor);
            Assert.Null(transfers.LastUpdatedId);
            Assert.Empty(escrow.ReleaseAttempts);
        }

        [Fact]
        public async Task CreditEvidence_CompletesMatchedTransfer()
        {
            var transfers = new StubTreasuryTransfers(Transfer("INS-1"));
            var audit = new RecordingAudit();
            var sut = Build(transfers, audit, out var proxy, out _, attestAs: "FNB");
            var result = await sut.RtnEvidence(new RtnEvidenceCallbackRequest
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
        public async Task UnattestedCredit_IsHeld_NoCompletionLedgerOrEscrow()
        {
            var transfers = new StubTreasuryTransfers(Transfer("INS-H1"));
            var audit = new RecordingAudit();
            var postings = new StubLedgerPostings();
            var sut = Build(transfers, audit, out _, out var escrow, postings);
            var result = await sut.RtnEvidence(new RtnEvidenceCallbackRequest
            {
                RtnClass = "CREDIT_EVIDENCE", InstructionId = "INS-H1", BankCode = "FNB", UpstreamDigest = "sha256:abc"
            });
            var accepted = Assert.IsType<AcceptedResult>(result);
            Assert.Null(transfers.LastUpdatedId);
            Assert.Null(transfers.BeneficiaryCreditRecordedFor);
            Assert.Null(postings.SettledFor);
            Assert.Empty(escrow.ReleaseAttempts);
            Assert.Contains("SettlementCallback_RtnTerminalEvidenceHeld", audit.Actions);
            Assert.Contains("UNATTESTED_TERMINAL_EVIDENCE", System.Text.Json.JsonSerializer.Serialize(accepted.Value));
        }
        [Fact]
        public async Task UnattestedRejection_IsHeld_NoFailureOrReversal()
        {
            var transfers = new StubTreasuryTransfers(Transfer("INS-H2"));
            var postings = new StubLedgerPostings();
            var sut = Build(transfers, new RecordingAudit(), out _, out _, postings);
            var result = await sut.RtnEvidence(new RtnEvidenceCallbackRequest
            {
                RtnClass = "REJECTION", InstructionId = "INS-H2", BankCode = "FNB", ErrorMessage = "pacs.002 RJCT"
            });
            Assert.IsType<AcceptedResult>(result);
            Assert.Null(transfers.LastUpdatedId);
            Assert.Null(postings.ReversedFor);
        }
        [Fact]
        public async Task UnattestedEarlyAck_RecordsAck_ButNeverReleasesEscrow()
        {
            var transfers = new StubTreasuryTransfers(Transfer("INS-H3"));
            var sut = Build(transfers, new RecordingAudit(), out _, out var escrow);
            escrow.ReleaseResult = true;
            var result = await sut.RtnEvidence(new RtnEvidenceCallbackRequest
            {
                RtnClass = "EARLY_ACK", InstructionId = "INS-H3", BankCode = "FNB", Uetr = "UETR-H3"
            });
            var ok = Assert.IsType<OkObjectResult>(result);
            Assert.Equal("INS-H3", transfers.PostingAcceptanceRecordedFor);
            Assert.Empty(escrow.ReleaseAttempts);
            Assert.Contains("\"released\":false", System.Text.Json.JsonSerializer.Serialize(ok.Value));
        }
        [Fact]
        public async Task CorridorSigningForAnotherBank_IsRefusedBeforeAnyMutation()
        {
            var transfers = new StubTreasuryTransfers(Transfer("INS-H4"));
            var audit = new RecordingAudit();
            var sut = Build(transfers, audit, out _, out _, attestAs: "SGBDBHB2");
            var result = await sut.RtnEvidence(new RtnEvidenceCallbackRequest
            {
                RtnClass = "CREDIT_EVIDENCE", InstructionId = "INS-H4", BankCode = "FNB", UpstreamDigest = "sha256:abc"
            });
            Assert.IsType<UnauthorizedObjectResult>(result);
            Assert.Null(transfers.LastUpdatedId);
            Assert.Null(transfers.BeneficiaryCreditRecordedFor);
            Assert.Contains("SettlementCallback_RtnSignatureRejected", audit.Actions);
        }
        [Fact]
        public async Task Rejection_FailsMatchedTransfer()
        {
            var transfers = new StubTreasuryTransfers(Transfer("INS-2"));
            var audit = new RecordingAudit();
            var sut = Build(transfers, audit, out _, out _, attestAs: "FNB");
            var result = await sut.RtnEvidence(new RtnEvidenceCallbackRequest
            {
                BankCode = "FNB",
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
            var result = await sut.RtnEvidence(new RtnEvidenceCallbackRequest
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
            var result = await sut.RtnEvidence(new RtnEvidenceCallbackRequest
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
            var result = await sut.RtnEvidence(new RtnEvidenceCallbackRequest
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
            var result = await sut.RtnEvidence(new RtnEvidenceCallbackRequest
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
            var result = await sut.RtnEvidence(new RtnEvidenceCallbackRequest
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
            var sut = Build(transfers, audit, out _, out _);
            var result = await sut.RtnEvidence(new RtnEvidenceCallbackRequest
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
            var sut = Build(transfers, audit, out _, out var escrow, attestAs: "FNB");
            escrow.ReleaseResult = true;
            var result = await sut.RtnEvidence(new RtnEvidenceCallbackRequest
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
            var sut = Build(transfers, audit, out _, out var escrow, attestAs: "FNB");
            escrow.ReleaseResult = false;
            var result = await sut.RtnEvidence(new RtnEvidenceCallbackRequest
            {
                BankCode = "FNB",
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
            await sut.RtnEvidence(new RtnEvidenceCallbackRequest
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
            var result = await sut.RtnEvidence(new RtnEvidenceCallbackRequest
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
            var sut = Build(transfers, audit, out _, out _, attestAs: "FNB");
            var result = await sut.RtnEvidence(new RtnEvidenceCallbackRequest
            {
                BankCode = "FNB",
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
            var result = await sut.RtnEvidence(new RtnEvidenceCallbackRequest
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
            await sut.RtnEvidence(new RtnEvidenceCallbackRequest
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
            var sut = Build(transfers, audit, out _, out _, attestAs: "FNB");
            var result = await sut.RtnEvidence(new RtnEvidenceCallbackRequest
            {
                BankCode = "FNB",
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
            var sut = Build(transfers, audit, out _, out _, postings, attestAs: "FNB");
            var result = await sut.RtnEvidence(new RtnEvidenceCallbackRequest
            {
                BankCode = "FNB",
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
            var sut = Build(transfers, audit, out _, out _, postings, attestAs: "FNB");
            var result = await sut.RtnEvidence(new RtnEvidenceCallbackRequest
            {
                BankCode = "FNB",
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
            var sut = Build(transfers, audit, out _, out _, postings, attestAs: "FNB");
            var result = await sut.RtnEvidence(new RtnEvidenceCallbackRequest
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
            var sut = Build(transfers, audit, out _, out _, postings, attestAs: "FNB");
            var result = await sut.RtnEvidence(new RtnEvidenceCallbackRequest
            {
                BankCode = "FNB",
                RtnClass = "CREDIT_EVIDENCE",
                InstructionId = "INS-L4"
            });
            // Evidence is bank truth — the anchor + completion stand even when the
            // ledger posting throws; the failure is surfaced, never swallowed.
            var ok = Assert.IsType<OkObjectResult>(result);
            Assert.Equal(TransferStatus.Completed, transfers.LastStatus);
            var payload = System.Text.Json.JsonSerializer.Serialize(ok.Value);
            Assert.Contains("ledgerPostingError", payload);
        }
        [Fact]
        public async Task CreditEvidence_ScopeMismatch_ConflictsAndDoesNotMutate()
        {
            var known = Transfer("INS-SCOPE");
            known.Uetr = "UETR-EXPECTED";
            known.Amount = 100m;
            known.Currency = "ZAR";
            var transfers = new StubTreasuryTransfers(known);
            var audit = new RecordingAudit();
            var sut = Build(transfers, audit, out _, out _);
            var result = await sut.RtnEvidence(new RtnEvidenceCallbackRequest
            {
                RtnClass = "CREDIT_EVIDENCE",
                InstructionId = "INS-SCOPE",
                Uetr = "UETR-WRONG",
                Amount = 101m,
                Currency = "USD"
            });
            Assert.IsType<ConflictObjectResult>(result);
            Assert.Null(transfers.LastUpdatedId);
            Assert.Contains(audit.Actions, a => a == "SettlementCallback_RtnEvidence_ScopeConflict");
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
            var sut = Build(transfers, audit, out var proxy, out _, attestAs: "FNB");
            var result = await sut.RtnEvidence(new RtnEvidenceCallbackRequest
            {
                BankCode = "FNB",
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
            public Task<TreasuryTransfer?> GetTransferAsync(string transferId)
                => Task.FromResult(_byId.TryGetValue(transferId, out var t) ? t : null);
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
                return Task.CompletedTask;
            }
            public string? PostingAcceptanceRecordedFor { get; private set; }
            public string? LastBankId { get; private set; }
            public string? BeneficiaryCreditRecordedFor { get; private set; }
            public Task<TruthGuardConflictSweep> SweepTruthGuardConflictsAsync(
                Microsoft.Extensions.Configuration.IConfiguration configuration,
                int batchSize = 200, CancellationToken ct = default)
                => Task.FromResult(new TruthGuardConflictSweep());
        }
        private sealed class StubEscrowSettlement : IEscrowSettlementService
        {
            public List<string> ConfirmedUetrs { get; } = new();
            public Task<bool> ConfirmBeneficiaryCreditAsync(string uetr, string? bankReference, string? upstreamDigest, CancellationToken ct = default)
            {
                ConfirmedUetrs.Add(uetr);
                return Task.FromResult(true);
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
            public Task<global::KoreNet.API.Models.BankLegDispatchResult> DispatchBankLegAsync(string escrowId, CancellationToken ct = default) => throw new NotImplementedException();
            public Task<global::KoreNet.API.Models.ClientPortalUpdate> UpdateClientPortalAsync(string escrowId, bool fundsVisible, bool spendable, CancellationToken ct = default) => throw new NotImplementedException();
            public Task<global::KoreNet.API.Models.EscrowRollbackResult> ExecuteRollbackAsync(global::KoreNet.API.Models.EscrowRollbackRequest request, CancellationToken ct = default) => throw new NotImplementedException();
            public Task<global::KoreNet.API.Models.SignOffResult> ExecuteSignOffAsync(global::KoreNet.API.Models.SignOffRequest request, CancellationToken ct = default) => throw new NotImplementedException();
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
        /// <summary>Test verifier that attests every request as signed by one corridor BIC.</summary>
        private sealed class AttestingVerifier : global::KoreNet.API.Services.Rtn.IRtnCorridorSignatureVerifier
        {
            private readonly string _bic;
            public AttestingVerifier(string bic) => _bic = bic;
            public global::KoreNet.API.Services.Rtn.RtnCorridorVerification Verify(
                Microsoft.AspNetCore.Http.IHeaderDictionary headers, byte[] body, DateTimeOffset now) =>
                new(global::KoreNet.API.Services.Rtn.RtnCorridorVerdict.Verified, "CORRIDOR_SIGNATURE_VERIFIED", "test",
                    new RtnInstitutionalAttestation
                    {
                        AttestedInstitution = _bic,
                        Method = RtnInstitutionalAuthMethod.InstitutionMessageSignature,
                        CredentialFingerprint = "SHA256:TEST",
                        VerifiedAt = now
                    });
        }

        private sealed class StubRtnFinalityProjection : IRtnFinalityProjectionService
        {
            public RtnFinalityProjectionInput? LastCredit { get; private set; }
            public Task<RtnFinalityProjectionResult> EnsureTrackedAsync(RtnFinalityProjectionInput input, CancellationToken cancellationToken = default)
                => Task.FromResult(new RtnFinalityProjectionResult { EntityFound = true });
            public Task<RtnFinalityProjectionResult> ProjectInstructionAcceptedAsync(RtnFinalityProjectionInput input, CancellationToken cancellationToken = default)
                => Task.FromResult(new RtnFinalityProjectionResult { EntityFound = true });
            public Task<RtnFinalityProjectionResult> ProjectPostingAcceptanceAsync(RtnFinalityProjectionInput input, CancellationToken cancellationToken = default)
                => Task.FromResult(new RtnFinalityProjectionResult { EntityFound = true });
            public Task<RtnFinalityProjectionResult> ProjectBeneficiaryCreditAsync(RtnFinalityProjectionInput input, CancellationToken cancellationToken = default)
            {
                LastCredit = input;
                return Task.FromResult(new RtnFinalityProjectionResult { EntityFound = true });
            }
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
