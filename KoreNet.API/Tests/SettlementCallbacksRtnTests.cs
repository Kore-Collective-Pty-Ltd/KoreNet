using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Models;
using Common.Fabric.Services;
using Fabric.Data.Data.Models;
using KoreNet.API.Controllers;
using KoreNet.API.Hubs;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.SignalR;
using Microsoft.Extensions.Logging.Abstractions;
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
            out RecordingClientProxy clientProxy)
        {
            var proxy = new RecordingClientProxy();
            clientProxy = proxy;
            return new SettlementCallbacksController(
                NullLogger<SettlementCallbacksController>.Instance,
                audit,
                transfers,
                new StubHubContext(proxy),
                new StubLick(),
                new StubVisibility());
        }

        private static TreasuryTransfer Transfer(string id, string status = TransferStatus.Dispatched)
            => new() { TransferId = id, Status = status, FromVaultId = "vault-a", ToRecipientCode = "fnb" };

        [Fact]
        public async Task CreditEvidence_CompletesMatchedTransfer()
        {
            var transfers = new StubTreasuryTransfers(Transfer("INS-1"));
            var audit = new RecordingAudit();
            var sut = Build(transfers, audit, out var proxy);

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
        public async Task Rejection_FailsMatchedTransfer()
        {
            var transfers = new StubTreasuryTransfers(Transfer("INS-2"));
            var audit = new RecordingAudit();
            var sut = Build(transfers, audit, out _);

            var result = await sut.RtnEvidence(new RtnEvidenceCallbackRequest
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
            var sut = Build(transfers, audit, out _);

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
            var sut = Build(transfers, audit, out _);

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
            var sut = Build(transfers, audit, out _);

            var result = await sut.RtnEvidence(new RtnEvidenceCallbackRequest
            {
                RtnClass = "FABRICATED_DELIVERY",
                InstructionId = "INS-3"
            });

            Assert.IsType<BadRequestObjectResult>(result);
            Assert.Null(transfers.LastUpdatedId);
        }

        [Fact]
        public async Task NonTerminal_MatchedTransfer_DoesNotMutateStatus()
        {
            var transfers = new StubTreasuryTransfers(Transfer("INS-4"));
            var audit = new RecordingAudit();
            var sut = Build(transfers, audit, out _);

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
            var sut = Build(transfers, audit, out _);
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
            var sut = Build(transfers, audit, out _);

            var result = await sut.RtnEvidence(new RtnEvidenceCallbackRequest
            {
                RtnClass = "CREDIT_EVIDENCE",
                KoreId = "KORE-77"
            });

            Assert.IsType<OkObjectResult>(result);
            Assert.Equal("KORE-77", transfers.LastUpdatedId);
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
