using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using KoreNet.API.Auth;
using KoreNet.API.Handlers;
using KoreNet.API.Messaging;
using KoreNet.API.Models;
using KoreNet.API.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class CryptoWithdrawalApprovalGateTests
{
    private const string ApprovalId = "11111111-2222-3333-4444-555555555555";
    private const string Vault = "vault-btc-01";
    private const string Destination = "bc1qexampledestination0000000000000000000";

    private readonly Mock<IApprovalWorkflowService> _approvals = new(MockBehavior.Strict);
    private readonly Mock<IAuditTrail> _audit = new();
    private readonly Mock<IEventPublisher> _events = new();

    private CryptoWithdrawalApprovalGate Gate() =>
        new(_approvals.Object, _audit.Object, _events.Object, NullLogger<CryptoWithdrawalApprovalGate>.Instance);

    private static CryptoWithdrawalApprovalClaim Claim(
        string? approvalId = ApprovalId,
        string asset = "BTC",
        decimal amount = 0.12345678m,
        string vault = Vault,
        string destination = Destination) =>
        new(approvalId, vault, asset, amount, destination, "TX-1");

    private static ApprovalRequest Approved(params ApprovalVote[] votes) => new()
    {
        RequestId = ApprovalId,
        PaymentId = "CWD-1",
        PaymentType = CryptoWithdrawalApprovalGate.PaymentType,
        Amount = 0.12345678m,
        Currency = "BTC",
        FromVaultId = Vault,
        ToAddress = Destination,
        InitiatedBy = "maker@korenet.cloud",
        Status = ApprovalStatus.Approved,
        RequiredApprovers = new[] { DelegatedAuthorityApprovalPolicy.CheckerRole },
        RequiredApprovalCount = 1,
        Votes = votes.Length > 0
            ? votes
            : new[] { new ApprovalVote { VoterId = "checker@korenet.cloud", Decision = VoteDecision.Approve } }
    };

    private void Returns(ApprovalRequest request) =>
        _approvals.Setup(a => a.GetApprovalRequestAsync(ApprovalId)).ReturnsAsync(request);

    private void VerifyRefusalPublished(string code)
    {
        _events.Verify(e => e.PublishAsync(
            CryptoWithdrawalApprovalGate.ErrorTopic,
            It.Is<object>(p => p.ToString()!.Contains(code)),
            It.IsAny<CancellationToken>()), Times.Once);
        _audit.Verify(a => a.LogAsync("CryptoWithdrawalApprovalDenied", It.IsAny<object>()), Times.Once);
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData("   ")]
    public async Task MissingApprovalIdIsRefusedWithoutLookup(string? approvalId)
    {
        var decision = await Gate().AuthorizeAndConsumeAsync(Claim(approvalId));

        Assert.False(decision.Authorized);
        Assert.Equal("APPROVAL_REQUIRED", decision.Code);
        _approvals.VerifyNoOtherCalls();
        VerifyRefusalPublished("APPROVAL_REQUIRED");
    }

    [Fact]
    public async Task UnknownApprovalIsRefused()
    {
        _approvals.Setup(a => a.GetApprovalRequestAsync(ApprovalId)).ThrowsAsync(new KeyNotFoundException());

        var decision = await Gate().AuthorizeAndConsumeAsync(Claim());

        Assert.Equal("APPROVAL_NOT_FOUND", decision.Code);
        VerifyRefusalPublished("APPROVAL_NOT_FOUND");
    }

    [Theory]
    [InlineData(ApprovalStatus.Pending, "APPROVAL_NOT_GRANTED")]
    [InlineData(ApprovalStatus.Rejected, "APPROVAL_NOT_GRANTED")]
    [InlineData(ApprovalStatus.Expired, "APPROVAL_NOT_GRANTED")]
    [InlineData(ApprovalStatus.Executed, "APPROVAL_ALREADY_CONSUMED")]
    public async Task OnlyAnApprovedUnconsumedApprovalAuthorises(ApprovalStatus status, string expected)
    {
        var request = Approved();
        request.Status = status;
        Returns(request);

        var decision = await Gate().AuthorizeAndConsumeAsync(Claim());

        Assert.False(decision.Authorized);
        Assert.Equal(expected, decision.Code);
        _approvals.Verify(a => a.MarkApprovalExecutedAsync(It.IsAny<string>(), It.IsAny<CancellationToken>()), Times.Never);
    }

    [Fact]
    public async Task ApprovalForAnotherPaymentTypeIsRefused()
    {
        var request = Approved();
        request.PaymentType = "force_settlement";
        Returns(request);

        var decision = await Gate().AuthorizeAndConsumeAsync(Claim());

        Assert.Equal("APPROVAL_TYPE_MISMATCH", decision.Code);
    }

    public static TheoryData<CryptoWithdrawalApprovalClaim> MismatchedClaims => new()
    {
        Claim(amount: 0.12345679m),
        Claim(asset: "ETH"),
        Claim(vault: "vault-btc-02"),
        Claim(destination: Destination + "x"),
        Claim(destination: Destination.ToUpperInvariant()),
    };

    [Theory]
    [MemberData(nameof(MismatchedClaims))]
    public async Task ApprovalMustMatchTheWithdrawalExactly(CryptoWithdrawalApprovalClaim claim)
    {
        Returns(Approved());

        var decision = await Gate().AuthorizeAndConsumeAsync(claim);

        Assert.Equal("APPROVAL_MISMATCH", decision.Code);
        _approvals.Verify(a => a.MarkApprovalExecutedAsync(It.IsAny<string>(), It.IsAny<CancellationToken>()), Times.Never);
    }

    [Fact]
    public async Task MakerApprovingTheirOwnRequestDoesNotCountAsAChecker()
    {
        Returns(Approved(new ApprovalVote { VoterId = "MAKER@korenet.cloud", Decision = VoteDecision.Approve }));

        var decision = await Gate().AuthorizeAndConsumeAsync(Claim());

        Assert.Equal("APPROVAL_CHECKER_MISSING", decision.Code);
    }

    [Fact]
    public async Task RejectingVotesDoNotCountAsApprovals()
    {
        Returns(Approved(
            new ApprovalVote { VoterId = "checker@korenet.cloud", Decision = VoteDecision.Reject },
            new ApprovalVote { VoterId = "other@korenet.cloud", Decision = VoteDecision.Abstain }));

        var decision = await Gate().AuthorizeAndConsumeAsync(Claim());

        Assert.Equal("APPROVAL_CHECKER_MISSING", decision.Code);
    }

    [Theory]
    [InlineData("BTC")]
    [InlineData("bitcoin")]
    public async Task MatchingApprovalIsConsumedOnce(string asset)
    {
        Returns(Approved());
        _approvals.Setup(a => a.MarkApprovalExecutedAsync(ApprovalId, It.IsAny<CancellationToken>())).ReturnsAsync(true);

        var decision = await Gate().AuthorizeAndConsumeAsync(Claim(asset: asset));

        Assert.True(decision.Authorized);
        Assert.Equal("maker@korenet.cloud", decision.MakerId);
        _approvals.Verify(a => a.MarkApprovalExecutedAsync(ApprovalId, It.IsAny<CancellationToken>()), Times.Once);
        _audit.Verify(a => a.LogAsync("CryptoWithdrawalApprovalConsumed", It.IsAny<object>()), Times.Once);
        _events.Verify(e => e.PublishAsync(It.IsAny<string>(), It.IsAny<object>(), It.IsAny<CancellationToken>()), Times.Never);
    }

    [Fact]
    public async Task FailureToConsumeRefusesTheWithdrawal()
    {
        Returns(Approved());
        _approvals.Setup(a => a.MarkApprovalExecutedAsync(ApprovalId, It.IsAny<CancellationToken>())).ReturnsAsync(false);

        var decision = await Gate().AuthorizeAndConsumeAsync(Claim());

        Assert.False(decision.Authorized);
        Assert.Equal("APPROVAL_CONSUME_FAILED", decision.Code);
    }

    [Fact]
    public async Task BusOutageDoesNotTurnARefusalIntoAnAuthorisation()
    {
        _events.Setup(e => e.PublishAsync(It.IsAny<string>(), It.IsAny<object>(), It.IsAny<CancellationToken>()))
            .ThrowsAsync(new InvalidOperationException("bus down"));

        var decision = await Gate().AuthorizeAndConsumeAsync(Claim(approvalId: null));

        Assert.False(decision.Authorized);
        Assert.Equal("APPROVAL_REQUIRED", decision.Code);
    }

    [Fact]
    public async Task ConcurrentUseOfOneApprovalAuthorisesOnlyOnce()
    {
        var request = Approved();
        _approvals.Setup(a => a.GetApprovalRequestAsync(ApprovalId)).ReturnsAsync(() => request);
        _approvals.Setup(a => a.MarkApprovalExecutedAsync(ApprovalId, It.IsAny<CancellationToken>()))
            .Callback(() => request.Status = ApprovalStatus.Executed)
            .ReturnsAsync(true);

        var gate = Gate();
        var results = await Task.WhenAll(
            gate.AuthorizeAndConsumeAsync(Claim()),
            gate.AuthorizeAndConsumeAsync(Claim()));

        Assert.Single(results, r => r.Authorized);
        Assert.Single(results, r => r.Code == "APPROVAL_ALREADY_CONSUMED");
    }
}

