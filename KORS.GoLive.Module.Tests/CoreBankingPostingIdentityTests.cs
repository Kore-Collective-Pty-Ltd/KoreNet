using Common.Fabric.Audit;
using Common.Fabric.Security;
using CoreBanking.Connectors.Module.Abstractions;
using CoreBanking.Connectors.Module.Services;
using FluentAssertions;
using Microsoft.Extensions.Logging;
using Moq;
using Xunit;

namespace KORS.GoLive.Module.Tests;

/// <summary>
/// W6-COREBANKING-ID: payment-identity binding + duplicate-execution guard at
/// the core-banking posting boundary (CoreBankingConnectorBase.ExecutePostingAsync).
/// </summary>
public class CoreBankingPostingIdentityTests
{
    private static PostingExecutionRequest NewRequest(
        string reference,
        string? paymentId = null,
        string? instructionHash = null,
        string? executionId = null,
        decimal amount = 100m) =>
        new(
            AccountId: "ACC-1",
            Amount: amount,
            Currency: "ZAR",
            PostingType: "CREDIT",
            ValueDate: new DateTime(2026, 1, 1, 0, 0, 0, DateTimeKind.Utc),
            Reference: reference,
            CounterpartyAccount: null,
            CounterpartyName: null,
            RemittanceInfo: null,
            BookingInstructionId: null,
            Uetr: null,
            AuthorizedBy: "test-operator",
            LickSignature: "deadbeef",
            LickTimestamp: DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
            PaymentId: paymentId,
            InstructionHash: instructionHash,
            ExecutionId: executionId);

    [Fact]
    public async Task IdenticalPostingWithoutIdentity_DerivesIdentity_AndSecondPostIsBlocked()
    {
        var fixture = new PostingFixture();
        var request = NewRequest($"W6-DERIVED-{Guid.NewGuid():N}");

        var first = await fixture.Connector.ExecutePostingAsync(request);
        var second = await fixture.Connector.ExecutePostingAsync(request);

        first.Success.Should().BeTrue();
        second.Success.Should().BeFalse();
        second.PostingState.Should().Be(PostingStates.REJECTED);
        second.RejectReason.Should().Be("DUPLICATE_COMPLETED");
        fixture.Connector.CoreCalls.Should().Be(1);
    }

    [Fact]
    public async Task SamePaymentId_WithDifferentInstruction_FailsClosed()
    {
        var fixture = new PostingFixture();
        var paymentId = $"PAY-W6-CONFLICT-{Guid.NewGuid():N}";

        var first = await fixture.Connector.ExecutePostingAsync(
            NewRequest($"W6-C1-{Guid.NewGuid():N}", paymentId: paymentId, amount: 100m));
        var conflict = await fixture.Connector.ExecutePostingAsync(
            NewRequest($"W6-C2-{Guid.NewGuid():N}", paymentId: paymentId, amount: 250m));

        first.Success.Should().BeTrue();
        conflict.Success.Should().BeFalse();
        conflict.RejectReason.Should().Be("PAYMENT_IDENTITY_CONFLICT");
        fixture.Connector.CoreCalls.Should().Be(1);
    }

    [Fact]
    public async Task ResolvedIdentity_IsForwardedToConnectorCore()
    {
        var fixture = new PostingFixture();
        var paymentId = $"PAY-W6-FWD-{Guid.NewGuid():N}";
        var request = NewRequest($"W6-FWD-{Guid.NewGuid():N}", paymentId: paymentId);

        var result = await fixture.Connector.ExecutePostingAsync(request);

        result.Success.Should().BeTrue();
        fixture.Connector.LastRequest.Should().NotBeNull();
        fixture.Connector.LastRequest!.PaymentId.Should().Be(paymentId);
        fixture.Connector.LastRequest.InstructionHash.Should().NotBeNullOrWhiteSpace();
        fixture.Connector.LastRequest.ExecutionId.Should().NotBeNullOrWhiteSpace();
    }

    [Fact]
    public async Task FailedPosting_AllowsRetryWithSameIdentity()
    {
        var fixture = new PostingFixture();
        fixture.Connector.NextResult = FailureResult();
        var request = NewRequest($"W6-RETRY-{Guid.NewGuid():N}");

        var failed = await fixture.Connector.ExecutePostingAsync(request);
        fixture.Connector.NextResult = SuccessResult();
        var retried = await fixture.Connector.ExecutePostingAsync(request);

        failed.Success.Should().BeFalse();
        retried.Success.Should().BeTrue();
        fixture.Connector.CoreCalls.Should().Be(2);
    }