public sealed class VaultWithdrawalServiceApprovalTests
{
    private readonly Mock<IVaultHandler> _vault = new();
    private readonly Mock<ICryptoWithdrawalApprovalGate> _gate = new(MockBehavior.Strict);
    private readonly Mock<IKoreIdService> _koreIds = new();

    private VaultWithdrawalService Service()
    {
        _vault.Setup(v => v.GetBalanceAsync(It.IsAny<string>())).ReturnsAsync(1_000_000d);
        _koreIds.Setup(k => k.GenerateTransactionKoreId()).Returns("TX-TEST");
        return new VaultWithdrawalService(
            _vault.Object,
            Mock.Of<IPdfConfirmationService>(),
            Mock.Of<IAuditTrail>(),
            _koreIds.Object,
            new FabricServiceTokenProvider(new ConfigurationBuilder().Build()),
            _gate.Object);
    }

    [Theory]
    [InlineData("BTC")]
    [InlineData("ETH")]
    [InlineData("USDT")]
    [InlineData("USDC")]
    public async Task RefusedApprovalNeverBroadcastsOrDebits(string asset)
    {
        _gate.Setup(g => g.AuthorizeAndConsumeAsync(It.IsAny<CryptoWithdrawalApprovalClaim>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(CryptoWithdrawalApprovalDecision.Deny("APPROVAL_REQUIRED", "no approval", null));

        var result = await Service().WithdrawCryptoAsync(
            "vault-1", asset, 1m, "dest", "mainnet", "standard", "memo", "idem-1",
            bypassBitcoinCore: false, useHotWallet: false, approvalRequestId: null);

        Assert.False(result.Success);
        Assert.Equal(CryptoWithdrawalResult.ApprovalRefusedStatus, result.Status);
        Assert.Equal("APPROVAL_REQUIRED", result.ErrorDetails);
        _vault.Verify(v => v.UpdateBalanceAsync(It.IsAny<string>(), It.IsAny<double>()), Times.Never);
    }

    [Fact]
    public async Task GateReceivesTheExactWithdrawal()
    {
        CryptoWithdrawalApprovalClaim? seen = null;
        _gate.Setup(g => g.AuthorizeAndConsumeAsync(It.IsAny<CryptoWithdrawalApprovalClaim>(), It.IsAny<CancellationToken>()))
            .Callback<CryptoWithdrawalApprovalClaim, CancellationToken>((c, _) => seen = c)
            .ReturnsAsync(CryptoWithdrawalApprovalDecision.Deny("APPROVAL_MISMATCH", "stop", "appr-1"));

        await Service().WithdrawCryptoAsync(
            "vault-9", "USDC", 25.5m, "0xabc", "ERC20", "standard", "memo", "idem-2",
            bypassBitcoinCore: false, useHotWallet: false, approvalRequestId: "appr-1");

        Assert.NotNull(seen);
        Assert.Equal("appr-1", seen!.ApprovalRequestId);
        Assert.Equal("vault-9", seen.VaultId);
        Assert.Equal("USDC", seen.Cryptocurrency);
        Assert.Equal(25.5m, seen.Amount);
        Assert.Equal("0xabc", seen.DestinationAddress);
        Assert.Equal("TX-TEST", seen.TransactionId);
    }

    [Fact]
    public async Task UnsupportedAssetGoesToManualTreasuryWithoutConsumingAnApproval()
    {
        var result = await Service().WithdrawCryptoAsync(
            "vault-1", "XRP", 1m, "dest", "mainnet", "standard", "memo", "idem-3",
            bypassBitcoinCore: false, useHotWallet: false, approvalRequestId: "appr-2");

        Assert.Equal("pending_manual_processing", result.Status);
        _gate.VerifyNoOtherCalls();
    }
}