    [Fact]
    public async Task MissingLickSignature_StillRejectedBeforeIdentityChecks()
    {
        var fixture = new PostingFixture();
        var request = NewRequest($"W6-NOLICK-{Guid.NewGuid():N}") with { LickSignature = null };

        var result = await fixture.Connector.ExecutePostingAsync(request);

        result.Success.Should().BeFalse();
        result.RejectReason.Should().Be("MISSING_LICK_SIGNATURE");
        fixture.Connector.CoreCalls.Should().Be(0);
    }

    [Fact]
    public void InstructionHash_IsDeterministicAndBindsPayload()
    {
        var request = NewRequest("W6-HASH", paymentId: "PAY-1");
        var hash1 = CoreBankingTruthGuards.ComputeInstructionHash(request);
        var hash2 = CoreBankingTruthGuards.ComputeInstructionHash(request);
        var amended = CoreBankingTruthGuards.ComputeInstructionHash(request with { Amount = 999m });

        hash1.Should().Be(hash2);
        hash1.Should().NotBe(amended);
        hash1.Should().MatchRegex("^[0-9a-f]{64}$");
    }

    private static PostingExecutionResult SuccessResult() =>
        new(true, "TXN-1", PostingStates.POSTED, DateTime.UtcNow, null, null);

    private static PostingExecutionResult FailureResult() =>
        new(false, null, PostingStates.REJECTED, null, "bank declined", "BANK_DECLINED");

    private sealed class AlwaysValidSigner : ILickSigner
    {
        public string Sign(string body, long ts) => "00";
        public bool Verify(string body, long ts, string hexSignature) => true;
    }

    private sealed class PostingFixture
    {
        public Mock<IAuditTrail> Audit { get; } = new();
        public TestConnector Connector { get; }

        public PostingFixture()
        {
            Audit.Setup(a => a.LogAsync(It.IsAny<string>(), It.IsAny<object>())).Returns(Task.CompletedTask);
            Audit.Setup(a => a.LogSecurityEventAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<object>()))
                .Returns(Task.CompletedTask);
            Audit.Setup(a => a.LogAsync(It.IsAny<AuditEntry>())).Returns(Task.CompletedTask);
            Audit.Setup(a => a.LogVaultOperationAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<object>()))
                .Returns(Task.CompletedTask);
            Audit.Setup(a => a.LogComplianceEventAsync(It.IsAny<string>(), It.IsAny<object>()))
                .Returns(Task.CompletedTask);
            Connector = new TestConnector(
                Mock.Of<ILogger>(), Audit.Object, new HttpClient(), new AlwaysValidSigner());
        }
    }

    private sealed class TestConnector : CoreBankingConnectorBase
    {
        public TestConnector(ILogger logger, IAuditTrail audit, HttpClient client, ILickSigner signer)
            : base(logger, audit, signer, client) { }

        public override string ConnectorId => "W6-TEST";
        public override string SystemName => "W6 Test Core Banking";
        public int CoreCalls { get; private set; }
        public PostingExecutionRequest? LastRequest { get; private set; }
        public PostingExecutionResult NextResult { get; set; } = new(true, "TXN", PostingStates.POSTED, DateTime.UtcNow);

        protected override Task<PostingExecutionResult> ExecutePostingCoreAsync(
            PostingExecutionRequest request, CancellationToken ct)
        {
            CoreCalls++;
            LastRequest = request;
            return Task.FromResult(NextResult);
        }

        protected override Task<ConnectorHealthResult> CheckHealthCoreAsync(CancellationToken ct)
            => Task.FromResult(new ConnectorHealthResult(true, ConnectorId, SystemName, Version, DateTime.UtcNow));
        protected override Task<AccountDiscoveryResult> DiscoverAccountsCoreAsync(AccountDiscoveryRequest request, CancellationToken ct)
            => Task.FromResult(new AccountDiscoveryResult(true, new List<DiscoveredAccount>(), 0));
        protected override Task<LedgerStateResult> QueryLedgerStateCoreAsync(LedgerStateRequest request, CancellationToken ct)
            => throw new NotSupportedException();
        protected override Task<TransactionRetrievalResult> RetrieveTransactionsCoreAsync(TransactionRetrievalRequest request, CancellationToken ct)
            => throw new NotSupportedException();
        protected override Task<PostingStatusResult> QueryPostingStatusCoreAsync(PostingStatusRequest request, CancellationToken ct)
            => throw new NotSupportedException();
        protected override Task<ArtifactRetrievalResult> RetrieveArtifactsCoreAsync(ArtifactRetrievalRequest request, CancellationToken ct)
            => throw new NotSupportedException();
        protected override Task<NostroQueryResult> QueryNostroCoreAsync(NostroQueryRequest request, CancellationToken ct)
            => throw new NotSupportedException();
    }
}
